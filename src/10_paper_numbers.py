"""
Step 10: List every number the paper and video may use.

What it does, in plain English:
  Reads the results files written by steps 2-9 and writes one Markdown file,
  results/paper_numbers.md, with each number the paper may quote and the file
  and key it comes from (for example `metrics.json · test.logistic_regression.caught`).
  Nothing here computes a new result: it only copies and rounds values that
  are already saved, so the paper can't drift from the pipeline. If a number
  isn't in the output, it doesn't go in the paper.

Input:  results/metrics.json, headline.txt, lachman_replay.json, labels_summary.json,
        perimeter_summary.json, detections_summary.json, dropped_pairs_no_origin.csv;
        dashboard/data/meta.json, lachman_replay.geojson;
        data/raw/wfigs/wfigs_incident_locations_ca.json (download note from step 1)
Output: results/paper_numbers.md
Prints: where the file was written and how many numbers it lists.
Owner: Paper lead.
"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

R = cfg.RESULTS
OUT = R / "paper_numbers.md"


HEADER = """# Paper numbers — ZombieWatch (frozen build)

Every number the paper and video may use, with the file it comes from. Build frozen on 2026-12-12 at the commit
that adds this file: no new features or model changes after it. If a number isn't in this list, it doesn't go in
the paper. To check one: open the file and follow the key path (e.g. `metrics.json · test.logistic_regression.caught`).
All results files are written by the numbered scripts in `src/` (`make all`); this file is written from them by
`src/10_paper_numbers.py` (`make numbers`), never typed by hand. Percentages are rounded to one decimal here; round the same way everywhere.

