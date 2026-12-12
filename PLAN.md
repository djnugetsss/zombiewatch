# ZombieWatch — Plan to Win (finish by Mon Dec 14)

**Goal:** CA High School Standard Track State Champion (top 2), then West Regional Champion, which gets us the DC trip.
**Rule:** every task below maps to rubric points. If a task doesn't earn points, skip it.

---

## Rubric map (Standard Track, 100 pts)
| Criterion | Pts | How we max it | Evidence (file) |
|---|---|---|---|
| SI Solution (2nd tie-break) | 20 | Pipeline diagram; clear explanation of the satellite + weather + model steps; dashboard that works | `submission/figures/architecture.png`, `dashboard/` |
| Research & Accuracy | 15 | Palisades/Lachman facts, Oakland 1991, Alaska holdover research, VIIRS specs, LAFD drone use, every claim cited | `submission/references.md` |
| Process & Learning | 15 | Role table, dated session log, problems we hit and how we fixed them, what each member learned, Team Leader's role | `PROCESS_LOG.md` |
| Objective Definition & Relevance | 10 | Who's at risk (homes next to burn scars, mop-up crews); what it cost (12 deaths, about 7,000 structures in Palisades) | paper section 2 |
| Safety | 10 | Advisory-only design, uncertainty language, no personal data, resolution limits stated, no use for evacuations | paper section 4 + UI |
| Use & Validation of SI Concepts | 10 | Time-split test, confusion matrix, recall/precision/lead time, comparison with 2 baselines, labels cross-checked against USFS data | `results/metrics.json` |
| Originality & Creativity (1st tie-break) | 10 | Spell out the gap: holdover research covers Alaska's winter fires; nobody predicts short-term holdovers in CA chaparral. Lachman replay. | paper section 3.1 |
| Video Quality | 10 | 4:00 max, horizontal, live dashboard demo, Lachman replay, real numbers, ≥1 thing that isn't in the PDF | `submission/video_script.md` |

Tie-breaks: **Originality first, then SI Solution.** Give both extra polish.

---

## Roles (fill in names)
| Role | Owns | Name |
|---|---|---|
| Data lead | Downloads, cleaning, labels (scripts 01–04) | |
| Model lead | Features, model, validation, metrics (05–07) | |
| Product lead | Dashboard, Lachman replay visual, video edit | |
| Writer / research lead | Paper, references, Safety section, process log | |
| Team Leader (teacher) | Reviews the plan, checks SI use, submits on the portal | |

If there are fewer people, combine roles. Write down who did what for Process & Learning.

---

