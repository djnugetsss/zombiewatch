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

  Honest limits: Open-Meteo's historical data comes from weather models
  (reanalysis) on a grid several km wide, so it smooths out local gusts.
  Palisades on Jan 7-9, 2025 shows a max gust of about 45 mph, while gusts
  measured on the ground were much stronger. Historical weather also stands
  in for the *forecast* a crew would have had on the containment day.

Input:  data/processed/labels.csv, data/processed/fires.geojson
Output: data/raw/weather/<fire_id>.csv (hourly cache)
        data/processed/weather_72h.csv (fire_id, max_gust_mph, min_rh_pct)
Prints: how many fires were downloaded vs already cached, and any failures.
Owner: Model lead.
"""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

OUT = cfg.PROCESSED / "weather_72h.csv"
HOURLY = ["wind_gusts_10m", "wind_speed_10m", "wind_direction_10m", "relative_humidity_2m"]


def fetch(fire_id, lat, lon, start, end):
    params = {"latitude": round(lat, 4), "longitude": round(lon, 4),
              "start_date": start, "end_date": end, "hourly": ",".join(HOURLY),
              "wind_speed_unit": "mph", "timezone": cfg.LOCAL_TZ}
    for attempt in range(6):
        try:
            r = requests.get(cfg.OPEN_METEO_URL, params=params, timeout=60)
            if r.status_code == 429:          # too many requests: wait and retry
                time.sleep(60)
                continue
            r.raise_for_status()
            h = r.json()["hourly"]
            df = pd.DataFrame({"time": h["time"], **{v: h[v] for v in HOURLY}})
            tmp = cfg.RAW_WEATHER / f"{fire_id}.csv.tmp"
            df.to_csv(tmp, index=False)
            tmp.rename(cfg.RAW_WEATHER / f"{fire_id}.csv")   # never leave a half-written file
            time.sleep(cfg.OPEN_METEO_PAUSE_S)
            return True
        except (requests.RequestException, KeyError, ValueError) as e:
            print(f"    {fire_id}: retry {attempt + 1} after {e}")
            time.sleep(5 * (attempt + 1))
    return False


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
        return fid, fetch(fid, centers[fid].y, centers[fid].x, c.strftime("%Y-%m-%d"), end)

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
    if failed:
        sys.exit(f"{len(failed)} fires failed to download; run again to retry them.")


if __name__ == "__main__":
    main()
