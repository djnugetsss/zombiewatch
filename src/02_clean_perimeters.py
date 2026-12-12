"""
Step 2: Clean the fire perimeters.

What it does, in plain English:
  Reads the CAL FIRE FRAP fire perimeters and keeps only the fires we study:
    - years 2012-2025
    - 10 acres or larger
    - wildfires only (prescribed burns removed)
    - a valid containment date that comes after the alarm date
  Each fire keeps an id, name, alarm date, containment date, size in acres,
  and its outline (geometry).

Input:  data/raw/frap/
Output: data/processed/fires.geojson
Prints: number of fires per year, and whether big known fires show up
        (Camp, Dixie, Palisades, Eaton) as a sanity check.
Owner: Data lead.
"""

import sys


def main():
    print("[02_clean_perimeters] Not written yet. See PLAN.md, Sat 10:00.")
    sys.exit(1)


if __name__ == "__main__":
    main()
