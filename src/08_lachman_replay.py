"""
Step 8: Replay the Lachman Fire (Jan 1-8, 2025) day by day.

What it does, in plain English:
  The Palisades Fire (Jan 7, 2025) is reported to be a holdover of the
  Lachman Fire, a small fire on New Year's Day near Skull Rock in the
  Santa Monica Mountains. This script asks: if ZombieWatch had been running
  then, what would the daily list have said each morning from Jan 1 to Jan 7?

  1. Where and when: Lachman is too small to be in CAL FIRE's FRAP file, so we
     use its NIFC WFIGS incident record (2025-CALFD-000042; downloaded once):
     the reported point of origin, discovery time and containment time.
     News reports give the same containment time (4:46 a.m. PT) and ~8 acres.
  2. Outline: hand-drawn. The real burn shape isn't public, so we draw a plain
     circle of 8 acres (radius ~100 m) centered on the WFIGS point. It's
     labeled "schematic" everywhere. We don't invent a realistic-looking edge.
  3. Weather: Open-Meteo hourly gusts, wind, wind direction and humidity at
     that point for Jan 1-10, 2025.
  4. Score: the trained logistic regression scores Lachman as of containment
     (same 9 facts as every other fire), with the same 200-refit band.
     Lachman was never used for training, validation or testing.
  5. Daily status, Jan 1-7: Lachman's rank among all scars on the statewide
     list that day (from step 7), plus the red-flag check on the next 72 h
     of weather, gives SEND CREW / RECHECK / LOWER RISK, the same rule the
     dashboard uses for every other scar. Jan 8 is after the Palisades Fire
     started, so it gets no status.
  6. Events for the replay timeline, all from data:
       CONTAINED          WFIGS containment time
       SANTA ANA ONSET    first hour with offshore wind (from 0-90°) and
                          gusts over 40 mph at the Lachman point
       PALISADES IGNITION earliest WFIGS discovery time for the Palisades Fire
  7. Satellite: counts VIIRS detections (step 3) inside the schematic
     outline + 375 m while Lachman burned, between containment and the
     Palisades ignition, and after. S-NPP is the primary satellite;
     NOAA-20/21 are reported separately. Nothing is assumed.

Input:  results/model_lr.json, model_lr_bootstrap.json, predictions.csv,
        daily_status.csv (step 7); data/processed/fires.geojson,
        detections_ca_snpp.parquet + detections_ca_noaa.parquet (step 3);
        data/raw/wfigs/ (WFIGS cache); Open-Meteo (downloaded once)
Output: results/lachman_replay.json (everything below, for the paper)
        results/lachman_replay.csv  (one row per day)
        results/lachman_replay.png  (hourly gusts + humidity, daily status, events)
        dashboard/data/lachman_replay.geojson (the replay layer for the dashboard)
Prints: Lachman's score, its daily status Jan 1-7 and why, and the events.
Owner: Model lead + Product lead.
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import requests  # noqa: E402
import shapely  # noqa: E402
from shapely.geometry import Point  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402
from shared import (daily_status, fetch_open_meteo, forecast_by_day, lr_score,  # noqa: E402
                    reasons, red_flag, to_day)

OUT_JSON = cfg.RESULTS / "lachman_replay.json"
OUT_CSV = cfg.RESULTS / "lachman_replay.csv"
OUT_PNG = cfg.RESULTS / "lachman_replay.png"
OUT_LAYER = cfg.DASHBOARD_DATA / "lachman_replay.geojson"
WX_FILE = cfg.RAW_WEATHER / f"lachman_{cfg.LACHMAN_ALARM}_{cfg.LACHMAN_WEATHER_END}.csv"
HOURLY = ["wind_gusts_10m", "wind_speed_10m", "wind_direction_10m", "relative_humidity_2m"]
ACRE_M2 = 4046.8564224
PT = cfg.LOCAL_TZ


def wfigs_record():
    """The Lachman WFIGS record, downloaded once (NIFC asks people not to query the service over and over)."""
    if not cfg.LACHMAN_RECORD_FILE.exists():
        r = requests.get(cfg.WFIGS_URL, params={"where": f"UniqueFireIdentifier='{cfg.LACHMAN_WFIGS_ID}'",
                                                "outFields": "*", "f": "json"}, timeout=60)
        r.raise_for_status()
        feats = r.json()["features"]
        assert len(feats) == 1, f"expected one WFIGS record for {cfg.LACHMAN_WFIGS_ID}, got {len(feats)}"
        cfg.LACHMAN_RECORD_FILE.write_text(json.dumps(feats[0], indent=2))
    rec = json.loads(cfg.LACHMAN_RECORD_FILE.read_text())
    a = rec["attributes"]
    ms = lambda k: pd.Timestamp(a[k], unit="ms", tz="UTC").tz_convert(PT)  # noqa: E731
    return {"id": a["UniqueFireIdentifier"], "irwin_id": a["IrwinID"], "agency_unit": a.get("POOProtectingUnit"),
            "discovered": ms("FireDiscoveryDateTime"), "contained": ms("ContainmentDateTime"),
            "wfigs_acres": a.get("IncidentSize"), "lat": rec["geometry"]["y"], "lon": rec["geometry"]["x"]}


def palisades_ignition(rec):
    """Earliest WFIGS discovery time of a 'Palisades' incident on the Palisades alarm date, near Lachman."""
    w = pd.read_csv(cfg.WFIGS_FILE)
    w["disc"] = pd.to_datetime(w["FireDiscoveryDateTime"], unit="ms", utc=True).dt.tz_convert(PT)
    km = np.hypot((w["point_lat"] - rec["lat"]) * 111.0, (w["point_lon"] - rec["lon"]) * 111.0 * np.cos(np.radians(rec["lat"])))
    m = w[w["IncidentName"].str.upper().str.startswith(cfg.PALISADES_NAME, na=False)
          & (w["disc"].dt.strftime("%Y-%m-%d") == cfg.PALISADES_ALARM) & (km < 5)]
    first = m.sort_values("disc").iloc[0]
    return {"time": first["disc"], "wfigs_id": first["UniqueFireIdentifier"],
            "km_from_lachman_point": round(float(km[first.name]), 2), "records_found": len(m)}


def lachman_features(rec, outline_m, wx):
    """The same 9 facts every other fire gets (src/06_features.py), as of containment."""
    fires = gpd.read_file(cfg.PROCESSED / "fires.geojson").to_crs(cfg.CRS_METERS)
    fires["cont_day"] = to_day(fires["cont_date"])
    c_day = rec["contained"].tz_localize(None).normalize()
    assert not ((fires["name"].str.upper() == "LACHMAN") & (fires["year"] == 2025)).any()
    recent = fires[(fires["cont_day"] <= c_day) & (fires["cont_day"] >= c_day - pd.Timedelta(days=cfg.RECENT_SCAR_DAYS))]
    d_km = shapely.distance(outline_m, recent.geometry.values) / 1000
    nearest = recent.iloc[int(np.argmin(d_km))]
    first3 = wx[pd.to_datetime(wx["time"]) < c_day + pd.Timedelta(hours=cfg.WEATHER_HOURS)]
    center = gpd.GeoSeries([outline_m.centroid], crs=cfg.CRS_METERS).to_crs(cfg.CRS_LATLON).iloc[0]
    month = c_day.month
    x = {"acres": cfg.LACHMAN_ACRES, "log_acres": float(np.log10(cfg.LACHMAN_ACRES)),
         "burn_days": int((c_day - rec["discovered"].tz_localize(None).normalize()).days),
         "month_sin": float(np.sin(2 * np.pi * month / 12)), "month_cos": float(np.cos(2 * np.pi * month / 12)),
         "lat": center.y, "lon": center.x,
         "recent_scar_km": float(min(d_km.min(), cfg.RECENT_SCAR_CAP_KM)),
         "max_gust_mph": float(first3["wind_gusts_10m"].max()), "min_rh_pct": float(first3["relative_humidity_2m"].min()),
         "cont_date": c_day.strftime("%Y-%m-%d")}
    return x, {"name": nearest["name"], "year": int(nearest["year"]), "cont_date": nearest["cont_day"].strftime("%Y-%m-%d"),
               "km": round(float(d_km.min()), 2)}


def santa_ana_onset(wx):
    t = pd.to_datetime(wx["time"])
    lo, hi = cfg.SANTA_ANA_DIR_DEG
    sa = wx["wind_direction_10m"].between(lo, hi) & (wx["wind_gusts_10m"] > cfg.SANTA_ANA_GUST_MPH)
    if not sa.any():
        return None
    i = sa.idxmax()
    return {"time": t[i].tz_localize(PT), "gust_mph": float(wx.loc[i, "wind_gusts_10m"]),
            "direction_deg": float(wx.loc[i, "wind_direction_10m"]), "hours_meeting_rule": int(sa.sum())}


def firms_check(outline_m, rec, ign_time):
    """VIIRS detections in the Lachman scar (schematic circle + 375 m), before, during and after the holdover.

    S-NPP is the primary satellite; NOAA-20/21 are listed separately (sensitivity only), as in step 3."""
    files = {"S-NPP (primary)": cfg.PROCESSED / "detections_ca_snpp.parquet",
             "NOAA-20/21 (sensitivity)": cfg.PROCESSED / "detections_ca_noaa.parquet"}
    if not all(p.exists() for p in files.values()):
        return {"status": "FIRMS detections not built yet (run make detections): satellite check pending",
                "by_satellite": None}
    zone = outline_m.buffer(cfg.BUFFER_M)
    windows = {"while_burning": (rec["discovered"], rec["contained"]),
               "holdover_contained_to_palisades": (rec["contained"], ign_time),
               "palisades_ignition_to_jan8_end": (ign_time, pd.Timestamp(cfg.REPLAY_END, tz=PT) + pd.Timedelta(days=1))}
    out = {}
    for label, path in files.items():
        d = pd.read_parquet(path, columns=["lat", "lon", "time_utc", "frp", "confidence", "satellite"])
        d = d[d["lat"].between(rec["lat"] - 0.2, rec["lat"] + 0.2) & d["lon"].between(rec["lon"] - 0.2, rec["lon"] + 0.2)]
        g = gpd.GeoSeries(gpd.points_from_xy(d["lon"], d["lat"]), crs=cfg.CRS_LATLON).to_crs(cfg.CRS_METERS)
        d = d.assign(t=d["time_utc"].dt.tz_convert(PT), km=g.distance(outline_m).values / 1000, inside=g.within(zone).values)
        res = {}
        for w, (a, b) in windows.items():
            x = d[(d["t"] >= a) & (d["t"] < b)]
            res[w] = {"inside_scar_375m": int(x["inside"].sum()),
                      "nearest_km": round(float(x["km"].min()), 2) if len(x) else None,
                      "first_inside_pt": x.loc[x["inside"], "t"].min().isoformat() if x["inside"].any() else None}
        out[label] = res
    h = out["S-NPP (primary)"]["holdover_contained_to_palisades"]
    hn = out["NOAA-20/21 (sensitivity)"]["holdover_contained_to_palisades"]
    burn = out["S-NPP (primary)"]["while_burning"]["inside_scar_375m"]
    status = (f"VIIRS saw {h['inside_scar_375m'] if h['inside_scar_375m'] else 'no'} heat in the scar between containment "
              f"and the Palisades ignition (S-NPP; NOAA-20/21: {hn['inside_scar_375m']}). "
              + (f"Nearest S-NPP detection in that time: {h['nearest_km']} km away. " if h["nearest_km"] is not None else "")
              + f"While Lachman was burning, S-NPP detected it {burn} time(s). "
              "375 m pixels miss small and underground smolders.")
    return {"status": status, "by_satellite": out, "zone": f"schematic outline + {cfg.BUFFER_M} m"}


def chart(wx, days, events, score, path):
    t = pd.to_datetime(wx["time"])
    m = t < pd.Timestamp(cfg.REPLAY_END) + pd.Timedelta(days=1)
    t, wx = t[m], wx[m]
    colors = {"SEND CREW": "#FF4D2E", "RECHECK": "#F2B233", "LOWER RISK": "#3FB68B"}
    ink, ink2 = "#191919", "#666666"
    fig, (a0, a1, a2) = plt.subplots(3, 1, figsize=(9, 5.2), dpi=200, sharex=True,
                                     gridspec_kw={"height_ratios": [0.55, 2, 1.4]})
    for d in days:
        x0 = pd.Timestamp(d["day"])
        if d["status"]:
            a0.axvspan(x0, x0 + pd.Timedelta(days=1), ymin=.1, ymax=.9, color=colors[d["status"]], lw=0)
            a0.text(x0 + pd.Timedelta(hours=12), 0.5, {"SEND CREW": "SEND", "RECHECK": "RECHECK", "LOWER RISK": "LOWER"}[d["status"]],
                    ha="center", va="center", fontsize=6.5, color="white" if d["status"] == "SEND CREW" else ink, weight="bold")
        else:
            a0.text(x0 + pd.Timedelta(hours=12), 0.5, "burning", ha="center", va="center", fontsize=6.5, color=ink2)
    a0.set_yticks([]); a0.set_ylim(0, 1)
    a0.set_title(f"Lachman scar replay, Jan 1–8, 2025 · daily status (top {cfg.DAILY_TOP_N} + red-flag rule) · "
                 f"score {100 * score:.1f}", fontsize=9, color=ink, loc="left")
    a1.plot(t, wx["wind_gusts_10m"], color="#257de0", lw=1.4)
    a1.axhline(cfg.RED_FLAG_GUST_MPH, color=ink2, lw=0.8, ls="--")
    a1.text(t.iloc[30], cfg.RED_FLAG_GUST_MPH + 1, f"red flag: gust > {cfg.RED_FLAG_GUST_MPH} mph", fontsize=6.5, color=ink2)
    a1.set_ylabel("Gust (mph)", fontsize=8, color=ink2)
    a1.set_ylim(0, max(cfg.RED_FLAG_GUST_MPH, wx["wind_gusts_10m"].max()) * 1.35)   # headroom for event labels
    a2.plot(t, wx["relative_humidity_2m"], color="#257de0", lw=1.4)
    a2.axhline(cfg.RED_FLAG_RH_PCT, color=ink2, lw=0.8, ls="--")
    a2.text(t.iloc[30], cfg.RED_FLAG_RH_PCT + 2, f"red flag: humidity < {cfg.RED_FLAG_RH_PCT}%", fontsize=6.5, color=ink2)
    a2.set_ylabel("Humidity (%)", fontsize=8, color=ink2); a2.set_ylim(0, 100)
    timed = sorted((pd.Timestamp(e["time"]).tz_convert(PT).tz_localize(None), e["label"]) for e in events if e["time"] is not None)
    top = a1.get_ylim()[1]
    for i, (x, label) in enumerate(timed):
        for ax in (a1, a2):
            ax.axvline(x, color=ink, lw=0.7, ls=":")
        close_next = i + 1 < len(timed) and timed[i + 1][0] - x < pd.Timedelta(hours=18)
        a1.text(x, top * (0.97 - 0.09 * (i % 2)), f" {label} {x:%H:%M} PT ",
                fontsize=6.5, color=ink, va="top", ha="right" if close_next else "left",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5})
    for ax in (a0, a1, a2):
        for side in ["top", "right"]:
            ax.spines[side].set_visible(False)
        ax.tick_params(labelsize=7, colors=ink2)
    a0.spines["left"].set_visible(False); a0.spines["bottom"].set_visible(False)
    a2.xaxis.set_major_locator(mdates.DayLocator())
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.text(0.01, 0.01, "Hourly reanalysis weather at the Lachman point (Open-Meteo), Pacific time. Each day's status uses the "
             "next 72 h. Outline is schematic. Source: results/lachman_replay.json", fontsize=6, color=ink2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main():
    rec = wfigs_record()
    pt = Point(rec["lon"], rec["lat"])
    pt_m = gpd.GeoSeries([pt], crs=cfg.CRS_LATLON).to_crs(cfg.CRS_METERS).iloc[0]
    radius = float(np.sqrt(cfg.LACHMAN_ACRES * ACRE_M2 / np.pi))
    outline_m = pt_m.buffer(radius, quad_segs=8)                    # 32-sided circle
    outline = gpd.GeoSeries([outline_m], crs=cfg.CRS_METERS).to_crs(cfg.CRS_LATLON).iloc[0]
    outline = shapely.set_precision(outline, 1e-6)
    tlat, tlon = cfg.SKULL_ROCK_TRAILHEAD
    th_m = gpd.GeoSeries([Point(tlon, tlat)], crs=cfg.CRS_LATLON).to_crs(cfg.CRS_METERS).iloc[0]

    if not WX_FILE.exists():
        cfg.RAW_WEATHER.mkdir(parents=True, exist_ok=True)
        assert fetch_open_meteo(WX_FILE, rec["lat"], rec["lon"], cfg.LACHMAN_ALARM, cfg.LACHMAN_WEATHER_END, HOURLY)
    wx = pd.read_csv(WX_FILE)

    x, nearest = lachman_features(rec, outline_m, wx)
    model = json.loads((cfg.RESULTS / "model_lr.json").read_text())
    boot = json.loads((cfg.RESULTS / "model_lr_bootstrap.json").read_text())
    score = float(lr_score(x, model))
    refit_scores = [lr_score(x, {**b, "features": boot["features"]}) for b in boot["refits"]]
    band = np.percentile(refit_scores, cfg.BAND_PCT)
    why = reasons(x, model)

    # ---------- daily status: Lachman ranked against every scar on the statewide list that day ----------
    pred = pd.read_csv(cfg.RESULTS / "predictions.csv")[["fire_id", "name", "year", "score"]]
    lst = pd.read_csv(cfg.RESULTS / "daily_status.csv").merge(pred, on="fire_id")
    c_day = rec["contained"].tz_localize(None).normalize()
    replay_days = pd.date_range(cfg.REPLAY_START, cfg.REPLAY_END)
    fc = forecast_by_day(wx, c_day, len(replay_days))
    ign = palisades_ignition(rec)
    ign_day = ign["time"].tz_localize(None).normalize()
    days, ranking = [], {}
    for D in replay_days:
        others = lst[lst["day"] == D.strftime("%Y-%m-%d")].sort_values("score", ascending=False)
        rank = int((others["score"] > score).sum()) + 1
        g, r = float(fc.loc[D, "gust72"]), float(fc.loc[D, "rh72"])
        rf = bool(red_flag(g, r))
        burning = D > ign_day
        status = None if burning else str(daily_status(rank, rf)[()])
        days.append({"day": D.strftime("%Y-%m-%d"), "day_index": int((D - c_day).days), "rank": rank,
                     "n_active": len(others) + 1, "in_top_n": rank <= cfg.DAILY_TOP_N,
                     "gust72_mph": round(g, 1), "rh72_pct": round(r, 0), "red_flag": rf, "status": status,
                     "note": "Palisades Fire burning; the scar is inside it" if burning else ""})
        # The whole list that morning with Lachman inserted (other scars move down one place below it).
        o = others.assign(rank=np.arange(1, len(others) + 1))
        o["rank"] = np.where(o["rank"] >= rank, o["rank"] + 1, o["rank"])
        o["status"] = daily_status(o["rank"], o["red_flag"].astype(bool))
        ranking[D.strftime("%Y-%m-%d")] = [{"fire_id": f, "rank": int(k), "status": s}
                                           for f, k, s in o[["fire_id", "rank", "status"]].itertuples(index=False)]

    sa = santa_ana_onset(wx[pd.to_datetime(wx["time"]) < pd.Timestamp(cfg.REPLAY_END) + pd.Timedelta(days=1)])
    events = [
        {"key": "contained", "label": "CONTAINED", "time": rec["contained"], "source": f"NIFC WFIGS {rec['id']}"},
        {"key": "santa_ana", "label": "SANTA ANA ONSET", "time": sa["time"] if sa else None,
         "source": f"Open-Meteo at the Lachman point: first hour with wind from {cfg.SANTA_ANA_DIR_DEG[0]}–"
                   f"{cfg.SANTA_ANA_DIR_DEG[1]}° and gusts > {cfg.SANTA_ANA_GUST_MPH} mph"
                   + ("" if sa else " (never reached in Jan 1-8; no marker)")},
        {"key": "palisades", "label": "PALISADES IGNITION", "time": ign["time"], "source": f"NIFC WFIGS {ign['wfigs_id']}"},
    ]
    sat = firms_check(outline_m, rec, ign["time"])
    iso = lambda t: None if t is None else pd.Timestamp(t).isoformat()  # noqa: E731

    out = {
        "fire": {"inc_id": cfg.LACHMAN_ID, "wfigs_id": rec["id"], "irwin_id": rec["irwin_id"],
                 "discovered_pt": iso(rec["discovered"]), "contained_pt": iso(rec["contained"]),
                 "acres_used": cfg.LACHMAN_ACRES, "wfigs_acres": rec["wfigs_acres"],
                 "origin_point": [round(rec["lat"], 6), round(rec["lon"], 6)],
                 "skull_rock_trailhead_km": round(float(pt_m.distance(th_m)) / 1000, 2),
                 "outline": f"hand-drawn schematic: circle of {cfg.LACHMAN_ACRES} acres (radius {radius:.0f} m) "
                            "around the WFIGS point; the real burn shape is not public",
                 "outline_acres_check": round(outline_m.area / ACRE_M2, 2),
                 "case_study_only": True},
        "features_at_containment": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()},
        "nearest_recent_scar": nearest,
        "score": round(score, 4), "band": [round(float(b), 4) for b in band], "reasons": why,
        "rule": {"top_n": cfg.DAILY_TOP_N, "red_flag_gust_mph_over": cfg.RED_FLAG_GUST_MPH,
                 "red_flag_rh_pct_under": cfg.RED_FLAG_RH_PCT, "forecast_hours": cfg.HORIZON_HOURS},
        "days": days,
        "events": [{**e, "time": iso(e["time"])} for e in events],
        "santa_ana_detail": None if sa is None else {**sa, "time": iso(sa["time"])},
        "palisades_ignition_detail": {**ign, "time": iso(ign["time"])},
        "satellite": sat,
        "caveats": [
            f"Lachman ({cfg.LACHMAN_ACRES} acres) is smaller than every training fire (minimum {cfg.MIN_ACRES} acres), "
            "so its score is an extrapolation.",
            "Weather is reanalysis (ERA5 via Open-Meteo) on a grid several km wide; it smooths local gusts, "
            "and it stands in for the forecast crews had.",
            "The daily rank compares Lachman with the 2023-2025 scars scored by step 7; fires not in FRAP "
            "(other small fires) are not on the list.",
        ],
    }
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2, default=str))
    pd.DataFrame(days).to_csv(OUT_CSV, index=False)
    chart(wx, days, events, score, OUT_PNG)

    # ---------- dashboard layer ----------
    hourly = wx[pd.to_datetime(wx["time"]) < pd.Timestamp(cfg.REPLAY_END) + pd.Timedelta(days=1)]
    props = {"inc_id": cfg.LACHMAN_ID, "name": "LACHMAN", "year": 2025, "case_study": True,
             "alarm_date": rec["discovered"].strftime("%Y-%m-%d"), "cont_date": c_day.strftime("%Y-%m-%d"),
             "contained_pt": rec["contained"].strftime("%Y-%m-%d %H:%M"), "acres": cfg.LACHMAN_ACRES,
             "burn_days": x["burn_days"], "recent_scar_km": round(x["recent_scar_km"], 1),
             "score": round(100 * score, 1), "band_lo": round(100 * band[0], 1), "band_hi": round(100 * band[1], 1),
             "reasons": why, "center": [round(rec["lat"], 5), round(rec["lon"], 5)],
             "days": days, "hourly": {"start": hourly["time"].iloc[0],
                                      "gust": hourly["wind_gusts_10m"].round(1).tolist(),
                                      "rh": hourly["relative_humidity_2m"].round(0).tolist(),
                                      "dir": hourly["wind_direction_10m"].round(0).tolist()},
             "outline_note": out["fire"]["outline"], "satellite": sat["status"], "satellite_detail": sat["by_satellite"],
             "discovered_pt": rec["discovered"].strftime("%Y-%m-%d %H:%M"),
             "outcome": {"reignited": True, "new_fire": "PALISADES", "new_fire_alarm": cfg.PALISADES_ALARM,
                         "days_after_cont": int((ign_day - c_day).days)}}
    layer = {"type": "FeatureCollection",
             "replay": {"days": [d.strftime("%Y-%m-%d") for d in replay_days],
                        "events": out["events"], "ranking": ranking, "rule": out["rule"]},
             "features": [{"type": "Feature", "properties": props, "geometry": shapely.geometry.mapping(outline)}]}
    cfg.DASHBOARD_DATA.mkdir(parents=True, exist_ok=True)
    OUT_LAYER.write_text(json.dumps(layer, separators=(",", ":"), default=str))

    # ---------- printed summary ----------
    print(f"[08_lachman_replay] {cfg.LACHMAN_ID} = WFIGS {rec['id']}: discovered {rec['discovered']:%Y-%m-%d %H:%M} PT, "
          f"contained {rec['contained']:%Y-%m-%d %H:%M} PT")
    print(f"  origin point {rec['lat']:.5f}, {rec['lon']:.5f} ({out['fire']['skull_rock_trailhead_km']} km from the "
          f"Skull Rock trailhead); outline: {out['fire']['outline']} (area check {out['fire']['outline_acres_check']} ac)")
    print(f"  nearest recent scar: {nearest['name']} {nearest['year']} (contained {nearest['cont_date']}), {nearest['km']} km")
    print(f"  score at containment: {100 * score:.1f} (band {100 * band[0]:.1f}–{100 * band[1]:.1f}); "
          f"72 h after containment: max gust {x['max_gust_mph']:.0f} mph, min RH {x['min_rh_pct']:.0f}%")
    print("  top reasons: " + "; ".join(f"{r['text']} ({'+' if r['push'] >= 0 else ''}{r['push']})" for r in why))
    print(f"\n  {'day':<12}{'C+':>3}{'rank':>8}{'72h gust':>10}{'72h RH':>8}  red flag  status")
    for d in days:
        print(f"  {d['day']:<12}{d['day_index']:>3}{d['rank']:>4} /{d['n_active']:<3}{d['gust72_mph']:>8.0f}{d['rh72_pct']:>8.0f}"
              f"  {'YES' if d['red_flag'] else 'no ':<8}  {d['status'] or d['note']}")
    print("\n  events:")
    for e in out["events"]:
        print(f"    {e['label']:<20}{e['time'] or 'not reached':<28}{e['source']}")
    print(f"  satellite: {sat['status']}")
    for p in [OUT_JSON, OUT_CSV, OUT_PNG, OUT_LAYER]:
        print(f"  wrote {p.relative_to(cfg.ROOT)}")


if __name__ == "__main__":
    main()
