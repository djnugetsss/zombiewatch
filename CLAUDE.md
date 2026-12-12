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
| Fire points of origin 2014– | NIFC WFIGS Wildland Fire Incident Locations (ArcGIS FeatureServer, joined to FRAP on IRWIN ID) | Where each new fire started, for the primary label |
| Containment success/failure labels 2017–2024 | USFS Research Data Archive RDS-2025-0011 (fireline QA/QC dataset) | Cross-check our reignition labels |
| Hourly weather (wind speed, gusts, relative humidity) | Open-Meteo Historical Weather API (free, no key) | Wind/humidity risk features |
| Lachman/Palisades case | NIFC WFIGS record 2025-CALFD-000042 (origin point, discovery 00:17 PT, containment 04:46 PT on Jan 1 2025), cross-checked with news reporting (Skull Rock / Temescal Ridge Trail area, ~8 acres) | Case-study replay (`src/08_lachman_replay.py`) |

Notes:
- **FRAP file checked (Dec 11):** `data/raw/frap/California_Historic_Fire_Perimeters_*.gpkg`, layer `California_Fire_Perimeters__all_`. Covers 1878–2025 (5,463 fires since 2012; 521 in 2025, including PALISADES 2025-01-07→2025-01-31 and EATON). Fields: YEAR_, FIRE_NAME, ALARM_DATE, CONT_DATE (dates are day-level, `T00:00:00Z`), GIS_ACRES, CAUSE, AGENCY, IRWINID. 50 fires since 2012 have no CONT_DATE, so drop them. Many small fires have CONT_DATE = ALARM_DATE.
- FRAP only includes fires ≥10 acres timber / ≥50 brush / ≥300 grass (CAL FIRE) or ≥10 acres (other agencies). **Lachman is not in FRAP**, so its perimeter is drawn by hand.
- **USFS RDS-2025-0011** unzipped to `data/raw/usfs_containment/Data/` → `FirelineEngagement.gdb` + `_variable_descriptions.csv` (read with pyogrio/geopandas).
  - **Caveat:** this dataset is about whether *firelines held during active suppression* (engagement), not about reignition after containment. Treat it as an **optional, weak cross-check** (e.g., do fires with failed lines reignite more?), not as ground-truth labels. Our labels come from new FRAP fires near a recent scar (primary) and FIRMS detections after CONT_DATE (secondary check); see Key definitions.
- **FIRMS requests submitted Dec 11** (S-NPP, NOAA-20, NOAA-21; United States; 2012-01-20→2025-12-31). Clip to California in code. **Use S-NPP as the primary source for all years so coverage is the same every year. Use NOAA-20/21 only as a separate sensitivity check, never mixed into training.**
- **WFIGS Incident Locations checked (Dec 12):** downloaded once by `src/01_download.py` to `data/raw/wfigs/` (112,210 California incidents, 2014+, because IRWIN started in 2014). Real field names: `IrwinID` (with braces), `FireDiscoveryDateTime` (UTC), `InitialLatitude`/`InitialLongitude`, `POOState` (`US-CA`), `IncidentTypeCategory` (WF/RX/CX). **We use the record's point geometry as the origin, not `InitialLatitude`/`InitialLongitude`.** The Initial fields are empty for 11,636 incidents. Where they exist, they're within 1 km of the fire's own FRAP outline only 43% of the time, versus 78% for the point geometry. FRAP fires have no IRWIN ID in 2012–2013, and only ~55–70% have a usable origin in 2014–2019, versus ~90% in 2022–2025.
- FIRMS archive requests go out by email and can take hours, so **request first**.
- **FIRMS archive arrived (Dec 12):** three zips in `data/raw/firms/` (`DL_FIRE_SV-C2_*` S-NPP 2012-01-20→2025-12-30, `J1V-C2` NOAA-20 2018-04-01→, `J2V-C2` NOAA-21 2023-03-01→), read straight from the zip by `src/03_join_detections.py`. Columns: latitude, longitude, acq_date + acq_time (UTC, HHMM), confidence (l/n/h), frp, daynight, type (0 = vegetation). We drop confidence `l` and type ≠ 0. Clip = California bounding box, then the 375 m perimeter join (no state-boundary file yet). S-NPP in the CA box: 935,159 kept points. Only **173 of 3,891 fires (4%)** have any S-NPP detection on C+1…C+30.
- **Lachman outline (done Dec 12):** not in FRAP, but it *is* in WFIGS as `2025-CALFD-000042` (unnamed there; matched by time, place and containment time to news reports). The hand-drawn outline is a plain 8-acre circle (radius ~102 m) around that WFIGS point, labeled "schematic" everywhere, because the real burn shape isn't public. The point is 0.16 km from the Skull Rock trailhead (Hikespeak coordinates, cross-check only).

