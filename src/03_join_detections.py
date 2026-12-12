"""
Step 3: Match satellite heat detections to fires.

What it does, in plain English:
  Loads the NASA FIRMS VIIRS 375 m heat detections (the emailed archive zips
  in data/raw/firms/, read straight from the zip, never edited) and finds
  which ones fall inside each fire's outline widened by 375 m (one pixel).
    - keeps only points inside the California bounding box
      (the fire join below then keeps only points on or next to a
      California FRAP fire, which is the real clip)
    - drops low-confidence detections (FIRMS confidence "l")
    - drops known non-vegetation heat sources (FIRMS `type` not 0:
      volcanoes, static industrial sources, offshore platforms)
    - keeps detections from the fire's alarm date through 30 days after
      containment (local Pacific calendar days, like the FRAP dates)
  S-NPP is the main satellite for every year (2012-2025), so coverage is the
  same each year. NOAA-20 (2018+) and NOAA-21 (2023+) are written to a
  SEPARATE file, only for a sensitivity check; they are never mixed into the
  model's features.

  Each row is one (fire, detection) pair; a detection on two overlapping
  scars appears once for each. `day_after_cont` = local date minus the
  containment date (0 = the containment day, 1..30 = the holdover window).

Input:  data/raw/firms/DL_FIRE_*.zip, data/processed/fires.geojson
Output: data/processed/detections_by_fire.parquet       (S-NPP, primary)
        data/processed/detections_by_fire_noaa.parquet  (NOAA-20/21, sensitivity only)
        data/processed/detections_ca_snpp.parquet        (all kept S-NPP points in the box,
                                                          for the Lachman check in step 8)
        data/processed/detections_ca_noaa.parquet        (same for NOAA-20/21, sensitivity only)
        results/detections_summary.json
Prints: detections kept after each filter, per satellite, and how many fires
        have any detection 1-30 days after containment.
Owner: Data lead.
"""

import json
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

OUT = cfg.PROCESSED / "detections_by_fire.parquet"
OUT_NOAA = cfg.PROCESSED / "detections_by_fire_noaa.parquet"
OUT_CA = cfg.PROCESSED / "detections_ca_snpp.parquet"
OUT_CA_NOAA = cfg.PROCESSED / "detections_ca_noaa.parquet"
OUT_SUMMARY = cfg.RESULTS / "detections_summary.json"
COLS = ["latitude", "longitude", "acq_date", "acq_time", "satellite", "confidence", "frp", "daynight", "type"]


def load_sensor(code):
    """Read one satellite's archive zip, keep the box, drop low confidence and non-vegetation sources."""
    zips = sorted(cfg.RAW_FIRMS.glob(f"DL_FIRE_{code}_*.zip"))
    if not zips:
        sys.exit(f"No FIRMS archive for {code} in {cfg.RAW_FIRMS.relative_to(cfg.ROOT)}")
    parts, counts = [], {"in_file": 0, "in_ca_box": 0, "low_confidence": 0, "not_vegetation": 0, "kept": 0}
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            name = next(n for n in zf.namelist() if n.endswith(".csv"))
            df = pd.read_csv(zf.open(name), usecols=COLS, engine="pyarrow")
        counts["in_file"] += len(df)
        b = cfg.CA_BBOX
        df = df[df["latitude"].between(b["lat_min"], b["lat_max"]) & df["longitude"].between(b["lon_min"], b["lon_max"])]
        counts["in_ca_box"] += len(df)
        low = df["confidence"].astype(str) == cfg.FIRMS_DROP_CONFIDENCE
        counts["low_confidence"] += int(low.sum())
        df = df[~low]
        other = df["type"] != cfg.FIRMS_VEGETATION_TYPE
        counts["not_vegetation"] += int(other.sum())
        parts.append(df[~other])
    df = pd.concat(parts, ignore_index=True)
    # acq_date + acq_time (HHMM) are UTC. FRAP dates are local calendar days, so compare in Pacific time.
    hhmm = df["acq_time"].astype(int).astype(str).str.zfill(4)
    df["time_utc"] = pd.to_datetime(df["acq_date"].astype(str) + " " + hhmm, format="%Y-%m-%d %H%M", utc=True)
    df["local_day"] = df["time_utc"].dt.tz_convert(cfg.LOCAL_TZ).dt.tz_localize(None).dt.normalize()
    df = df.drop(columns=["acq_date", "acq_time"]).rename(columns={"latitude": "lat", "longitude": "lon"})
    df["confidence"] = df["confidence"].astype(str)
    counts["kept"] = len(df)
    return df.reset_index(drop=True), counts


