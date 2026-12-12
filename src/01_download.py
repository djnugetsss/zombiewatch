"""
Step 1: Get the raw data.

What it does, in plain English:
  Checks that each dataset is in its folder under data/raw/, and downloads
  the one that can be fetched automatically. Anything already there is
  skipped, so running it again is safe and doesn't re-download.

  - CAL FIRE FRAP fire perimeters       -> data/raw/frap/   (manual download; checked here)
  - USFS RDS-2025-0011 fireline data     -> data/raw/usfs_containment/   (manual; checked)
  - NASA FIRMS VIIRS 375 m detections    -> data/raw/firms/   (emailed archive; checked)
  - NIFC WFIGS Incident Locations        -> data/raw/wfigs/wfigs_incident_locations_ca.csv
      Downloaded here. One row per wildland fire incident in California
      since 2014 (when the IRWIN system started), with its IRWIN id,
      discovery time and reported location. Step 4 uses this as each new
      fire's point of origin. NIFC asks users not to query the service
      over and over, so we download once and keep the file. Delete it to
      download again.

Output: data/raw/wfigs/wfigs_incident_locations_ca.csv (+ a .json note
        saying when and how it was downloaded)
Prints: which datasets are present and what is still missing.
Owner: Data lead.
"""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg  # noqa: E402

PAGE = 2000   # the service's maxRecordCount


def check(label, paths):
    ok = bool(paths)
    print(f"  {'OK     ' if ok else 'MISSING'} {label}" + (f"  ({len(paths)} file(s))" if ok else ""))
    return ok


def query(params):
    for attempt in range(4):
        try:
            r = requests.get(cfg.WFIGS_URL, params={**params, "f": "json"}, timeout=60)
            r.raise_for_status()
            data = r.json()
            if "error" in data:
                raise RuntimeError(data["error"])
            return data
        except (requests.RequestException, RuntimeError, ValueError) as e:
            if attempt == 3:
                raise
            print(f"    retrying after error: {e}")
            time.sleep(5 * (attempt + 1))


def download_wfigs():
    if cfg.WFIGS_FILE.exists():
        n = len(pd.read_csv(cfg.WFIGS_FILE, usecols=["OBJECTID"]))
        print(f"  OK      WFIGS incident locations already downloaded ({n:,} rows)")
        return True
    total = query({"where": cfg.WFIGS_WHERE, "returnCountOnly": "true"})["count"]
    print(f"  ...     downloading {total:,} WFIGS incident locations ({cfg.WFIGS_WHERE})")
    rows = []
    for offset in range(0, total, PAGE):
        data = query({
            "where": cfg.WFIGS_WHERE, "outFields": ",".join(cfg.WFIGS_FIELDS),
            "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": PAGE,
            "returnGeometry": "true", "outSR": 4326,
        })
        for f in data["features"]:
            g = f.get("geometry") or {}
            rows.append({**f["attributes"], "point_lon": g.get("x"), "point_lat": g.get("y")})
        print(f"          {len(rows):,} / {total:,}", end="\r")
    print()
    df = pd.DataFrame(rows).drop_duplicates("OBJECTID")
    if len(df) != total:
        sys.exit(f"Expected {total:,} WFIGS rows but got {len(df):,}. Not saving; try again.")
    # Dates come as milliseconds since 1970 (UTC).
    df["FireDiscoveryDateTime"] = pd.to_datetime(df["FireDiscoveryDateTime"], unit="ms", utc=True)
    cfg.RAW_WFIGS.mkdir(parents=True, exist_ok=True)
    df.to_csv(cfg.WFIGS_FILE, index=False)
    note = {"source": "NIFC WFIGS Wildland Fire Incident Locations", "url": cfg.WFIGS_URL,
            "where": cfg.WFIGS_WHERE, "fields": cfg.WFIGS_FIELDS, "rows": len(df),
            "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    cfg.WFIGS_FILE.with_suffix(".json").write_text(json.dumps(note, indent=2))
    print(f"  OK      wrote {cfg.WFIGS_FILE.relative_to(cfg.ROOT)} ({len(df):,} rows)")
    return True


def main():
    print("[01_download] Raw data status:")
    frap = check("FRAP fire perimeters", sorted(cfg.RAW_FRAP.glob("California_Historic_Fire_Perimeters_*.gpkg")))
    check("USFS RDS-2025-0011", sorted(cfg.RAW_USFS.glob("Data/*.gdb")))
    firms = check("FIRMS VIIRS archive (emailed zips)", sorted(cfg.RAW_FIRMS.glob("DL_FIRE_*.zip")))
    wfigs = download_wfigs()
    if not firms:
        print("\n  FIRMS not here yet: steps 03 and 05+ will wait. Steps 02 and 04 can run.")
    if not (frap and wfigs):
        sys.exit("\nFRAP and WFIGS are needed for steps 02 and 04.")


if __name__ == "__main__":
    main()
