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
     (The FIRMS-based Baseline 2 waits for the satellite data.)
  5. Scores the same model on the 1 km label as a sensitivity check.
  6. Refits the model 200 times on resampled training data to give every
     fire's score an uncertainty band (10th-90th percentile).

Input:  data/processed/features.csv
Output: results/metrics.json (all numbers, incl. the headline sentence)
        results/headline.txt
        results/caught_vs_missed.png
        results/predictions.csv (every fire's score, band and status)
        results/model_lr.json (weights, so the dashboard can explain scores)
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

IN = cfg.PROCESSED / "features.csv"
OUT_METRICS = cfg.RESULTS / "metrics.json"
OUT_HEADLINE = cfg.RESULTS / "headline.txt"
OUT_CHART = cfg.RESULTS / "caught_vs_missed.png"
OUT_PRED = cfg.RESULTS / "predictions.csv"
OUT_MODEL = cfg.RESULTS / "model_lr.json"
X = cfg.MODEL_FEATURES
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


def run(df, label):
    """Train on train, set cutoffs on val, score everything. Returns metrics + per-fire scores."""
    tr, va, te = (df["split"] == s for s in ("train", "val", "test"))
    y = df[label]
    lead = df["days_after_cont"].where(df[label] == 1) if label == "label_primary" else None

    lr = lr_model().fit(df.loc[tr, X], y[tr])
    s_lr = lr.predict_proba(df[X])[:, 1]
    xgb = xgb_model(y[tr]).fit(df.loc[tr, X], y[tr])
    s_xgb = xgb.predict_proba(df[X])[:, 1]
    c_lr, c_xgb = cutoffs(s_lr[va]), cutoffs(s_xgb[va])
    wind = (df["max_gust_mph"] > cfg.BASELINE2_GUST_MPH).values

    methods = {
        "logistic_regression": (s_lr >= c_lr["flag"], s_lr),
        "xgboost": (s_xgb >= c_xgb["flag"], s_xgb),
        "wind_only_rule": (wind, wind.astype(float)),
        "contained_safe": (np.zeros(len(df), bool), np.zeros(len(df))),
    }
    res = {}
    for split_name, m in [("validation", va), ("test", te)]:
        res[split_name] = {k: evaluate(y[m], f[m], s[m], None if lead is None else lead[m].values)
                           for k, (f, s) in methods.items()}
    return res, lr, s_lr, s_xgb, c_lr, c_xgb


def bootstrap_band(df):
    tr = df[df["split"] == "train"]
    pos, neg = tr[tr["label_primary"] == 1], tr[tr["label_primary"] == 0]
    rng = np.random.default_rng(cfg.SEED)
    preds = np.empty((cfg.BOOTSTRAP_RUNS, len(df)))
    for i in range(cfg.BOOTSTRAP_RUNS):
        sample = pd.concat([pos.sample(len(pos), replace=True, random_state=rng.integers(1e9)),
                            neg.sample(len(neg), replace=True, random_state=rng.integers(1e9))])
        preds[i] = lr_model().fit(sample[X], sample["label_primary"]).predict_proba(df[X])[:, 1]
    lo, hi = np.percentile(preds, cfg.BAND_PCT, axis=0)
    return lo, hi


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
    lo, hi = bootstrap_band(df)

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
    }
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_METRICS.write_text(json.dumps(metrics, indent=2))
    OUT_HEADLINE.write_text(headline + "\n")
    OUT_MODEL.write_text(json.dumps({
        "features": X, "mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(),
        "weights": co.coef_[0].tolist(), "intercept": float(co.intercept_[0]), "cutoffs": c_lr}, indent=2))

    status = np.where(s_lr >= c_lr["send_crew"], "SEND CREW", np.where(s_lr >= c_lr["flag"], "RECHECK", "LOWER RISK"))
    pd.DataFrame({"fire_id": df["fire_id"], "name": df["name"], "year": df["year"], "split": df["split"],
                  "score": s_lr.round(4), "band_lo": lo.round(4), "band_hi": hi.round(4),
                  "score_xgb": s_xgb.round(4), "status": status, "label_primary": df["label_primary"],
                  "new_fire_name": df["new_fire_name"], "new_fire_alarm": df["new_fire_alarm"],
                  "days_after_cont": df["days_after_cont"]}).to_csv(OUT_PRED, index=False)
    chart(test, P, N, OUT_CHART)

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
    print(f"\nExpected caught by chance at the LR flag rate: {chance:.1f} "
          f"(one-sided binomial p = {p_luck:.3f} that {m['caught']}+ catches is luck)")
    print("\nLogistic regression weights (per 1 standard deviation; odds ratio > 1 raises risk):")
    for f, c in sorted(coefs.items(), key=lambda kv: -abs(kv[1]["weight_per_sd"])):
        print(f"  {f:<16} {c['weight_per_sd']:+.2f}  (x{c['odds_ratio_per_sd']})")
    print(f"\nHEADLINE: {headline}")
    print(f"\nWrote {', '.join(p.name for p in [OUT_METRICS, OUT_HEADLINE, OUT_CHART, OUT_PRED, OUT_MODEL])} in results/")


if __name__ == "__main__":
    main()
