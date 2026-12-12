"""
Helpers used by more than one step (05, 07, 08, 09).

What's in here, in plain English:
  - fetch_open_meteo: download hourly weather for one place and date range
    (used for every scar in step 5 and for Lachman in step 8).
  - forecast_by_day: for each day D, the strongest gust and the driest
    humidity in the next 72 hours (D 00:00 to D+2 23:00, Pacific time).
    Historical weather stands in for the forecast a crew would have had.
  - daily_status: the dashboard's daily rule (numbers live in config.py):
        SEND CREW  = in the day's top N  AND  red-flag weather in the next 72 h
        RECHECK    = in the day's top N, no red-flag weather
        LOWER RISK = not in the top N (still verify)
  - rank_by_day: ranks every scar on the daily list by its risk score.
  - lr_score / reasons: score one fire with the saved logistic regression and
    list the 3 facts that pushed its score the most.

Keeping these in one file means the evaluation (07), the Lachman replay (08)
and the dashboard (09) can't drift apart.
"""

import time

import numpy as np
import pandas as pd
import requests

import config as cfg

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
STATUS_CODE = {"SEND CREW": "S", "RECHECK": "R", "LOWER RISK": "L"}


# ---------- weather ----------
def fetch_open_meteo(path, lat, lon, start, end, hourly):
    """Download hourly weather (local Pacific time, mph) to `path`. Returns True on success."""
    params = {"latitude": round(lat, 4), "longitude": round(lon, 4),
              "start_date": start, "end_date": end, "hourly": ",".join(hourly),
              "wind_speed_unit": "mph", "timezone": cfg.LOCAL_TZ}
    for attempt in range(6):
        try:
            r = requests.get(cfg.OPEN_METEO_URL, params=params, timeout=60)
            if r.status_code == 429:          # too many requests: wait and retry
                time.sleep(60)
                continue
            r.raise_for_status()
            h = r.json()["hourly"]
            df = pd.DataFrame({"time": h["time"], **{v: h[v] for v in hourly}})
            tmp = path.with_suffix(".csv.tmp")
            df.to_csv(tmp, index=False)
            tmp.rename(path)                  # never leave a half-written file
            time.sleep(cfg.OPEN_METEO_PAUSE_S)
            return True
        except (requests.RequestException, KeyError, ValueError) as e:
            print(f"    {path.name}: retry {attempt + 1} after {e}")
            time.sleep(5 * (attempt + 1))
    return False


def forecast_by_day(hourly, first_day, n_days):
    """Max gust / min RH over the 72 h starting at local midnight of each day. NaN if not fully covered."""
    t = pd.to_datetime(hourly["time"])
    daily = pd.DataFrame({"g": hourly["wind_gusts_10m"].values, "r": hourly["relative_humidity_2m"].values},
                         index=t).groupby(t.dt.normalize().values).agg(g=("g", "max"), r=("r", "min"), n=("g", "size"))
    k = cfg.HORIZON_HOURS // 24
    days = pd.date_range(pd.Timestamp(first_day).normalize(), periods=n_days)
    g = daily["g"].rolling(k).max().shift(-(k - 1))        # value at D = max over D .. D+k-1
    r = daily["r"].rolling(k).min().shift(-(k - 1))
    full = daily["n"].rolling(k).sum().shift(-(k - 1)) >= cfg.HORIZON_HOURS - 1   # allow one DST hour
    out = pd.DataFrame({"gust72": g.where(full), "rh72": r.where(full)}).reindex(days)
    out.index.name = "day"
    return out


def red_flag(gust72, rh72):
    return (np.asarray(gust72) > cfg.RED_FLAG_GUST_MPH) | (np.asarray(rh72) < cfg.RED_FLAG_RH_PCT)


def daily_status(rank, flag, top_n=cfg.DAILY_TOP_N):
    rank, flag = np.asarray(rank), np.asarray(flag, dtype=bool)
    return np.where(rank <= top_n, np.where(flag, "SEND CREW", "RECHECK"), "LOWER RISK")


# ---------- the daily list ----------
def scar_days(fires):
    """One row per scar per day on the list: days C+0 .. C+MONITOR_LAST_DAY. `fires` needs fire_id, cont_day
    (other columns, such as score, are copied to every day)."""
    k = np.arange(cfg.MONITOR_LAST_DAY + 1)
    rows = pd.DataFrame({col: np.repeat(fires[col].values, len(k)) for col in fires.columns if col != "cont_day"})
    rows["day_index"] = np.tile(k, len(fires))
    c = np.repeat(fires["cont_day"].values, len(k))
    rows["day"] = c + pd.to_timedelta(rows["day_index"], unit="D").values
    return rows


def rank_by_day(rows, score_col="score"):
    """Rank 1 = highest score among scars on the list that day (ties broken by fire_id). Adds rank, n_active."""
    rows = rows.sort_values(["day", "fire_id"], kind="mergesort")
    rows["rank"] = rows.groupby("day")[score_col].rank(ascending=False, method="first").astype(int)
    rows["n_active"] = rows.groupby("day")["fire_id"].transform("size")
    return rows


def to_day(series):
    """FRAP / feature dates (midnight UTC = the local calendar day) -> naive calendar day."""
    return pd.to_datetime(series, utc=True).dt.tz_convert(None).dt.normalize()


# ---------- model ----------
def lr_score(x, model):
    """Logistic regression probability for one fire: x is a dict of feature values."""
    z = [(x[f] - m) / s for f, m, s in zip(model["features"], model["mean"], model["scale"])]
    logit = model["intercept"] + float(np.dot(model["weights"], z))
    return 1 / (1 + np.exp(-logit))


def reasons(row, model):
    """Top 3 pushes on the score (weight x standard deviations from average), as plain sentences."""
    z = {f: (row[f] - m) / s for f, m, s in zip(model["features"], model["mean"], model["scale"])}
    w = dict(zip(model["features"], model["weights"]))
    push = {f: w[f] * z[f] for f in model["features"]}
    groups = {
        "size": (["log_acres"], f"Fire size {row['acres']:,.0f} acres"),
        "burn": (["burn_days"], f"Burned {int(row['burn_days'])} day{'' if int(row['burn_days']) == 1 else 's'} before containment"),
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
