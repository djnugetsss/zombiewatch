# Paper numbers — ZombieWatch (frozen build)

Every number the paper and video may use, with the file it comes from. Build frozen on 2026-12-12 at the commit
that adds this file: no new features or model changes after it. If a number isn't in this list, it doesn't go in
the paper. To check one: open the file and follow the key path (e.g. `metrics.json · test.logistic_regression.caught`).
All results files are written by the numbered scripts in `src/` (`make all`); this file is written from them by
`src/10_paper_numbers.py` (`make numbers`), never typed by hand. Percentages are rounded to one decimal here; round the same way everywhere.

**Wording rules for the paper:** the FIRMS result to quote is the *leakage-checked* one (section 3), never the raw
12 of 20. The Lachman score is an extrapolation (8 acres, smaller than every training fire). Weather is ERA5
reanalysis standing in for the forecast.

## 1. Headline (containment-day score, test 2023–2025)

> On 955 California fires contained in 2023–2025 that it never saw, ZombieWatch's logistic regression flagged 208 scars (22%) and caught 9 of 20 reignitions (recall 45%, 95% CI 26%–66%), a median of 17 days before the new fire started, versus 0 of 20 for "contained = safe" and about 4.4 expected by flagging the same number of scars at random. Adding NASA FIRMS satellite detections from the 30 days after containment (model v2, evaluation only) caught 12 of 20 instead of 9 (precision 4% → 5%), but 2 of those catches came from the new fire's own heat: counting only detections from before each new fire started, v2 catches 10 (precision 4%). Only 1 of the 20 test reignitions showed any satellite heat in the scar before its new fire.

*Source: `results/headline.txt` (same text as `metrics.json · headline`).*

| Number | Value | Source file · key |
|---|---|---|
| Test fires (2023–2025) | 955 | `metrics.json · test.logistic_regression.fires` |
| Test reignitions (2 km label) | 20 | `metrics.json · test.logistic_regression.positives` |
| Scars flagged (top 10% cutoff from 2022) | 208 (21.8% of fires) | `metrics.json · test.logistic_regression.flagged` |
| Reignitions caught | 9 of 20 | `metrics.json · test.logistic_regression.caught` |
| Recall · 95% Wilson CI | 45.0% · 25.8–65.8% | `metrics.json · test.logistic_regression.recall, recall_95ci` |
| Precision · 95% CI | 4.3% · 2.3–8.0% | `metrics.json · test.logistic_regression.precision, precision_95ci` |
| False alarms per 100 fires | 20.8 | `metrics.json · test.logistic_regression.false_alarms_per_100_fires` |
| Confusion matrix (TP / FP / FN / TN) | 9 / 199 / 11 / 736 | `metrics.json · test.logistic_regression.confusion_matrix` |
| PR-AUC · ROC-AUC | 0.039 · 0.644 | `metrics.json · test.logistic_regression.pr_auc, roc_auc` |
| Median lead time (caught fires) | 17 days | `metrics.json · test.logistic_regression.median_lead_days` |
| Expected caught by random flagging (same rate) | 4.36 | `metrics.json · expected_caught_by_chance_lr_flag_rate` |
| One-sided binomial p (vs. random flagging) | 0.0174 | `metrics.json · p_value_vs_random_flagging` |
| "Contained = safe" (status quo): caught · flagged | 0 of 20 · 0 | `metrics.json · test.contained_safe` |
| Wind-only rule (gust > 35 mph): caught · flagged | 1 of 20 · 101 | `metrics.json · test.wind_only_rule` |
| XGBoost (comparison): caught · flagged | 6 of 20 · 149 | `metrics.json · test.xgboost` |
| Validation 2022: caught · flagged | 2 of 8 · 23 of 227 | `metrics.json · validation.logistic_regression` |
| 1 km label (sensitivity), test: caught · flagged | 4 of 11 · 204 | `metrics.json · sensitivity_1km_label.test.logistic_regression` |
| Top-10% flag cutoff (LR score) | 0.6894 | `metrics.json · alert_rule.cutoffs_lr.flag` |

## 2. Daily rule, N = 5 (dashboard statuses, test 2023–2025)

> Under the daily rule (top 5 scars statewide AND red-flag weather in the next 72 h), ZombieWatch would have sent a crew to 6 of 20 2023–2025 scars before their new fire started (recall 30%, 95% CI 14%–52%), with on average 2.0 Send-crew scars a day statewide; shuffling the ranking at random catches about 2.9.

*Source: `metrics.json · daily_rule.headline`.*

