"""
Step 9: Export the map layers for the dashboard.

What it does, in plain English:
  Packs the model's results into small files that dashboard/index.html can
  load in a web browser (no server code needed):
    - dashboard/data/scars.geojson: every 2023-2025 test fire (fires the
      model never trained on), scored as of its containment day, with:
        status (Send crew / Recheck / Lower risk), risk score with its
        uncertainty band, rank, the top 3 reasons in plain words, the hourly
        gusts and humidity for the 72 h after containment, and what actually
        happened afterwards (shown as hindsight, for evaluation).
      Outlines are simplified to ~100 m so the file loads fast.
    - dashboard/data/detections.geojson: FIRMS satellite detections. Empty
      until the FIRMS archive arrives (the dashboard says so; nothing is faked).
    - dashboard/data/meta.json: header numbers, data sources and freshness,
      the alert cutoffs and the headline sentence from results/metrics.json.

  The "reasons" come straight from the logistic regression: each fact's
  push on the score = its weight x how far this fire is from the average
  fire (in standard deviations). The three biggest pushes are shown.

Input:  data/processed/fires.geojson, data/processed/features.csv,
        results/predictions.csv, results/model_lr.json, results/metrics.json,
        data/raw/weather/<fire_id>.csv
Output: dashboard/data/scars.geojson, detections.geojson, meta.json
Prints: how many scars were exported at each risk level, and file sizes.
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

OUT_SCARS = cfg.DASHBOARD_DATA / "scars.geojson"
OUT_DET = cfg.DASHBOARD_DATA / "detections.geojson"
OUT_META = cfg.DASHBOARD_DATA / "meta.json"
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def reasons(row, model):
    """Top 3 pushes on the score, as plain sentences. Paired features are combined."""
    z = {f: (row[f] - m) / s for f, m, s in zip(model["features"], model["mean"], model["scale"])}
    w = dict(zip(model["features"], model["weights"]))
    push = {f: w[f] * z[f] for f in model["features"]}
    groups = {
        "size": (["log_acres"], f"Fire size {row['acres']:,.0f} acres"),
        "burn": (["burn_days"], f"Burned {int(row['burn_days'])} days before containment"),
        "season": (["month_sin", "month_cos"], f"Contained in {MONTHS[pd.Timestamp(row['cont_date']).month - 1]}"),
        "place": (["lat", "lon"], f"Location {row['lat']:.2f}°N {abs(row['lon']):.2f}°W (regional pattern)"),
        "scar": (["recent_scar_km"],
                 f"No other scar within {cfg.RECENT_SCAR_CAP_KM} km in the past year"
                 if row["recent_scar_km"] >= cfg.RECENT_SCAR_CAP_KM
                 else f"Another fire scar {row['recent_scar_km']:.1f} km away, contained in the past year"),
        "gust": (["max_gust_mph"], f"Gusts up to {row['max_gust_mph']:.0f} mph in the 72 h after containment"),
        "rh": (["min_rh_pct"], f"Humidity fell to {row['min_rh_pct']:.0f}% in the 72 h after containment"),
    }
    out = [{"text": text, "push": round(float(sum(push[f] for f in feats)), 2)}
           for feats, text in groups.values()]
    out.sort(key=lambda r: -abs(r["push"]))
    return out[:3]


def make_ids(df):
    base = "INC-" + df["year"].astype(str) + "-" + df["name"].str.replace(r"[^A-Z0-9]+", "-", regex=True).str.strip("-")
    dup = base.duplicated(keep=False)
    return np.where(dup, base + "-" + df["fire_id"].str[:4].str.upper(), base)


def main():
    model = json.loads((cfg.RESULTS / "model_lr.json").read_text())
    metrics = json.loads((cfg.RESULTS / "metrics.json").read_text())
    pred = pd.read_csv(cfg.RESULTS / "predictions.csv")
    feat = pd.read_csv(cfg.PROCESSED / "features.csv")
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson")[["fire_id", "alarm_date", "burn_days", "geometry"]]

    test = pred[pred["split"] == "test"].merge(
        feat[["fire_id", "cont_date", "acres"] + cfg.MODEL_FEATURES], on="fire_id")
    test = test.sort_values("score", ascending=False).reset_index(drop=True)
    test["rank"] = np.arange(1, len(test) + 1)
    test["inc_id"] = make_ids(test)

    rows = []
    for _, r in test.iterrows():
        w = pd.read_csv(cfg.RAW_WEATHER / f"{r['fire_id']}.csv")
        peak = int(w["wind_gusts_10m"].idxmax())
        rows.append({
            "fire_id": r["fire_id"], "inc_id": r["inc_id"], "name": r["name"], "year": int(r["year"]),
            "cont_date": r["cont_date"], "acres": round(float(r["acres"]), 1),
            "score": round(100 * r["score"], 1), "band_lo": round(100 * r["band_lo"], 1),
            "band_hi": round(100 * r["band_hi"], 1), "status": r["status"], "rank": int(r["rank"]),
            "reasons": reasons(r, model),
            "gust": w["wind_gusts_10m"].round(1).tolist(), "rh": w["relative_humidity_2m"].round(0).tolist(),
            "wx_start": w["time"].iloc[0], "max_gust": round(float(r["max_gust_mph"]), 1),
            "peak_gust_hour": peak, "min_rh": round(float(r["min_rh_pct"]), 0),
            "recent_scar_km": round(float(r["recent_scar_km"]), 1),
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
    # Write GeoJSON by hand so list/dict properties (reasons, hourly series) stay real JSON.
    features = [{"type": "Feature", "properties": {k: v for k, v in rec.items() if k != "geometry"},
                 "geometry": shapely.geometry.mapping(rec["geometry"])}
                for rec in gdf.drop(columns=["fire_id"]).to_dict(orient="records")]
    OUT_SCARS.write_text(json.dumps({"type": "FeatureCollection", "features": features},
                                    separators=(",", ":"), default=str))
    OUT_DET.write_text(json.dumps({"type": "FeatureCollection", "features": [],
                                   "status": "FIRMS archive not downloaded yet"}))

    wfigs_note = json.loads(cfg.WFIGS_FILE.with_suffix(".json").read_text())
    t = metrics["test"]["logistic_regression"]
    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "EVAL · 2023–25 TEST FIRES · SCORED AT CONTAINMENT",
        "counts": props["status"].value_counts().to_dict(), "scars": len(props),
        "test_result": {k: t[k] for k in ["caught", "positives", "flagged", "recall", "recall_95ci",
                                           "precision", "false_alarms_per_100_fires"]},
        "headline": metrics["headline"],
        "alert_rule": metrics["alert_rule"],
        "sources": [
            {"name": "CAL FIRE FRAP fire perimeters", "freshness": "records through 2025"},
            {"name": "NIFC WFIGS incident origins", "freshness": wfigs_note["downloaded_utc"][:10]},
            {"name": "Open-Meteo historical weather", "freshness": "hourly, 72 h after containment"},
            {"name": "NASA FIRMS VIIRS 375 m", "freshness": "ARCHIVE PENDING"},
        ],
    }
    OUT_META.write_text(json.dumps(meta, indent=2))

    print(f"[09_export_dashboard] {len(props)} test scars: "
          + ", ".join(f"{k} {v}" for k, v in props["status"].value_counts().items()))
    for p in [OUT_SCARS, OUT_DET, OUT_META]:
        print(f"  wrote {p.relative_to(cfg.ROOT)} ({p.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
