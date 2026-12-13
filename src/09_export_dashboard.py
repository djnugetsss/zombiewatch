"""
Step 9: Export the map layers for the dashboard.

What it does, in plain English:
  Packs the model's results into small files that dashboard/index.html can
  load in a web browser (no server code needed):
    - dashboard/data/scars.geojson: every scar that is on the daily list on
      some day in 2023-2025: the 2023-2025 test fires, plus late-2022
      validation fires still on the list in early January 2023. For each:
        its risk score (as of containment) with the uncertainty band, the top
        3 reasons in plain words, and one entry per day on the list
        (C+0 .. C+30): its rank that day, the next-72 h gust and humidity,
        and the status from the daily rule (step 7):
          SEND CREW  = in the day's top N AND red-flag weather ahead
          RECHECK    = in the top N, no red-flag weather
          LOWER RISK = not in the top N (still verify)
        Also what actually happened afterwards (hindsight, for evaluation).
      Outlines are simplified to ~100 m so the file loads fast.
    - dashboard/data/detections.geojson: NASA FIRMS VIIRS heat detections
      from S-NPP (the primary satellite; step 3), two groups:
        "scar":   detections inside an exported scar (+375 m) from its
                  containment day through C+30, tagged with which scar(s)
                  and how many days after containment
        "replay": every S-NPP detection Jan 1-8 2025 in the Lachman /
                  Palisades / Eaton box, for the replay
      Each point has its UTC time, Pacific time, FRP (MW) and confidence.
    - dashboard/data/meta.json: the rule, test results and headlines from
      results/metrics.json, data sources and freshness, plus everything the
      Model & Results view shows ("results": baselines, validation, the
      FIRMS v2 leakage check) and the Data & Safety view's record counts
      ("data_counts", from the perimeter, detection and label summaries),
      and the day the dashboard opens on ("default_day"): the test-period
      day with the most SEND CREW scars in results/daily_status.csv (the
      latest such day if several tie).
      The page shows these numbers; it never types its own.
  The Lachman replay layer is written by step 8, not here.

Input:  data/processed/fires.geojson, data/processed/features.csv,
        data/processed/detections_by_fire.parquet, detections_ca_snpp.parquet,
        results/predictions.csv, results/model_lr.json, results/metrics.json,
        results/daily_status.csv, results/perimeter_summary.json,
        results/labels_summary.json, results/detections_summary.json
Output: dashboard/data/scars.geojson, detections.geojson, meta.json
Prints: how many scars were exported, scar-days per status, and file sizes.
Owner: Product lead.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402
from shared import STATUS_CODE, reasons, to_day  # noqa: E402

OUT_SCARS = cfg.DASHBOARD_DATA / "scars.geojson"
OUT_DET = cfg.DASHBOARD_DATA / "detections.geojson"
OUT_META = cfg.DASHBOARD_DATA / "meta.json"


def make_ids(df):
    base = "INC-" + df["year"].astype(str) + "-" + df["name"].str.replace(r"[^A-Z0-9]+", "-", regex=True).str.strip("-")
    dup = base.duplicated(keep=False)
    return np.where(dup, base + "-" + df["fire_id"].str[:4].str.upper(), base)


def detection_points(d, layer):
    """One GeoJSON point per detection (a point on two overlapping scars lists both)."""
    key = ["lat", "lon", "time_utc", "frp", "confidence", "daynight"]
    if layer == "scar":
        d = d.groupby(key, sort=True).agg(fires=("fire_id", list), k=("day_after_cont", list)).reset_index()
    local = d["time_utc"].dt.tz_convert(cfg.LOCAL_TZ)
    feats = []
    for i, r in enumerate(d.itertuples(index=False)):
        p = {"layer": layer, "sat": "S-NPP", "t": r.time_utc.strftime("%Y-%m-%dT%H:%MZ"),
             "day": local.iloc[i].strftime("%Y-%m-%d"), "pt": local.iloc[i].strftime("%H:%M"),
             "frp": round(float(r.frp), 2), "conf": r.confidence, "dn": r.daynight}
        if layer == "scar":
            p["fires"], p["k"] = r.fires, [int(x) for x in r.k]
        feats.append({"type": "Feature", "properties": p,
                      "geometry": {"type": "Point", "coordinates": [round(float(r.lon), 5), round(float(r.lat), 5)]}})
    return feats


RESULT_KEYS = ["caught", "positives", "flagged", "recall", "recall_95ci", "precision", "precision_95ci",
               "false_alarms_per_100_fires", "median_lead_days"]


def pick(d):
    return {k: d.get(k) for k in RESULT_KEYS}


def results_block(metrics):
    """The numbers the dashboard's Model & Results view shows (test = 2023-2025 unless named)."""
    fv = metrics["firms_v2"]
    lk = fv["leakage_check_test"]
    return {
        "years": metrics["years"], "counts": metrics["counts"],
        "test": {k: pick(metrics["test"][k]) for k in ["logistic_regression", "xgboost", "wind_only_rule", "contained_safe"]},
        "random_expected_caught": metrics["expected_caught_by_chance_lr_flag_rate"],
        "p_value_vs_random": metrics["p_value_vs_random_flagging"],
        "validation_lr": pick(metrics["validation"]["logistic_regression"]),
        "firms_v2": {"raw": pick(fv["test"]["logistic_regression"]),
                     "leakage_checked": pick(lk["lr_with_detections_before_new_fire_only"]),
                     "reignitions_with_any_detection_c1_c30": lk["reignitions_with_any_detection_c1_c30"],
                     "with_detection_before_new_fire": lk["of_those_with_any_detection_before_new_fire"],
                     "used_by": fv["used_by"]},
    }


