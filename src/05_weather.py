"""
Step 5: Get the weather after each fire was contained.

What it does, in plain English:
  For each fire, asks the free Open-Meteo Historical Weather API for hourly
  wind speed, wind gusts, wind direction, and relative humidity at the
  center of the fire's outline, from the containment date to 30 days later.
  Every answer is saved to disk, so we never download the same thing twice.

Input:  data/processed/fires.geojson
Output: data/raw/weather/<fire_id>.csv (cache), data/processed/weather_hourly.parquet
Prints: how many fires have weather, and how many were already cached.
Owner: Model lead.
"""

import sys


def main():
    print("[05_weather] Not written yet. See PLAN.md, Sat 5:00.")
    sys.exit(1)


if __name__ == "__main__":
    main()
