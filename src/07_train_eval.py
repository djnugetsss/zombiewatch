"""
Step 7: Train the model and test it honestly.

What it does, in plain English:
  1. Splits the fires by year so the model is always tested on years it
     never saw: learn from 2014-2021, set the alert cutoffs on 2022, test
     on 2023-2025. Years are never mixed.
  2. Trains a logistic regression (the main model): it gives each fact a
     weight and adds them up into a risk score. Rare reignitions are given
     extra weight so the model doesn't just say "no" every time.
     An XGBoost model (many small decision trees) is trained the same way,
     only to compare.
  3. Turns scores into alerts: the riskiest 10% of fires (cutoff taken from
     2022 scores) are flagged Recheck or Send crew; the top 3% are Send crew.
  4. Compares against simple baselines on the 2023-2025 test fires:
       - "contained = safe" (today's status quo: never flags anything)
       - wind-only rule: flag if gusts top 35 mph in the 72 h after containment
     (The FIRMS-based Baseline 2, "any detection + gust > 35 mph", is
     reported with model v2 below.)
  5. Scores the same model on the 1 km label as a sensitivity check.
  6. Refits the model 200 times on resampled training data to give every
     fire's score an uncertainty band (10th-90th percentile).
  7. Model v2: the same, plus two satellite facts (S-NPP detections inside
     the scar on days C+1..C+30: how many, and the hottest). It reports
     whether recall and precision changed versus v1, and two checks:
       - leakage: those 30 days are not known at containment, and a new fire
         that starts in or next to the scar adds its own heat. So each test
         reignition is re-scored counting only detections from BEFORE its
         new fire started. Catches that disappear came from the new fire.
       - other satellites: test fires re-scored with NOAA-20/21 detections
         instead of S-NPP (the model itself only ever learns from S-NPP).
     v1 stays the score used by the daily rule, the dashboard and Lachman,
     because v2 needs 30 days of future data.
  8. Tests the dashboard's DAILY rule. Every day, each scar from its
     containment day through C+30 is on a list ranked by risk score.
       SEND CREW  = in the day's top 5 AND the next 72 h show red-flag
                    weather (gust > 40 mph or humidity < 15%)
       RECHECK    = in the top 5 without red-flag weather
       LOWER RISK = everything else (still verify)
     A reignition counts as caught only if the scar was marked SEND CREW on
     a day BEFORE the new fire's start date. It is compared with "red-flag
     weather alone", "top 5 alone" and with randomly shuffled rankings.

Input:  data/processed/features.csv
Output: results/metrics.json (all numbers, incl. the headline sentence)
        results/headline.txt
        results/caught_vs_missed.png
        results/predictions.csv (every fire's score, band and status)
        results/model_lr.json (weights, so the dashboard can explain scores)
        results/model_lr_firms.json (v2 weights, for the record)
        results/model_lr_bootstrap.json (the 200 refits, for Lachman's band in step 8)
        results/daily_status.csv (every scar, every day on the list: rank, forecast, status)
Prints: test results for every method and the headline sentence.
        Every number in the paper and video must come from this output.
Owner: Model lead.
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import binomtest  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402
from shared import daily_status, forecast_by_day, rank_by_day, red_flag, scar_days, to_day  # noqa: E402

IN = cfg.PROCESSED / "features.csv"
OUT_METRICS = cfg.RESULTS / "metrics.json"
OUT_HEADLINE = cfg.RESULTS / "headline.txt"
OUT_CHART = cfg.RESULTS / "caught_vs_missed.png"
OUT_PRED = cfg.RESULTS / "predictions.csv"
OUT_MODEL = cfg.RESULTS / "model_lr.json"
OUT_BOOT = cfg.RESULTS / "model_lr_bootstrap.json"
OUT_DAILY = cfg.RESULTS / "daily_status.csv"
OUT_MODEL_F = cfg.RESULTS / "model_lr_firms.json"
X = cfg.MODEL_FEATURES
XF = cfg.MODEL_FEATURES_FIRMS
FIRMS_COLS = ["log1p_firms_n_30d", "log1p_firms_maxfrp_30d"]
SENS = f"label_{cfg.SENSITIVITY_DISTANCE_M}m"


def wilson(k, n, z=1.96):
    """95% Wilson interval for k successes out of n (works well for small counts)."""
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, mid - half), 3), round(min(1, mid + half), 3)]


def lr_model():
    return make_pipeline(StandardScaler(),
                         LogisticRegression(C=cfg.LR_C, class_weight="balanced", max_iter=2000))


def xgb_model(y):
    pos = int(y.sum())
    return XGBClassifier(**cfg.XGB_PARAMS, scale_pos_weight=(len(y) - pos) / pos, eval_metric="logloss")


def cutoffs(val_scores):
    return {"flag": float(np.percentile(val_scores, 100 - cfg.ALERT_TOP_PCT)),
            "send_crew": float(np.percentile(val_scores, 100 - cfg.SEND_CREW_TOP_PCT))}


def evaluate(y, flagged, score, lead_days):
    y, flagged = np.asarray(y).astype(int), np.asarray(flagged).astype(bool)
    tp = int((flagged & (y == 1)).sum()); fp = int((flagged & (y == 0)).sum())
    fn = int((~flagged & (y == 1)).sum()); tn = int((~flagged & (y == 0)).sum())
    n, pos = len(y), int(y.sum())
    caught_lead = pd.Series(lead_days)[flagged & (y == 1)].dropna() if lead_days is not None else pd.Series(dtype=float)
    out = {
        "fires": n, "positives": pos, "flagged": int(flagged.sum()),
        "caught": tp, "missed": fn,
        "recall": round(tp / pos, 3) if pos else None, "recall_95ci": wilson(tp, pos),
        "precision": round(tp / (tp + fp), 3) if tp + fp else None, "precision_95ci": wilson(tp, tp + fp),
        "false_alarms_per_100_fires": round(100 * fp / n, 1),
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "pr_auc": round(float(average_precision_score(y, score)), 3) if pos else None,
        "roc_auc": round(float(roc_auc_score(y, score)), 3) if 0 < pos < n else None,
        "median_lead_days": float(caught_lead.median()) if len(caught_lead) else None,
    }
    return out


def run(df, label, feats=X):
    """Train on train, set cutoffs on val, score everything. Returns metrics + per-fire scores."""
    tr, va, te = (df["split"] == s for s in ("train", "val", "test"))
    y = df[label]
    lead = df["days_after_cont"].where(df[label] == 1) if label == "label_primary" else None

    lr = lr_model().fit(df.loc[tr, feats], y[tr])
    s_lr = lr.predict_proba(df[feats])[:, 1]
    xgb = xgb_model(y[tr]).fit(df.loc[tr, feats], y[tr])
    s_xgb = xgb.predict_proba(df[feats])[:, 1]
    c_lr, c_xgb = cutoffs(s_lr[va]), cutoffs(s_xgb[va])
    wind = (df["max_gust_mph"] > cfg.BASELINE2_GUST_MPH).values

    methods = {
        "logistic_regression": (s_lr >= c_lr["flag"], s_lr),
        "xgboost": (s_xgb >= c_xgb["flag"], s_xgb),
        "wind_only_rule": (wind, wind.astype(float)),
        "contained_safe": (np.zeros(len(df), bool), np.zeros(len(df))),
    }
    if feats != X:   # CLAUDE.md Baseline 2: any post-containment detection + gust > 35 mph
        b2 = ((df["firms_n_30d"] > 0) & (df["max_gust_mph"] > cfg.BASELINE2_GUST_MPH)).values
        methods["detection_and_wind_rule"] = (b2, b2.astype(float))
    res = {}
    for split_name, m in [("validation", va), ("test", te)]:
        res[split_name] = {k: evaluate(y[m], f[m], s[m], None if lead is None else lead[m].values)
                           for k, (f, s) in methods.items()}
    return res, lr, s_lr, s_xgb, c_lr, c_xgb


def firms_v2(df, v1_test, label):
    """Model v2 (v1 + FIRMS 30-day count and max FRP): compare with v1, then the leakage and NOAA checks."""
    res, lr, s_lr, s_xgb, c_lr, c_xgb = run(df, label, XF)
    te = (df["split"] == "test").values
    y = df[label].values
    lead = df["days_after_cont"].where(df[label] == 1).values if label == "label_primary" else None

    def rescore(cols_from):
        d = df.copy()
        for c, src in cols_from.items():
            d[c] = src
        s = lr.predict_proba(d[XF])[:, 1]
        return evaluate(y[te], (s >= c_lr["flag"])[te], s[te], None if lead is None else lead[te])

    pos = df[label] == 1
    out = {"features": XF, "test": res["test"], "validation": res["validation"], "cutoffs_lr": c_lr,
           "change_vs_v1_test": {}}
    for k in ["logistic_regression", "xgboost"]:
        a, b = v1_test[k], res["test"][k]
        out["change_vs_v1_test"][k] = {
            "caught": [a["caught"], b["caught"]], "flagged": [a["flagged"], b["flagged"]],
            "recall": [a["recall"], b["recall"]], "precision": [a["precision"], b["precision"]],
            "pr_auc": [a["pr_auc"], b["pr_auc"]], "note": "[v1 without FIRMS, v2 with FIRMS]"}
    # Leakage: reignitions keep only detections BEFORE their new fire's start day (non-reignitions unchanged).
    out["leakage_check_test"] = {
        "reignitions_with_any_detection_c1_c30": int((pos & te & (df["firms_n_30d"] > 0)).sum()),
        "of_those_with_any_detection_before_new_fire": int((pos & te & (df["firms_n_before_new"] > 0)).sum()),
        "lr_with_detections_before_new_fire_only": rescore({
            "log1p_firms_n_30d": np.where(pos, np.log1p(df["firms_n_before_new"]), df["log1p_firms_n_30d"]),
            "log1p_firms_maxfrp_30d": np.where(pos, np.log1p(df["firms_maxfrp_before_new"]),
                                               df["log1p_firms_maxfrp_30d"])}),
        "how": "each reignition is re-scored counting only detections from before its new fire's start day; "
               "same model, same cutoffs. Non-reignitions keep all 30 days, so this is a conservative check."}
    # Other satellites: same S-NPP-trained model, test features from NOAA-20/21 instead.
    out["noaa_sensitivity_test"] = rescore({"log1p_firms_n_30d": df["log1p_noaa_firms_n_30d"],
                                            "log1p_firms_maxfrp_30d": df["log1p_noaa_firms_maxfrp_30d"]})
    out["noaa_sensitivity_test"]["how"] = ("S-NPP-trained v2 model, test fires scored with NOAA-20 + NOAA-21 "
                                           "detections in place of S-NPP (NOAA-21 starts Mar 2023)")
    return out, lr, s_lr


def bootstrap_band(df):
    tr = df[df["split"] == "train"]
    pos, neg = tr[tr["label_primary"] == 1], tr[tr["label_primary"] == 0]
    rng = np.random.default_rng(cfg.SEED)
    preds = np.empty((cfg.BOOTSTRAP_RUNS, len(df)))
    refits = []
    for i in range(cfg.BOOTSTRAP_RUNS):
        sample = pd.concat([pos.sample(len(pos), replace=True, random_state=rng.integers(1e9)),
                            neg.sample(len(neg), replace=True, random_state=rng.integers(1e9))])
        m = lr_model().fit(sample[X], sample["label_primary"])
        preds[i] = m.predict_proba(df[X])[:, 1]
        sc, co = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
        refits.append({"mean": sc.mean_.round(8).tolist(), "scale": sc.scale_.round(8).tolist(),
                       "weights": co.coef_[0].round(8).tolist(), "intercept": round(float(co.intercept_[0]), 8)})
    lo, hi = np.percentile(preds, cfg.BAND_PCT, axis=0)
    return lo, hi, refits


# ---------- the dashboard's daily rule ----------
def daily_rows(df, scores):
    """Every scar x every day it is on the list (C+0..C+30), ranked, with the 72 h forecast from that day."""
    fires = pd.DataFrame({"fire_id": df["fire_id"], "cont_day": to_day(df["cont_date"]), "score": scores})
    rows = rank_by_day(scar_days(fires))
    wx = []
    for fid, c in fires[["fire_id", "cont_day"]].itertuples(index=False):
        p = cfg.RAW_WEATHER_WINDOW / f"{fid}.csv"
        if p.exists():
            wx.append(forecast_by_day(pd.read_csv(p), c, cfg.MONITOR_LAST_DAY + 1).reset_index().assign(fire_id=fid))
    rows = rows.merge(pd.concat(wx), on=["fire_id", "day"], how="left")
    rows["has_weather"] = rows["gust72"].notna() & rows["rh72"].notna()
    rows["red_flag"] = red_flag(rows["gust72"], rows["rh72"]) & rows["has_weather"]
    meta = df[["fire_id", "split", "label_primary", "days_after_cont"]]
    rows = rows.merge(meta, on="fire_id")
    # Days that count: every list day for scars that did not reignite; only days BEFORE the new fire's start for those that did.
    rows["before_new_fire"] = (rows["label_primary"] == 0) | (rows["day_index"] < rows["days_after_cont"])
    return rows.sort_values(["day", "fire_id"], kind="mergesort").reset_index(drop=True)


def daily_block(per, col, lead_col=None):
    y, f = per["label_primary"] == 1, per[col]
    tp, fp, pos, n = int((f & y).sum()), int((f & ~y).sum()), int(y.sum()), len(per)
    lead = per.loc[f & y, lead_col].dropna() if lead_col else pd.Series(dtype=float)
    return {"fires": n, "positives": pos, "fires_flagged": int(f.sum()), "caught": tp, "missed": pos - tp,
            "recall": round(tp / pos, 3) if pos else None, "recall_95ci": wilson(tp, pos),
            "precision": round(tp / (tp + fp), 3) if tp + fp else None, "precision_95ci": wilson(tp, tp + fp),
            "false_alarms_per_100_fires": round(100 * fp / n, 1),
            "median_lead_days": float(lead.median()) if len(lead) else None}


def daily_eval(rows, split, top_n):
    """Per-fire results of the daily rule for one split, plus the daily crew workload in that split's years."""
    years = {"val": cfg.VAL_YEARS, "test": cfg.TEST_YEARS}[split]
    r = rows.assign(top=rows["rank"] <= top_n)
    r["send"] = r["top"] & r["red_flag"]
    mine = r[(r["split"] == split) & r["before_new_fire"]]
    assert mine["has_weather"].all(), "missing daily-rule weather: run make weather"
    per = mine.groupby("fire_id").agg(send=("send", "any"), top=("top", "any"), red_flag=("red_flag", "any"),
                                      label_primary=("label_primary", "first"), new_fire_day=("days_after_cont", "first"))
    first_send = mine[mine["send"]].groupby("fire_id")["day_index"].min()
    per["lead_send"] = per["new_fire_day"] - first_send
    days = pd.date_range(f"{min(years)}-01-01", f"{max(years)}-12-31")
    sends = r[r["send"] & r["day"].isin(days)].groupby("day").size().reindex(days, fill_value=0)
    out = {"daily_rule_send_crew": daily_block(per, "send", "lead_send"),
           "top_n_alone": daily_block(per, "top"),
           "red_flag_alone": daily_block(per, "red_flag"),
           "send_crew_scars_per_day": {"mean": round(float(sends.mean()), 2), "max": int(sends.max()),
                                       "days_with_any": int((sends > 0).sum()), "days": len(days)}}
    return out


