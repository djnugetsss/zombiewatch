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
RAW_WEATHER_WINDOW = RAW / "weather_window"   # hourly C .. C+32 for the daily rule (val/test-era scars)
RAW_WFIGS = RAW / "wfigs"

# ---------- NIFC WFIGS Incident Locations (points of origin, 2014+) ----------
WFIGS_URL = ("https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
             "WFIGS_Incident_Locations/FeatureServer/0/query")
WFIGS_WHERE = "POOState='US-CA'"
WFIGS_FIELDS = ["OBJECTID", "IrwinID", "UniqueFireIdentifier", "IncidentName", "IncidentTypeCategory",
                "FireDiscoveryDateTime", "InitialLatitude", "InitialLongitude", "POOState"]
WFIGS_FILE = RAW_WFIGS / "wfigs_incident_locations_ca.csv"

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
FRAP_ESCAPED_RX_CAUSE = 18     # FRAP CAUSE code "Escaped Prescribed Burn" (excluded)
FRAP_RESOURCE_BENEFIT = 2      # FRAP OBJECTIVE code "Resource Benefit (Wildland Fire Use)" (excluded)
BUFFER_M = 375                 # one VIIRS pixel around the perimeter
SIMPLIFY_M = 30                # outlines simplified to 30 m (< 1/10 of a VIIRS pixel) to keep files small
HOLDOVER_START_DAYS = 1        # holdover window starts at C+1 day ...
HOLDOVER_END_DAYS = 30         # ... and ends at C+30 days; later = reburn

# Primary label: a new FRAP fire B whose POINT OF ORIGIN is inside or within
# 2 km of the earlier fire A's outline, starting C_A+1 .. C_A+30 days.
# 2 km (decided Dec 12): reported origins are only ~1 km precise. 1 km is the sensitivity check.
NEW_FIRE_DISTANCE_M = 2000                        # the primary label
NEW_FIRE_DISTANCE_SENSITIVITY_M = (500, 1000, 2000)  # all reported; 1000 is the main sensitivity check
SENSITIVITY_DISTANCE_M = 1000                     # model is also scored on the 1 km label
OLD_OUTLINE_RULE_M = 1000                         # diagnostic only: the Dec 11 outline rule we replaced
ORIGIN_MAX_OFFSET_M = 5000     # WFIGS origin must be within 5 km of B's own FRAP outline, or it isn't trusted
ORIGIN_MAX_DATE_DIFF_DAYS = 3  # WFIGS discovery date must be within 3 days of B's FRAP alarm date
ORIGIN_FIRMS_HOURS = 24        # fallback origin (not built yet): centroid of B's FIRMS detections in its first 24 h
BIG_OVER_SMALL_RATIO = 10      # diagnostic only: flag pairs where B is > 10x A's acres
LOCAL_TZ = "America/Los_Angeles"  # FRAP dates are local calendar days

QUIET_HOURS = 72               # secondary (FIRMS) label: need >=72 h with no detections first
MAX_BURN_DAYS = 180            # fires with C - alarm > 180 days are not labeled (likely date typos)
DATA_END = "2025-12-31"        # last day new fires can appear in our FRAP file
FIRE_DAY_FIRST = 1             # fire-day rows: C+1 ...
FIRE_DAY_LAST = 14             # ... through C+14
HORIZON_HOURS = 72             # predict "reignition within the next 72 h"

# ---------- FIRMS VIIRS detections (step 3) ----------
FIRMS_PRIMARY = "SV-C2"                  # S-NPP: the only satellite used for features (same coverage 2012-2025)
FIRMS_SENSITIVITY = ("J1V-C2", "J2V-C2") # NOAA-20 (2018+), NOAA-21 (2023+): separate file, sensitivity check only
FIRMS_DROP_CONFIDENCE = "l"              # VIIRS confidence is l / n / h; "l" (low) is dropped
FIRMS_VEGETATION_TYPE = 0                # FIRMS `type`: 0 = presumed vegetation fire; 1-3 (volcano, static source, offshore) dropped
FIRMS_WINDOW_DAYS = (1, 30)              # model v2 features: detections on local days C+1 .. C+30 (requested Dec 12)

# ---------- Weather (Open-Meteo Historical Weather API, free, no key) ----------
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_HOURS = 72             # weather window: the 72 h after containment (local days C, C+1, C+2)
OPEN_METEO_PAUSE_S = 0.1       # pause after each request, per worker
OPEN_METEO_WORKERS = 4         # parallel requests: ~4/s, under the free limits (600/min, 5,000/hour)

# ---------- Weather thresholds ----------
SANTA_ANA_DIR_DEG = (0, 90)    # offshore (north-east) wind directions
SANTA_ANA_GUST_MPH = 40
BASELINE2_GUST_MPH = 35        # Baseline 2: any detection + gust above this