| Number | Value | Source file · key |
|---|---|---|
| Rule | Send crew = top 5 AND (gust > 40 mph OR RH < 15%) in next 72 h | `metrics.json · daily_rule.rule` |
| Crew sent before the new fire | 6 of 20 | `metrics.json · daily_rule.top_5.test.daily_rule_send_crew.caught` |
| Recall · 95% CI | 30.0% · 14.5–51.9% | `metrics.json · daily_rule.top_5.test.daily_rule_send_crew.recall_95ci` |
| Scars ever at Send crew | 201 of 955 | `metrics.json · daily_rule.top_5.test.daily_rule_send_crew.fires_flagged` |
| Precision · 95% CI | 3.0% · 1.4–6.4% | `metrics.json · daily_rule.top_5.test.daily_rule_send_crew.precision` |
| Median lead (first Send crew → new fire) | 21 days | `metrics.json · daily_rule.top_5.test.daily_rule_send_crew.median_lead_days` |
| Send-crew scars per day statewide | 1.98 mean · 5 max · 725 of 1096 days with any | `metrics.json · daily_rule.top_5.test.send_crew_scars_per_day` |
| Top 5 alone: caught · scars | 6 of 20 · 261 | `metrics.json · daily_rule.top_5.test.top_n_alone` |
| Red flag alone: caught · scars | 19 of 20 · 866 of 955 | `metrics.json · daily_rule.top_5.test.red_flag_alone` |
| Random ranking (500 shuffles): expected caught · p | 2.94 · 0.034 | `metrics.json · daily_rule.random_ranking_test` |
| Validation 2022, N = 5 | 1 of 8 | `metrics.json · daily_rule.top_5.validation.daily_rule_send_crew` |
| N = 3 (sensitivity), test: caught · Send-crew scars/day | 3 of 20 · 1.26 | `metrics.json · daily_rule.top_3.test` |
| N = 3, validation: caught | 1 of 8 | `metrics.json · daily_rule.top_3.validation.daily_rule_send_crew` |
| N = 10 (sensitivity), test: caught · Send-crew scars/day | 7 of 20 · 3.57 | `metrics.json · daily_rule.top_10.test` |
| N = 10, validation: caught | 4 of 8 | `metrics.json · daily_rule.top_10.validation.daily_rule_send_crew` |

## 3. FIRMS satellite features (model v2, evaluation only) — quote the leakage-checked result

> Adding NASA FIRMS satellite detections from the 30 days after containment (model v2, evaluation only) caught 12 of 20 instead of 9 (precision 4% → 5%), but 2 of those catches came from the new fire's own heat: counting only detections from before each new fire started, v2 catches 10 (precision 4%). Only 1 of the 20 test reignitions showed any satellite heat in the scar before its new fire.

*Source: `metrics.json · firms_v2.headline`. Model v2 is evaluation only; the daily rule, dashboard and Lachman replay keep the v1 score, because v2's features need 30 days of future data.*

