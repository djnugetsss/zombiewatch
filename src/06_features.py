"""
Step 6: Build the table the model learns from, and the two baselines.

What it does, in plain English:
  Makes one row per fire per day, for days 1 through 14 after containment.
  Each row answers: "Will this fire reignite in the next 72 hours?"
  The facts (features) on each row are:
    - days since containment
    - number and max strength (FRP) of heat detections since containment, so far
    - fire size (acres) and how long it burned (containment minus alarm date)
    - month, latitude, longitude
    - next-72-hour max wind gust, min humidity, and mean wind speed
    - Santa Ana flag: offshore wind (direction 0-90 degrees) with gusts above 40 mph
  It also scores two simple baselines to compare against:
    - Baseline 1, "contained = safe": always says no risk
    - Baseline 2, simple rule: any heat since containment + gust above 35 mph = risk

Input:  data/processed/fires.geojson, detections_by_fire.parquet, labels.csv,
        weather_hourly.parquet
Output: data/processed/fire_days.parquet
Prints: number of rows, number of positive rows, and rows per year.
Owner: Model lead.
"""

import sys


def main():
    print("[06_features] Not written yet. See PLAN.md, Sun 9:00.")
    sys.exit(1)


if __name__ == "__main__":
    main()