**Wording rules for the paper:** the FIRMS result to quote is the *leakage-checked* one (section 3), never the raw
12 of 20. The Lachman score is an extrapolation (8 acres, smaller than every training fire). Weather is ERA5
reanalysis standing in for the forecast."""

NOT_SOURCED = """
## Not yet sourced — do not use until a script produces them
- Any NWS forecast or Red Flag Warning for Jan 5–7, 2025 (not pulled).
- Lachman's "8 acres" and "4:46 a.m." from news: confirm which article says so (`submission/references.md`, item 9 to-do). 4:46 PT is in the WFIGS record.
- Statewide FIRMS counts clipped to the California border (we only clip to a bounding box).
"""


def main():
    m = json.loads((R/"metrics.json").read_text())
    lr = json.loads((R/"lachman_replay.json").read_text())
    lab = json.loads((R/"labels_summary.json").read_text())
    per = json.loads((R/"perimeter_summary.json").read_text())
    det = json.loads((R/"detections_summary.json").read_text())
    meta = json.loads((cfg.DASHBOARD_DATA / "meta.json").read_text())
    dropped = len(pd.read_csv(R/"dropped_pairs_no_origin.csv"))
    wfigs = json.loads(cfg.WFIGS_FILE.with_suffix(".json").read_text())

    P = lambda x: "n/a" if x is None else f"{100*x:.1f}%"
    CI = lambda c: f"{100*c[0]:.1f}–{100*c[1]:.1f}%"
    out = []
    def h(t, quote=None, src=None):
        out.append(f"\n## {t}\n")
        if quote:
            out.append(f"> {quote}\n\n*Source: {src}.*\n")
        out.append("| Number | Value | Source file · key |\n|---|---|---|")
    def row(name, val, src): out.append(f"| {name} | {val} | `{src}` |")

    out.append(HEADER)

    t = m["test"]["logistic_regression"]
    h("1. Headline (containment-day score, test 2023–2025)", (R/"headline.txt").read_text().strip(),
      "`results/headline.txt` (same text as `metrics.json · headline`)")
    row("Test fires (2023–2025)", f"{t['fires']:,}", "metrics.json · test.logistic_regression.fires")
    row("Test reignitions (2 km label)", t["positives"], "metrics.json · test.logistic_regression.positives")
    row("Scars flagged (top 10% cutoff from 2022)", f"{t['flagged']} ({P(t['flagged']/t['fires'])} of fires)", "metrics.json · test.logistic_regression.flagged")
    row("Reignitions caught", f"{t['caught']} of {t['positives']}", "metrics.json · test.logistic_regression.caught")
    row("Recall · 95% Wilson CI", f"{P(t['recall'])} · {CI(t['recall_95ci'])}", "metrics.json · test.logistic_regression.recall, recall_95ci")
    row("Precision · 95% CI", f"{P(t['precision'])} · {CI(t['precision_95ci'])}", "metrics.json · test.logistic_regression.precision, precision_95ci")
    row("False alarms per 100 fires", t["false_alarms_per_100_fires"], "metrics.json · test.logistic_regression.false_alarms_per_100_fires")
    row("Confusion matrix (TP / FP / FN / TN)", " / ".join(str(t["confusion_matrix"][k]) for k in ["tp","fp","fn","tn"]), "metrics.json · test.logistic_regression.confusion_matrix")
    row("PR-AUC · ROC-AUC", f"{t['pr_auc']} · {t['roc_auc']}", "metrics.json · test.logistic_regression.pr_auc, roc_auc")
    row("Median lead time (caught fires)", f"{t['median_lead_days']:g} days", "metrics.json · test.logistic_regression.median_lead_days")
    row("Expected caught by random flagging (same rate)", m["expected_caught_by_chance_lr_flag_rate"], "metrics.json · expected_caught_by_chance_lr_flag_rate")
    row("One-sided binomial p (vs. random flagging)", m["p_value_vs_random_flagging"], "metrics.json · p_value_vs_random_flagging")
    for k, name in [("contained_safe", '"Contained = safe" (status quo)'), ("wind_only_rule", "Wind-only rule (gust > 35 mph)"), ("xgboost", "XGBoost (comparison)")]:
        b = m["test"][k]
        row(f"{name}: caught · flagged", f"{b['caught']} of {b['positives']} · {b['flagged']}", f"metrics.json · test.{k}")
    v = m["validation"]["logistic_regression"]
    row("Validation 2022: caught · flagged", f"{v['caught']} of {v['positives']} · {v['flagged']} of {v['fires']}", "metrics.json · validation.logistic_regression")
    s1 = m["sensitivity_1km_label"]["test"]["logistic_regression"]
    row("1 km label (sensitivity), test: caught · flagged", f"{s1['caught']} of {s1['positives']} · {s1['flagged']}", "metrics.json · sensitivity_1km_label.test.logistic_regression")
    row("Top-10% flag cutoff (LR score)", f"{m['alert_rule']['cutoffs_lr']['flag']:.4f}", "metrics.json · alert_rule.cutoffs_lr.flag")

    d = m["daily_rule"]; d5 = d["top_5"]["test"]; dm = d5["daily_rule_send_crew"]
    h("2. Daily rule, N = 5 (dashboard statuses, test 2023–2025)", d["headline"], "`metrics.json · daily_rule.headline`")
    row("Rule", f"Send crew = top {d['rule']['top_n']} AND (gust > {d['rule']['red_flag_gust_mph_over']} mph OR RH < {d['rule']['red_flag_rh_pct_under']}%) in next {d['rule']['forecast_hours']} h", "metrics.json · daily_rule.rule")
    row("Crew sent before the new fire", f"{dm['caught']} of {dm['positives']}", "metrics.json · daily_rule.top_5.test.daily_rule_send_crew.caught")
    row("Recall · 95% CI", f"{P(dm['recall'])} · {CI(dm['recall_95ci'])}", "metrics.json · daily_rule.top_5.test.daily_rule_send_crew.recall_95ci")
    row("Scars ever at Send crew", f"{dm['fires_flagged']} of {dm['fires']}", "metrics.json · daily_rule.top_5.test.daily_rule_send_crew.fires_flagged")
    row("Precision · 95% CI", f"{P(dm['precision'])} · {CI(dm['precision_95ci'])}", "metrics.json · daily_rule.top_5.test.daily_rule_send_crew.precision")
    row("Median lead (first Send crew → new fire)", f"{dm['median_lead_days']:g} days", "metrics.json · daily_rule.top_5.test.daily_rule_send_crew.median_lead_days")
    pd_ = d5["send_crew_scars_per_day"]
    row("Send-crew scars per day statewide", f"{pd_['mean']} mean · {pd_['max']} max · {pd_['days_with_any']} of {pd_['days']} days with any", "metrics.json · daily_rule.top_5.test.send_crew_scars_per_day")
    row("Top 5 alone: caught · scars", f"{d5['top_n_alone']['caught']} of 20 · {d5['top_n_alone']['fires_flagged']}", "metrics.json · daily_rule.top_5.test.top_n_alone")
    row("Red flag alone: caught · scars", f"{d5['red_flag_alone']['caught']} of 20 · {d5['red_flag_alone']['fires_flagged']} of {d5['red_flag_alone']['fires']}", "metrics.json · daily_rule.top_5.test.red_flag_alone")
    rr = d["random_ranking_test"]
    row(f"Random ranking ({rr['runs']} shuffles): expected caught · p", f"{rr['expected_caught']} · {rr['p_value_random_catches_at_least_as_many']}", "metrics.json · daily_rule.random_ranking_test")
    vv = d["top_5"]["validation"]["daily_rule_send_crew"]
    row("Validation 2022, N = 5", f"{vv['caught']} of {vv['positives']}", "metrics.json · daily_rule.top_5.validation.daily_rule_send_crew")
    for n in (3, 10):
        e = d[f"top_{n}"]["test"]
        row(f"N = {n} (sensitivity), test: caught · Send-crew scars/day", f"{e['daily_rule_send_crew']['caught']} of 20 · {e['send_crew_scars_per_day']['mean']}", f"metrics.json · daily_rule.top_{n}.test")
        ev = d[f"top_{n}"]["validation"]["daily_rule_send_crew"]
        row(f"N = {n}, validation: caught", f"{ev['caught']} of {ev['positives']}", f"metrics.json · daily_rule.top_{n}.validation.daily_rule_send_crew")

    f = m["firms_v2"]; ft = f["test"]["logistic_regression"]; lk = f["leakage_check_test"]; lf = lk["lr_with_detections_before_new_fire_only"]
    h("3. FIRMS satellite features (model v2, evaluation only) — quote the leakage-checked result", f["headline"],
      f"`metrics.json · firms_v2.headline`. Model v2 is {f['used_by']}")
    row("Test reignitions with any S-NPP detection C+1…C+30", f"{lk['reignitions_with_any_detection_c1_c30']} of 20", "metrics.json · firms_v2.leakage_check_test.reignitions_with_any_detection_c1_c30")
    row("…of those, with any detection before the new fire started", lk["of_those_with_any_detection_before_new_fire"], "metrics.json · firms_v2.leakage_check_test.of_those_with_any_detection_before_new_fire")
    row("**v2 leakage-checked: caught · flagged** (quote this)", f"**{lf['caught']} of {lf['positives']} · {lf['flagged']}**", "metrics.json · firms_v2.leakage_check_test.lr_with_detections_before_new_fire_only")
    row("v2 leakage-checked: recall · precision", f"{P(lf['recall'])} ({CI(lf['recall_95ci'])}) · {P(lf['precision'])}", "metrics.json · firms_v2.leakage_check_test.lr_with_detections_before_new_fire_only")
    row("v2 raw (includes the new fire's own heat): caught · flagged · precision", f"{ft['caught']} of 20 · {ft['flagged']} · {P(ft['precision'])}", "metrics.json · firms_v2.test.logistic_regression")
    row("v1 for comparison: caught · flagged · precision", f"{t['caught']} of 20 · {t['flagged']} · {P(t['precision'])}", "metrics.json · test.logistic_regression")
    row("v2 PR-AUC test (v1 → v2)", " → ".join(str(x) for x in f["change_vs_v1_test"]["logistic_regression"]["pr_auc"]), "metrics.json · firms_v2.change_vs_v1_test.logistic_regression.pr_auc")
    fv = f["validation"]["logistic_regression"]
    row("v2 validation 2022: caught · PR-AUC (v1 PR-AUC)", f"{fv['caught']} of {fv['positives']} · {fv['pr_auc']} ({v['pr_auc']})", "metrics.json · firms_v2.validation.logistic_regression")
    no = f["noaa_sensitivity_test"]
    row("NOAA-20/21 in place of S-NPP (sensitivity): caught", f"{no['caught']} of {no['positives']}", "metrics.json · firms_v2.noaa_sensitivity_test")
    b2 = f["test"]["detection_and_wind_rule"]
    row("Baseline 2 (any detection + gust > 35 mph): caught · flagged", f"{b2['caught']} of 20 · {b2['flagged']}", "metrics.json · firms_v2.test.detection_and_wind_rule")
    x1 = f["sensitivity_1km_label"]
    row("1 km label: v2 raw · leakage-checked", f"{x1['test']['logistic_regression']['caught']} of 11 · {x1['leakage_check_test']['lr_with_detections_before_new_fire_only']['caught']} of 11", "metrics.json · firms_v2.sensitivity_1km_label")
    row("v2 XGBoost: caught", f"{f['test']['xgboost']['caught']} of 20", "metrics.json · firms_v2.test.xgboost")

    h("4. Lachman case study (Jan 1–8, 2025; never trained or tested on)")
    fi = lr["fire"]
    row("WFIGS record", fi["wfigs_id"], "lachman_replay.json · fire.wfigs_id")
    row("Discovered · contained (PT)", f"{fi['discovered_pt'][:16].replace('T',' ')} · {fi['contained_pt'][:16].replace('T',' ')}", "lachman_replay.json · fire.discovered_pt, contained_pt")
    row("Acres used (news) · WFIGS acres", f"{fi['acres_used']} · {fi['wfigs_acres']}", "lachman_replay.json · fire.acres_used, wfigs_acres")
    row("Origin point · distance to Skull Rock trailhead", f"{fi['origin_point'][0]}, {fi['origin_point'][1]} · {fi['skull_rock_trailhead_km']} km", "lachman_replay.json · fire.origin_point, skull_rock_trailhead_km")
    row("Outline", fi["outline"], "lachman_replay.json · fire.outline")
    lp = json.loads((cfg.DASHBOARD_DATA / "lachman_replay.geojson").read_text())["features"][0]["properties"]
    row("Score at containment · band (10th–90th pct, 200 refits), as shown on the dashboard", f"{lp['score']} · {lp['band_lo']}–{lp['band_hi']}", "dashboard/data/lachman_replay.geojson · score, band_lo, band_hi (rounded from the unrounded band; lachman_replay.json stores it to 4 decimals)")
    nr = lr["nearest_recent_scar"]
    row("Nearest recent scar", f"{nr['name']} {nr['year']}, {nr['km']} km", "lachman_replay.json · nearest_recent_scar")
    for dd in lr["days"]:
        row(f"{dd['day']} (C+{dd['day_index']})", f"rank {dd['rank']} of {dd['n_active']} · 72 h gust {dd['gust72_mph']:g} mph · min RH {dd['rh72_pct']:g}% · {dd['status'] or dd['note']}", f"lachman_replay.json · days[{dd['day_index']}]")
    for e in lr["events"]:
        row(e["label"], f"{e['time'][:16].replace('T',' ')} PT ({e['source']})", f"lachman_replay.json · events[{e['key']}]")
    sa = lr["santa_ana_detail"]
    row("Santa Ana onset detail", f"gust {sa['gust_mph']} mph from {sa['direction_deg']:g}° · {sa['hours_meeting_rule']} h meet the rule Jan 1–8", "lachman_replay.json · santa_ana_detail")
    for sat, b in lr["satellite"]["by_satellite"].items():
        for w, lab_ in [("while_burning", "while burning"), ("holdover_contained_to_palisades", "containment → Palisades ignition"), ("palisades_ignition_to_jan8_end", "ignition → end of Jan 8")]:
            x = b[w]
            extra = f" · first {x['first_inside_pt'][:16].replace('T',' ')} PT" if x["first_inside_pt"] else ""
            row(f"VIIRS {sat}, {lab_}", f"{x['inside_scar_375m']} detections in scar +375 m{extra}", f"lachman_replay.json · satellite.by_satellite[{sat}].{w}")

    h("5. Labels")
    row("Fires labeled", f"{lab['fires_labeled']:,} of {lab['fires_in_file']:,}", "labels_summary.json · fires_labeled")
    for k, v_ in lab["positives_by_split"].items():
        row(f"Reignitions, {k} (0.5 / 1 / 2 km)", f"{v_['500m']} / {v_['1000m']} / {v_['2000m']}", f"labels_summary.json · positives_by_split[{k}]")
    row("Reignitions, all years (0.5 / 1 / 2 km)", " / ".join(str(lab["positives"][k]) for k in ["500m", "1000m", "2000m"]), "labels_summary.json · positives")
    row("Candidate pairs dropped: no trusted origin", dropped, "dropped_pairs_no_origin.csv (rows)")
    c = m["counts"]
    row("Model rows train / val / test (fires · positives)", " / ".join(f"{c[s]['fires']:,} · {c[s]['positives']}" for s in ["train", "val", "test"]), "metrics.json · counts")

    h("6. Data sizes")
    row("FRAP perimeter records (all years)", f"{per['filters'][0]['remaining']:,}", "perimeter_summary.json · filters[0]")
    row("Fires kept 2012–2025 (≥ 10 ac, filters applied)", f"{per['fires_kept']:,}", "perimeter_summary.json · fires_kept")
    row("Contained the same day they started", f"{per['contained_same_day']:,}", "perimeter_summary.json · contained_same_day")
    row("NIFC WFIGS California incidents (2014+)", f"{wfigs['rows']:,}", "data/raw/wfigs/wfigs_incident_locations_ca.json · rows (raw folder, not committed; also in CLAUDE.md)")
    for code, name in [("SV-C2", "S-NPP (primary)"), ("J1V-C2", "NOAA-20 (sensitivity)"), ("J2V-C2", "NOAA-21 (sensitivity)")]:
        x = det["sensors"][code]
        row(f"FIRMS {name}: rows in file → CA box → kept", f"{x['in_file']:,} → {x['in_ca_box']:,} → {x['kept']:,} ({x['first_day']} … {x['last_day']})", f"detections_summary.json · sensors.{code}")
        row(f"FIRMS {name}: fires with any detection C+1…C+30", f"{x['fires_with_post_containment']:,} of {sum(det['sensors'][code]['fires_by_year'].values()):,} ({P(x['share_of_fires_with_post_containment'])})", f"detections_summary.json · sensors.{code}.fires_with_post_containment")
    row("Dashboard scars (2023–2025 daily list)", f"{meta['scars']:,}", "dashboard/data/meta.json · scars")
    row("Dashboard VIIRS points: scars · replay box", f"{meta['firms']['scar_points']} · {meta['firms']['replay_points']}", "dashboard/data/meta.json · firms")

    out.append(NOT_SOURCED)
    OUT.write_text("\n".join(out) + "\n")
    print(f"[10_paper_numbers] wrote {OUT.relative_to(cfg.ROOT)}: {sum(1 for x in out if x.startswith('| ') and not x.startswith('| Number'))} numbers")


if __name__ == "__main__":
    main()