def random_ranking(rows, df, scores, split, top_n, observed):
    """Same days, same weather, same N, but scores shuffled among fires: how many would be caught by luck?"""
    rng = np.random.default_rng(cfg.SEED)
    code = rows["fire_id"].map(dict(zip(df["fire_id"], range(len(df))))).values
    day_codes = rows["day"].factorize()[0]
    target = ((rows["split"] == split) & (rows["label_primary"] == 1) & rows["before_new_fire"]).values
    rf = rows["red_flag"].values
    caught = []
    for _ in range(cfg.RANDOM_RANKING_RUNS):
        sc = pd.Series(rng.permutation(scores)[code])
        rk = sc.groupby(day_codes).rank(ascending=False, method="first").values
        caught.append(len(set(code[target & rf & (rk <= top_n)])))
    caught = np.array(caught)
    return {"runs": cfg.RANDOM_RANKING_RUNS, "expected_caught": round(float(caught.mean()), 2),
            "p_value_random_catches_at_least_as_many": round(float((caught >= observed).mean()), 4)}


def chart(test, positives, n_test, path):
    rows = [("Logistic regression (main model)", "logistic_regression"),
            ("XGBoost (comparison)", "xgboost"),
            (f"Wind-only rule (gust > {cfg.BASELINE2_GUST_MPH} mph)", "wind_only_rule"),
            ('"Contained = safe" (status quo)', "contained_safe")]
    caught_c, missed_c, ink, ink2 = "#257de0", "#d4d4d4", "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(9, 3.6), dpi=200)
    for i, (name, key) in enumerate(rows):
        m = test[key]
        ax.barh(i, m["caught"], color=caught_c, height=0.55, edgecolor="white", linewidth=2)
        ax.barh(i, m["missed"], left=m["caught"], color=missed_c, height=0.55, edgecolor="white", linewidth=2)
        if m["caught"]:
            ax.text(m["caught"] / 2, i, str(m["caught"]), ha="center", va="center", color="white", fontsize=9, weight="bold")
        if m["missed"]:
            ax.text(m["caught"] + m["missed"] / 2, i, str(m["missed"]), ha="center", va="center", color=ink, fontsize=9)
        ax.text(positives + 0.4, i, f"flags {m['flagged']} of {n_test} fires · "
                f"{m['false_alarms_per_100_fires']:g} false alarms / 100", va="center", fontsize=8, color=ink2)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=9, color=ink)
    ax.invert_yaxis()
    ax.set_xlim(0, positives * 2.1)
    ax.set_xticks(range(0, positives + 1, max(1, positives // 5)))
    ax.set_xlabel(f"Reignitions in 2023–2025 test fires (of {positives})", fontsize=9, color=ink2)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.spines["bottom"].set_bounds(0, positives)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", colors=ink2, labelsize=8)
    ax.set_title("Caught (blue) vs. missed (gray) reignitions on fires the model never saw",
                 fontsize=10, color=ink, loc="left")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=caught_c, label="Caught"), Patch(color=missed_c, label="Missed")],
              loc="upper right", bbox_to_anchor=(1, -0.07), ncol=2, fontsize=8, frameon=False)
    fig.text(0.01, 0.01, f"Label: new fire whose origin is within {cfg.NEW_FIRE_DISTANCE_M / 1000:g} km of the scar, "
             f"1–30 days after containment. Model cutoffs = top {cfg.ALERT_TOP_PCT}% of 2022 validation scores. "
             "Source: results/metrics.json", fontsize=6.5, color=ink2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main():
    df = pd.read_csv(IN)
    df = df[df["split"].isin(["train", "val", "test"])].reset_index(drop=True)
    counts = df.groupby("split").agg(fires=("fire_id", "size"), positives=("label_primary", "sum"))
    print(f"[07_train_eval] {len(df):,} fires; features: {', '.join(X)}")
    print(counts.loc[["train", "val", "test"]].to_string())

    res, lr, s_lr, s_xgb, c_lr, c_xgb = run(df, "label_primary")
    sens, *_ = run(df, SENS)
    lo, hi, refits = bootstrap_band(df)
    v2, lr_f, s_lr_f = firms_v2(df, res["test"], "label_primary")
    v2_sens, *_ = firms_v2(df, sens["test"], SENS)

    test = res["test"]
    P, N = test["logistic_regression"]["positives"], test["logistic_regression"]["fires"]
    m = test["logistic_regression"]
    chance = P * m["flagged"] / N
    # Could this many catches be luck? One-sided binomial test against flagging the same share at random.
    p_luck = float(binomtest(m["caught"], P, m["flagged"] / N, alternative="greater").pvalue)
    ci = m["recall_95ci"]
    lead = f", a median of {m['median_lead_days']:g} days before the new fire started" if m["median_lead_days"] else ""
    headline = (f"On {N:,} California fires contained in 2023–2025 that it never saw, ZombieWatch's logistic regression "
                f"flagged {m['flagged']} scars ({m['flagged'] / N:.0%}) and caught {m['caught']} of {P} reignitions "
                f"(recall {m['recall']:.0%}, 95% CI {ci[0]:.0%}–{ci[1]:.0%}){lead}, versus 0 of {P} for "
                f"\"contained = safe\" and about {chance:.1f} expected by flagging the same number of scars at random.")

    # ---------- the dashboard's daily rule ----------
    rows = daily_rows(df, s_lr)
    TOPN = cfg.DAILY_TOP_N
    daily = {"rule": {"top_n": TOPN, "red_flag_gust_mph_over": cfg.RED_FLAG_GUST_MPH,
                      "red_flag_rh_pct_under": cfg.RED_FLAG_RH_PCT, "forecast_hours": cfg.HORIZON_HOURS,
                      "list_days": f"C+0 .. C+{cfg.MONITOR_LAST_DAY}",
                      "caught_means": "marked SEND CREW on a day before the new fire's start date",
                      "n_chosen": "before any daily-rule numbers were computed (assumed crew capacity)"}}
    for n in cfg.DAILY_TOP_N_SENSITIVITY:
        daily[f"top_{n}"] = {"validation": daily_eval(rows, "val", n), "test": daily_eval(rows, "test", n)}
    d = daily[f"top_{TOPN}"]["test"]
    dm = d["daily_rule_send_crew"]
    daily["random_ranking_test"] = random_ranking(rows, df, s_lr, "test", TOPN, dm["caught"])
    dci = dm["recall_95ci"]
    daily["headline"] = (
        f"Under the daily rule (top {TOPN} scars statewide AND red-flag weather in the next 72 h), ZombieWatch would "
        f"have sent a crew to {dm['caught']} of {dm['positives']} 2023–2025 scars before their new fire started "
        f"(recall {dm['recall']:.0%}, 95% CI {dci[0]:.0%}–{dci[1]:.0%}), with on average "
        f"{d['send_crew_scars_per_day']['mean']:.1f} Send-crew scars a day statewide; shuffling the ranking at random "
        f"catches about {daily['random_ranking_test']['expected_caught']:.1f}.")

    # ---------- model v2 (FIRMS) vs v1 ----------
    a, b = m, v2["test"]["logistic_regression"]
    lk = v2["leakage_check_test"]
    lkb = lk["lr_with_detections_before_new_fire_only"]

    def prec(v):
        return "n/a" if v is None else f"{v:.0%}"
    leak_lost = b["caught"] - lkb["caught"]
    firms_sentence = (
        f"Adding NASA FIRMS satellite detections from the 30 days after containment (model v2, evaluation only) "
        f"caught {b['caught']} of {P} instead of {a['caught']} (precision {prec(a['precision'])} → {prec(b['precision'])}), "
        f"but {leak_lost} of those catches came from the new fire's own heat: counting only detections from before "
        f"each new fire started, v2 catches {lkb['caught']} (precision {prec(lkb['precision'])}). Only "
        f"{lk['of_those_with_any_detection_before_new_fire']} of the {P} test reignitions showed any satellite heat "
        f"in the scar before its new fire.")
    headline = headline + " " + firms_sentence
    sf = lr_f.named_steps["standardscaler"]; cf = lr_f.named_steps["logisticregression"]
    v2["lr_weights"] = {f: {"weight_per_sd": round(float(w), 3), "odds_ratio_per_sd": round(float(np.exp(w)), 2)}
                        for f, w in zip(XF, cf.coef_[0])}
    v2["sensitivity_1km_label"] = {"test": v2_sens["test"], "leakage_check_test": v2_sens["leakage_check_test"]}
    v2["headline"] = firms_sentence
    v2["used_by"] = ("evaluation only; the daily rule, dashboard and Lachman replay keep the v1 score, "
                     "because v2's features need 30 days of future data")

    sc = lr.named_steps["standardscaler"]; co = lr.named_steps["logisticregression"]
    coefs = {f: {"weight_per_sd": round(float(w), 3), "odds_ratio_per_sd": round(float(np.exp(w)), 2)}
             for f, w in zip(X, co.coef_[0])}

    metrics = {
        "label": f"primary: new FRAP fire whose origin is within {cfg.NEW_FIRE_DISTANCE_M} m of the scar, "
                 f"{cfg.HOLDOVER_START_DAYS}-{cfg.HOLDOVER_END_DAYS} days after containment",
        "unit": "one row per fire, scored on its containment day",
        "years": {"train": [min(cfg.TRAIN_YEARS), max(cfg.TRAIN_YEARS)], "val": cfg.VAL_YEARS, "test": cfg.TEST_YEARS},
        "counts": {s: {k: int(v) for k, v in r.items()} for s, r in counts.iterrows()},
        "features": X,
        "alert_rule": {"flag_top_pct": cfg.ALERT_TOP_PCT, "send_crew_top_pct": cfg.SEND_CREW_TOP_PCT,
                       "cutoffs_lr": c_lr, "cutoffs_xgb": c_xgb, "set_on": "validation (2022)"},
        "test": test, "validation": res["validation"],
        "sensitivity_1km_label": {"test": sens["test"]},
        "expected_caught_by_chance_lr_flag_rate": round(chance, 2),
        "p_value_vs_random_flagging": round(p_luck, 4),
        "lr_weights": coefs,
        "headline": headline,
        "daily_rule": daily,
        "firms_v2": v2,
    }
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_METRICS.write_text(json.dumps(metrics, indent=2))
    OUT_HEADLINE.write_text(headline + "\n")
    OUT_MODEL.write_text(json.dumps({
        "features": X, "mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(),
        "weights": co.coef_[0].tolist(), "intercept": float(co.intercept_[0]), "cutoffs": c_lr}, indent=2))

    OUT_MODEL_F.write_text(json.dumps({
        "features": XF, "mean": sf.mean_.tolist(), "scale": sf.scale_.tolist(),
        "weights": cf.coef_[0].tolist(), "intercept": float(cf.intercept_[0]), "cutoffs": v2["cutoffs_lr"],
        "note": v2["used_by"]}, indent=2))

    status = np.where(s_lr >= c_lr["send_crew"], "SEND CREW", np.where(s_lr >= c_lr["flag"], "RECHECK", "LOWER RISK"))
    pd.DataFrame({"fire_id": df["fire_id"], "name": df["name"], "year": df["year"], "split": df["split"],
                  "score": s_lr.round(4), "band_lo": lo.round(4), "band_hi": hi.round(4),
                  "score_xgb": s_xgb.round(4), "score_firms_v2": s_lr_f.round(4), "status": status, "label_primary": df["label_primary"],
                  "new_fire_name": df["new_fire_name"], "new_fire_alarm": df["new_fire_alarm"],
                  "days_after_cont": df["days_after_cont"]}).to_csv(OUT_PRED, index=False)
    chart(test, P, N, OUT_CHART)
    OUT_BOOT.write_text(json.dumps({"features": X, "band_pct": cfg.BAND_PCT, "refits": refits}))
    keep = rows[rows["has_weather"]]
    pd.DataFrame({"fire_id": keep["fire_id"], "day": keep["day"].dt.strftime("%Y-%m-%d"),
                  "day_index": keep["day_index"], "rank": keep["rank"], "n_active": keep["n_active"],
                  "gust72": keep["gust72"].round(1), "rh72": keep["rh72"].round(0),
                  "red_flag": keep["red_flag"].astype(int),
                  "status": daily_status(keep["rank"], keep["red_flag"], cfg.DAILY_TOP_N)}).to_csv(OUT_DAILY, index=False)

    # ---------- Printed summary ----------
    def show(title, block):
        print(f"\n{title}")
        print(f"  {'method':<22}{'caught':>8}{'flagged':>9}{'recall':>8}{'precision':>11}{'FA/100':>8}{'PR-AUC':>8}")
        for k, v in block.items():
            print(f"  {k:<22}{v['caught']:>4} /{v['positives']:<3}{v['flagged']:>8}{(v['recall'] or 0):>8.0%}"
                  f"{(v['precision'] or 0):>11.0%}{v['false_alarms_per_100_fires']:>8}{(v['pr_auc'] or 0):>8.3f}")
    show("TEST 2023-2025, 2 km label (primary):", test)
    show("VALIDATION 2022, 2 km label:", res["validation"])
    show("TEST 2023-2025, 1 km label (sensitivity):", sens["test"])
    show("TEST 2023-2025, 2 km label, MODEL v2 (+ FIRMS C+1..C+30):", v2["test"])
    show("VALIDATION 2022, 2 km label, MODEL v2:", v2["validation"])
    show("TEST 2023-2025, 1 km label, MODEL v2:", v2_sens["test"])
    for name, blk in [("leakage check (before new fire only)", lkb), ("NOAA-20/21 instead of S-NPP", v2["noaa_sensitivity_test"])]:
        print(f"  v2 LR, {name}: caught {blk['caught']} / {blk['positives']}, flagged {blk['flagged']}, "
              f"precision {prec(blk['precision'])}")
    print(f"  test reignitions with any S-NPP detection C+1..C+30: {lk['reignitions_with_any_detection_c1_c30']}; "
          f"with any before the new fire: {lk['of_those_with_any_detection_before_new_fire']}")
    print("  v2 weights: " + ", ".join(f"{f} {c['weight_per_sd']:+.2f}" for f, c in v2["lr_weights"].items() if f in FIRMS_COLS))

    print(f"\nExpected caught by chance at the LR flag rate: {chance:.1f} "
          f"(one-sided binomial p = {p_luck:.3f} that {m['caught']}+ catches is luck)")
    print("\nLogistic regression weights (per 1 standard deviation; odds ratio > 1 raises risk):")
    for f, c in sorted(coefs.items(), key=lambda kv: -abs(kv[1]["weight_per_sd"])):
        print(f"  {f:<16} {c['weight_per_sd']:+.2f}  (x{c['odds_ratio_per_sd']})")
    print(f"\nHEADLINE: {headline}")

    print(f"\nDAILY RULE (top N + red flag: gust > {cfg.RED_FLAG_GUST_MPH} mph or RH < {cfg.RED_FLAG_RH_PCT}% "
          f"in the next {cfg.HORIZON_HOURS} h). Caught = Send crew before the new fire's start date.")
    print(f"  {'N':>3} {'split':<6}{'method':<16}{'caught':>8}{'fires sent':>12}{'FA/100':>8}{'crews/day':>11}{'lead':>6}")
    for n in cfg.DAILY_TOP_N_SENSITIVITY:
        for sp in ["validation", "test"]:
            e = daily[f"top_{n}"][sp]
            for k, lab in [("daily_rule_send_crew", "daily rule"), ("top_n_alone", "top N alone"),
                           ("red_flag_alone", "red flag alone")]:
                v = e[k]
                cpd = f"{e['send_crew_scars_per_day']['mean']:.2f}" if k == "daily_rule_send_crew" else ""
                print(f"  {n:>3} {sp[:5]:<6}{lab:<16}{v['caught']:>4} /{v['positives']:<3}{v['fires_flagged']:>10}"
                      f"{v['false_alarms_per_100_fires']:>8}{cpd:>11}{v['median_lead_days'] or '':>6}")
    rr = daily["random_ranking_test"]
    print(f"  random ranking (test, N={cfg.DAILY_TOP_N}, {rr['runs']} shuffles): expected {rr['expected_caught']} caught; "
          f"p = {rr['p_value_random_catches_at_least_as_many']} that luck catches {dm['caught']}+")
    print(f"\nDAILY HEADLINE: {daily['headline']}")
    print(f"\nWrote {', '.join(p.name for p in [OUT_METRICS, OUT_HEADLINE, OUT_CHART, OUT_PRED, OUT_MODEL, OUT_MODEL_F, OUT_BOOT, OUT_DAILY])} in results/")


if __name__ == "__main__":
    main()