# ---------- Model v1 (fire-level, no FIRMS) ----------
RECENT_SCAR_DAYS = 365         # "recent scar" = another fire contained in the 365 days up to C
RECENT_SCAR_CAP_KM = 50        # distances capped at 50 km (also used when there is no recent scar)
MODEL_FEATURES = ["log_acres", "burn_days", "month_sin", "month_cos", "lat", "lon",
                  "recent_scar_km", "max_gust_mph", "min_rh_pct"]
# Model v2 (Dec 12): v1 + count and max FRP of S-NPP detections on C+1..C+30, as log(1 + x).
# Not known on the containment day, and can include the new fire's own heat: see the leakage check in step 7.
MODEL_FEATURES_FIRMS = MODEL_FEATURES + ["log1p_firms_n_30d", "log1p_firms_maxfrp_30d"]
LR_C = 1.0                     # logistic regression regularization (scikit-learn default)
XGB_PARAMS = {"n_estimators": 200, "max_depth": 2, "learning_rate": 0.05, "subsample": 0.8,
              "colsample_bytree": 0.8, "random_state": 0, "n_jobs": 1}
ALERT_TOP_PCT = 10             # containment-day evaluation of the score: top 10% of fires = flagged ...
SEND_CREW_TOP_PCT = 3          # ... top 3% = high. Both cutoffs set on 2022 validation scores.

# ---------- Daily operations rule (dashboard, decided Dec 12) ----------
# Every day D, each scar from its containment day C through C+30 is on the daily list,
# ranked by its risk score. Status that day:
#   SEND CREW  = in the day's top N  AND  the 72 h forecast from D shows red-flag weather
#   RECHECK    = in the day's top N, no red-flag weather
#   LOWER RISK = not in the top N (still verify)
# "Red flag" here is our own simple rule, not the National Weather Service's official criteria.
MONITOR_LAST_DAY = HOLDOVER_END_DAYS   # on the list from day C+0 through C+30
DAILY_TOP_N = 5                # assumed daily recheck capacity, statewide. Fixed before any daily-rule numbers were computed.
DAILY_TOP_N_SENSITIVITY = (3, 5, 10)   # all reported
RED_FLAG_GUST_MPH = 40         # red flag if the max gust in the next 72 h is above this ...
RED_FLAG_RH_PCT = 15           # ... or the min relative humidity in the next 72 h is below this
RANDOM_RANKING_RUNS = 500      # random-ranking comparison: shuffle scores, keep the same N and weather
BOOTSTRAP_RUNS = 200           # refits used for each fire's uncertainty band
BAND_PCT = (10, 90)            # band shown next to every score: 10th-90th percentile of the refits
SEED = 0
DASHBOARD_SIMPLIFY_M = 100     # dashboard outlines simplified to ~100 m so the map loads fast

# ---------- Time split (never shuffle across years) ----------
TRAIN_YEARS = range(2014, 2022)   # 2014-2021 (2012-2013 have no IRWIN ids, so their labels are incomplete)
VAL_YEARS = [2022]
TEST_YEARS = [2023, 2024, 2025]

# ---------- Lachman case study ----------
# Case-study fires are never labeled and never used for training, validation or testing.
CASE_STUDY_ONLY = [("LACHMAN", 2025)]
LACHMAN_ALARM = "2025-01-01"
PALISADES_ALARM = "2025-01-07"
REPLAY_START = "2025-01-01"
REPLAY_END = "2025-01-08"
# Lachman is not in FRAP (too small). Its location and times come from NIFC WFIGS record
# 2025-CALFD-000042 (LA City Fire, discovered 2025-01-01 00:17 PT, contained 04:46 PT). News reports
# (ABC7, Firehouse, LA Times) give the same containment time (4:46 a.m.), ~8 acres (WFIGS says 5) and
# place it near Skull Rock, reached by the Temescal Ridge Trail. See submission/references.md.
# Cross-check only: the Skull Rock trailhead (Hikespeak) is printed with its distance to the WFIGS point.
SKULL_ROCK_TRAILHEAD = (34.07631, -118.5462)   # lat, lon of the Via Las Palmas trailhead, not the rock itself
LACHMAN_WFIGS_ID = "2025-CALFD-000042"
LACHMAN_RECORD_FILE = RAW_WFIGS / "lachman_record.json"   # that one WFIGS record, downloaded once
LACHMAN_ACRES = 8              # news reports; hand-drawn outline = a circle of this area around the WFIGS point
LACHMAN_ID = "INC-2025-LACHMAN"
LACHMAN_WEATHER_END = "2025-01-10"   # hourly weather Jan 1-10 so the 72 h forecast from Jan 8 is covered
PALISADES_NAME = "PALISADES"   # PALISADES IGNITION = earliest WFIGS discovery with this name on PALISADES_ALARM
# Dashboard replay: S-NPP detections shown Jan 1-8 2025 in this box (covers Lachman/Palisades and Eaton).
REPLAY_BOX = {"lat_min": 33.9, "lat_max": 34.35, "lon_min": -118.85, "lon_max": -117.9}
