"""
Step 2: Clean the fire perimeters.

What it does, in plain English:
  Reads the CAL FIRE FRAP fire perimeters (one outline per fire, with the
  date it started and the date it was contained) and keeps only the fires
  we study. Each filter is applied one at a time and the script prints how
  many fires each one removed, so we can explain every number to judges.

  Filters, in order:
    1. Fire year 2012-2025 (the years the VIIRS satellite covers)
    2. Fire is in California (FRAP has a few in NV, OR and AZ)
    3. 10 acres or larger
    4. Not an escaped prescribed burn (CAUSE code 18). It started as a
       planned burn, so heat afterwards may be planned burning.
    5. Not a "resource benefit" fire (OBJECTIVE code 2). These are fires
       managers let burn on purpose, so "contained" means something different.
    6. Has an alarm (start) date
    7. Has a containment date
    8. Containment date is on or after the alarm date
    9. Has an outline (geometry)
  Planned prescribed burns are kept in a separate FRAP dataset, so they are
  not in this file to begin with. The code lists come from CAL FIRE's FRAP
  field metadata.

  Dates: FRAP dates are calendar days (stored as midnight UTC). We keep them
  as plain dates (YYYY-MM-DD). "C + 1 day" means the next calendar day.

  Outlines: simplified to within 30 m (config.SIMPLIFY_M). That changes the
  total burned area by about 0.05%, far less than one 375 m satellite pixel,
  and keeps the file small enough for GitHub and the dashboard.
  Acres come from FRAP's GIS_ACRES, so simplifying does not change them.

  One row per FRAP record. Fires in a lightning complex share an IRWIN id
  but have their own outline and containment date, so they stay separate.

Input:  data/raw/frap/California_Historic_Fire_Perimeters_*.gpkg
        (layer California_Fire_Perimeters__all_)
Output: data/processed/fires.geojson
          fire_id, name, year, alarm_date, cont_date, burn_days, acres,
          agency, cause, irwin_id, geometry (longitude/latitude, EPSG:4326)
        results/perimeter_summary.json (filter counts and fires per year)
Prints: fires removed by each filter, fires per year, and whether big known
        fires show up (Camp, Dixie, Palisades, Eaton) as a sanity check.
Owner: Data lead.
"""

import json
import sys
import warnings
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

LAYER = "California_Fire_Perimeters__all_"
LONG_BURN_DAYS = cfg.MAX_BURN_DAYS  # these fires stay in fires.geojson but step 04 does not label them

# Big fires that must survive the filters (name, year). If one is missing, something is wrong.
SANITY_FIRES = [("CAMP", 2018), ("DIXIE", 2021), ("PALISADES", 2025), ("EATON", 2025)]

OUT_FIRES = cfg.PROCESSED / "fires.geojson"
OUT_SUMMARY = cfg.RESULTS / "perimeter_summary.json"


def find_frap_file():
    files = sorted(cfg.RAW_FRAP.glob("California_Historic_Fire_Perimeters_*.gpkg"))
    if not files:
        sys.exit(f"No FRAP file found in {cfg.RAW_FRAP}. Download it first (see PLAN.md).")
    if len(files) > 1:
        print(f"Found {len(files)} FRAP files; using the newest one.")
        files.sort(key=lambda p: p.stat().st_mtime)
    return files[-1]


def load_frap(path):
    with warnings.catch_warnings():
        # FRAP writes some dates as "...T00:00:00.0Z"; GDAL warns but reads them correctly.
        warnings.filterwarnings("ignore", message="Non-conformant content")
        return gpd.read_file(path, layer=LAYER, engine="pyogrio")