## Key definitions (don't change without logging why)
- **Containment date (C):** from the perimeter dataset.
- **Post-containment detection:** a VIIRS detection inside the fire perimeter buffered by 375 m, timestamped after C.
- **Reignition, primary label (label = 1)** (origin-point rule, changed Dec 12; see PROCESS_LOG.md): an earlier fire A is labeled 1 if a *new* FRAP fire B has its alarm date between C_A + 1 day and C_A + 30 days, and **B's point of origin** is inside or within **2 km** of A's perimeter (changed from 1 km on Dec 12: reported origins are only about 1 km precise). B must be a different record that doesn't share A's IRWIN id. Event time = B's alarm date. New fires starting more than 30 days later count as a *reburn*, not a holdover. Counts at 0.5 km and 1 km are always reported next to the 2 km label, and **1 km is the main sensitivity check**, also used to score the model (`src/04_label_reignitions.py`).
- **B's point of origin**, in order: (1) the NIFC WFIGS Incident Locations point joined on IRWIN id, trusted only if it is within 5 km of B's own FRAP outline and its discovery date (Pacific time) is within 3 days of B's FRAP alarm date; (2) *fallback, not built yet:* the centroid of B's FIRMS detections in its first 24 h; (3) neither → the pair is **dropped and counted** (`results/dropped_pairs_no_origin.csv`), never guessed.
- **Size ratio** (B acres ÷ A acres > 10) is a printed diagnostic only, not a filter.
- **Reignition, secondary label:** ≥1 post-containment detection between C+1 day and C+30 days that comes after ≥72 h with no detections in A's buffered perimeter. Used only as a separate check on the primary label, never merged into it.
- **FIRMS post-containment detections are features, not labels**, in the main model.
- **Unit of prediction (v1, Dec 12):** one row per fire, scored on its containment day C, predicting the primary label ("a new fire starts on or within 2 km of this scar in C+1 … C+30"). The fire-day version (C+1 … C+14, next 72 h) moves to v2, once FIRMS features exist.
- **Exclusions:** prescribed burns (CAUSE 18 escaped prescribed burns, OBJECTIVE 2 resource-benefit fires), fires < 10 acres (except the Lachman case study), and detections at known industrial heat sources (FIRMS `type` field ≠ 0 where available).
- **Lachman is a case study only** (`config.CASE_STUDY_ONLY`): never labeled, and never used for training, validation, or testing. `04` checks this with an assert.
- **Excluded from labeling but kept in `fires.geojson` and listed in `results/labels_summary.json`:** fires with burn_days (C − alarm date) > 180 (likely CONT_DATE typos), and fires whose C+30 window runs past the end of the data (C after 2025-12-01), because a reignition in 2026 couldn't be seen.

## Features (v1: simple, no FIRMS) — `src/06_features.py`
- fire size (log acres), burn_days (C − alarm date)
- month of containment (as a point on a circle: sin/cos)
- latitude, longitude of the perimeter centroid
- distance to the nearest recent scar: another fire contained in the 365 days up to C (km, capped at 50). Only uses fires already contained by C, so there's no peeking ahead.
- max wind gust and min relative humidity over the 72 h after containment (local days C … C+2), Open-Meteo hourly at the perimeter centroid (`src/05_weather.py`). Historical weather stands in for the forecast a crew would have had.

## Features (v2, after FIRMS arrives)
- **Built Dec 12 (`06`, used in `07` as "model v2", evaluation only):** `firms_n_30d` and `firms_maxfrp_30d`: count and max FRP of S-NPP detections in the scar (+375 m) on local days C+1…C+30; the model uses log(1 + x). **Not known on containment day, and they count the new fire's own heat when it starts in or next to the scar**, so `07` always reports a leakage check (each reignition re-scored with only detections from before its new fire) and a NOAA-20/21 swap. The daily rule, dashboard ranking and Lachman keep the v1 score.
- Still to do: the same counts "so far" (C+1 … D−1) as a daily feature for a fire-day model; days since containment; next-72h mean wind speed; Santa Ana flag (offshore 0–90° with gusts > 40 mph)

