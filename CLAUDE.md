# ZombieWatch — CLAUDE.md

Read this file before every task. It is the source of truth for this project.

## What we're building
**ZombieWatch** is an entry for the **2027 Presidential SI Challenge, High School, Standard Track**.
It's an SI system that scores every recently "contained" California wildfire for **reignition (holdover) risk**. It uses NASA satellite heat detections found inside the burn scar *after* the containment date, combined with wind and humidity forecasts.
Output: a ranked map of burn scars with a status (Safe to release / Recheck / Send crew) and the reason for it.

**Working title (paper-style):** *ZombieWatch: Satellite-Based Prediction of Holdover Wildfire Reignition in Southern California*

**The hook:** The Palisades Fire (Jan 7, 2025) was a holdover of the Lachman Fire (Jan 1, 2025). That fire was declared out, but it smoldered underground in root systems for about 6 days before Santa Ana winds brought it back. LAFD said holdover fires are "nearly impossible to detect with infrared imaging." Existing holdover-detection research covers Alaska's winter (overwintering) fires, not short-term holdovers in California chaparral. That gap is ours.

## Hard rules (breaking these can disqualify us)
1. **All content is original and created after Aug 1, 2026, specifically for this challenge.** Don't copy code or text from any other project, including Arien.
2. **Every SI tool must be disclosed.** Each time an SI tool (Claude, Claude Code, Cursor, ChatGPT, Copilot, etc.) is used for code, writing, or analysis, add a line to `AI_DISCLOSURE.md` with: date, tool, what it was used for.
3. **Log the process.** After every work session, append to `PROCESS_LOG.md`: what we did, who did it, what broke, how we fixed it, what we learned. The log becomes the "Process & Learning" section, which is worth 15 points.
4. **Never invent numbers.** Every metric in the paper or video must come from a script in this repo that can be re-run. Save outputs to `results/`.
5. **Cite every data source and paper** in `submission/references.md` as soon as it's used.
6. **The video link must work without a password.** Judges stop watching at 4:00.

## Deadlines
- **Internal target: Monday Dec 14, 2026** (PDF + video done)
- Official: submit through the Team Leader's portal by **Dec 23, 2026, 2:00 pm PT** (aim for Dec 22 at the latest)
- After the deadline: no edits to the PDF, video, or anything linked from them.

## Stack
- Python 3.11+, `uv` or `pip` + `venv`
- Data: `pandas`, `geopandas`, `shapely`, `pyproj`, `requests`
- Model: `scikit-learn`, `xgboost`
- Charts: `matplotlib`
- Dashboard: a single static `dashboard/index.html` built with Leaflet (via CDN) that reads `dashboard/data/*.geojson`. No backend.
- Keep everything runnable with `make` targets or numbered scripts.

## Folder structure
```
zombiewatch/
  CLAUDE.md            <- this file
  PLAN.md              <- day-by-day plan + rubric checklist
  PROCESS_LOG.md       <- session log (for Process & Learning)
  AI_DISCLOSURE.md     <- every SI tool used
  data/raw/            <- downloads, never edited (gitignored if big)
  data/processed/      <- cleaned outputs from scripts
  src/                 <- numbered pipeline scripts (01_..., 02_...)
  results/             <- metrics JSON, charts PNG, tables CSV
  dashboard/           <- index.html + data/
  submission/          <- paper draft, references, figures, video script
```

## Data sources (all public, free)
| Data | Source | Use |
|---|---|---|
| Satellite active fire detections (VIIRS 375 m, S-NPP 2012– and NOAA-20 2018–) | NASA FIRMS Archive Download (firms.modaps.eosdis.nasa.gov/download), CSV, California bounding box | Heat inside scars after containment |
| Fire perimeters + alarm/containment dates 2012–2025 | CAL FIRE FRAP fire perimeters (fields include alarm date + containment date). Supplement: NIFC WFIGS Interagency Fire Perimeters (2021+) | Which fires, where, when contained |
| Containment success/failure labels 2017–2024 | USFS Research Data Archive RDS-2025-0011 (fireline QA/QC dataset) | Cross-check our reignition labels |
| Hourly weather (wind speed, gusts, relative humidity) | Open-Meteo Historical Weather API (free, no key) | Wind/humidity risk features |
| Lachman/Palisades case | News reporting + federal indictment details (Skull Rock / Temescal Ridge Trail area, Jan 1–7 2025) | Case-study replay |

Notes:
- FIRMS archive requests go out by email and can take hours, so **request first**.
- Lachman (~8 acres) may be missing from FRAP because of size thresholds. If so, draw its perimeter by hand from the reported location and document that choice.

## Key definitions (don't change without logging why)
- **Containment date (C):** from the perimeter dataset.
- **Post-containment detection:** a VIIRS detection inside the fire perimeter buffered by 375 m, timestamped after C.
- **Reignition event (label = 1):** a fire with ≥1 post-containment detection between C+1 day and C+30 days, after ≥24 h with no detections. Detections more than 30 days later count as a *reburn*, not a holdover, and are excluded.
- **Unit of prediction:** fire-day (one row per fire per day for days C+1 … C+14), predicting "reignition within the next 72 h."
- **Exclusions:** prescribed burns, fires < 10 acres (except the Lachman case study), and detections at known industrial heat sources (FIRMS `type` field ≠ 0 where available).