def apply_filters(gdf):
    """Apply each filter in turn and record how many fires it removed."""
    filters = [
        (f"year {cfg.FIRST_YEAR}-{cfg.LAST_YEAR}",
         lambda d: d["YEAR_"].between(cfg.FIRST_YEAR, cfg.LAST_YEAR)),
        ("in California", lambda d: d["STATE"] == "CA"),
        (f">= {cfg.MIN_ACRES} acres", lambda d: d["GIS_ACRES"] >= cfg.MIN_ACRES),
        ("not an escaped prescribed burn", lambda d: d["CAUSE"] != cfg.FRAP_ESCAPED_RX_CAUSE),
        ("not a resource-benefit fire", lambda d: d["OBJECTIVE"] != cfg.FRAP_RESOURCE_BENEFIT),
        ("has alarm date", lambda d: d["ALARM_DATE"].notna()),
        ("has containment date", lambda d: d["CONT_DATE"].notna()),
        ("containment on/after alarm", lambda d: d["CONT_DATE"] >= d["ALARM_DATE"]),
        ("has geometry", lambda d: d.geometry.notna() & ~d.geometry.is_empty),
    ]
    steps = [{"step": "all FRAP records", "removed": 0, "remaining": len(gdf)}]
    for name, keep in filters:
        before = len(gdf)
        gdf = gdf[keep(gdf)]
        steps.append({"step": name, "removed": before - len(gdf), "remaining": len(gdf)})
    return gdf.copy(), steps


def fix_geometry(gdf):
    """Repair invalid outlines (e.g. self-touching rings) and keep only the polygon parts."""
    bad = ~gdf.geometry.is_valid
    if bad.any():
        fixed = shapely.make_valid(gdf.geometry[bad].values)
        polys = [shapely.union_all([p for p in shapely.get_parts(g)
                                    if p.geom_type in ("Polygon", "MultiPolygon")])
                 for g in fixed]
        gdf.loc[bad, "geometry"] = polys
    return gdf, int(bad.sum())


def simplify(gdf):
    """Simplify outlines to within SIMPLIFY_M meters (done in a meter-based projection)."""
    meters = gdf.to_crs(cfg.CRS_METERS)
    meters["geometry"] = meters.geometry.simplify(cfg.SIMPLIFY_M, preserve_topology=True)
    still_bad = int((~meters.geometry.is_valid).sum())
    if still_bad:
        meters, _ = fix_geometry(meters)
    return meters


def tidy(gdf):
    """Rename to our column names, turn timestamps into plain dates, reproject to lon/lat."""
    alarm = gdf["ALARM_DATE"].dt.tz_convert(None).dt.normalize()
    cont = gdf["CONT_DATE"].dt.tz_convert(None).dt.normalize()
    out = gpd.GeoDataFrame({
        "fire_id": gdf["GlobalID"].str.strip("{}").str.lower(),
        "name": gdf["FIRE_NAME"].fillna("UNNAMED").str.strip().str.upper(),
        "year": gdf["YEAR_"].astype(int),
        "alarm_date": alarm.dt.strftime("%Y-%m-%d"),
        "cont_date": cont.dt.strftime("%Y-%m-%d"),
        "burn_days": (cont - alarm).dt.days.astype(int),
        "acres": gdf["GIS_ACRES"].astype(float).round(1),
        "agency": gdf["AGENCY"],
        "cause": gdf["CAUSE"].astype("Int64"),
        "irwin_id": gdf["IRWINID"].str.strip("{}").str.upper(),
    }, geometry=gdf.geometry.values, crs=gdf.crs)
    out = out.to_crs(cfg.CRS_LATLON)
    # Snap to 6 decimal places (~0.1 m). shapely keeps shapes valid while
    # rounding; letting the GeoJSON writer round can break an outline.
    out["geometry"] = shapely.set_precision(out.geometry.values, 1e-6)
    return out.sort_values(["alarm_date", "name"]).reset_index(drop=True)


