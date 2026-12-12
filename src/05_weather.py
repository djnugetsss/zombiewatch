"""
Step 5: Get the weather right after each fire was contained.

What it does, in plain English:
  For every fire we model (2014 onward), asks the free Open-Meteo Historical
  Weather API for hourly wind gusts, wind speed, wind direction and relative
  humidity at the center of the fire's outline, for the 72 hours after
  containment (local calendar days C, C+1, C+2). Then it boils each fire down
  to two numbers: the strongest gust and the driest humidity in those 72 hours.

  Every answer is saved to data/raw/weather/<fire_id>.csv, so running the
  script again only downloads fires it hasn't seen yet.

  Second job, for the dashboard's daily rule: for every scar whose 30-day
  list period touches 2022-2025 (validation and test years), it also gets
  hourly gusts and humidity for days C .. C+32 (data/raw/weather_window/).
  That covers the "next 72 hours" forecast for every day the scar is on the
  daily list (C+0 .. C+30).

  Honest limits: Open-Meteo's historical data comes from weather models
  (reanalysis) on a grid several km wide, so it smooths out local gusts.
  Palisades on Jan 7-9, 2025 shows a max gust of about 45 mph, while gusts
  measured on the ground were much stronger. Historical weather also stands
  in for the *forecast* a crew would have had on the containment day.

Input:  data/processed/labels.csv, data/processed/fires.geojson
Output: data/raw/weather/<fire_id>.csv (hourly cache, 72 h after containment)
        data/raw/weather_window/<fire_id>.csv (hourly cache, days C .. C+32)
        data/processed/weather_72h.csv (fire_id, max_gust_mph, min_rh_pct)
Prints: how many fires were downloaded vs already cached, and any failures.
Owner: Model lead.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402
from shared import fetch_open_meteo  # noqa: E402

OUT = cfg.PROCESSED / "weather_72h.csv"
HOURLY = ["wind_gusts_10m", "wind_speed_10m", "wind_direction_10m", "relative_humidity_2m"]
WINDOW_HOURLY = ["wind_gusts_10m", "relative_humidity_2m"]
WINDOW_DAYS = cfg.MONITOR_LAST_DAY + cfg.HORIZON_HOURS // 24   # C .. C+32 = 33 days


def main():
    labels = pd.read_csv(cfg.PROCESSED / "labels.csv")
    labels = labels[labels["year"] >= min(cfg.TRAIN_YEARS)]
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson").set_index("fire_id")
    centers = fires.to_crs(cfg.CRS_METERS).geometry.centroid.to_crs(cfg.CRS_LATLON)

    cfg.RAW_WEATHER.mkdir(parents=True, exist_ok=True)
    def cached(f):
        p = cfg.RAW_WEATHER / f"{f}.csv"
        return p.exists() and len(pd.read_csv(p)) == cfg.WEATHER_HOURS
    todo = [f for f in labels["fire_id"] if not cached(f)]
    print(f"[05_weather] {len(labels):,} fires (from {min(cfg.TRAIN_YEARS)}); "
          f"{len(labels) - len(todo):,} cached, {len(todo):,} to download")
    cont = labels.set_index("fire_id")["cont_date"]
    def job(fid):
        c = pd.Timestamp(cont[fid])
        end = (c + pd.Timedelta(hours=cfg.WEATHER_HOURS) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        return fid, fetch_open_meteo(cfg.RAW_WEATHER / f"{fid}.csv", centers[fid].y, centers[fid].x,
                                     c.strftime("%Y-%m-%d"), end, HOURLY)

    failed = []
    with ThreadPoolExecutor(max_workers=cfg.OPEN_METEO_WORKERS) as pool:
        for i, (fid, ok) in enumerate(pool.map(job, todo), 1):
            if not ok:
                failed.append(fid)
            if i % 250 == 0:
                print(f"  {i:,} / {len(todo):,}", flush=True)

    rows = []
    for fid in labels["fire_id"]:
        f = cfg.RAW_WEATHER / f"{fid}.csv"
        if not f.exists():
            continue
        w = pd.read_csv(f)
        rows.append({"fire_id": fid, "max_gust_mph": w["wind_gusts_10m"].max(),
                     "min_rh_pct": w["relative_humidity_2m"].min(), "hours": len(w)})
    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False)
    print(f"\nWrote {OUT.relative_to(cfg.ROOT)}: {len(out):,} fires with weather, {len(failed)} failed")
    print(f"  max gust (mph): median {out['max_gust_mph'].median():.1f}, "
          f"over {cfg.BASELINE2_GUST_MPH} mph: {(out['max_gust_mph'] > cfg.BASELINE2_GUST_MPH).sum():,}")
    print(f"  min RH (%): median {out['min_rh_pct'].median():.0f}")
    failed += window_weather(labels, centers)
    if failed:
        sys.exit(f"{len(failed)} downloads failed; run again to retry them.")


def window_weather(labels, centers):
    """Hourly gusts + humidity for days C .. C+32, for scars on the daily list in 2022-2025."""
    cont = pd.to_datetime(labels.set_index("fire_id")["cont_date"], utc=True).dt.tz_convert(None).dt.normalize()
    first = pd.Timestamp(f"{min(cfg.VAL_YEARS)}-01-01")
    ids = cont[cont + pd.Timedelta(days=cfg.MONITOR_LAST_DAY) >= first].index.tolist()
    cfg.RAW_WEATHER_WINDOW.mkdir(parents=True, exist_ok=True)

    def cached(f):
        p = cfg.RAW_WEATHER_WINDOW / f"{f}.csv"
        return p.exists() and len(pd.read_csv(p)) == WINDOW_DAYS * 24
    todo = [f for f in ids if not cached(f)]
    print(f"\n  daily-rule weather (days C..C+{WINDOW_DAYS - 1}): {len(ids):,} scars, "
          f"{len(ids) - len(todo):,} cached, {len(todo):,} to download")

    def job(fid):
        c = cont[fid]
        end = (c + pd.Timedelta(days=WINDOW_DAYS - 1)).strftime("%Y-%m-%d")
        return fid, fetch_open_meteo(cfg.RAW_WEATHER_WINDOW / f"{fid}.csv", centers[fid].y, centers[fid].x,
                                     c.strftime("%Y-%m-%d"), end, WINDOW_HOURLY)
    failed = []
    with ThreadPoolExecutor(max_workers=cfg.OPEN_METEO_WORKERS) as pool:
        for i, (fid, ok) in enumerate(pool.map(job, todo), 1):
            if not ok:
                failed.append(fid)
            if i % 250 == 0:
                print(f"  {i:,} / {len(todo):,}", flush=True)
    print(f"  daily-rule weather: {len(ids) - len(failed):,} scars ready, {len(failed)} failed")
    return failed


if __name__ == "__main__":
    main()