## Features (v1)
- days since containment
- count and max FRP of post-containment detections so far
- fire size (acres), total burn duration (C − alarm date)
- month, latitude, longitude (region)
- next-72h max wind gust, min relative humidity, mean wind speed (Open-Meteo at the perimeter centroid)
- Santa Ana flag: next-72h offshore winds (direction 0–90°) with gusts > 40 mph

## Modeling
- **Baseline 1 (status quo):** "contained = safe" (always predicts 0). This shows what's being missed.
- **Baseline 2 (simple rule):** any post-containment detection + gust > 35 mph → risk.
- **Model:** XGBoost (or logistic regression if positives are too few), with class weights.
- **Split:** by time. Train 2012–2021, validate 2022, test 2023–2025. Never shuffle across years.
- **Metrics:** recall (caught X of Y reignitions), precision, false alarms per 100 fire-days, PR-AUC, and lead time (hours of warning before reignition). Report confusion matrices.
- **Case study:** run the model as of Jan 2–6, 2025 on the Lachman scar using the actual Santa Ana forecast. Report honestly whether satellites saw anything. If not, show how much the wind-only component would have flagged it.

## Dashboard design: "operations center," not vibecoded
Look and feel: a serious, official intelligence/operations console, the kind a fire agency command center would run. Think Palantir-style or "god's eye view" mission software. The dashboard is our own original design: no Palantir name, logo, or copied UI.

**Never do:** purple/blue gradients, glassmorphism, emoji, rounded "friendly" cards, bouncy animations, stock icons sprinkled everywhere, marketing hero sections, generic Tailwind-template look, lorem ipsum, fake data.

**Do:**
- **Layout:** a full-screen map with thin docked panels: left = ranked incident list, right = selected-scar detail, top = status bar, bottom = timeline/replay scrubber. Dense, information-first, no wasted space.
- **Map:** a dark satellite or dark vector basemap (CARTO Dark Matter or Esri World Imagery). Burn-scar polygons with thin 1px outlines and low-opacity fills. Satellite detections as small precise points with a faint glow. A subtle lat/long grid overlay. Coordinates readout at the cursor.
- **Color:** near-black background (#0A0C0F), panels #11151A, hairline borders #1F262E. Text #C9D1D9, muted #6B7682. Status colors used *only* for risk: Send crew = #FF4D2E (alert orange-red), Recheck = #F2B233 (amber), Lower risk = #3FB68B (muted green). One accent for UI controls: #4AA8FF.
- **Type:** Inter (or IBM Plex Sans) for UI; **JetBrains Mono / IBM Plex Mono for all numbers, IDs, coordinates, timestamps**. Small caps-style uppercase labels with letter-spacing (e.g., `RISK SCORE`, `LAST DETECTION`). Tabular numbers.
- **Data language:** every value shows units and a timestamp in UTC + PT ("GUST 54 MPH · FCST T+36H"). IDs like `INC-2025-LACHMAN`. Show a confidence/uncertainty band next to every score.
- **Detail panel:** the score as a big monospace number, a status chip, "WHY" with the top 3 drivers as plain sentences, a mini time-series chart (risk over days since containment), the data sources used, and a permanent `ADVISORY ONLY — DECISIONS BY FIRE AGENCY` line.
- **Replay mode:** a bottom scrubber with tick marks per day (Jan 1–8, 2025). Detections and scores update as you scrub. Mark key events on the timeline ("CONTAINED", "SANTA ANA ONSET", "PALISADES IGNITION").
- **Motion:** minimal and purposeful only. A slow radar-style pulse on Send-crew scars, 150 ms panel transitions. Nothing decorative.
- **Header bar:** system name `ZOMBIEWATCH // HOLDOVER RISK MONITOR`, data freshness ("FIRMS VIIRS · UPDATED 14:02 PT"), count of scars monitored, count at each risk level.
- **Quality bar:** it should look like a real tool in the video at 1080p. Check every screen at 1920×1080 and on a laptop before the video shoot.

## Safety (write it into the design, not just the paper)
- Advisory only: a human fire official makes every decision. The UI says so on every screen.
- No personal data. Only public satellite, weather, and perimeter data.
- Show uncertainty: never show "SAFE" as a guarantee. Use "Lower risk — still verify."
- Don't use for evacuation decisions; point users to official alerts (Watch Duty, LAFD, CAL FIRE).
- Emotional safety: talk about Palisades victims respectfully, with no graphic images.
- The satellite's resolution limit (375 m pixels) is stated plainly, along with the fact that it misses small and deep smolders.

## Coding conventions
- Scripts are numbered and idempotent: `src/01_download.py`, `src/02_clean_perimeters.py`, …
- `src/09_export_dashboard.py` writes the dashboard layers (`dashboard/data/scars.geojson`, `detections.geojson`); `08` writes only the Lachman replay layer.
- Every threshold and definition lives in `src/config.py`. Never hardcode them in scripts.
- Each script prints a short summary and writes to `data/processed/` or `results/`.
- Put a docstring at the top of each script explaining what it does in plain English, so teammates can explain it to judges.
- Prefer simple and explainable over clever. Judges will ask "how does it work?"