def main():
    path = find_frap_file()
    print(f"[02_clean_perimeters] Reading {path.name}")
    raw = load_frap(path)

    kept, steps = apply_filters(raw)
    kept, n_fixed = fix_geometry(kept)
    kept = simplify(kept)
    fires = tidy(kept)

    if fires["fire_id"].duplicated().any():
        sys.exit("fire_id is not unique; check the FRAP GlobalID field.")
    bad_geom = ~fires.geometry.is_valid | ~fires.geom_type.isin(["Polygon", "MultiPolygon"])
    if bad_geom.any():
        sys.exit(f"{bad_geom.sum()} outlines are invalid or not polygons after cleaning.")

    cfg.PROCESSED.mkdir(parents=True, exist_ok=True)
    cfg.RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_FIRES.unlink(missing_ok=True)
    fires.to_file(OUT_FIRES, driver="GeoJSON", engine="pyogrio",
                  # Not RFC7946 mode: GDAL's RFC7946 cleanup turns some outlines
                  # into GeometryCollections. Data is already lon/lat (EPSG:4326).
                  layer_options={"COORDINATE_PRECISION": 6})

    per_year = fires.groupby("year").size()
    same_day = int((fires["burn_days"] == 0).sum())
    long_burns = fires[fires["burn_days"] > LONG_BURN_DAYS]

    sanity = {}
    for name, year in SANITY_FIRES:
        # Names repeat (there was also a 14-acre CAMP fire in 2018), so take the largest.
        hit = fires[(fires["name"] == name) & (fires["year"] == year)].nlargest(1, "acres")
        sanity[f"{name} {year}"] = (
            {"alarm_date": hit.iloc[0]["alarm_date"], "cont_date": hit.iloc[0]["cont_date"],
             "acres": float(hit.iloc[0]["acres"])} if len(hit) else None)

    summary = {
        "source_file": path.name,
        "filters": steps,
        "geometries_repaired": n_fixed,
        "simplify_tolerance_m": cfg.SIMPLIFY_M,
        "fires_kept": len(fires),
        "fires_per_year": {int(k): int(v) for k, v in per_year.items()},
        "contained_same_day": same_day,
        f"burn_days_over_{LONG_BURN_DAYS}": long_burns[["name", "year", "alarm_date", "cont_date", "acres"]]
            .to_dict(orient="records"),
        "sanity_fires": sanity,
    }
    OUT_SUMMARY.write_text(json.dumps(summary, indent=2))

    # ---------- Printed summary ----------
    print("\nFilters (fires removed -> remaining):")
    for s in steps:
        print(f"  {s['step']:<34} -{s['removed']:>6,}  -> {s['remaining']:>6,}")
    print(f"  outlines repaired (invalid geometry): {n_fixed}")

    print("\nFires per year:")
    for year, n in per_year.items():
        print(f"  {year}  {n:>4}")
    print(f"  total {len(fires):>5,}")

    print(f"\nContained the same day as the alarm: {same_day:,} of {len(fires):,} "
          f"({same_day / len(fires):.0%})")

    print("\nSanity check (big fires that should be here):")
    for label, hit in sanity.items():
        if hit:
            print(f"  OK       {label:<15} {hit['alarm_date']} -> {hit['cont_date']}  {hit['acres']:>10,.0f} acres")
        else:
            print(f"  MISSING  {label}")

    if len(long_burns):
        print(f"\nCheck these: containment more than {LONG_BURN_DAYS} days after alarm "
              f"(possible CONT_DATE typo; kept here, not labeled in step 04):")
        for _, r in long_burns.iterrows():
            print(f"  {r['name']:<14} {r['alarm_date']} -> {r['cont_date']}  "
                  f"({r['burn_days']} days, {r['acres']:,.0f} acres)")

    size_mb = OUT_FIRES.stat().st_size / 1e6
    print(f"\nWrote {OUT_FIRES.relative_to(cfg.ROOT)} ({len(fires):,} fires, {size_mb:.1f} MB)")
    print(f"Wrote {OUT_SUMMARY.relative_to(cfg.ROOT)}")

    if not all(sanity.values()):
        sys.exit("A sanity-check fire is missing. Look at the filters before going on.")


if __name__ == "__main__":
    main()