| Number | Value | Source file · key |
|---|---|---|
| Test reignitions with any S-NPP detection C+1…C+30 | 3 of 20 | `metrics.json · firms_v2.leakage_check_test.reignitions_with_any_detection_c1_c30` |
| …of those, with any detection before the new fire started | 1 | `metrics.json · firms_v2.leakage_check_test.of_those_with_any_detection_before_new_fire` |
| **v2 leakage-checked: caught · flagged** (quote this) | **10 of 20 · 230** | `metrics.json · firms_v2.leakage_check_test.lr_with_detections_before_new_fire_only` |
| v2 leakage-checked: recall · precision | 50.0% (29.9–70.1%) · 4.3% | `metrics.json · firms_v2.leakage_check_test.lr_with_detections_before_new_fire_only` |
| v2 raw (includes the new fire's own heat): caught · flagged · precision | 12 of 20 · 232 · 5.2% | `metrics.json · firms_v2.test.logistic_regression` |
| v1 for comparison: caught · flagged · precision | 9 of 20 · 208 · 4.3% | `metrics.json · test.logistic_regression` |
| v2 PR-AUC test (v1 → v2) | 0.039 → 0.054 | `metrics.json · firms_v2.change_vs_v1_test.logistic_regression.pr_auc` |
| v2 validation 2022: caught · PR-AUC (v1 PR-AUC) | 2 of 8 · 0.088 (0.107) | `metrics.json · firms_v2.validation.logistic_regression` |
| NOAA-20/21 in place of S-NPP (sensitivity): caught | 12 of 20 | `metrics.json · firms_v2.noaa_sensitivity_test` |
| Baseline 2 (any detection + gust > 35 mph): caught · flagged | 0 of 20 · 3 | `metrics.json · firms_v2.test.detection_and_wind_rule` |
| 1 km label: v2 raw · leakage-checked | 5 of 11 · 4 of 11 | `metrics.json · firms_v2.sensitivity_1km_label` |
| v2 XGBoost: caught | 6 of 20 | `metrics.json · firms_v2.test.xgboost` |

## 4. Lachman case study (Jan 1–8, 2025; never trained or tested on)

| Number | Value | Source file · key |
|---|---|---|
| WFIGS record | 2025-CALFD-000042 | `lachman_replay.json · fire.wfigs_id` |
| Discovered · contained (PT) | 2025-01-01 00:17 · 2025-01-01 04:46 | `lachman_replay.json · fire.discovered_pt, contained_pt` |
| Acres used (news) · WFIGS acres | 8 · 5 | `lachman_replay.json · fire.acres_used, wfigs_acres` |
| Origin point · distance to Skull Rock trailhead | 34.075328, -118.544948 · 0.16 km | `lachman_replay.json · fire.origin_point, skull_rock_trailhead_km` |
| Outline | hand-drawn schematic: circle of 8 acres (radius 102 m) around the WFIGS point; the real burn shape is not public | `lachman_replay.json · fire.outline` |
| Score at containment · band (10th–90th pct, 200 refits), as shown on the dashboard | 9.4 · 0.6–21.9 | `dashboard/data/lachman_replay.geojson · score, band_lo, band_hi (rounded from the unrounded band; lachman_replay.json stores it to 4 decimals)` |
| Nearest recent scar | FRANKLIN 2024, 11.02 km | `lachman_replay.json · nearest_recent_scar` |
| 2025-01-01 (C+0) | rank 4 of 9 · 72 h gust 16.6 mph · min RH 20% · RECHECK | `lachman_replay.json · days[0]` |
| 2025-01-02 (C+1) | rank 4 of 8 · 72 h gust 24.8 mph · min RH 20% · RECHECK | `lachman_replay.json · days[1]` |
| 2025-01-03 (C+2) | rank 4 of 9 · 72 h gust 24.8 mph · min RH 17% · RECHECK | `lachman_replay.json · days[2]` |
| 2025-01-04 (C+3) | rank 4 of 9 · 72 h gust 24.8 mph · min RH 17% · RECHECK | `lachman_replay.json · days[3]` |
| 2025-01-05 (C+4) | rank 5 of 10 · 72 h gust 53.5 mph · min RH 11% · SEND CREW | `lachman_replay.json · days[4]` |
| 2025-01-06 (C+5) | rank 5 of 10 · 72 h gust 53.5 mph · min RH 6% · SEND CREW | `lachman_replay.json · days[5]` |
| 2025-01-07 (C+6) | rank 5 of 10 · 72 h gust 53.5 mph · min RH 6% · SEND CREW | `lachman_replay.json · days[6]` |
| 2025-01-08 (C+7) | rank 5 of 10 · 72 h gust 51.5 mph · min RH 6% · Palisades Fire burning; the scar is inside it | `lachman_replay.json · days[7]` |
| CONTAINED | 2025-01-01 04:46 PT (NIFC WFIGS 2025-CALFD-000042) | `lachman_replay.json · events[contained]` |
| SANTA ANA ONSET | 2025-01-07 11:00 PT (Open-Meteo at the Lachman point: first hour with wind from 0–90° and gusts > 40 mph) | `lachman_replay.json · events[santa_ana]` |
| PALISADES IGNITION | 2025-01-07 10:30 PT (NIFC WFIGS 2025-CALFD-000738) | `lachman_replay.json · events[palisades]` |
| Santa Ana onset detail | gust 42.5 mph from 15° · 24 h meet the rule Jan 1–8 | `lachman_replay.json · santa_ana_detail` |
| VIIRS S-NPP (primary), while burning | 5 detections in scar +375 m · first 2025-01-01 01:57 PT | `lachman_replay.json · satellite.by_satellite[S-NPP (primary)].while_burning` |
| VIIRS S-NPP (primary), containment → Palisades ignition | 0 detections in scar +375 m | `lachman_replay.json · satellite.by_satellite[S-NPP (primary)].holdover_contained_to_palisades` |
| VIIRS S-NPP (primary), ignition → end of Jan 8 | 9 detections in scar +375 m · first 2025-01-07 13:04 PT | `lachman_replay.json · satellite.by_satellite[S-NPP (primary)].palisades_ignition_to_jan8_end` |
| VIIRS NOAA-20/21 (sensitivity), while burning | 6 detections in scar +375 m · first 2025-01-01 01:33 PT | `lachman_replay.json · satellite.by_satellite[NOAA-20/21 (sensitivity)].while_burning` |
| VIIRS NOAA-20/21 (sensitivity), containment → Palisades ignition | 0 detections in scar +375 m | `lachman_replay.json · satellite.by_satellite[NOAA-20/21 (sensitivity)].holdover_contained_to_palisades` |
| VIIRS NOAA-20/21 (sensitivity), ignition → end of Jan 8 | 19 detections in scar +375 m · first 2025-01-07 12:39 PT | `lachman_replay.json · satellite.by_satellite[NOAA-20/21 (sensitivity)].palisades_ignition_to_jan8_end` |

## 5. Labels

| Number | Value | Source file · key |
|---|---|---|
| Fires labeled | 3,879 of 3,891 | `labels_summary.json · fires_labeled` |
| Reignitions, train 2014-2021 (0.5 / 1 / 2 km) | 4 / 8 / 26 | `labels_summary.json · positives_by_split[train 2014-2021]` |
| Reignitions, val 2022 (0.5 / 1 / 2 km) | 3 / 4 / 8 | `labels_summary.json · positives_by_split[val 2022]` |
| Reignitions, test 2023-2025 (0.5 / 1 / 2 km) | 3 / 11 / 20 | `labels_summary.json · positives_by_split[test 2023-2025]` |
| Reignitions, all years (0.5 / 1 / 2 km) | 10 / 23 / 54 | `labels_summary.json · positives` |
| Candidate pairs dropped: no trusted origin | 46 | `dropped_pairs_no_origin.csv (rows)` |
| Model rows train / val / test (fires · positives) | 2,233 · 26 / 227 · 8 / 955 · 20 | `metrics.json · counts` |

## 6. Data sizes

| Number | Value | Source file · key |
|---|---|---|
| FRAP perimeter records (all years) | 23,334 | `perimeter_summary.json · filters[0]` |
| Fires kept 2012–2025 (≥ 10 ac, filters applied) | 3,891 | `perimeter_summary.json · fires_kept` |
| Contained the same day they started | 1,392 | `perimeter_summary.json · contained_same_day` |
| NIFC WFIGS California incidents (2014+) | 112,210 | `data/raw/wfigs/wfigs_incident_locations_ca.json · rows (raw folder, not committed; also in CLAUDE.md)` |
| FIRMS S-NPP (primary): rows in file → CA box → kept | 7,150,394 → 1,080,478 → 935,159 (2012-01-20 … 2025-12-30) | `detections_summary.json · sensors.SV-C2` |
| FIRMS S-NPP (primary): fires with any detection C+1…C+30 | 173 of 3,891 (4.4%) | `detections_summary.json · sensors.SV-C2.fires_with_post_containment` |
| FIRMS NOAA-20 (sensitivity): rows in file → CA box → kept | 4,206,744 → 743,871 → 650,648 (2018-04-01 … 2025-12-30) | `detections_summary.json · sensors.J1V-C2` |
| FIRMS NOAA-20 (sensitivity): fires with any detection C+1…C+30 | 86 of 3,891 (2.2%) | `detections_summary.json · sensors.J1V-C2.fires_with_post_containment` |
| FIRMS NOAA-21 (sensitivity): rows in file → CA box → kept | 1,325,249 → 128,634 → 101,214 (2023-03-01 … 2025-12-31) | `detections_summary.json · sensors.J2V-C2` |
| FIRMS NOAA-21 (sensitivity): fires with any detection C+1…C+30 | 30 of 3,891 (0.8%) | `detections_summary.json · sensors.J2V-C2.fires_with_post_containment` |
| Dashboard scars (2023–2025 daily list) | 955 | `dashboard/data/meta.json · scars` |
| Dashboard VIIRS points: scars · replay box | 403 · 802 | `dashboard/data/meta.json · firms` |

## Not yet sourced — do not use until a script produces them
- Any NWS forecast or Red Flag Warning for Jan 5–7, 2025 (not pulled).
- Lachman's "8 acres" and "4:46 a.m." from news: confirm which article says so (`submission/references.md`, item 9 to-do). 4:46 PT is in the WFIGS record.
- Statewide FIRMS counts clipped to the California border (we only clip to a bounding box).

