"""
Step 4: Decide which fires reignited.

What it does, in plain English:
  Labels each fire as "reignited" (1) or "did not" (0), using the rule
  in CLAUDE.md:
    A fire reignited if it had at least one heat detection between
    1 and 30 days after its containment date, after at least 24 hours with
    no detections. Heat more than 30 days later counts as a new burn,
    not a holdover, and is not counted.
  Then it checks our labels against the USFS containment success/failure
  records (2017-2024) and reports how often they agree.

Input:  data/processed/detections_by_fire.parquet, data/processed/fires.geojson,
        data/raw/usfs_containment/
Output: data/processed/labels.csv, results/label_check.json
Prints: number of reignitions per year, and the % agreement with USFS.
        If there are fewer than 30 positives, see the PLAN.md fallback
        and log the decision.
Owner: Data lead + Model lead.
"""

import sys


def main():
    print("[04_label_reignitions] Not written yet. See PLAN.md, Sat 3:00.")
    sys.exit(1)


if __name__ == "__main__":
    main()