def data_counts(snpp, wfigs_note, feat):
    """Record counts per data source, from the summaries the earlier steps wrote."""
    per = json.loads((cfg.RESULTS / "perimeter_summary.json").read_text())
    lab = json.loads((cfg.RESULTS / "labels_summary.json").read_text())
    dist = f"{lab['definition']['origin_distance_m_primary']}m"
    years = sorted(int(y) for y in per["fires_per_year"])
    return {
        "frap_records": per["filters"][0]["remaining"], "frap_fires_kept": per["fires_kept"],
        "frap_years": [years[0], years[-1]],
        "wfigs_ca_incidents": wfigs_note["rows"],
        "firms_snpp_in_ca_box": snpp["in_ca_box"], "firms_snpp_kept": snpp["kept"],
        "firms_first_day": snpp["first_day"], "firms_last_day": snpp["last_day"],
        "firms_fires_with_post_containment": snpp["fires_with_post_containment"],
        "weather_fires": int(feat["max_gust_mph"].notna().sum()),
        "fires_labeled": lab["fires_labeled"],
        "reignitions": {"total": lab["positives"][dist],
                        **{k.split()[0]: v[dist] for k, v in lab["positives_by_split"].items()}},
        "origin_distance_m": lab["definition"]["origin_distance_m_primary"],
    }


def default_day(daily, first_day, last_day):
    """The day the dashboard opens on: the test-period day with the most SEND CREW scars (latest if tied)."""
    d = daily[(daily["day"] >= first_day) & (daily["day"] <= last_day)]
    per_day = d[d["status"] == "SEND CREW"].groupby("day").size()
    top = int(per_day.max())
    best = max(per_day[per_day == top].index)
    return {"day": best, "send_crew": top, "scars_on_list": int((d["day"] == best).sum()),
            "days_tied": int((per_day == top).sum()),
            "why": "the 2023-2025 test-period day with the most Send-crew scars (the latest if tied)"}


