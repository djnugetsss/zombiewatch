"""
Shared settings for every ZombieWatch script.

All the numbers that define the project (buffer size, the holdover window,
the train/test years, and so on) live here, so every script uses the same
values. They come straight from the "Key definitions" section of CLAUDE.md.
If you change one, log why in PROCESS_LOG.md.
"""

from pathlib import Path

# ---------- Folders ----------
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
DASHBOARD_DATA = ROOT / "dashboard" / "data"

RAW_FRAP = RAW / "frap"
RAW_FIRMS = RAW / "firms"
RAW_USFS = RAW / "usfs_containment"
RAW_WEATHER = RAW / "weather"

# ---------- Study area and years ----------
# California bounding box used for the FIRMS archive request.
CA_BBOX = {"lat_min": 32.5, "lat_max": 42.1, "lon_min": -124.5, "lon_max": -114.1}
FIRST_YEAR = 2012
LAST_YEAR = 2025

# Map projection in meters (California Albers), so buffers are true distances.
CRS_METERS = "EPSG:3310"
CRS_LATLON = "EPSG:4326"

# ---------- Key definitions (CLAUDE.md) ----------
MIN_ACRES = 10                 # skip fires smaller than this (except Lachman)
BUFFER_M = 375                 # one VIIRS pixel around the perimeter
HOLDOVER_START_DAYS = 1        # holdover window starts at C+1 day ...
HOLDOVER_END_DAYS = 30         # ... and ends at C+30 days; later = reburn
QUIET_HOURS = 24               # need >=24 h with no detections before a reignition
FIRE_DAY_FIRST = 1             # fire-day rows: C+1 ...
FIRE_DAY_LAST = 14             # ... through C+14
HORIZON_HOURS = 72             # predict "reignition within the next 72 h"

# ---------- Weather thresholds ----------
SANTA_ANA_DIR_DEG = (0, 90)    # offshore (north-east) wind directions
SANTA_ANA_GUST_MPH = 40
BASELINE2_GUST_MPH = 35        # Baseline 2: any detection + gust above this

# ---------- Time split (never shuffle across years) ----------
TRAIN_YEARS = range(2012, 2022)   # 2012-2021
VAL_YEARS = [2022]
TEST_YEARS = [2023, 2024, 2025]

# ---------- Lachman case study ----------
LACHMAN_ALARM = "2025-01-01"
PALISADES_ALARM = "2025-01-07"
REPLAY_START = "2025-01-01"
REPLAY_END = "2025-01-08"