## TONIGHT — Fri Dec 11 (30 min, do before bed)
- [ ] **Request the FIRMS archive** (it's emailed and can take hours): firms.modaps.eosdis.nasa.gov/download → Earthdata login → VIIRS S-NPP 375 m, 2012-01-20 → 2025-12-31, California bounding box (lat 32.5–42.1, lon −124.5 to −114.1), CSV. Submit a second request for NOAA-20 (2018-04-01 →).
- [ ] Download the **CAL FIRE FRAP fire perimeters** (latest release) → `data/raw/frap/`
- [ ] Download **USFS RDS-2025-0011** → `data/raw/usfs_containment/`
- [ ] Open this folder in Cursor and run `python3 -m venv .venv`
- [ ] Log it: first entry in `PROCESS_LOG.md` + `AI_DISCLOSURE.md`

---

## SAT Dec 12 — Data + labels (pipeline works by tonight)
**9:00–10:00 · Setup** (Data lead)
- [x] Claude Code prompt: *"Read CLAUDE.md. Create requirements.txt, a Makefile with targets for each numbered script, and empty numbered scripts 01–08 with docstrings."*

**10:00–12:30 · Perimeters** (Data lead) → `src/02_clean_perimeters.py`
- [ ] Filter FRAP to 2012–2025, ≥10 acres, wildfires only (drop prescribed burns), valid containment date
- [ ] Output `data/processed/fires.geojson` (id, name, alarm_date, cont_date, acres, geometry)
- [ ] Print: number of fires per year. Sanity check: do the big ones show up (Camp, Dixie, Palisades, Eaton)?

**12:30–3:00 · FIRMS join** (Data lead) → `src/03_join_detections.py`
- [ ] Load the FIRMS CSVs and keep `confidence` ≠ low
- [ ] Spatial-join detections to perimeters buffered 375 m
- [ ] Keep detections between alarm_date and cont_date + 30 days
- [ ] Output `data/processed/detections_by_fire.parquet`

**3:00–5:00 · Labels** (Data lead + Model lead) → `src/04_label_reignitions.py`
- [ ] Apply the reignition definition from CLAUDE.md
- [ ] Output `data/processed/labels.csv` and print the count of reignitions per year
- [ ] **Hand-check 10 positives** on the FIRMS map viewer. Screenshot them, since they go in the paper and Process log.
- [ ] Cross-check against the USFS containment-failure records (2017–2024): % agreement → `results/label_check.json`
- [ ] If there are < 30 positives: widen the window to C+45 or include fires ≥5 acres. **Log the decision and why.**

**5:00–7:00 · Weather** (Model lead) → `src/05_weather.py`
- [ ] For each fire, get hourly gusts, wind speed, wind direction, RH from Open-Meteo for C → C+30, using the perimeter centroid
- [ ] Cache to `data/raw/weather/` so we never re-download

**Evening (Writer, in parallel all day):**
- [ ] `submission/references.md`: Palisades holdover reporting, LAFD quote, Oakland 1991, Alaska holdover research, VIIRS 375 m specs, FIRMS, FRAP, USFS RDS, Open-Meteo
- [ ] Draft paper sections 1–2 (Summary placeholder, Objective)
- [ ] Log Saturday in `PROCESS_LOG.md`

**Saturday done =** labels + weather files exist, and we know the number of positives.

---

## SUN Dec 13 — Model + validation + dashboard
**9:00–11:30 · Features + baselines** (Model lead) → `src/06_features.py`
- [ ] Build the fire-day table (C+1 … C+14), target = reignition in the next 72 h
- [ ] Add the features listed in CLAUDE.md
- [ ] Baseline 1 ("contained = safe") and Baseline 2 (simple rule)

**11:30–2:00 · Model + metrics** (Model lead) → `src/07_train_eval.py`
- [ ] Time split: train 2012–21 / val 2022 / test 2023–25
- [ ] XGBoost with class weights (logistic regression as a backup)
- [ ] `results/metrics.json`: recall, precision, PR-AUC, false alarms per 100 fire-days, median lead time, for the model vs both baselines
- [ ] Charts → `results/`: confusion matrix, PR curve, feature importance, "caught vs missed" bar chart
- [ ] **One headline sentence**, written from the real numbers: *"On 2023–2025 fires it never saw, ZombieWatch flagged X of Y reignitions an average of Z hours early, versus 0 of Y for 'contained = safe'."*

**2:00–3:30 · Lachman replay** (Model lead + Product lead) → `src/08_lachman_replay.py`
- [ ] Perimeter: FRAP if it's there, otherwise a hand-drawn polygon at Skull Rock / Temescal Ridge Trail (document it)
- [ ] Pull FIRMS Jan 1–8, 2025 and Open-Meteo Jan 1–8 for that point
- [ ] Score each day Jan 2–6. Report honestly: did the satellite see heat? What did the wind component say about Jan 6–7?
- [ ] Chart: daily risk score Jan 2–7 with the Santa Ana arrival marked

**3:30–4:15 · Dashboard export** (Model lead) → `src/09_export_dashboard.py`
- [ ] Score every scar on its latest fire-day and write `dashboard/data/scars.geojson` (id, name, cont_date, acres, score, uncertainty band, status, top 3 reasons as sentences, sources) + `dashboard/data/detections.geojson`
- [ ] Add a `make export` target and include it in `make all`

**4:15–7:30 · Dashboard** (Product lead) → `dashboard/index.html`
- [ ] Leaflet map, dark theme, burn scars colored by risk
- [ ] Click a scar → panel: status, score, top 3 reasons ("3 heat detections after containment, gusts 55 mph in 48 h"), plus the advisory disclaimer
- [ ] "Replay" mode: slider over Jan 1–8, 2025 for Lachman
- [ ] Footer: data sources + "Advisory only — official decisions by fire agencies"
- [ ] Host it free (GitHub Pages or Vercel) so judges can try it. Put the link in the PDF.

**Writer (all day):** draft sections 3–4 (Solution, Safety) and make the architecture diagram.

**Sunday done =** real metrics, the Lachman chart, and a working dashboard link.

---

## MON Dec 14 — Paper + video, done
**9:00–12:00 · Paper** (Writer, everyone reviews) → `submission/paper.md`, then export to PDF
Page budget (10 pages + title page, 12-pt font or larger):
| Section | Pages | Must include |
|---|---|---|
| Title page | — | Title, names, school, grades, Team Leader + school, **video link with no password** (+ dashboard link) |
| 1. Summary | 1 | Goal, who it helps, SI methods, how we'd use it, what we learned about using SI responsibly |
| 2. Objective | 1 | Palisades/Lachman, Oakland 1991, who's affected, evidence of the need |
| 3. Solution | 3 | Architecture diagram; data → labels → features → model → dashboard; why it beats one-time drone scans and "contained = safe"; what's creative about it (3.1 gap vs. Alaska research) |
| 4. Safety | 1 | Everything in the CLAUDE.md Safety list |
| 5. Learning Achievements | 2 | Role table, what each member learned, problems we hit and how we fixed them, Team Leader's support, **how we tested accuracy + results tables + charts**, research done |
| 6. Next Steps | 1 | What we'd add in 3 more weeks (LANDFIRE fuels, GOES satellite data every 10 min, drone follow-up), what changes for regionals, what it takes to deploy (partnering with CAL FIRE/LAFD) |
| 7. References & Acknowledgements | 1 | Every source + the **SI tool disclosure table** from AI_DISCLOSURE.md + the originality certification statement |

**12:00–4:00 · Video** (Product lead films, everyone appears) → `submission/video_script.md`
| Time | Content |
|---|---|
| 0:00–0:25 | Cold open: the Jan 1 → Jan 7 timeline, with the Lachman scar on a map. "It was declared out." |
| 0:25–0:55 | The problem: holdovers, LAFD's "nearly impossible to detect," the gap |
| 0:55–2:15 | Live dashboard demo + the Lachman replay slider |
| 2:15–3:10 | Results: the headline sentence, the caught-vs-missed chart, honest limits |
| 3:10–3:40 | Safety + human-in-the-loop |
| 3:40–4:00 | Team on camera, next steps, closing line |
- [ ] Shoot horizontally, script in plain language, captions on
- [ ] Include ≥1 thing that isn't in the PDF (e.g., a behind-the-scenes clip of the team hand-checking satellite detections)
- [ ] Final length **≤ 3:55**. Upload as unlisted on YouTube and test the link logged out, on a phone, and on a school Chromebook.

**4:00–6:00 · Rubric audit** (everyone, using the checklist below)

**6:00 · Hand off to the Team Leader** for review. Submit by Dec 22.

---

## Final rubric audit checklist
- [ ] Every criterion row above has its evidence file finished
- [ ] Every number in the paper/video matches `results/metrics.json`
- [ ] Every claim has a citation
- [ ] AI disclosure table is complete (Claude, Claude Code, Cursor, etc. — what each was used for)
- [ ] Originality statement included (original, created after Aug 1, 2026, all SI tools and all sources credited)
- [ ] PDF ≤ 11 pages total, ≤ 30 MB, 12-pt font or larger
- [ ] Video ≤ 4:00, ≤ 300 MB, link works logged out
- [ ] Dashboard link works logged out
- [ ] Safety appears in both the paper and the UI
- [ ] The "what's new" sentence is clear on page 1 (originality is the first tie-break)
- [ ] Nothing gets edited after it's submitted

## Fallbacks (decide fast, log the decision)
- **FIRMS email doesn't arrive by Sat noon:** use the FIRMS API (MAP_KEY, area endpoint, 10-day chunks) for 2018–2025 only.
- **Too few positives (< 30):** loosen the definition (see Sat) or switch to the simpler, honest framing: "risk ranking validated on X cases."
- **Model doesn't beat Baseline 2:** say so in the paper and present the rule-based system plus SI explanations. An honest result is still a strong Validation section.
- **Out of time Monday:** cut dashboard polish first. Never cut validation or the video.
