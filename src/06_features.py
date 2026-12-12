"""
Step 6: Build the table the model learns from (v1: simple, no satellite data).

What it does, in plain English:
  Makes one row per fire (2014 onward), describing the fire as it looked on
  the day it was contained. The model will use these facts to guess whether a
  new fire will start on or near the scar in the next 30 days:
    - log_acres:        how big the fire was (log scale, so 100 -> 1,000 acres
                        counts the same as 1,000 -> 10,000)
    - burn_days:        how many days it burned before containment
    - month_sin/cos:    time of year, as a point on a circle, so December and
                        January end up next to each other
    - lat, lon:         where the fire is (center of its outline)
    - recent_scar_km:   distance to the nearest OTHER fire contained in the
                        365 days up to this containment (capped at 50 km).
                        Only fires already contained by then count, so the
                        model never peeks at the future.
    - max_gust_mph, min_rh_pct: strongest gust and driest humidity in the
                        72 h after containment (from step 5)
  It also carries the answers (labels): label_primary (2 km origin rule) and
  label_1000m (the 1 km sensitivity check), plus which split each row is in.

Input:  data/processed/labels.csv, fires.geojson, weather_72h.csv
Output: data/processed/features.csv
Prints: rows and positives per split, and any rows dropped for missing weather.
Owner: Model lead.
"""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

OUT = cfg.PROCESSED / "features.csv"


def split_of(year):
    if year in cfg.TRAIN_YEARS:
        return "train"
    if year in cfg.VAL_YEARS:
        return "val"
    if year in cfg.TEST_YEARS:
        return "test"
    return "unused"


def recent_scar_km(fires, ids):
    """Distance from each fire in `ids` to the nearest other fire contained in the prior 365 days."""
    a = fires.loc[ids]
    a_pos, f_pos = fires.sindex.query(a.geometry, predicate="dwithin", distance=cfg.RECENT_SCAR_CAP_KM * 1000)
    A, F = a.iloc[a_pos], fires.iloc[f_pos]
    gap = (A["cont_date"].values - F["cont_date"].values).astype("timedelta64[D]").astype(int)
    same = (A.index.values == F.index.values) | (A["irwin_id"].notna().values
                                                  & (A["irwin_id"].values == F["irwin_id"].values))
    ok = (gap >= 0) & (gap <= cfg.RECENT_SCAR_DAYS) & ~same
    d = shapely.distance(A.geometry.values[ok], F.geometry.values[ok]) / 1000
    nearest = pd.Series(d, index=A.index[ok]).groupby(level=0).min()
    return nearest.reindex(ids).fillna(cfg.RECENT_SCAR_CAP_KM).clip(upper=cfg.RECENT_SCAR_CAP_KM)


def main():
    labels = pd.read_csv(cfg.PROCESSED / "labels.csv")
    labels = labels[labels["year"] >= min(cfg.TRAIN_YEARS)].copy()
    weather = pd.read_csv(cfg.PROCESSED / "weather_72h.csv")
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson").set_index("fire_id").to_crs(cfg.CRS_METERS)
    fires["cont_date"] = pd.to_datetime(fires["cont_date"])

    ids = labels["fire_id"].tolist()
    center = fires.loc[ids].geometry.centroid.to_crs(cfg.CRS_LATLON)
    month = pd.to_datetime(labels["cont_date"]).dt.month

    feat = pd.DataFrame({
        "fire_id": labels["fire_id"].values,
        "name": labels["name"].values,
        "year": labels["year"].values,
        "cont_date": labels["cont_date"].values,
        "acres": labels["acres"].values,
        "log_acres": np.log10(labels["acres"].values),
        "burn_days": fires.loc[ids, "burn_days"].values,
        "month_sin": np.sin(2 * np.pi * month.values / 12),
        "month_cos": np.cos(2 * np.pi * month.values / 12),
        "lat": center.y.values,
        "lon": center.x.values,
        "recent_scar_km": recent_scar_km(fires, ids).values,
    })
    feat = feat.merge(weather[["fire_id", "max_gust_mph", "min_rh_pct"]], on="fire_id", how="left")
    feat = feat.merge(labels[["fire_id", "label_primary", f"label_{cfg.SENSITIVITY_DISTANCE_M}m",
                              "days_after_cont", "new_fire_name", "new_fire_alarm"]], on="fire_id", how="left")
    feat["split"] = feat["year"].map(split_of)

    missing = feat[cfg.MODEL_FEATURES].isna().any(axis=1)
    if missing.any():
        print(f"  dropping {missing.sum()} fires with missing features (usually no weather yet)")
    feat = feat[~missing].reset_index(drop=True)
    feat.to_csv(OUT, index=False)

    print(f"[06_features] Wrote {OUT.relative_to(cfg.ROOT)}: {len(feat):,} fires, {len(cfg.MODEL_FEATURES)} features")
    sens = f"label_{cfg.SENSITIVITY_DISTANCE_M}m"
    t = feat.groupby("split").agg(fires=("fire_id", "size"), pos_2km=("label_primary", "sum"),
                                  pos_1km=(sens, "sum"))
    print(t.loc[[s for s in ["train", "val", "test"] if s in t.index]].to_string())
    print(f"  recent_scar_km: median {feat['recent_scar_km'].median():.1f}; "
          f"none within {cfg.RECENT_SCAR_CAP_KM} km: {(feat['recent_scar_km'] >= cfg.RECENT_SCAR_CAP_KM).sum()}")


if __name__ == "__main__":
    main()
