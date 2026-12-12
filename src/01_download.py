"""
Step 1: Get the raw data.

What it does, in plain English:
  Downloads the public datasets ZombieWatch needs and puts each one in its own
  folder under data/raw/. Files already there are skipped, so running it
  again is safe.

  - CAL FIRE FRAP fire perimeters (with alarm and containment dates) -> data/raw/frap/
  - USFS RDS-2025-0011 fireline containment success/failure data     -> data/raw/usfs_containment/
  - NASA FIRMS VIIRS 375 m detections                                 -> data/raw/firms/
      The FIRMS archive is sent by email, so this script only checks that
      the CSVs were saved into data/raw/firms/. Fallback (PLAN.md): the
      FIRMS area API with a MAP_KEY, in 10-day chunks, for 2018-2025.

Output: prints which datasets are present and what is still missing.
Owner: Data lead.
"""

import sys


def main():
    print("[01_download] Not written yet. See PLAN.md, Fri Dec 11 / Sat fallbacks.")
    sys.exit(1)


if __name__ == "__main__":
    main()