def main():
    model = json.loads((cfg.RESULTS / "model_lr.json").read_text())
    metrics = json.loads((cfg.RESULTS / "metrics.json").read_text())
    pred = pd.read_csv(cfg.RESULTS / "predictions.csv")
    feat = pd.read_csv(cfg.PROCESSED / "features.csv")
    daily = pd.read_csv(cfg.RESULTS / "daily_status.csv")
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson")[["fire_id", "alarm_date", "burn_days", "geometry"]]

    first_day = pd.Timestamp(f"{min(cfg.TEST_YEARS)}-01-01")
    scars = pred[pred["split"].isin(["val", "test"])].merge(
        feat[["fire_id", "cont_date", "acres"] + cfg.MODEL_FEATURES], on="fire_id")
    scars = scars[to_day(scars["cont_date"]) + pd.Timedelta(days=cfg.MONITOR_LAST_DAY) >= first_day]
    scars = scars.sort_values("score", ascending=False).reset_index(drop=True)
    scars["inc_id"] = make_ids(scars)
    by_fire = {f: g.sort_values("day_index") for f, g in daily[daily["fire_id"].isin(scars["fire_id"])].groupby("fire_id")}

    rows = []
    for _, r in scars.iterrows():
        d = by_fire[r["fire_id"]]
        assert list(d["day_index"]) == list(range(cfg.MONITOR_LAST_DAY + 1)), r["fire_id"]
        rows.append({
            "fire_id": r["fire_id"], "inc_id": r["inc_id"], "name": r["name"], "year": int(r["year"]),
            "split": r["split"], "cont_date": to_day(pd.Series([r["cont_date"]])).iloc[0].strftime("%Y-%m-%d"),
            "acres": round(float(r["acres"]), 1),
            "score": round(100 * r["score"], 1), "band_lo": round(100 * r["band_lo"], 1),
            "band_hi": round(100 * r["band_hi"], 1),
            "reasons": reasons(r, model),
            "max_gust": round(float(r["max_gust_mph"]), 1), "min_rh": round(float(r["min_rh_pct"]), 0),
            "recent_scar_km": round(float(r["recent_scar_km"]), 1),
            # one value per day on the list, C+0 .. C+30
            "daily": {"rank": d["rank"].tolist(), "n": d["n_active"].tolist(),
                      "gust": d["gust72"].round(1).tolist(), "rh": d["rh72"].round(0).astype(int).tolist(),
                      "rf": "".join(str(int(x)) for x in d["red_flag"]),
                      "st": "".join(STATUS_CODE[x] for x in d["status"])},
            "outcome": ({"reignited": True, "new_fire": r["new_fire_name"], "new_fire_alarm": r["new_fire_alarm"],
                         "days_after_cont": int(r["days_after_cont"])}
                        if r["label_primary"] == 1 else {"reignited": False}),
        })
    props = pd.DataFrame(rows)
    gdf = gpd.GeoDataFrame(props.merge(fires, on="fire_id"), geometry="geometry", crs=cfg.CRS_LATLON)
    gdf["burn_days"] = gdf["burn_days"].astype(int)
    gdf["alarm_date"] = pd.to_datetime(gdf["alarm_date"]).dt.strftime("%Y-%m-%d")
    meters = gdf.to_crs(cfg.CRS_METERS)
    gdf["geometry"] = meters.geometry.simplify(cfg.DASHBOARD_SIMPLIFY_M, preserve_topology=True).to_crs(cfg.CRS_LATLON).values
    gdf["geometry"] = shapely.set_precision(gdf.geometry.values, 1e-5)
    c = meters.geometry.centroid.to_crs(cfg.CRS_LATLON)
    gdf["center"] = [[round(p.y, 4), round(p.x, 4)] for p in c]

    cfg.DASHBOARD_DATA.mkdir(parents=True, exist_ok=True)
    # Write GeoJSON by hand so list/dict properties (reasons, daily series) stay real JSON.
    features = [{"type": "Feature", "properties": {k: v for k, v in rec.items() if k != "geometry"},
                 "geometry": shapely.geometry.mapping(rec["geometry"])}
                for rec in gdf.to_dict(orient="records")]
    OUT_SCARS.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                                    separators=(",", ":"), default=str))
    # ---------- FIRMS detections (S-NPP only, as in the model) ----------
    det = pd.read_parquet(cfg.PROCESSED / "detections_by_fire.parquet")
    det = det[det["fire_id"].isin(props["fire_id"]) & det["day_after_cont"].between(0, cfg.HOLDOVER_END_DAYS)]
    ca = pd.read_parquet(cfg.PROCESSED / "detections_ca_snpp.parquet")
    b, t = cfg.REPLAY_BOX, ca["time_utc"].dt.tz_convert(cfg.LOCAL_TZ)
    rep = ca[ca["lat"].between(b["lat_min"], b["lat_max"]) & ca["lon"].between(b["lon_min"], b["lon_max"])
             & (t >= pd.Timestamp(cfg.REPLAY_START, tz=cfg.LOCAL_TZ))
             & (t < pd.Timestamp(cfg.REPLAY_END, tz=cfg.LOCAL_TZ) + pd.Timedelta(days=1))]
    det_summary = json.loads((cfg.RESULTS / "detections_summary.json").read_text())
    snpp = det_summary["sensors"][cfg.FIRMS_PRIMARY]
    dfeat = detection_points(det, "scar") + detection_points(rep.sort_values("time_utc"), "replay")
    OUT_DET.write_text(json.dumps({
        "type": "FeatureCollection",
        "source": "NASA FIRMS VIIRS 375 m, S-NPP (archive, collection 2); low confidence and non-vegetation "
                  "sources removed; NOAA-20/21 not shown (sensitivity check only)",
        "archive_last_day": snpp["last_day"], "box_replay": b, "features": dfeat}, separators=(",", ":")))

    wfigs_note = json.loads(cfg.WFIGS_FILE.with_suffix(".json").read_text())
    t = metrics["test"]["logistic_regression"]
    dr = metrics["daily_rule"]
    dt = dr[f"top_{cfg.DAILY_TOP_N}"]["test"]
    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": f"DAILY LIST · TOP {cfg.DAILY_TOP_N} × RED FLAG · 2023–25 EVAL",
        "period": [first_day.strftime("%Y-%m-%d"), f"{max(cfg.TEST_YEARS)}-12-31"],
        "scars": len(props),
        "rule": dr["rule"],
        "daily_result": {"send_crew": dt["daily_rule_send_crew"], "top_n_alone": dt["top_n_alone"],
                         "red_flag_alone": dt["red_flag_alone"], "per_day": dt["send_crew_scars_per_day"],
                         "random_ranking": dr["random_ranking_test"]},
        "daily_headline": dr["headline"],
        "containment_result": {k: t[k] for k in ["caught", "positives", "flagged", "recall", "recall_95ci",
                                                  "precision", "false_alarms_per_100_fires"]},
        "headline": metrics["headline"],
        "firms": {"archive_last_day": snpp["last_day"], "scar_points": sum(f["properties"]["layer"] == "scar" for f in dfeat),
                  "replay_points": sum(f["properties"]["layer"] == "replay" for f in dfeat),
                  "v2_headline": metrics["firms_v2"]["headline"]},
        "sources": [
            {"name": "CAL FIRE FRAP fire perimeters", "freshness": "records through 2025"},
            {"name": "NIFC WFIGS incident origins", "freshness": wfigs_note["downloaded_utc"][:10]},
            {"name": "Open-Meteo historical weather (ERA5)", "freshness": "hourly, stands in for the 72 h forecast"},
            {"name": "NASA FIRMS VIIRS 375 m (S-NPP)", "freshness": f"archive through {snpp['last_day']}"},
        ],
        # Model & Results view: copied from results/metrics.json, never typed into the page
        "results": results_block(metrics),
        # Data & Safety view: how much of each source the pipeline used
        "data_counts": data_counts(snpp, wfigs_note, feat),
        # the day the dashboard opens on, chosen from results/daily_status.csv
        "default_day": default_day(daily, first_day.strftime("%Y-%m-%d"), f"{max(cfg.TEST_YEARS)}-12-31"),
    }
    OUT_META.write_text(json.dumps(meta, indent=2))

    codes = pd.Series(list("".join(props["daily"].map(lambda d: d["st"]))))
    inv = {v: k for k, v in STATUS_CODE.items()}
    print(f"[09_export_dashboard] {len(props)} scars on the daily list in "
          f"{min(cfg.TEST_YEARS)}-{max(cfg.TEST_YEARS)} ({(props['split'] == 'val').sum()} are late-2022 validation scars); "
          "scar-days: " + ", ".join(f"{inv[k]} {v:,}" for k, v in codes.value_counts().items()))
    print(f"  detections: {meta['firms']['scar_points']} points on {det['fire_id'].nunique()} scars (C+0..C+30), "
          f"{meta['firms']['replay_points']} in the Jan 1-8 2025 replay box")
    dd = meta["default_day"]
    print(f"  dashboard opens on {dd['day']}: {dd['send_crew']} SEND CREW of {dd['scars_on_list']} scars on the list "
          f"({dd['days_tied']} days tie at {dd['send_crew']}; latest chosen)")
    for p in [OUT_SCARS, OUT_DET, OUT_META]:
        print(f"  wrote {p.relative_to(cfg.ROOT)} ({p.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
