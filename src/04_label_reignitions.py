"""
Step 4: Decide which fires reignited (primary label).

What it does, in plain English:
  A holdover shows up in the records as a *new* fire that STARTS on or near
  an old burn scar soon after the old fire was declared contained. The
  Palisades Fire starting on the Lachman scar is the classic example.
  So for every fire A, we look for a new fire B where:
    - B's alarm date is 1 to 30 days after A's containment date, and
    - B's point of origin (where it started) is inside, or within 2 km of,
      A's outline, and
    - B is a different record from A and doesn't share A's IRWIN incident id.
  If at least one such B exists, A gets label = 1 (reignited), otherwise 0.
  2 km because reported origins are only about 1 km precise. We also report
  the counts at 0.5 km and 1 km (the main sensitivity check) to show how much
  the cutoff matters.

  Why the point of origin and not B's whole outline: FRAP only has a fire's
  FINAL outline. A big fire that started miles away and burned over an old
  scar would match even though it isn't a holdover. (Palisades matched the
  Franklin scar that way, but it really came from Lachman.)

  Where B's point of origin comes from:
    1. NIFC WFIGS Incident Locations (from step 1), joined on IRWIN id. We use
       the record's point location; we checked that it lands inside or near
       the fire's own outline far more often than the InitialLatitude/
       InitialLongitude fields do. We only trust it if it is within 5 km of B's
       own FRAP outline and its discovery date is within 3 days of B's FRAP
       alarm date (otherwise the link is probably wrong).
    2. Later fallback, not built yet: the center of B's FIRMS detections in
       its first 24 hours (FIRMS hasn't arrived yet).
    3. If neither: we can't tell, so the pair is dropped and counted.
       Candidates are found with B's outline (if B's outline isn't near A,
       its origin can't be either) and listed in
       results/dropped_pairs_no_origin.csv.
  IRWIN started in 2014, so new fires in 2012-2013 (and many in 2014-2019)
  have no IRWIN id. Early years will have more dropped pairs.

  Not labeled (listed in results/labels_summary.json):
    - burn_days over 180 (containment date is probably a typo)
    - containment after 2025-12-01: the 30-day window runs into 2026, which
      our FRAP file doesn't cover
    - case-study fires (Lachman): never labeled, never trained or tested on

  Limits to state in the paper:
    - FRAP only records fires of 10+ acres, so small rekindles are not seen.
    - Reported origins are approximate: only about a third land inside their
      own fire's final outline, which is why the primary cutoff is 2 km.
    - A new fire that starts on a scar is not *always* a holdover. Hand-check
      results/reignition_pairs.csv.

Input:  data/processed/fires.geojson, data/raw/wfigs/wfigs_incident_locations_ca.csv
Output: data/processed/labels.csv (one row per labeled fire)
        results/reignition_pairs.csv (every A -> B origin match up to 2 km)
        results/dropped_pairs_no_origin.csv (candidates we couldn't check)
        results/labels_summary.json (settings, counts per year, diagnostics)
Prints: positives per year at 0.5 / 1 / 2 km, dropped pairs, and what
        happened to the big-fire-over-small-scar matches of the old rule.
Owner: Data lead + Model lead.
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

IN_FIRES = cfg.PROCESSED / "fires.geojson"
OUT_LABELS = cfg.PROCESSED / "labels.csv"
OUT_PAIRS = cfg.RESULTS / "reignition_pairs.csv"
OUT_DROPPED = cfg.RESULTS / "dropped_pairs_no_origin.csv"
OUT_SUMMARY = cfg.RESULTS / "labels_summary.json"

DISTANCES = cfg.NEW_FIRE_DISTANCE_SENSITIVITY_M
MAX_D = max(DISTANCES)
PRIMARY = cfg.NEW_FIRE_DISTANCE_M


def km(d):
    return f"{d / 1000:g} km"


def load_fires():
    for f, step in [(IN_FIRES, "make perimeters"), (cfg.WFIGS_FILE, "make download")]:
        if not f.exists():
            sys.exit(f"{f} not found. Run `{step}` first.")
    fires = gpd.read_file(IN_FIRES).to_crs(cfg.CRS_METERS)  # meters, so 1 km is 1,000 units
    fires["alarm_date"] = pd.to_datetime(fires["alarm_date"])
    fires["cont_date"] = pd.to_datetime(fires["cont_date"])
    return fires


def attach_origins(fires):
    """Give each fire a point of origin from WFIGS (or a reason it has none)."""
    w = pd.read_csv(cfg.WFIGS_FILE, usecols=["IrwinID", "FireDiscoveryDateTime", "point_lon", "point_lat"])
    w["irwin_id"] = w["IrwinID"].str.strip("{}").str.upper()
    w = w.dropna(subset=["point_lon", "point_lat"]).drop_duplicates("irwin_id")
    m = fires[["irwin_id"]].merge(w, on="irwin_id", how="left")
    m.index = fires.index

    found = m["point_lon"].notna()
    origin = gpd.GeoSeries(gpd.points_from_xy(m["point_lon"], m["point_lat"]),
                           index=fires.index, crs=cfg.CRS_LATLON).to_crs(cfg.CRS_METERS)
    offset = pd.Series(np.nan, index=fires.index)
    offset[found] = shapely.distance(origin[found].values, fires.geometry[found].values)
    disc_day = (pd.to_datetime(m["FireDiscoveryDateTime"], utc=True)
                .dt.tz_convert(cfg.LOCAL_TZ).dt.tz_localize(None).dt.normalize())
    date_diff = (disc_day - fires["alarm_date"]).dt.days

    status = pd.Series("ok", index=fires.index)
    status[(date_diff.abs() > cfg.ORIGIN_MAX_DATE_DIFF_DAYS).fillna(False)] = \
        f"WFIGS date off by > {cfg.ORIGIN_MAX_DATE_DIFF_DAYS} days"
    status[(offset > cfg.ORIGIN_MAX_OFFSET_M).fillna(False)] = f"WFIGS origin > {km(cfg.ORIGIN_MAX_OFFSET_M)} from own outline"
    status[~found] = "IRWIN id not in WFIGS"
    status[fires["irwin_id"].isna()] = "no IRWIN id"

    fires = fires.copy()
    fires["origin"] = origin.where(status == "ok", None)
    fires["origin_status"] = status
    fires["origin_offset_m"] = offset
    return fires


def unlabelable_reason(fires):
    last_cont = pd.Timestamp(cfg.DATA_END) - pd.Timedelta(days=cfg.HOLDOVER_END_DAYS)
    reason = pd.Series("", index=fires.index)
    reason[fires["cont_date"] > last_cont] = f"30-day window runs past {cfg.DATA_END}"
    reason[fires["burn_days"] > cfg.MAX_BURN_DAYS] = f"burn_days > {cfg.MAX_BURN_DAYS}"
    for name, year in cfg.CASE_STUDY_ONLY:
        reason[(fires["name"] == name) & (fires["year"] == year)] = "case study only"
    return reason


def time_and_identity_ok(a, b):
    days = (b["alarm_date"].values - a["cont_date"].values).astype("timedelta64[D]").astype(int)
    same_record = a["fire_id"].values == b["fire_id"].values
    same_incident = (a["irwin_id"].notna().values & (a["irwin_id"].values == b["irwin_id"].values))
    ok = (days >= cfg.HOLDOVER_START_DAYS) & (days <= cfg.HOLDOVER_END_DAYS) & ~same_record & ~same_incident
    return ok, days


def pair_table(a, b, days, dist, dist_col):
    return pd.DataFrame({
        "fire_id": a["fire_id"].values, "name": a["name"].values, "year": a["year"].values,
        "cont_date": a["cont_date"].dt.strftime("%Y-%m-%d").values, "acres": a["acres"].values,
        "new_fire_id": b["fire_id"].values, "new_fire_name": b["name"].values,
        "new_fire_alarm": b["alarm_date"].dt.strftime("%Y-%m-%d").values, "new_fire_acres": b["acres"].values,
        "days_after_cont": days, dist_col: np.round(dist).astype(int),
        "size_ratio": np.round(b["acres"].values / a["acres"].values, 1),
    })


def outline_pairs(fires, labelable):
    """Old rule, kept for accounting: B's OUTLINE within MAX_D of A's outline."""
    b_idx, a_idx = fires.sindex.query(fires.geometry, predicate="dwithin", distance=MAX_D)
    a, b = fires.iloc[a_idx], fires.iloc[b_idx]
    ok, days = time_and_identity_ok(a, b)
    ok &= labelable.iloc[a_idx].values
    a, b, days = a[ok], b[ok], days[ok]
    dist = shapely.distance(a.geometry.values, b.geometry.values)
    t = pair_table(a, b, days, dist, "outline_distance_m")
    t["origin_status"] = b["origin_status"].values
    return t


def origin_pairs(fires, labelable):
    """New rule: B's ORIGIN POINT within MAX_D of A's outline."""
    bs = fires[fires["origin_status"] == "ok"]
    b_idx, a_idx = fires.sindex.query(gpd.GeoSeries(bs["origin"], crs=cfg.CRS_METERS),
                                      predicate="dwithin", distance=MAX_D)
    a, b = fires.iloc[a_idx], bs.iloc[b_idx]
    ok, days = time_and_identity_ok(a, b)
    ok &= labelable.iloc[a_idx].values
    a, b, days = a[ok], b[ok], days[ok]
    dist = shapely.distance(a.geometry.values, gpd.GeoSeries(b["origin"]).values)
    t = pair_table(a, b, days, dist, "origin_distance_m")
    for d in DISTANCES:
        t[f"within_{d}m"] = t["origin_distance_m"] <= d
    return t.sort_values(["year", "cont_date", "name", "days_after_cont", "origin_distance_m"]).reset_index(drop=True)


def build_labels(fires, labelable, pairs, dropped):
    lab = fires[labelable]
    labels = pd.DataFrame({
        "fire_id": lab["fire_id"], "name": lab["name"], "year": lab["year"],
        "alarm_date": lab["alarm_date"].dt.strftime("%Y-%m-%d"),
        "cont_date": lab["cont_date"].dt.strftime("%Y-%m-%d"), "acres": lab["acres"],
    })
    for d in DISTANCES:
        hit = set(pairs.loc[pairs[f"within_{d}m"], "fire_id"])
        labels[f"label_{d}m"] = labels["fire_id"].isin(hit).astype(int)
    labels["label_primary"] = labels[f"label_{PRIMARY}m"]

    prim = pairs[pairs[f"within_{PRIMARY}m"]]
    first = prim.drop_duplicates("fire_id")   # earliest new fire, then nearest origin
    labels = labels.merge(prim.groupby("fire_id").size().rename("n_new_fires"), on="fire_id", how="left")
    labels = labels.merge(first[["fire_id", "new_fire_id", "new_fire_name", "new_fire_alarm",
                                 "days_after_cont", "origin_distance_m"]], on="fire_id", how="left")
    drop_prim = dropped[dropped["outline_distance_m"] <= PRIMARY]
    labels = labels.merge(drop_prim.groupby("fire_id").size().rename("n_unchecked_candidates"),
                          on="fire_id", how="left")
    for c in ["n_new_fires", "n_unchecked_candidates"]:
        labels[c] = labels[c].fillna(0).astype(int)
    for c in ["days_after_cont", "origin_distance_m"]:
        labels[c] = labels[c].astype("Int64")
    cols = ["fire_id", "name", "year", "alarm_date", "cont_date", "acres", "label_primary"] + \
           [f"label_{d}m" for d in DISTANCES] + \
           ["n_new_fires", "new_fire_id", "new_fire_name", "new_fire_alarm", "days_after_cont",
            "origin_distance_m", "n_unchecked_candidates"]
    return labels[cols].sort_values(["cont_date", "name"]).reset_index(drop=True)


def old_rule_fate(outline, pairs):
    """What happened to each pair the Dec 11 rule (B's outline within 1 km) matched, under today's rule."""
    old = outline[outline["outline_distance_m"] <= cfg.OLD_OUTLINE_RULE_M].copy()
    kept = set(zip(pairs.loc[pairs[f"within_{PRIMARY}m"], "fire_id"],
                   pairs.loc[pairs[f"within_{PRIMARY}m"], "new_fire_id"]))
    old["fate"] = np.where(old["origin_status"] != "ok", "dropped: no usable origin",
                  np.where([(a, b) in kept for a, b in zip(old["fire_id"], old["new_fire_id"])],
                           "kept", f"removed: origin > {km(PRIMARY)} from scar"))
    return old


def main():
    print(f"[04_label_reignitions] Reading {IN_FIRES.relative_to(cfg.ROOT)} + {cfg.WFIGS_FILE.name}")
    fires = attach_origins(load_fires())
    reason = unlabelable_reason(fires)
    labelable = reason == ""

    outline = outline_pairs(fires, labelable)
    pairs = origin_pairs(fires, labelable)
    dropped = outline[outline["origin_status"] != "ok"].reset_index(drop=True)
    labels = build_labels(fires, labelable, pairs, dropped)
    old = old_rule_fate(outline, pairs)

    # Guard: the case study must never reach the labels.
    for name, year in cfg.CASE_STUDY_ONLY:
        assert not ((labels["name"] == name) & (labels["year"] == year)).any(), f"{name} {year} leaked into labels"

    cfg.PROCESSED.mkdir(parents=True, exist_ok=True)
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    labels.to_csv(OUT_LABELS, index=False)
    pairs.to_csv(OUT_PAIRS, index=False)
    dropped.to_csv(OUT_DROPPED, index=False)

    # ---------- Tables ----------
    usable = fires.assign(ok=fires["origin_status"] == "ok").groupby("year")["ok"].mean()
    per_year = labels.groupby("year").agg(fires=("fire_id", "size"),
                                          **{f"pos_{d}m": (f"label_{d}m", "sum") for d in DISTANCES})
    per_year["dropped_pairs"] = dropped[dropped["outline_distance_m"] <= PRIMARY].groupby("year").size()
    per_year["dropped_pairs"] = per_year["dropped_pairs"].fillna(0).astype(int)
    per_year["origin_pct"] = (100 * usable).round(0).astype(int)

    def span(ys):
        ys = list(ys)
        return f"{ys[0]}-{ys[-1]}" if len(ys) > 1 else f"{ys[0]}"
    split = {f"train {span(cfg.TRAIN_YEARS)}": list(cfg.TRAIN_YEARS), f"val {span(cfg.VAL_YEARS)}": list(cfg.VAL_YEARS),
             f"test {span(cfg.TEST_YEARS)}": list(cfg.TEST_YEARS)}
    by_split = {s: {f"{d}m": int(per_year.loc[per_year.index.isin(ys), f"pos_{d}m"].sum()) for d in DISTANCES}
                for s, ys in split.items()}

    big_old = old[old["size_ratio"] > cfg.BIG_OVER_SMALL_RATIO]
    prim_pairs = pairs[pairs[f"within_{PRIMARY}m"]]
    big_new = int((prim_pairs["size_ratio"] > cfg.BIG_OVER_SMALL_RATIO).sum())
    pal = fires[(fires["name"] == "PALISADES") & (fires["year"] == 2025)]
    pal_matches = prim_pairs[prim_pairs["new_fire_name"] == "PALISADES"]
    excluded = fires.loc[~labelable, ["name", "year", "alarm_date", "cont_date", "burn_days", "acres"]].copy()
    excluded["reason"] = reason[~labelable]
    for c in ["alarm_date", "cont_date"]:
        excluded[c] = excluded[c].dt.strftime("%Y-%m-%d")
    case_in_file = [f"{n} {y}" for n, y in cfg.CASE_STUDY_ONLY
                    if ((fires["name"] == n) & (fires["year"] == y)).any()]

    summary = {
        "definition": {
            "origin_distance_m_primary": PRIMARY, "origin_distance_m_reported": list(DISTANCES),
            "new_fire_start_days_after_cont": [cfg.HOLDOVER_START_DAYS, cfg.HOLDOVER_END_DAYS],
            "origin_source": "NIFC WFIGS Incident Locations point, joined on IRWIN id",
            "origin_max_offset_from_own_outline_m": cfg.ORIGIN_MAX_OFFSET_M,
            "origin_max_date_diff_days": cfg.ORIGIN_MAX_DATE_DIFF_DAYS,
            "firms_origin_fallback": "not built yet (FIRMS not downloaded)",
            "max_burn_days": cfg.MAX_BURN_DAYS, "data_end": cfg.DATA_END,
            "case_study_only": [f"{n} {y}" for n, y in cfg.CASE_STUDY_ONLY],
        },
        "fires_in_file": len(fires), "fires_labeled": len(labels),
        "positives": {f"{d}m": int(labels[f"label_{d}m"].sum()) for d in DISTANCES},
        "positives_by_split": by_split,
        "per_year": {int(y): {k: int(v) for k, v in row.items()} for y, row in per_year.iterrows()},
        "origin_status_all_fires": fires["origin_status"].value_counts().to_dict(),
        "origin_offset_from_own_outline": {
            "inside": float((fires["origin_offset_m"] == 0).mean() / fires["origin_offset_m"].notna().mean()),
            "within_1km": float((fires["origin_offset_m"] <= 1000).sum() / fires["origin_offset_m"].notna().sum()),
        },
        "pairs_dropped_no_origin": {f"{d}m": int((dropped["outline_distance_m"] <= d).sum()) for d in DISTANCES},
        "pairs_dropped_by_reason_1km": dropped[dropped["outline_distance_m"] <= PRIMARY]["origin_status"]
            .value_counts().to_dict(),
        "fires_label0_with_unchecked_candidates": int(((labels["label_primary"] == 0)
                                                       & (labels["n_unchecked_candidates"] > 0)).sum()),
        "old_outline_rule_1km": {"pairs": len(old), "fate": old["fate"].value_counts().to_dict()},
        "old_big_over_small_pairs": {"pairs": len(big_old), "fate": big_old["fate"].value_counts().to_dict(),
                                     "list": big_old[["name", "year", "acres", "new_fire_name", "new_fire_acres",
                                                      "fate"]].to_dict(orient="records")},
        "new_pairs_big_over_small_1km": big_new,
        "palisades_2025_matched_as_new_fire": pal_matches[["name", "cont_date", "origin_distance_m"]]
            .to_dict(orient="records"),
        "case_study_fires_in_fires_geojson": case_in_file,
        "excluded_from_labeling": excluded.to_dict(orient="records"),
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2, default=int))

    # ---------- Printed summary ----------
    print(f"\nRule: new fire's ORIGIN inside or within {km(PRIMARY)} of the earlier fire's outline, "
          f"alarm C+{cfg.HOLDOVER_START_DAYS}..C+{cfg.HOLDOVER_END_DAYS} days")
    print(f"Origins: WFIGS point via IRWIN id; trusted if <= {km(cfg.ORIGIN_MAX_OFFSET_M)} from own outline "
          f"and date within {cfg.ORIGIN_MAX_DATE_DIFF_DAYS} days. FIRMS fallback: not built yet.")
    print("\nOrigin status, all fires:")
    for s, n in fires["origin_status"].value_counts().items():
        print(f"  {s:<40} {n:>5,}")

    print(f"\nNot labeled: {len(excluded)}")
    for r, n in excluded["reason"].value_counts().items():
        print(f"  {r:<40} {n:>3}")
    print(f"  case-study fires in fires.geojson: {', '.join(case_in_file) or 'none (Lachman is not in FRAP)'}")

    print("\nPositives per year (year of the earlier fire):")
    head = "  ".join(f"{km(d):>6}" for d in DISTANCES)
    print(f"  year  fires  {head}   dropped*  origin%**")
    for y, r in per_year.iterrows():
        vals = "  ".join(f"{r[f'pos_{d}m']:>6}" for d in DISTANCES)
        print(f"  {y}  {r['fires']:>5}  {vals}   {r['dropped_pairs']:>7}  {r['origin_pct']:>6}%")
    tot = "  ".join(f"{int(labels[f'label_{d}m'].sum()):>6}" for d in DISTANCES)
    print(f"  all   {len(labels):>5}  {tot}   {int(per_year['dropped_pairs'].sum()):>7}")
    print(f"  * candidate pairs within {km(PRIMARY)} dropped because the new fire has no usable origin")
    print("  ** share of that year's fires with a usable WFIGS origin")
    print(f"  Primary label = {km(PRIMARY)} column.")

    print("\nPositives by model split:")
    print(f"  {'':<16} " + "  ".join(f"{km(d):>6}" for d in DISTANCES))
    for s, v in by_split.items():
        print(f"  {s:<16} " + "  ".join(f"{v[f'{d}m']:>6}" for d in DISTANCES))

    n_unchk = summary["fires_label0_with_unchecked_candidates"]
    print(f"\nLabeled 0 but had a candidate we couldn't check (no origin): {n_unchk} fires")
    print(f"Pairs dropped for no origin at 0.5 / 1 / 2 km: "
          + " / ".join(str(v) for v in summary["pairs_dropped_no_origin"].values()))

    print(f"\nOld Dec 11 rule (B's outline within {km(cfg.OLD_OUTLINE_RULE_M)}): {len(old)} pairs ->",
          ", ".join(f"{k}: {v}" for k, v in summary["old_outline_rule_1km"]["fate"].items()))
    print(f"Old big-over-small pairs (B > {cfg.BIG_OVER_SMALL_RATIO}x A): {len(big_old)} ->",
          ", ".join(f"{k}: {v}" for k, v in summary["old_big_over_small_pairs"]["fate"].items()))
    for _, r in big_old.sort_values("new_fire_acres", ascending=False).iterrows():
        print(f"  {r['name']:<12} {r['year']} ({r['acres']:>9,.0f} ac) <- {r['new_fire_name']:<14} "
              f"({r['new_fire_acres']:>9,.0f} ac)  {r['fate']}")
    print(f"Size-ratio diagnostic, new {km(PRIMARY)} pairs with B > {cfg.BIG_OVER_SMALL_RATIO}x A: {big_new}")

    pal_status = pal["origin_status"].iloc[0] if len(pal) else "not in file"
    print(f"\nPalisades 2025 as a new fire (origin status: {pal_status}): "
          + (", ".join(f"{r['name']} ({r['origin_distance_m']} m)" for _, r in pal_matches.iterrows())
             or f"no match within {km(PRIMARY)} (old rule wrongly matched FRANKLIN)"))

    print(f"\nWrote {OUT_LABELS.relative_to(cfg.ROOT)}, {OUT_PAIRS.relative_to(cfg.ROOT)}, "
          f"{OUT_DROPPED.relative_to(cfg.ROOT)}, {OUT_SUMMARY.relative_to(cfg.ROOT)}")
    n_pos = int(labels["label_primary"].sum())
    if n_pos < 30:
        print(f"\nWARNING: only {n_pos} primary positives (< 30). See the PLAN.md fallback and log the decision.")


if __name__ == "__main__":
    main()