## Modeling
- **Baseline 1 (status quo):** "contained = safe" (always predicts 0). This shows what's being missed.
- **Baseline 2 (simple rule):** any post-containment detection (C+1…C+30) + gust > 35 mph → risk. Built Dec 12, reported with model v2 (same leakage caveat). **Baseline 2a (wind only):** max gust > 35 mph in the 72 h after containment → risk.
- **Model (decided Dec 12):** **logistic regression is the primary model** (standardized features, balanced class weights), because it's simple to explain and holds up with few positives. **XGBoost** (shallow, class-weighted) is reported only as a comparison.
- **Scoring the score (unchanged):** at containment, flag the top 10% of fires by score (top 3% = high). Cutoffs set on 2022 validation scores, never on test. This gives the main headline.
- **Daily rule (the dashboard's statuses, decided Dec 12):** every day D, each scar from its containment day C through C+30 is on one statewide list ranked by risk score. **SEND CREW** = in the day's top N (N = 5) **and** red-flag weather in the next 72 h (max gust > 40 mph **or** min RH < 15%, Open-Meteo hourly at the scar). **RECHECK** = top N without red flag. **LOWER RISK** = not in the top N (still verify). N = 5 is an assumed statewide daily recheck capacity, fixed before any daily-rule numbers were computed; N = 3 and 10 are always reported. "Red flag" is our own simple rule, not the NWS official criteria. A reignition counts as caught only if the scar was at SEND CREW on a day **before** the new fire's start date. Compared against "top N alone", "red flag alone" and 500 random shufflings of the ranking. Computed in `07`, saved to `results/daily_status.csv` and `metrics.json["daily_rule"]`.
- **Split:** by time. **Train 2014–2021** (2012–2013 dropped: no IRWIN ids, so their labels are incomplete), validate 2022, test 2023–2025. Never shuffle across years.
- **Metrics (v1, per fire):** recall (caught X of Y), precision, false alarms per 100 fires, PR-AUC, median lead time (days from containment to the new fire, for the ones we caught), with 95% Wilson intervals and confusion matrices. Reported for the 2 km label and the 1 km sensitivity label.
- **Case study (`08`):** score Lachman at containment with the trained model (same 9 features, same 200-refit band), then apply the daily rule each morning Jan 1–7, 2025, ranking Lachman against every scar on that day's statewide list. Weather = Open-Meteo hourly (reanalysis standing in for the forecast). Timeline events come from data: CONTAINED (WFIGS), SANTA ANA ONSET (first hour at the scar with wind from 0–90° and gusts > 40 mph), PALISADES IGNITION (earliest WFIGS discovery of the Palisades Fire). Satellite check (FIRMS, S-NPP primary, NOAA-20/21 separately): detections inside the schematic outline + 375 m while burning, between containment and the Palisades ignition, and after; reported as found.

## Dashboard design: "Ember Ops" (v2, replaces v1)
References are in `design/inspiration/`. Look at them before changing the UI. **Borrow the style, never copy:** no logos, product names, photos, drone imagery or screens copied from them. Everything is our own design and our own data.
- `03_drone_fire_ember.png` → **the look:** warm ember gradients, soft dark tiles, big light numerals with small units, a single orange accent.
- `02_logistics_map_hero.png` → **the layout:** the map is the hero. There's a monospace-ID list rail on the left, a bottom timeline with a NOW marker and density ticks, and square floating map controls.
- `01_dashboard_cards_map.png` → KPI stat tiles and a legend card floating over the map.
- `04_drone_house_panels.png` → alert callouts with a thin orange corner accent and a leader line to the map.

**Still banned:** purple/blue gradients, emoji, stock photos, bouncy animation, marketing hero sections, lorem ipsum, fake data. A subtle ember gradient and a soft 12 px radius are now **allowed**, but loud glassmorphism is still banned (blur ≤ 8 px, mostly opaque panels).

### Layout (1920×1080 first)
- **The map is full-bleed behind everything.** Panels float on top with a 16 px inset, so the map shows around them.
- **Top-left, KPI row:** 4 tiles, about 200×96 each.
  - `SCARS MONITORED`
  - `SEND CREW TODAY` (ember)
  - `RECHECK`
  - `VIIRS DETECTIONS · 24H`

  Each tile has a big light numeral and a small caption.
- **Left rail (380 px, floating, below the KPIs): the ranked scar list.** Each row looks like the logistics tracking list:
  - **Line 1:** the ID in large monospace (`INC-2025-LACHMAN`), with the status chip at the right.
  - **Line 2:** a progress line `C+0 ──●──── C+30` with the dot at today's day, plus the rank (`#5`) and score.
  - **Line 3:** small meta (`8 AC · CONTAINED 01-01 04:46 PT`).
  - Draw the TOP 5 cut line as an ember hairline labeled `TOP 5 · CREW CAPACITY`.
- **Right panel (440 px, floating): the scar detail.** It contains:
  - a header with the ID and status chip
  - a big score `9.4` with `/100` small, and its uncertainty band drawn as a hatched bar (striped remainder, like the "Fire Analytics" bars)
  - a 2×2 weather tile grid: `GUST 53.5 mph`, `MIN RH 6 %`, a wind direction compass (small dial, `NE`), `VIIRS 0`
  - "WHY": the 3 reasons as rows with a small bar each
  - the daily status chart
- **Top-right, floating square controls:** zoom +/−, layers, basemap toggle, presentation mode (P).
- **Floating legend card** (bottom-right, above the timeline): Send crew / Recheck / Lower risk / Schematic outline / VIIRS detection.
- **Bottom, full width (~120 px): the timeline.**
  - day labels
  - a "NOW" style marker on the selected day
  - density ticks per day (the number of Send-crew + Recheck scars), drawn like the logistics waveform
  - event flags (CONTAINED / SANTA ANA ONSET / PALISADES IGNITION) as small ember pins
- **Top bar (thin, 48 px):** `ZOMBIEWATCH` wordmark + `// HOLDOVER RISK MONITOR`, a date chip, data freshness, and `ADVISORY ONLY — DECISIONS BY FIRE AGENCY` (never truncated).
- **Safety strip:** keep it, but restyle it as a thin bar under the timeline.

### Visual tokens
- **Backgrounds:**
  - App background `#0B0C0E`
  - Panels `rgba(18,19,22,0.86)` with a top-down inner gradient `rgba(255,255,255,0.035) → 0`
  - 1 px border `rgba(255,255,255,0.07)`, radius 12 px, soft shadow `0 8px 24px rgba(0,0,0,0.45)`
- **Ember accent:** `#FF6A2B`, gradient `#FF6A2B → #FFA24D`. Use it for Send crew, the selected state, and key numbers only.
- **Status colors:**
  - Send crew `#FF4D2E`, with a soft ember glow
  - Recheck `#F2B233`
  - Lower risk `#8A94A3` (cool slate; don't use green)
- **Text:** `#E6E8EB`, muted `#8B929C`, faint `#5B626C`.
- **Numerals:** "Inter Tight" or "Manrope" at weight 300–400, large (KPI 40 px, score 64 px), with units at 45% size in the muted color. **IDs, coordinates and timestamps:** JetBrains Mono, uppercase, letter-spacing 0.04em. **Labels:** 11–12 px uppercase, tracking 0.08em, muted.
- **Bars:** filled part is the ember gradient, the remainder is diagonal hatching (`repeating-linear-gradient` 45°, 1 px lines at 6 px spacing, `rgba(255,255,255,0.08)`).
- **Map:**
  - dimmed satellite basemap with a radial vignette at the edges
  - burn scars with a 2 px outline in their status color and a 12% fill
  - Send-crew scars with the ember glow + pulse rings
  - VIIRS points as warm-white dots with a glow
- **Callout on the map** (replay and selected scar): a small dark card with an ember corner accent (an L-shaped 2 px corner), an alert icon, two lines (`SEND CREW · C+5` / `GUST 53.5 MPH · RH 6% · VIIRS 0`), and a thin leader line to the scar.
- **Motion:** 150–200 ms ease-out for panel and hover changes, a slow 4 s pulse, and the KPI numbers count up once on load. Nothing else moves.

### Rules
- Every number shown still comes from `dashboard/data/*` (produced by `09`). No placeholder numbers.
- Keep presentation mode (P) and test at 1920×1080 and 1440×900. Every safety line must stay visible.
- Keep it one static `index.html` with Leaflet via CDN, and Google Fonts via CDN for Inter Tight / JetBrains Mono.

### v3: multi-view app (overrides the single-page Layout above where they conflict)
The single page was too crowded. ZombieWatch is now a small app with a **left sidebar** and **separate views**, each one clean and open with plenty of empty space. See `design/inspiration/05_sidebar_tabs_app.png` for the sidebar and overview feel (style only, copy nothing).

**Sidebar (240 px, collapsible to 72 px icons):** the ZOMBIEWATCH wordmark at the top, then these nav items:
1. **Overview**
2. **Live Map**
3. **Scars**
4. **Case Study: Lachman**
5. **Model & Results**
6. **Data & Safety**

At the bottom: the data freshness line and `ADVISORY ONLY — DECISIONS BY FIRE AGENCY` (always visible). The selected item gets an ember pill. The URL hash (`#overview`, `#map`, `#scars`, `#lachman`, `#results`, `#data`) sets the view, so links and the video can open a view directly.

**Views:**
1. **Overview (landing).** A greeting-style header with the date chip.
   - The 4 KPI tiles in a row.
   - A large statewide map card (about 60% of the width) with all scars glowing by status.
   - Next to it, a **"Today's crew list"** card with only the top 5 and their status chips.
   - Below, two small cards: "Send-crew scars per day" (sparkline over the selected period) and "Satellite detections, last 7 days."
   - Nothing else. This is the "first glance" screen.
2. **Live Map.** The map is the hero, full-bleed. There's a slim floating list rail on the left (can collapse), floating map controls and the legend.
   - Clicking a scar opens a **right drawer** (slides in, 440 px) with the score, the weather tiles and WHY.
   - The drawer is closed by default, so the map is clean.
   - The bottom timeline shows only in this view.
3. **Scars.** A full ranked table of the scars for the selected day.
   - Columns: rank, ID, C+day progress bar, score with hatched band, status chip, gust, RH, VIIRS.
   - Search and filters live here, not on the map.
   - Clicking a row opens the scar in Live Map.
4. **Case Study: Lachman.** A focused replay screen.
   - A title strip: `CASE STUDY · NEVER TRAINED OR TESTED ON`.
   - The map at zoom 13 with the callout.
   - A large day stepper Jan 1 → Jan 8 with the status strip and the three event pins.
   - On the right, a short "what happened / what ZombieWatch said / what satellites saw (0)" column.
   - This is the view the video records.
5. **Model & Results.** Uses only numbers from `results/` (export what's needed via `09`):
   - the headline sentence
   - a caught-vs-missed bar chart (ZombieWatch 9/20, XGBoost 6/20, wind-only 1/20, contained = safe 0/20, random ≈4.4)
   - the daily rule N = 5 (6/20)
   - the leakage-checked FIRMS result (10/20)
   - a "Honest limits" card (precision ~4%, validation 2/8, loose red-flag check)
6. **Data & Safety.**
   - The pipeline diagram (the same as `submission/figures/architecture.png`).
   - Data sources with counts.
   - The full safety list from CLAUDE.md "Safety".
   - The SI-use note.

**Typography (replaces the Numerals/IDs rule above):**
- **Satoshi** (Fontshare CDN, `api.fontshare.com`) for hero and display: the wordmark, view titles, big KPI numerals and the score. Weight 500 for titles, 400 for numerals.
- **Geist Sans** (Google Fonts) for UI: nav, card titles, labels, buttons, chips.
- **IBM Plex Sans** (Google Fonts) for body and explanatory text: tooltips, the Results and Safety copy.
- **Geist Mono** (Google Fonts) for IDs, coordinates and timestamps (replaces JetBrains Mono).
- Fall back to `system-ui` if a CDN fails.

**Spacing:** 24 px gutters between cards, 20 px card padding, and generous empty space. Each view shows **at most 4–6 cards**. If a view feels crowded, move content to another view instead of shrinking it.

**Keep everything else:** the Ember Ops tokens and colors, the safety strip (now docked under the main content on every view), P presentation mode, no fake numbers, a single static `index.html`, Leaflet via CDN.

## Safety (write it into the design, not just the paper)
- Advisory only: a human fire official makes every decision. The UI says so on every screen.
- No personal data. Only public satellite, weather, and perimeter data.
- Show uncertainty: never show "SAFE" as a guarantee. Use "Lower risk — still verify."
- Don't use for evacuation decisions; point users to official alerts (Watch Duty, LAFD, CAL FIRE).
- Emotional safety: talk about Palisades victims respectfully, with no graphic images.
- The satellite's resolution limit (375 m pixels) is stated plainly, along with the fact that it misses small and deep smolders.

## Coding conventions
- Scripts are numbered and idempotent: `src/01_download.py`, `src/02_clean_perimeters.py`, …
- `src/09_export_dashboard.py` writes the dashboard layers (`dashboard/data/scars.geojson`, `detections.geojson` (S-NPP only: scar detections C+0…C+30 and the Jan 1–8 2025 replay box), `meta.json`); `08` writes only the Lachman replay layer (`dashboard/data/lachman_replay.geojson`).
- Helpers used by more than one step (Open-Meteo download, the daily rule, scoring, plain-English reasons) live in `src/shared.py`, so 07, 08 and 09 can't drift apart.
- Every threshold and definition lives in `src/config.py`. Never hardcode them in scripts.
- Each script prints a short summary and writes to `data/processed/` or `results/`.
- Put a docstring at the top of each script explaining what it does in plain English, so teammates can explain it to judges.
- Prefer simple and explainable over clever. Judges will ask "how does it work?"
