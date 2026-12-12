"""
Step 3: Match satellite heat detections to fires.

What it does, in plain English:
  Loads the NASA FIRMS VIIRS heat detections and finds which ones fall
  inside each fire's outline, widened by 375 m (one satellite pixel).
    - drops low-confidence detections
    - drops known industrial heat sources (FIRMS `type` field not 0)
    - keeps detections from the alarm date to 30 days after containment
  The result is the list of every detection that belongs to each fire.

Input:  data/raw/firms/*.csv, data/processed/fires.geojson
Output: data/processed/detections_by_fire.parquet
Prints: number of detections kept, and how many fires have any detection
        after their containment date.
Owner: Data lead.
"""

import sys


def main():
    print("[03_join_detections] Not written yet. See PLAN.md, Sat 12:30.")
    sys.exit(1)


if __name__ == "__main__":
    main()
