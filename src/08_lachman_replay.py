"""
Step 8: Replay the Lachman Fire (Jan 1-8, 2025) day by day.

What it does, in plain English:
  The Palisades Fire (Jan 7, 2025) was a holdover of the Lachman Fire
  (Jan 1, 2025). This script asks: if ZombieWatch had been running then,
  what would it have said on each day from Jan 2 to Jan 6?
    - Perimeter: from FRAP if Lachman is there. Otherwise a hand-drawn
      outline at the reported Skull Rock / Temescal Ridge Trail area.
      That choice gets logged and stated in the paper.
    - Pulls FIRMS detections and Open-Meteo weather for Jan 1-8, 2025.
    - Scores each day with the trained model.
  It reports honestly whether the satellite saw any heat. If it saw none,
  it shows how much the wind-only part of the score would have flagged it.

Input:  trained model from step 7, data/raw/firms/, Open-Meteo
Output: results/lachman_replay.json, results/lachman_replay.png
        (daily risk Jan 2-7, with the Santa Ana arrival marked),
        dashboard/data/lachman_replay.geojson
Owner: Model lead + Product lead.
"""

import sys


def main():
    print("[08_lachman_replay] Not written yet. See PLAN.md, Sun 2:00.")
    sys.exit(1)


if __name__ == "__main__":
    main()