def join_to_fires(det, fires):
    """Every (fire, detection) pair: inside the 375 m buffer, alarm day .. C+30."""
    pts = gpd.GeoSeries(gpd.points_from_xy(det["lon"], det["lat"]), crs=cfg.CRS_LATLON).to_crs(cfg.CRS_METERS)
    buf = fires.geometry.buffer(cfg.BUFFER_M)
    f_pos, d_pos = pts.sindex.query(buf, predicate="intersects")
    F, D = fires.iloc[f_pos].reset_index(drop=True), det.iloc[d_pos].reset_index(drop=True)
    day = D["local_day"].values
    keep = (day >= F["alarm_date"].values) & \
           (day <= F["cont_date"].values + np.timedelta64(cfg.HOLDOVER_END_DAYS, "D"))
    out = pd.concat([F.loc[keep, ["fire_id"]].reset_index(drop=True), D[keep].reset_index(drop=True)], axis=1)
    out["day_after_cont"] = ((out["local_day"].values - F.loc[keep, "cont_date"].values)
                             .astype("timedelta64[D]").astype(int))
    return out.sort_values(["fire_id", "time_utc"]).reset_index(drop=True)


def describe(j, fires, label):
    post = j[j["day_after_cont"].between(cfg.HOLDOVER_START_DAYS, cfg.HOLDOVER_END_DAYS)]
    yr = fires.set_index("fire_id")["year"]
    by_year = post.groupby(post["fire_id"].map(yr))["fire_id"].nunique()
    fires_by_year = fires.groupby("year").size()
    s = {"pairs_alarm_to_c30": len(j), "fires_with_any": int(j["fire_id"].nunique()),
         "pairs_c1_to_c30": len(post), "fires_with_post_containment": int(post["fire_id"].nunique()),
         "share_of_fires_with_post_containment": round(post["fire_id"].nunique() / len(fires), 3),
         "fires_with_post_containment_by_year": {int(k): int(v) for k, v in by_year.items()},
         "fires_by_year": {int(k): int(v) for k, v in fires_by_year.items()}}
    print(f"  {label}: {len(j):,} (fire, detection) pairs alarm..C+30 on {s['fires_with_any']:,} fires; "
          f"{len(post):,} pairs on C+1..C+30 on {s['fires_with_post_containment']:,} of {len(fires):,} fires "
          f"({s['share_of_fires_with_post_containment']:.0%})")
    return s


def main():
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson").to_crs(cfg.CRS_METERS)
    for c in ["alarm_date", "cont_date"]:
        fires[c] = pd.to_datetime(fires[c]).dt.tz_localize(None).dt.normalize()
    fires = fires[["fire_id", "year", "alarm_date", "cont_date", "geometry"]].reset_index(drop=True)
    print(f"[03_join_detections] {len(fires):,} fires; buffer {cfg.BUFFER_M} m; window alarm .. C+{cfg.HOLDOVER_END_DAYS}")

    summary = {"filters": {"box": cfg.CA_BBOX, "drop_confidence": cfg.FIRMS_DROP_CONFIDENCE,
                           "keep_type": cfg.FIRMS_VEGETATION_TYPE, "buffer_m": cfg.BUFFER_M,
                           "window": f"alarm date .. C+{cfg.HOLDOVER_END_DAYS} (local days)"},
               "primary": cfg.FIRMS_PRIMARY, "sensitivity_only": cfg.FIRMS_SENSITIVITY, "sensors": {}}
    joined, noaa_points = {}, []
    for code in [cfg.FIRMS_PRIMARY, *cfg.FIRMS_SENSITIVITY]:
        det, counts = load_sensor(code)
        print(f"  {code}: {counts['in_file']:,} in file -> {counts['in_ca_box']:,} in CA box -> "
              f"-{counts['low_confidence']:,} low confidence, -{counts['not_vegetation']:,} not vegetation "
              f"-> {counts['kept']:,} kept ({det['time_utc'].min():%Y-%m-%d} .. {det['time_utc'].max():%Y-%m-%d})")
        if code == cfg.FIRMS_PRIMARY:
            det.to_parquet(OUT_CA, index=False)
        else:
            noaa_points.append(det)
        joined[code] = join_to_fires(det, fires)
        summary["sensors"][code] = {**counts, "first_day": f"{det['time_utc'].min():%Y-%m-%d}",
                                    "last_day": f"{det['time_utc'].max():%Y-%m-%d}",
                                    **describe(joined[code], fires, code)}

    joined[cfg.FIRMS_PRIMARY].to_parquet(OUT, index=False)
    pd.concat([joined[c] for c in cfg.FIRMS_SENSITIVITY], ignore_index=True).to_parquet(OUT_NOAA, index=False)
    pd.concat(noaa_points, ignore_index=True).to_parquet(OUT_CA_NOAA, index=False)
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2))
    for p in [OUT, OUT_NOAA, OUT_CA, OUT_CA_NOAA, OUT_SUMMARY]:
        print(f"  wrote {p.relative_to(cfg.ROOT)} ({p.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
