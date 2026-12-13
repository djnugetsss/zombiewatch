# Process Log — ZombieWatch

One entry per work session. This becomes the "Process & Learning" section (15 pts).

## Template
### YYYY-MM-DD — session title
- **Who:** 
- **Did:** 
- **Problem hit:** 
- **How we fixed it:** 
- **What we learned (per person):** 
- **Team Leader support:** 

---

### 2026-12-11 — Project kickoff
- **Who:** Ansh
- **Did:** Researched last year's winners and this year's rubric. Considered and rejected several ideas (orphaned solar diagnosis; drone-based thermal hotspot scanning, rejected because LAFD already does it and it needed physical data collection). Picked ZombieWatch: satellite-based holdover reignition prediction.
- **Problem hit:** Our first wildfire idea (drone heat-trend scans) turned out to already exist in industry.
- **How we fixed it:** Pivoted to a gap the research points to: short-term holdover prediction for California, using public satellite data.
- **What we learned:** Originality has to be checked against what fire agencies already do, not just against what sounds new.
- **Team Leader support:** 

### 2026-12-11 — Saturday 9:00 setup task (done early, Fri night)
- **Who:** Ansh, with Claude Code (see AI_DISCLOSURE.md)
- **Did:** Created `requirements.txt`, a `Makefile` (`make help`, `make setup`, one target per script, `make all`), `src/config.py` with every number from the CLAUDE.md key definitions in one place, and stub scripts `src/01_download.py` through `src/08_lachman_replay.py`. Each stub has a docstring saying what it does, its inputs and outputs, and who owns it. Until it's written, each stub prints "Not written yet" and exits with an error, so `make all` can't look like it passed.
- **Problem hit:** The laptop only has Python 3.9.6, but our stack needs 3.11+ (recent xgboost/pandas). `make setup` stops and says so.
- **How we fixed it:** Fixed in the next session (see below).
- **What we learned:** Putting the definitions (375 m buffer, C+1 to C+30 window, 72 h horizon, year split) in one config file means changing a rule is a one-line edit. We can point to it when judges ask how we defined a reignition.
- **Team Leader support:** 

### 2026-12-11 — Python 3.11 environment + perimeter cleaning (`src/02_clean_perimeters.py`)
- **Who:** Ansh, with Claude Code (see AI_DISCLOSURE.md)
- **Did:** Got `make setup` working, then wrote and ran `src/02_clean_perimeters.py`. It turns the FRAP GeoPackage into `data/processed/fires.geojson` and saves every count to `results/perimeter_summary.json`. Of 5,463 FRAP fires since 2012, 3,891 survived the filters: in California, ≥10 acres, not an escaped prescribed burn, not a resource-benefit fire, valid alarm and containment dates. Camp, Dixie, Palisades and Eaton all show up with the right dates.
- **Problems hit, and how we fixed them:**
  1. Python 3.11 wasn't actually installed, and `brew install python@3.11` refused without the Xcode Command Line Tools. Fix: `brew install uv`, then `uv python install 3.11`. The Makefile now finds that Python automatically.
  2. xgboost wouldn't import: "libomp.dylib not found." Fix: `brew install libomp` (Macs need the OpenMP library for xgboost).
  3. The "drop prescribed burns" rule: this FRAP layer has no prescribed-burn flag, because planned burns are kept in a separate FRAP dataset. We looked up the code lists in CAL FIRE's field metadata instead of guessing. Decision: drop CAUSE 18 (escaped prescribed burn, 29 fires) and OBJECTIVE 2 (resource-benefit fire that managers let burn, 16 fires). Heat after "containment" in those fires may be planned, so it isn't a true holdover.
  4. Our sanity check said "Camp 2018: 14 acres." There was also a small July fire named CAMP. Fix: when names repeat, the check uses the largest fire with that name and year.
  5. The first output was 109 MB, over GitHub's 100 MB limit and too big for the dashboard. Fix: simplified outlines to within 30 m (`SIMPLIFY_M` in config.py). That changes total burned area by about 0.05%, which is tiny next to a 375 m satellite pixel. The file is now 10.4 MB.
  6. After writing, 83 outlines came back as "GeometryCollections," plus 1 invalid one. Cause: GDAL's RFC 7946 GeoJSON mode, and rounding coordinates while writing. Fix: round the coordinates ourselves first with shapely (keeps shapes valid), and turn off RFC 7946 mode. The script now stops if any outline is invalid.
- **Open question for the team:** 10 fires have containment dates more than 180 days after the alarm, e.g. TIVY 2021 (25 acres, contained exactly one year later) and GORGE 2018 (exactly 365 days). Some look like a typo in the year. We kept them for now, and the script prints the list. Decide before labeling (step 04) whether to drop them, and log the decision.
- **What we learned:** Check data against what the source's own documentation says, not what we expect a field to mean. Check that a written file reads back correctly, not just that the script ran. Fire names repeat, so match fires on name + year + size, not name alone.
- **Team Leader support:** 

### 2026-12-11 — Changed the reignition definition + first labels (`src/04_label_reignitions.py`)
- **Who:** Ansh (decided the definition change), with Claude Code (CLAUDE.md edits, script, this entry's draft; see AI_DISCLOSURE.md)
- **Decision 1: don't label fires with burn_days > 180.** Step 02 found 10 fires contained more than 180 days after they started. Two were contained exactly 365 days later (TIVY 2021, GORGE 2018), which looks like a typo in the year. Our whole label is "what happened 1–30 days after containment," so a wrong containment date puts the window in the wrong place. These fires stay in `fires.geojson` and are listed in `results/labels_summary.json`, so nothing is hidden.
- **Decision 2: the primary label is now "a new FRAP fire on or near the scar."** Fire A counts as reignited if a new FRAP fire B starts 1–30 days after A's containment date, and B's outline is inside or within 1 km of A's. Reasons:
  - *No circular logic.* FIRMS heat after containment is our main feature. If FIRMS heat were also the label, the model would mostly learn "heat now means heat later." A new reported fire is a separate source of truth.
  - *It measures what actually matters.* A new fire that crews have to respond to is the harm we're trying to prevent. LAFD said holdovers are "nearly impossible to detect with infrared imaging," so a satellite-only label would measure what the satellite can see, not whether the fire came back.
  - *We can build it now*, from FRAP alone, while the FIRMS email is still on the way.
- **Decision 3: FIRMS becomes a secondary label with a 72 h quiet gap (was 24 h)**, used only to check the primary label. VIIRS only passes overhead a few times a day, and clouds or smoke can hide a fire for a day. A 24 h gap could count a fire that never stopped burning as a "reignition."
- **Added by Claude Code, logged here so the team can review it:** fires contained after 2025-12-01 aren't labeled either (2 fires). Their 30-day window runs into 2026, which our FRAP file doesn't cover, so a 0 for them would just mean "we couldn't see."
- **Result (from `results/labels_summary.json`):** 3,879 fires labeled, 80 positives (2.1%). By model split: 45 in training (2012–2021), 8 in validation (2022), 27 in testing (2023–2025). That's above the plan's 30-positive threshold.
- **Problem hit: a new fire that burns *over* a scar also counts.** FRAP only gives a fire's final outline, not where it started. Palisades 2025 got matched to the FRANKLIN scar (contained 2024-12-19) because Palisades grew to 23,000+ acres and its edge ended up within 1 km of Franklin. In reality Palisades came from Lachman, which isn't in FRAP at all. In 28 of the 85 matched pairs the new fire is more than 10× the size of the earlier one. Example: the 410,000-acre RANCH fire (2018) overlaps three earlier scars. Many of these are probably big fires that spread into an old scar, not holdovers.
- **How we'll fix it:** not decided yet. Options: (a) compare A with where B *started*, using its point of origin from NIFC incident records (joined by IRWIN ID) or B's first FIRMS detections; (b) a size rule for B. Until then, the hand-check of positives should start with those 28 pairs.
- **What we learned:** Where the label comes from matters as much as the model. If the label and the features come from the same sensor, good results can be fake. And a rule that sounds right ("a new fire near the scar") can still catch the wrong thing. Our own hook case, Palisades, exposed it.
- **Team Leader support:** 

### 2026-12-12 — Origin-point rule for the primary label (`src/01_download.py`, `src/04_label_reignitions.py`)
- **Who:** Ansh (chose the origin-point rule and the fallback order), with Claude Code (WFIGS download, join checks, script, CLAUDE.md/config edits, this entry's draft; see AI_DISCLOSURE.md)
- **Why we changed the rule:** the old rule measured from the new fire's *final outline*. Big fires that started miles away and burned over an old scar counted as "reignitions," including our own hook case (Palisades matched the FRANKLIN scar). A holdover is about where the new fire *starts*, so the rule now uses B's point of origin: inside or within 1 km of A's outline, B's alarm 1–30 days after A's containment.
- **Did:**
  - Wrote `src/01_download.py`. It checks the manual downloads, and it downloads NIFC WFIGS Incident Locations for California once (112,210 incidents, 2014+) to `data/raw/wfigs/`. NIFC asks people not to query the service over and over, so we cache it.
  - Checked the real field names: `IrwinID`, `FireDiscoveryDateTime`, `InitialLatitude`/`InitialLongitude`, and a point geometry. Joined to FRAP on IRWIN ID (2,708 of 2,741 FRAP fires with an IRWIN ID were found).
  - Rewrote `04` with the origin rule. It reports positives at 0.5, 1 and 2 km, counts every pair it had to drop, and checks that Lachman never reaches the labels. Moved the FRAP cause/objective codes into `config.py`, so no thresholds are hardcoded in scripts. `fires.geojson` came out unchanged.
- **Problems hit, and how we fixed them:**
  1. *Which coordinates are the origin?* The metadata says `InitialLatitude`/`InitialLongitude` are "the initial reported point of origin," but they're empty for Palisades and 11,635 other incidents. We tested both against each fire's own FRAP outline. The point geometry is within 1 km 78% of the time (29% inside). The Initial fields manage 43%, and 956 are more than 10 km off. We use the point geometry.
  2. *Some IRWIN links are wrong* (one origin was 180 km from its own fire). Added two checks, both Claude Code's suggestion, logged so the team can review them. An origin counts only if it's within 5 km of B's own outline (96% are) and its discovery date is within 3 days of B's FRAP alarm date. Failures: 108 too far, 49 wrong date. Those count as "no origin."
- **Results (from `results/labels_summary.json`):**
  - 1 km (primary label): 23 positives out of 3,879 labeled fires. Train 8, val 4, test 11.
  - 0.5 km: 10 positives. 2 km: 54 positives (train 26, val 8, test 20).
  - Of the old rule's 85 pairs: 18 kept, 41 removed (B's origin is more than 1 km from A), 26 dropped (no usable origin).
  - Of the 28 big-fire-over-small-scar pairs: 18 removed, 7 dropped (no origin), 3 kept (BORDER←BORDER 2, BAR←THOMPSON, HILL←ROAD). All three RANCH (2018) matches were removed.
  - Palisades' origin is 10.4 km from the Franklin scar, so it no longer matches.
- **New problems found:**
  - *Too few positives.* 23 is below our 30 threshold, and training has only 8, too few for XGBoost.
  - *Labels are less complete in early years.* No fire has an IRWIN ID in 2012–2013, and only 55–72% have a usable origin in 2014–2019, versus 81–92% in 2022–2025. So training years "see" fewer reignitions than test years, even if nothing really changed. 25 fires are labeled 0 even though a candidate new fire exists, because that fire's origin is unknown.
  - *Origins are approximate.* Only about a third of origins land inside their own fire's outline, so the 0.5–1 km cutoff is close to the data's precision. 6 of the 24 one-km pairs only match because B's reported origin sits outside B's own outline.
- **Decision needed (not made yet):** use 2 km as the primary distance, build the FIRMS first-24 h origin fallback once the archive arrives (could recover up to 26 dropped pairs at 1 km and 46 at 2 km), train only on 2014+ or 2017+, and/or switch to logistic regression. Whatever we choose, log it here.
- **What we learned:** read what a field means in the documentation, then *test* it against data you trust. Here the "official" origin field was the worse one. And a stricter, more honest label can shrink the dataset a lot, so you have to trade label quality against having enough examples to learn from.
- **Team Leader support:** 

### 2026-12-12 — Decision: 2 km origin label, train on 2014+, logistic regression first
- **Who:** Ansh (made all three decisions), with Claude Code (applied them in config.py, CLAUDE.md and `04`; drafted this entry)
- **Decision 1: the primary label uses 2 km, not 1 km; 1 km becomes the sensitivity check.** Reported origins are only about 1 km precise. When we checked WFIGS origins against each fire's *own* outline, only about a third landed inside it, and 78% were within 1 km. With a 1 km cutoff, whether a pair counts would partly depend on origin error rather than on where the fire really started. 2 km gives that error room. We still report 0.5 km and 1 km, and we score the model on the 1 km label too, so judges can see how much the choice matters.
- **Decision 2: train on 2014–2021 only (drop 2012–2013).** Pre-2014 labels are incomplete. IRWIN started in 2014, so no 2012–2013 fire has an IRWIN ID, and therefore none has an origin. A "0" in those years mostly means "we couldn't check," not "it didn't reignite." Training on them would teach the model that the early years were safe.
- **Decision 3: logistic regression is the primary model; XGBoost is only a comparison.** With only a few dozen positives, a simple model is less likely to overfit, and we can explain every weight to judges ("stronger gusts raise the score by …").
- **Labels after the change (from `results/labels_summary.json`):** 54 positives at 2 km. Train 2014–2021: 26, validation 2022: 8, test 2023–2025: 20. At 1 km: 8 / 4 / 11. Of the 28 old big-fire-over-small-scar pairs: 14 removed, 7 kept, 7 dropped (no origin).
- **Still true:** even from 2014 on, origin coverage rises over time (54–72% of fires in 2014–2019, 81–92% in 2022–2025), so training labels are less complete than test labels. 42 fires are labeled 0 with a nearby new fire we couldn't check. The FIRMS origin fallback should help.
- **Also added for step 07 (Claude Code's proposals, recorded in CLAUDE.md, open for team review):** v1 is one row per fire, scored at containment (the fire-day version waits for FIRMS). A "wind-only" Baseline 2a until FIRMS arrives. Alert rule: top 10% of fires = Recheck or Send crew, top 3% = Send crew, with thresholds set on 2022 validation scores, never on test. Wilson 95% intervals on recall and precision.
- **What we learned:** a model can only be as good as the years where the labels are trustworthy. Sometimes the honest move is to throw data away.
- **Team Leader support:** 

### 2026-12-12 — Weather, features, first model, and the dashboard (`src/05`, `06`, `07`, `09`, `dashboard/index.html`)
- **Who:** Ansh (asked for the simple feature set, LR-first model, chart, headline and dashboard), with Claude Code (wrote the scripts and the page, ran and checked them, drafted this entry; see AI_DISCLOSURE.md)
- **Did:**
  - `05_weather.py`: hourly gusts, wind and humidity from the Open-Meteo archive (ERA5 reanalysis) for the 72 h after containment, at each fire's centroid. 3,415 fires (2014+), 0 failures. Each fire is cached in `data/raw/weather/`, so reruns don't hit the API again.
  - `06_features.py`: one row per fire with size, burn_days, month (sin/cos), lat/lon, distance to the nearest scar contained in the past year (capped at 50 km), max gust and min humidity.
  - `07_train_eval.py`: logistic regression (primary), XGBoost (comparison), the wind-only rule (Baseline 2a) and "contained = safe" (Baseline 1). Cutoffs come from 2022 validation scores. Outputs `results/metrics.json`, `caught_vs_missed.png`, `headline.txt`, `predictions.csv`, `model_lr.json`.
  - `09_export_dashboard.py` + `dashboard/index.html`: the operations-center map of the 2023–2025 test scars, with ranked list, detail panel (score, uncertainty band, top 3 reasons, gust/humidity charts), and a Jan 1–8 2025 replay. Run with `make dashboard && make serve`, then open http://localhost:8000.
- **Results (test 2023–2025, 2 km label, from `results/metrics.json`):**
  - Logistic regression: caught 9 of 20 (recall 45%, 95% CI 26–66%), flagged 208 of 955 fires, 20.8 false alarms per 100 fires, PR-AUC 0.039, ROC-AUC 0.64, median lead 17 days. Flagging 208 fires at random would catch about 4.4 (one-sided binomial p = 0.017).
  - XGBoost: 6 of 20, flagged 149. Wind-only rule: 1 of 20, flagged 101. Contained = safe: 0 of 20.
  - Validation 2022: LR caught 2 of 8. 1 km sensitivity label on test: LR 4 of 11, XGBoost 1 of 11, wind-only 0 of 11.
- **Honest caveats (these go in the paper):**
  1. *The flag rate drifted.* Cutoffs were set to flag 10% (and 3% Send crew) of 2022 fires, but on 2023–2025 they flag 22% (and 12%), because scores run higher in those years. Part of the recall comes from flagging more fires. The p-value compares against random flagging at the same 22% rate, so it accounts for that.
  2. *The model mostly learns season, burn length, size and place, not wind.* The gust weight is slightly negative (−0.13 per SD), and the wind-only rule does barely better than nothing. Likely reasons: reanalysis smooths out gusts, the window is only 72 h while new fires come up to 30 days later, and a few dozen positives is not much to learn from.
  3. *PR-AUC is low (0.04 vs a 0.021 base rate).* Precision is about 4%: most flagged scars don't reignite.
  4. *Still missing:* FIRMS detections (archive not arrived), Baseline 2 (needs FIRMS), and the Lachman replay layer (step 08).
- **Problems hit, and how we fixed them:**
  1. The weather download ran at about 60 fires a minute. Switched to 4 parallel workers, with files written atomically and a 72-row check before a cached file counts.
  2. CARTO's dark basemap started asking for an API key, so we switched to Esri World Imagery (dimmed) and Esri Dark Gray, and updated `submission/references.md`.
  3. Layout bugs found in screenshots: the timeline grew and covered the safety strip, the header overflowed and hid the advisory, 115 pulsing rings cluttered the map (now only Send-crew scars in view at zoom ≥ 8), and the replay note covered the legend. All fixed. Not yet checked at a true 1920×1080 screen (the test browser was 1224×635).
- **What we learned:** a weather feature that "should" matter can fail to help once you test it. We report that instead of hiding it. And a cutoff picked on one year doesn't automatically mean the same thing in later years.
- **Team Leader support:** 

### 2026-12-12 — Dashboard reframed as a daily top-N list with a red-flag check (`src/shared.py`, `05`, `07`, `09`, `dashboard/index.html`)
- **Who:** Ansh (chose the rule: daily top-N ranking; Send crew only if top N *and* red-flag winds, gust > 40 mph or RH < 15%), with Claude Code (wrote the code, picked N = 5 as a default, ran the tests, drafted this entry; see AI_DISCLOSURE.md)
- **Why:** "top 10% of all fires ever" isn't how a crew works. A crew needs a short list *each morning*, and the danger comes when the weather turns. The new rule asks two plain questions every day: is this scar among today's highest-risk scars, and do the next 72 hours look like fire weather?
- **The rule:** every day, each scar from its containment day through C+30 is on one statewide list ranked by risk score.
  - SEND CREW = in the day's top 5 AND red-flag weather in the next 72 h.
  - RECHECK = top 5 without red flag.
  - LOWER RISK = everything else (still verify).
  - "Caught" = the scar was at SEND CREW on a day *before* the new fire started.
  - N = 5 is an assumed statewide daily recheck capacity, fixed before any daily-rule numbers were computed (N = 3 and 10 are reported too). **The team should confirm or change N**, and log it here.
- **Did:**
  - `05` now also downloads hourly gusts and humidity for days C … C+32 for every scar on the list in 2022–2025 (1,186 scars, 0 failures).
  - `07` builds the daily list and saves it (`results/daily_status.csv`), then tests the rule (`metrics.json["daily_rule"]`). It also saves the 200 bootstrap refits so Lachman can get the same uncertainty band.
  - Shared helpers (weather download, the rule, scoring, reasons) moved to `src/shared.py`, so 07, 08 and 09 use the exact same rule.
  - `09` exports each scar's 31 daily entries.
  - The dashboard now shows a chosen day:
    - a ranked list with a "TOP 5 CUT" line
    - a detail panel that spells out both checks and the result
    - a 31-day status and weather chart per scar
    - a 2023–2025 day scrubber whose bars show how many scars are at Send crew or Recheck each day
- **Results (test 2023–2025, 20 reignitions, from `results/metrics.json`):**
  - Daily rule, N = 5: a crew sent before the new fire on 6 of 20 (recall 30%, 95% CI 14–52%), median 21 days ahead. 201 of 955 scars reach Send crew at least once. On average 2.0 Send-crew scars a day statewide (max 5).
  - Random rankings with the same N and weather catch about 2.9 (500 shuffles; p = 0.034 for 6 or more by luck).
  - N = 3: 3 of 20. N = 10: 7 of 20, with about 3.6 Send-crew scars a day.
  - Validation 2022: only 1 of 8 at N = 5 (4 of 8 at N = 10).
  - The containment-day results and headline are unchanged (9 of 20).
- **Honest problems (paper must say these):**
  1. *The red-flag check barely filters anything.* 866 of 955 test scars hit "gust > 40 mph or RH < 15%" at least once in their 30 days, so "top 5 alone" also catches 6 of 20. It only removes Send-crew days, not missed fires. Low humidity is very common in California's fire season, and using OR makes the rule loose. The NWS's real red-flag criteria combine wind *and* dryness; we didn't use them because the team chose OR. Worth revisiting (e.g., AND, or a Santa Ana flag).
  2. *Validation was weak* (1 of 8), so the 6 of 20 on test may be partly luck. The 95% interval is wide.
  3. *The ranking only uses the containment-day score.* Within a scar's 30 days, its rank changes only because other scars join or leave the list. Daily FIRMS heat features (v2) would make it a real daily score.
  4. Only fires in FRAP (10+ acres) are on the list. Small fires like Lachman never compete, except in the replay.
- **Problems hit and fixed:** the daily rows lost the score column (fixed in `scar_days`). The list hid the score column when rows were long (CSS grid fix). The chart key overlapped the scrubber bars. "Burned 1 days" wording.
- **Checked:** reran 07, 08 and 09 twice: every output file identical. Predictions, model weights and the headline match the last commit exactly. The dashboard was tested in Chrome at 1224×691 (replay Jan 6 and Jan 8, daily mode May 24 2024, detail charts), with no console errors. A true 1920×1080 check is still to do.
- **What we learned:** a filter that sounds strict ("red-flag weather") can pass almost everything. Always count how often a rule fires before trusting it. And changing *how alerts are given* can change the results as much as changing the model.
- **Team Leader support:** 

### 2026-12-12 — Lachman replay, Jan 1–8 2025 (`src/08_lachman_replay.py`)
- **Who:** Ansh (asked for the replay and its three event markers), with Claude Code (found the WFIGS record, wrote the script and the dashboard wiring, drafted this entry; see AI_DISCLOSURE.md)
- **Finding Lachman:** it's not in FRAP. Searching WFIGS near the Palisades origin for Jan 1 2025 found an unnamed LA City Fire record, `2025-CALFD-000042`:
  - discovered 00:17 PT, contained 04:46 PT, 5 acres, point 0.8 km from the Palisades origin and 0.16 km from the Skull Rock trailhead
  - news reports give the same containment time (4:46 a.m.) and ~8 acres near Skull Rock
  - we use that record's point and times. Its link to Lachman is our match, not a WFIGS label (sources in `submission/references.md`; a teammate should confirm the news details directly)
- **Hand-drawn outline:** a plain circle of 8 acres (radius 102 m) around the WFIGS point, labeled "schematic" in the chart and dashboard. We chose a plain circle on purpose: drawing a realistic-looking edge would invent data.
- **What the replay says (from `results/lachman_replay.json`):**
  - Score at containment: 9.4 (band 0.6–21.9), low. The model lowers it because January and 8 acres are both "low-risk" in the training data. It's smaller than every training fire, so it's an extrapolation.
  - Daily status: RECHECK Jan 1–4 (#4 of 8–9 scars statewide, no red flag), then **SEND CREW on Jan 5, 6 and 7** (#5 of 10; the 72 h forecast from Jan 5 already includes 54 mph gusts and 6–11% humidity). Jan 8 = Palisades burning.
  - So the rule would have sent a crew **2 days before** the Palisades ignition (10:30 PT Jan 7, WFIGS).
- **Honest caveats:**
  1. *The weather did the work, not the ranking.* Lachman is only #4–5 of 8–10, because in January there are few scars statewide, so "top 5" is half the list. With N = 3 it would have stayed Lower risk/Recheck.
  2. *We use real weather as a stand-in for the forecast.* A crew on Jan 5 would have seen an NWS forecast, not what actually happened. We haven't pulled the actual NWS forecasts or warnings for Jan 5–7 yet. That's a to-do before the paper claims anything about what crews could have known.
  3. *SANTA ANA ONSET lands after ignition.* Using our existing definition (wind from 0–90° and gusts > 40 mph at the scar), the first such hour is 11:00 PT Jan 7, 30 minutes *after* the reported ignition. Offshore wind started about 21:00 Jan 6 in the same data, and gusts were 37–38 mph from 06:00, but the reanalysis smooths gusts, so it crosses 40 late. We kept the definition rather than tune it after seeing the answer.
  4. *Satellites: not checked yet.* The FIRMS archive hasn't arrived, so the replay says "satellite check pending" instead of guessing.
- **Problems hit and fixed:** the chart's event labels overlapped (ignition and onset are 30 min apart). Labels are now staggered with times, and the gust axis has headroom.
- **What we learned:** a "missing" fire can be hiding under a different name. Searching by time and place found it. And a good-looking result (crew sent 2 days early) needs its "why" checked: here it was the wind forecast, which every scar in LA got that week.
- **Team Leader support:** 

### 2026-12-12 — FIRMS satellite detections: join, model v2, dashboard layer
- **Who:** Ansh (asked for the join, the two FIRMS features and the dashboard points), with Claude Code (wrote `src/03_join_detections.py`, the v2 model and checks in `06`/`07`, the Lachman satellite check in `08`, the detection layer in `09` and the dashboard, and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  - `03` reads the three FIRMS archive zips directly. It keeps the California bounding box, drops low-confidence (`l`) and non-vegetation (`type` ≠ 0) detections, and joins the rest to every fire outline buffered 375 m, from the alarm date to C+30 (Pacific calendar days).
  - S-NPP: 7.15 M rows in the file → 1.08 M in the box → 935,159 kept. NOAA-20/21 go to a **separate** file, for sensitivity only.
  - `results/detections_summary.json` holds the counts.
- **First surprise: the satellite rarely sees anything after containment.** Only 173 of 3,891 fires (4%) have any S-NPP detection on C+1…C+30. Among labeled reignitions: 4 of 26 in train, 1 of 8 in validation, 3 of 20 in test.
- **Model v2** = v1 + count and max FRP of S-NPP detections on C+1…C+30 (as log(1 + x), because a few big fires have hundreds). It was retrained the same way (train 2014–21, cutoffs on 2022, test 2023–25). Test results, from `results/metrics.json["firms_v2"]`:
  - Logistic regression: **9 → 12 of 20 caught** (recall 45% → 60%). Precision 4.3% → 5.2%, PR-AUC 0.039 → 0.054. It flags 232 fires instead of 208.
  - Validation 2022: unchanged at 2 of 8, and PR-AUC went *down* (0.107 → 0.088). XGBoost: 6 → 6.
  - 1 km label: 4 → 5 of 11.
  - Baseline 2 (any detection + gust > 35 mph): 0 of 20; it flags only 3 fires.
- **Why the gain is mostly not real (the leakage check):**
  - The 3 extra catches are exactly the 3 test reignitions with detections.
  - For 2 of them (BAR → THOMPSON, LITTLE → PAN, both new fires on day 1), every detection is the *new fire's own heat*. A new fire that starts in or next to the scar lands inside our 375 m buffer.
  - We re-scored each reignition counting only detections from before its new fire started (same model, same cutoffs). v2 then catches **10 of 20** at 4.3% precision, the same precision as v1.
  - The one real case is PAN 2024: 4 faint night-time detections (≤ 3.5 MW) on days 10–13, two weeks before LITTLE started 0.7 km away. The same spot west of Fresno had small fires over and over that June, so it might be a recurring local heat source rather than a holdover.
  - Also, 30 days of detections aren't known on the containment day, so v2 can't be used for the daily list. The daily rule, dashboard ranking and Lachman keep the v1 score; v2 is reported for evaluation only.
- **Sensitivity check, other satellites:** the same model with NOAA-20/21 detections in place of S-NPP on the test fires also catches 12 of 20. The result doesn't depend on which satellite we use.
- **Lachman (`08`):** VIIRS saw the fire while it burned (S-NPP: 5 detections in the scar + 375 m, the first at 01:57 PT Jan 1; NOAA-20/21: 6). It saw **nothing** in the scar between containment (04:46 PT Jan 1) and the Palisades ignition (10:30 PT Jan 7), on any of the three satellites, and S-NPP saw nothing within ~20 km. The first Palisades detection in the scar is at 13:04 PT Jan 7. This matches LAFD's statement that the holdover was undetectable by infrared, and it shows our pipeline places Lachman correctly.
- **Dashboard:** `dashboard/data/detections.geojson` (S-NPP only) has 403 points on 109 of the 955 exported scars (C+0…C+30) and 802 points in the Jan 1–8 2025 Lachman/Palisades/Eaton box.
  - Detections are drawn as small warm-white points with a faint glow. The current day is brightest, and points fade over 7 days.
  - Hovering a point shows UTC + PT time, FRP, confidence and which scar.
  - The detail panel has a satellite block: detections so far, max FRP, last detection, and "none seen ≠ no heat". The daily chart has detection ticks.
  - The replay timeline has ticks for detections in the Lachman scar. The header shows the archive date instead of "PENDING".
  - Checked in Chrome at 1224×635 (replay Jan 6 and Jan 8, daily mode on PAN 2024), with no console errors.
- **Problems hit and fixed:** `01` looked for `*.csv` but FIRMS sends zips (now checks `DL_FIRE_*.zip`). A replay timeline label overlapped the event labels (moved into a hover title). A first draft of the headline called v2 an improvement before we'd checked the leakage; it was rewritten to state the leakage-checked number.
- **Not done / to do:**
  - No real California state boundary yet. The bounding box plus the 375 m join does the clipping, so detections in Nevada, Oregon or Mexico can't reach a California scar unless they're within 375 m of it. Add the Census state boundary file if we want statewide counts.
  - Copy the FIRMS product DOIs into references.
  - A daily "detections so far" feature (C+1…D−1) for a fire-day model is the leakage-free way to use FIRMS.
  - Labels were not touched (`labels.csv` is byte-identical). v1 scores and daily statuses are unchanged, and reruns of 03 and 06–09 are byte-identical.
- **What we learned:** a feature can look helpful just because it contains the answer. When a new fire starts inside the scar, "heat in the scar" *is* the new fire. Always ask "could this feature have been known before the event?" and test it by removing everything after the event.
- **Team Leader support:** 

### 2026-12-12 — Build frozen; paper numbers and FIRMS citations
- **Who:** Ansh (decided to freeze the build and asked for the numbers list and DOIs), with Claude Code (committed, looked up the DOIs, generated `results/paper_numbers.md`, drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  - Committed the last two sessions to `labels-origin-2km` as `d157f0d`: daily top-N rule, Lachman replay, FIRMS join, model v2, dashboard detections.
  - **Froze the build:** from here on, no new features or model changes. Only documentation, the paper and the video.
  - Added the exact FIRMS product DOIs to `submission/references.md`, item 11 (Version 002 / Collection 2 standard products):
    - S-NPP: VNP14IMG, 10.5067/VIIRS/VNP14IMG.002
    - NOAA-20: VJ114IMG, 10.5067/VIIRS/VJ114IMG.002
    - NOAA-21: VJ214IMG, 10.5067/VIIRS/VJ214IMG.002
  - Wrote `results/paper_numbers.md`: every number the paper and video may use, each with its source file and key. It covers:
    - the headline and baselines
    - the daily rule at N = 5, plus N = 3/10 as sensitivity
    - the FIRMS model with its leakage-checked result
    - the Lachman day-by-day statuses, events and satellite counts
    - label counts and data sizes
    - a "not yet sourced, don't use" list
- **What broke and how we fixed it:**
  1. NASA's Earthdata catalog pages refused automated reads (HTTP 403), so the DOIs came from NASA's public CMR metadata service (cmr.earthdata.nasa.gov) instead. That service's citation block for NOAA-20 repeats the S-NPP title, a catalog typo. We cite the record's own title and noted the typo in references.md.
  2. The first draft of the numbers file showed Lachman's band as 0.5–21.9, but the dashboard shows 0.6–21.9. The cause: `lachman_replay.json` stores the band already rounded to 4 decimals (0.0055), and rounding that again gives 0.5. The numbers file now takes the displayed value from the dashboard layer, which is rounded once from the unrounded band. Rule for the paper: copy numbers from `paper_numbers.md`, never re-round them.
  3. The values were pulled into `paper_numbers.md` by a one-off script, so nothing was retyped by hand.
- **What we learned:** a frozen numbers list catches mismatches (like the double-rounded band) before they reach the paper. Writing down which result to quote (the leakage-checked FIRMS number, not the raw one) keeps the video and paper consistent.
- **Team Leader support:** 

### 2026-12-12 — `src/10_paper_numbers.py` (`make numbers`)
- **Who:** Ansh (asked to make the numbers list a repo script), with Claude Code (moved the script into `src/`, added the Make target, checked the output, drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  - The one-off script that wrote `results/paper_numbers.md` is now step 10 of the pipeline, so the list can be regenerated like every other result (CLAUDE.md rule 4).
  - Added `make numbers`; `make all` now runs 01–10.
  - The script only copies and rounds values already saved by steps 2–9. It computes nothing new, so the freeze still holds.
- **Check:**
  - Run as-is, the new script wrote a file **byte-identical** to the committed `paper_numbers.md`.
  - We then changed one header sentence: it said the values came from "a one-off script" and now names `src/10_paper_numbers.py`. That is the only difference; no number changed.
  - Running it twice, including from outside the repo folder, gives the same file.
- **What broke and how we fixed it:** moving the code into a function indented the two long text blocks, which added spaces to the output (the first comparison failed on exactly those lines). They're now module-level constants, and the output matched.
- **What we learned:** "identical" is a cheap, strict test for a refactor. It caught a whitespace change we wouldn't have noticed by eye.
- **Team Leader support:** 

### 2026-12-12 — Dashboard polish for the video (no model or data changes)
- **Who:** Ansh (asked for bigger text, the replay zoom, the Send-crew pulse and a cursor-following readout), with Claude Code (made the changes in `dashboard/index.html`, checked them at 1920×1080 and 1440×900, drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  1. **Text about 25% bigger** everywhere: every CSS font size and the timeline's SVG labels. The side panels, top bar, timeline and charts were widened to match: left list 340 → 420 px, detail panel 390 → 480 px, top bar 44 → 54 px, timeline 96 → 118 px.
  2. **Replay opens centered on the Lachman scar at zoom 14**, both on load and whenever LACHMAN REPLAY is chosen.
  3. **Slow radar pulse on every scar at SEND CREW that day**: two rings, 4-second period, at every zoom level. There are at most 5 a day statewide, so it's never noisy. With "reduce motion" turned on, it becomes one still ring.
  4. **The LAT/LON readout follows the cursor**: it sits below-right of the pointer, flips near the edges, stays inside the map, updates while the map pans or zooms, and hides when the cursor leaves the map.
- **Checked:**
  - Real 1920×1080 screenshots with headless Chrome. The browser window on this laptop can't be resized that large, so this is the first true 1080p check.
  - 1440×900 for laptops.
  - Live behavior in Chrome: zoom 14 on Lachman, pulses in both modes, the readout's coordinates and position. No console errors.
- **What broke and how we fixed it:**
  - *Found at 1920×1080, before any change:* the top bar overflowed and cut off "ADVISORY ONLY — DECISIONS BY FIRE AGENCY". Bigger text would have made it worse. Now the advisory, name, date and counts never shrink, and the freshness text shrinks first (with "…"). The freshness text was also shortened to "FIRMS S-NPP THRU 2025-12-30 · BUILT … UTC · … PT", and the mode chip is hidden because the lit timeline button already shows the mode. All of it now fits at 1920.
  - The safety strip was cut at the right edge. "Public perimeter, weather and satellite data only" was shortened to "public data only", and laptops get slightly smaller strip text. Every safety line now shows at both sizes.
  - On a laptop, the replay note covered the map attribution. It now sits above it.
  - The first readout test showed a state-level position after the map had zoomed in, a stale value from before the zoom. It's now recomputed on every map move. On a narrow map the readout could also flip off the left edge, so it's now kept inside the map.
- **What we learned:** check the real video size, not just "a big window". The 1080p screenshot found a cut-off safety line that every smaller test had hidden (at smaller widths that part of the bar is hidden on purpose).
- **Team Leader support:** 

### 2026-12-12 — First drafts of the paper and video script
- **Who:** Ansh (asked for the drafts), with Claude (Anthropic) (drafted both files). Claude Code checked the drafts' numbers against `results/paper_numbers.md`, committed them and drafted this entry. See AI_DISCLOSURE.md.
- **What we did:**
  - `submission/paper.md`, draft v1. It follows the challenge sections: Summary, Objective, Solution, Safety, Learning Achievements, Next Steps, References.
    - It was written from `results/paper_numbers.md`, this log, CLAUDE.md and `submission/references.md`.
    - Anything the team still has to fill in or confirm is in [BRACKETS]: names, schools, links, roles, each member's "what I learned", acknowledgements, the full SI disclosure table, and the four figure files.
  - `submission/video_script.md`: seven timed sections (target 3:50, hard max 4:00) and a shot list. The part that isn't in the PDF is the team on camera hand-checking one reignition pair (0:55–1:15).
  - Added references 13–16 to `submission/references.md`:
    - 13: NBC LA, the LAFD infrared quote
    - 14: Fox News, the Palisades deaths and structures count
    - 15: LA Times via AOL, Oakland 1991 and the Lachman mop-up
    - 16: Scholten & Veraverbeke, Alaska overwintering fires (our novelty gap)
  - No code, model or data changed (the build is still frozen).
- **Checked against `results/paper_numbers.md`.** These match:
  - the headline: 9 of 20, 208 of 955 flagged, CI 26–66%, 17-day lead, 4.4 by chance, p = 0.017
  - XGBoost 6 of 20 · 149; wind-only 1 of 20 · 101
  - the 1 km label: 4 of 11
  - the daily rule: 6 of 20, 2.0 a day, 2.9 random, p = 0.034, 866 of 955 meet the red-flag rule
  - the FIRMS result: 12 raw, 10 leakage-checked, only 1 of 20 with heat before the new fire
  - label and data counts: 54 / 26 / 8 / 20, 2,233 train, 3,891 fires, 112,210 WFIGS records, 935,159 detections, 46 dropped pairs
  - every row of the Lachman day table, the satellite counts, and the Palisades ignition at 10:30 PT
- **Problems found in the drafts (all four fixed the same day; see below):**
  1. **Video, section 2 on-screen text:** "0 SATELLITE DETECTIONS · JAN 1 → JAN 7" is wrong. S-NPP saw 5 detections while Lachman burned on Jan 1, and 9 after the Palisades ignition on Jan 7. Zero is only for the window from containment to ignition. The voice-over says it correctly; the caption needs to say "CONTAINMENT → PALISADES IGNITION".
  2. **Video, section 5:** "humidity under 11 percent" on Jan 5 is wrong. The value is 11% on Jan 5 and 6% on Jan 6–7.
  3. **Video sections 5 and 6, and the paper's Summary ("a 53 mph wind forecast"):** the weather is observed reanalysis standing in for a forecast, not an archived forecast. Section 5.3 of the paper already says so; the Summary and the voice-over should say "winds" or "the weather that came", not "forecast".
  4. **Paper, section 5.4 item 2:** "removed 18 of the 28 suspicious big-fire matches" is the count from the 1 km origin rule. With the final 2 km label it is 14 removed, 7 kept and 7 dropped for lack of an origin (see the label-change entries above). Use the 2 km numbers, or say which rule the 18 comes from.
- **What we learned:** a numbers file is only useful if the draft is checked back against it. Most numbers were copied exactly. The slips were in captions and wording ("forecast", "under 11", "Jan 1 → Jan 7") that change what a number means without changing the number itself.
- **Team Leader support:** 
- **Fixes (Ansh chose the wording; Claude Code made the edits):**
  1. The caption now reads "0 DETECTIONS IN SCAR · CONTAINMENT → IGNITION".
  2. The voice-over now gives humidity as 11% on Jan 5, falling to 6% on Jan 6–7.
  3. The paper's Summary now says "53 mph gusts (observed weather standing in for the forecast)". The video's section 5 now says "the weather data shows…". Section 6 of the video never used "forecast", so it needed no change.
  4. Paper section 5.4 now says 14 of the 28 matches were removed under the final 2 km rule, and that 7 more were dropped for having no reliable origin.

### 2026-12-12 — Dashboard visual fixes for the video (no model or data changes)
- **Who:** Ansh (listed the six fixes), with Claude Code (made them in `dashboard/index.html`, checked them at 1920×1080, at 1440×900 and in Chrome, and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  1. **A brighter basemap.** The satellite layer is dimmed much less (brightness 0.42 → 0.78), so terrain, streets and the coastline are readable. Replay now opens at zoom 13 with the Lachman scar left of and above center (`REPLAY_SHIFT`), so Pacific Palisades and the coast are in frame.
  2. **The Lachman scar stands out.** It is drawn as a bright 3 px outlined circle: amber at RECHECK, red at SEND CREW, light gray once Palisades is burning. At SEND CREW it gets large pulse rings, 3.5× the scar's width on screen: 46 px at zoom 13, 91 px at 14 and 179 px at 15. At zoom 12 there is a 40 px minimum so the rings stay visible.
  3. **A callout card on the map** in replay, joined to the scar by a leader line. It shows the status, C+day and date, the next-72 h gust and min RH, and the VIIRS count. It updates as you scrub. The card picks whichever corner around the scar keeps it inside the map and clear of the legend and the text bar.
  4. **A bigger daily chart** in the detail panel: 140 → 210 px tall, 2.5 px lines, full-color status strip, a y-axis with labels (STATUS, 60 MPH, 40, 100% RH, 15%) and larger C+day labels.
  5. **Presentation mode (press P):**
     - The top bar, list, detail panel and timeline are scaled to 125%.
     - Search and the status filter buttons are hidden; the filter resets to ALL so a hidden filter can't change the list.
     - The map itself is not scaled.
     - Press P again to leave.
  6. **The replay text bar** is now solid and docked to the bottom of the map. The map attribution moves up above it, so they never overlap.
- **Wording fix found on the way:** the replay text said "VIIRS IN SCAR SINCE CONTAINMENT", but it only counted detections before the Palisades ignition. On Jan 7–8 that read 0 while S-NPP had already seen the new fire in the scar. It now says "CONTAINMENT → IGNITION: 0" and, from Jan 7, "AFTER IGNITION: 3" (Jan 7) or "9" (Jan 8). These are the same counts as `paper_numbers.md`; no number changed.
- **Checked:**
  - 1920×1080 headless screenshots of replay Jan 5, 6 and 7, of daily mode (Jan 5 2025 with FRANKLIN selected) and of presentation mode.
  - 1440×900 for laptops.
  - In Chrome: basemap readability, ring sizes at zooms 12–15, the callout text for every replay day, and P toggles in both modes.
  - No console errors on load, while scrubbing Jan 1–8, on mode switches or on P toggles. `node --check` passes.
- **What broke and how we fixed it:**
  - In a narrow window, the callout card slid under the map legend. It now chooses its corner, and if no corner fits completely, it takes the one with the least overlap.
  - Pressing P during the opening fly-in left the map zoomed out at state level. `map.stop()` starts its own zoom back to where the flight was, which overrode our recenter. Leaflet's `setView` already cancels a running flight, so we removed `stop()`.
  - A test that sent the P key to the page itself, not to an element, crashed the key handler (`closest` is not a function). Real key presses always come from an element, but the handler now checks first.
  - Headless Chrome doesn't finish loading map tiles at zoom 13, so the basemap was checked in a real Chrome window.
- **What we learned:** test the order of events, not just the end state. The P-key bug only showed up when the key came while the map was still flying.
- **Not changed:** the hourly weather chart (not on the list). Presentation mode is meant for the 1920×1080 recording; on a small laptop window it leaves the map narrow.
- **Team Leader support:** 

### 2026-12-12 — Dashboard redesign: "Ember Ops" (visual and layout only)
- **Who:** Ansh (wrote the Ember Ops spec in CLAUDE.md and picked the 4 reference images in `design/inspiration/`), with Claude Code (rebuilt the UI in `dashboard/index.html`, checked it and drafted this entry; see AI_DISCLOSURE.md)
- **Rollback point:** the previous dashboard is tagged `dashboard-v1` (commit 397b12a). The spec and reference images were committed separately in 556e5ca.
- **What we did:**
  - **Map as the hero.** The map now fills the whole screen. Every panel floats over it with a 16 px inset:
    - top bar
    - 4 KPI tiles
    - ranked list on the left
    - scar detail on the right
    - square map controls
    - legend card
    - timeline
  - **New style.** Dark, mostly opaque panels with a 12 px radius; one orange "ember" accent; big light numerals (Inter Tight); IDs and timestamps in JetBrains Mono; hatched bars.
  - **KPI tiles.** Scars monitored, Send crew today, Recheck, VIIRS detections · 24H. Each is counted from `dashboard/data/` for the selected day and counts up once.
  - **Ranked list rows.** Each row has the ID, a status chip, a C+0 … C+30 progress line with today's dot, the rank and score, and a small meta line. An ember line marks "TOP 5 · CREW CAPACITY".
  - **Detail panel:**
    - the score with its 10th–90th percentile band as a hatched bar
    - a 2×2 weather grid (gust, min RH, wind-from dial, VIIRS)
    - the top-3 "why" reasons with bars
    - the recolored daily chart
  - **Timeline.**
    - Daily mode shows a density waveform of Send-crew and Recheck scars per day.
    - Replay shows per-day ticks.
    - Both have a NOW marker and orange pins for CONTAINED, SANTA ANA ONSET and PALISADES IGNITION.
  - **Callout card.** It now has an L-shaped orange corner and an alert icon, and it also appears on the selected scar in daily mode.
- **Kept exactly as before:**
  - data loading, the daily rule, replay logic, the P key and the safety-strip text
  - Apart from two layout lines, the logic functions match `dashboard-v1` byte for byte: P now also re-measures the open map area, and daily mode fits California into the space between the panels.
  - `diff -w` shows the safety text is identical.
  - No new numbers; everything shown comes from `dashboard/data/`.
- **Things to know when presenting:**
  - The wind-from dial shows a real direction only for Lachman, because hourly wind direction is only stored for the case study (taken at the hour of the peak gust in the next 72 h). Other scars say "NO HOURLY DIRECTION" rather than guess.
  - "VIIRS DETECTIONS · 24H" means S-NPP detections on that Pacific-time day. In replay that's the replay area; in daily mode it's the listed scars + 375 m.
- **Checked:**
  - Headless screenshots at 1920×1080 and 1440×900 for replay Jan 5, 6 and 7, daily mode (with and without a selected scar) and presentation mode.
  - Real Chrome: load, replay stepping, P on and off, switching modes, stepping in daily mode, selecting a scar, and the layer and basemap buttons.
  - No console errors anywhere. `node --check` passes.
  - Every safety line is visible at both target sizes.
- **What broke and how we fixed it:**
  - At 1440×900 the KPI tiles shrank, so their labels wrapped and captions were cut off. Fixed with a set tile width, single-line labels and shorter captions.
  - The detail header ("NEAREST SCAR") overflowed at 1440. It now wraps.
  - On Jan 7 at 1440 the callout line "VIIRS 0 BEFORE IGNITION · 3 AFTER" ran under the right panel. It now has its own line.
  - In a window smaller than 1440 wide, the safety strip was cut off on the right, which hid "NO PERSONAL DATA · PUBLIC DATA ONLY". Below 1420 px it now wraps to two lines, and the timeline moves up to make room.
- **What we learned:** a floating layout has no fixed map area, so anything placed "on the map" has to measure which space is still open. That includes the replay framing, California's fit and the callout's corner. Hard-coded offsets broke as soon as the screen size changed.
- UI style inspired by public design shots on Dribbble; no assets copied.
- **Team Leader support:** 

### 2026-12-12 — Ember Ops cleanup (visual only)
- **Who:** Ansh (listed the five fixes), with Claude Code (made them in `dashboard/index.html`, checked them and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  1. **More of the list fits.** The daily-rule explanation moved from the top of the left list to an ⓘ button next to the list title (hover, focus or click; Esc closes). The header and rows are a little tighter. At 1920×1080, 7 full rows plus the TOP 5 line now fit (it was about 5½).
  2. **The detail panel fits without scrolling.** The model description ("relative risk index … not a probability", plus the Lachman extrapolation note) moved behind an ⓘ next to RISK SCORE. Section spacing and the weather tiles are tighter. At 1920×1080 the whole WHY THIS SCORE section shows without scrolling, with the top of the daily chart below it.
  3. **Timeline pins no longer overlap.** PALISADES IGNITION (01/07 10:30 PT) and SANTA ANA ONSET (11:00 PT) are only 30 minutes apart. Each label now takes the lower level unless it would overlap a label already there, in which case it goes up a level. A leader line runs from each label to a dot at its exact time on the axis, and the upper leader steps 3 px aside so the two lines stay separate.
  4. **Replay text bar removed.** Everything it said is already on screen: status, C+day, gust, RH and VIIRS before/after ignition are on the map callout, and the rank is in the list and the detail panel. Its row now gives the pins room.
  5. **Send-crew pulse rings are about 30% brighter** (ring and glow opacity ×1.3).
- **Not changed:** data, the daily rule, replay logic, the P key and the safety-strip text (diff checked). No new numbers.
- **Checked:**
  - Headless screenshots at 1920×1080 for replay Jan 6 and Jan 7: 0 console lines.
  - Real Chrome:
    - both ⓘ popovers on hover, keyboard focus and Esc, and the popover closing when the panel redraws
    - P on and off
    - the timeline header coming back in daily mode
    - the rings showing over the satellite basemap
  - No console errors. `node --check` passes.
- **What we learned:** when two events are close in time, give each label its own level and its own leader line. Otherwise the labels read as one blob.
- **Follow-up (Ansh):** "Not a probability" is back on screen without opening the ⓘ: the label now reads RISK SCORE · RANK, NOT A PROBABILITY. Checked at 1440×900 and 1920×1080; it fits on one line.
- **Team Leader support:** 

### 2026-12-12 — v3: the dashboard becomes a multi-view app
- **Who:** Ansh (wrote the v3 spec in CLAUDE.md and design/DESIGN_V3.md), with Claude Code (restructured `dashboard/index.html`, extended `src/09_export_dashboard.py`, checked the result and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  - Tagged the single-page version `dashboard-v2` so we can roll back, then committed the v3 spec.
  - Split the crowded single page into six views behind a left sidebar (240 px, collapses to 72 px). The URL hash picks the view, so the video can open one directly: `#overview`, `#map`, `#scars`, `#lachman`, `#results`, `#data`.
    1. **Overview:** 4 KPI tiles, a statewide map card, today's top-5 crew list, Send-crew scars per day (2023–2025) and satellite detections for the last 7 days.
    2. **Live Map:** full-screen map, a slim list rail that collapses, and the timeline. The detail drawer is closed by default and slides in when a scar is picked (× or Esc closes it).
    3. **Scars:** the full ranked table for the day, with the status filters and search. Clicking a row opens that scar on the Live Map.
    4. **Case Study: Lachman:** title strip "CASE STUDY · NEVER TRAINED OR TESTED ON", the map at zoom 13 with the callout, a large Jan 1→8 day stepper with the event pins, and a column: what happened / what ZombieWatch said / what satellites saw (0).
    5. **Model & Results:** headline, caught-vs-missed chart, daily rule, leakage-checked satellite result and an "Honest limits" card.
    6. **Data & Safety:** pipeline diagram, data sources with counts, the six safety rules and the SI-use note.
  - New fonts: Satoshi (Fontshare) for display, Geist for UI, IBM Plex Sans for body text, and Geist Mono for IDs and times. All fall back to system-ui.
  - **No typed numbers on Results or Data.** `09` now copies the needed values from `results/metrics.json` and the step summaries into `meta.json` (`results` and `data_counts`). The page reads them from there. Re-running 09 left `scars.geojson` and `detections.geojson` byte-identical; only `meta.json` changed.
  - The dashboard now opens on the last containment day in the export (Nov 17 2025, 14 scars), not Dec 31: fires contained after Dec 1 2025 are not exported, so lists after Nov 17 only shrink.
- **Not changed:** the daily rule, scoring, replay logic, the P key (it now also collapses the sidebar) and the safety-strip text (diff checked). The strip and the "ADVISORY ONLY" box show on every view.
- **Dropped:** the hourly wind chart in the Lachman panel. The case column gives the same facts in words, and the hourly data still drives the wind-direction dial on the Live Map.
- **What broke and how we fixed it:**
  - The pipeline figure the spec points to (`submission/figures/architecture.png`) doesn't exist yet. The diagram is drawn in HTML from the paper's Figure 1 description instead.
  - At 1440×900 the Overview cards ran into each other. Spacing is tighter on short screens, and the page scrolls instead of overlapping.
  - The PALISADES IGNITION and SANTA ANA ONSET pins overlapped once the case-study stepper got bigger. Pins can now use three levels.
  - With the sidebar collapsed on a short window, the vertical "ADVISORY ONLY" text ran off the bottom. It now wraps into a second column.
  - Headless screenshots showed the KPIs mid-count-up. Real Chrome showed the right values (14/0/5/0); a timer now also writes the final value.
- **Checked:**
  - Headless screenshots of every view at 1920×1080 and 1440×900 (Overview, Live Map with and without the drawer, Scars, Lachman Jan 5–7, Results, Data, P mode): 0 console lines. Every safety line visible.
  - Real Chrome: routing, drawer open/close, rail and sidebar collapse, popovers, table row → map, P mode, fonts loaded. No console errors.
- **What we learned:** one page can't be a monitor, a report and a video set at once. Giving each job its own view made every screen calmer, and putting the results in `meta.json` means the app can't show a number the scripts didn't produce.
- **Team Leader support:** 

### 2026-12-12 — v3 polish: opening day, scar dots, satellite overview map
- **Who:** Ansh (asked for the four changes), with Claude Code (made them in `dashboard/index.html` and `src/09_export_dashboard.py`, checked them and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  1. **Opening day chosen in code.** `09` now reads `results/daily_status.csv` and picks the 2023–2025 test-period day with the most Send-crew scars, the latest if several tie. It writes that day to `meta.json` (`default_day`). Overview, Live Map and Scars all open on it: **Sep 7 2025, 5 Send crew of 77 scars**. Five is the most any day can have (crew capacity N = 5), and 189 days reach it, so "latest if tied" is what decides.
  2. **Scars as glowing dots when zoomed out.** On both maps a scar is drawn as a dot (about 10 px Send crew, 7 px Recheck, 5 px Lower risk, each with a soft glow) below zoom 9, or whenever it is under 16 px wide on screen. Zoomed in, it switches back to its outline. Before, most scars were too small to see at state zoom. Lachman keeps its schematic outline at every zoom. Dots have a larger invisible click target, and the legend shows both forms.
  3. **Overview map** uses the same dimmed satellite imagery as the Live Map, with a soft edge vignette, and fits all of California.
  4. **Lower-right Overview card.** The rule: if the "satellite detections, last 7 days" card is mostly zeros (4 or more of 7 days) on the opening day, the page shows "Scars by days since containment" (C+0…C+30, stacked by status) instead. The check runs in code. On Sep 7 2025 only 2 of the 7 days are zero (22 detections in all), so the satellite card stays. The histogram was tested by forcing it on in the test harness.
- **Not changed:** the daily rule, scores, statuses, replay logic, P mode and the safety-strip text. Re-running 09 left `scars.geojson` and `detections.geojson` byte-identical; only `meta.json` gained `default_day`.
- **What broke and how we fixed it:**
  - In P mode at 1920×1080 the Case Study column ran past the bottom: the last lines of "What satellites saw" were hidden. This was already true in the last commit. The column now gets 64 px more width in P mode, and the map controls and title strip move over with it. At 1440×900 in P mode it still scrolls.
  - The satellite Overview map showed faint straight lines: tile seams from fractional zoom. Dimming the whole tile pane once (not each tile) and using whole zoom levels removed them. Overlapping the tiles by 1 px made them brighter, so we dropped that.
  - Headless Chrome froze CSS transitions, so P-mode screenshots showed the sidebar still 240 px wide. Turning transitions off in the test harness only gave the real 72 px layout.
- **Checked:** headless screenshots at 1920×1080 of Overview, Live Map (zoomed out, zoomed in on a scar with the drawer), Scars, Case Study Jan 5–7, Results, Data, and P mode on Case Study and Overview: 0 console lines, every safety line visible. `node --check` passes.
- **What we learned:** a 10-acre scar is under one pixel at state zoom. A minimum on-screen size is what makes the statewide map readable. Picking the opening day with a stated rule in the export script also means we can say why the app opens on the day it does.
- **Team Leader support:** 

### 2026-12-12 — Bug: a stale cached meta.json broke the dashboard
- **Who:** Ansh (found and reported the bug), with Claude Code (fixed `dashboard/index.html`, tested it and drafted this entry; see AI_DISCLOSURE.md)
- **What broke:** the browser kept an old cached `meta.json` from before `default_day` existed. The page read `m.default_day.day`, threw "Cannot read properties of undefined (reading 'day')", and stopped loading. Overview showed "Data not loaded", and the Live Map showed day 0, which displays as JAN 01 1970.
- **How we fixed it:**
  1. **No stale data files.** Every file in `dashboard/data/` is now fetched with `cache: "no-store"`. `meta.json` gets a new `?v=` on every load. The other three files get `?v=<meta.generated_utc>`, so they always match the `meta.json` in use.
  2. **A fallback, not a crash.** If `default_day` is missing, the page opens on the latest day in the daily data (the last day any scar is on the list) and logs a console warning to re-run `09`. If `meta.json` has no `period`, it is taken from the scars too. If the Results or Data block is missing, only that view shows a "re-run make dashboard" note.
  3. **Never 1970.** Nothing renders until every file has loaded and the opening day is set, so an empty day 0 can no longer reach the screen.
- **How we tested it:** on a separate copy of the site, one headless Chrome profile across three loads:
  - (1) current `meta.json` → Sep 7 2025, 77 scars.
  - (2) the server switched to the `meta.json` from commit 4d1b288 (no `default_day`) → every view (Overview, Live Map, Scars, Case Study, Results) rendered on Dec 17 2025, the latest listed day (1 scar on the list). No "1970", no "Data not loaded". The only console output is the intended warning.
  - Same old file with the previous commit's page → the original TypeError, so the test does reproduce the bug.
  - (3) current `meta.json` back → Sep 7 again, so nothing was served stale.
  - The server log shows every data request from the new page carrying `?v=`.
  - All six views with the current data: 0 console lines. `node --check` passes.
- **What we learned:** a static page and its data files can come from different builds when the browser caches one and not the other. The data needs a version in its URL, and the page must handle an older file without crashing.
- **Team Leader support:** 

### 2026-12-12 — One status tag everywhere; the fallback day follows 09's rule
- **Who:** Ansh (asked for both changes and specified the tag), with Claude Code (made them in `dashboard/index.html`, checked them and drafted this entry; see AI_DISCLOSURE.md)
- **What we did:**
  1. **Fallback opening day = 09's rule.** If `meta.json` has no `default_day`, the page now works out the opening day the same way `09` does: the test-period day with the most Send-crew scars, latest if tied. It uses the scars' daily statuses. It falls back to the latest listed day only if no day has any Send crew. Before, it opened on the latest listed day, which had just 1 scar. Tested with the old `meta.json` from commit 4d1b288: the page picked **2025-09-07 (5 Send crew)**, the same day `09` writes. With the current `meta.json` it also opens on 2025-09-07.
  2. **One status tag instead of the rounded pills.** The tag is a 3-bar level meter: three 3×10 px bars with 2 px gaps. Send crew fills 3 bars, Recheck 2, Lower risk 1, and the rest are 15% white. It is followed by the label in Geist Mono 11 px uppercase (letter-spacing 0.08em), all in the status color. There is no pill shape, border or dot, and the corner radius is 1 px. One helper (`levelTag`) draws it in the Overview crew list, the Live Map rail, the Scars table, the drawer, the Case Study column and the map legend. Send-crew rows in the crew list, rail and table also get a 2 px ember left edge and a 4% red tint.
- **Why:** the pills glowed and competed with the numbers. The meter shows the level in shape as well as color, so it does not rely on color alone, and it stays readable in Geist Mono at 11 px.
- **Not changed:** statuses, the daily rule, scores and the safety text.
- **Checked:** headless screenshots at 1920×1080 of Overview, Live Map (with the drawer for a Send-crew and a Lower-risk scar), Scars, Case Study Jan 3 and Jan 6, Results, Data and P mode: 0 console lines. Enlarged crops confirm 3/2/1 filled bars. `node --check` passes.
- **Team Leader support:** 

### 2026-12-12 — Send-crew rows: left edge only; simpler legend
- **Who:** Ansh (asked for both tweaks), with Claude Code (made them in `dashboard/index.html`, checked them and drafted this entry; see AI_DISCLOSURE.md)
- **What broke and how we fixed it:** in the Overview crew list, Send-crew rows looked boxed in ember. The 2 px left edge was an inset shadow on a row with 8 px rounded corners. The shadow curved around the corners and joined the row's bottom line, so it read as a box. The edge is now a straight 2 px bar of its own, and Send-crew rows have square corners. Only the left edge and the 4% red tint are left. The Live Map rail uses the same bar. The Scars table's square cells never showed the problem.
- **Legend:** each status row is now just the map dot and the level tag. The outline swatch is gone; the "dot zoomed out · outline zoomed in" note still explains the switch.
- **Checked:** headless screenshots at 1920×1080 of Overview, Live Map (with and without the drawer), Scars, Case Study, Results and Data: 0 console lines. Enlarged crops of the crew list, rail and legend. `node --check` passes.
- **What we learned:** an inset shadow on a rounded box follows the curve. For a straight accent edge, draw it as its own element.
- **Team Leader support:** 

### 2026-12-12 — Final copy cleanup: words a judge understands on first read
- **Who:** Ansh (wrote the list of changes), with Claude Code (applied them in `dashboard/index.html`, `submission/paper.md` and `submission/video_script.md`, checked the views and drafted this entry; see AI_DISCLOSURE.md)
- **What we did (text only, no data, logic or layout changes):**
  - **"Red flag" → "fire weather"** everywhere in the app, the paper and the video script. Our rule (gust > 40 mph or humidity < 15%) is not an NWS Red Flag Warning, so the old name overclaimed. The rule's ⓘ now says "Our fire-weather check, not an official NWS warning." The paper says the same where it defines the rule. The paper still names the real NWS Red Flag Warnings once, as future work.
  - **"C+N" → "Day N",** defined once in the map legend ("Day = days since containment"). Weather reads "gust 24 mph · RH 9%" instead of "G24 MPH · RH9%".
  - **Fire names without hash suffixes** (INC-2025-PANOCHE-FA3F → INC-2025-PANOCHE). The suffix is removed only when it matches that scar's own record ID. The full ID shows on hover.
  - **Developer wording removed:** "copied from results/ by src/09", "COUNTS FROM results/ SUMMARIES" (now "ALL PUBLIC, ALL FREE"), "v2 as first scored" (now "With satellite heat, before the leakage check"), and the UTC times next to PT.
  - **One-sentence intros** on Overview, Scars, Results and the Case Study subheader ("Jan 1–8, 2025 · Santa Monica Mountains"). The Results paragraph is now "Caught 9 of 20 reignitions on fires it never saw, a median of 17 days early. Doing nothing catches 0; random guessing about 4.4." Every number in it is still read from `meta.json`. The Case Study satellite text says no heat was detected by the 3 satellites checked (S-NPP, NOAA-20, NOAA-21). It is worded that way only while the data shows 0 for all three; otherwise it states the counts.
  - **KPI labels:** "SATELLITE HEAT · TODAY", "TOP 5 = DAILY CREW CAPACITY". The sparkline caption is "AVG 2 PER DAY · 2023–2025": the average, 1.98, rounded. The exact 1.98 is still on Model & Results.
  - **Honest limits:** "it does not predict" → "it can't promise a scar will reignite".
- **What broke and how we fixed it:** "FIRE WEATHER" is longer than "RED FLAG", so the Live Map list's third line cut off the gust and humidity. The line now puts the weather before the containment date, which is also in the drawer, and the full line shows on hover.
- **Not changed:** every number, status, the daily rule and the safety strip. "Advisory only" no longer repeats in the Overview intro, but it is still in the sidebar box and the safety strip on every view.
- **Checked:** headless screenshots at 1920×1080 of Overview, Live Map (with the drawer for a Send-crew and a Lower-risk scar), Scars, Case Study Jan 6 and Jan 8, Results, Data and P mode: 0 console lines. `node --check` passes.
- **What we learned:** borrowing an official term ("Red Flag") for our own rule makes it sound more authoritative than it is. Naming it plainly is more honest, and easier for a judge to follow.
- **Team Leader support:** 

### 2026-12-12 — Dashboard: telling apart scars with the same name
- **Who:** Ansh (asked for the change and checked it), Claude Code (wrote and tested the code).
- **What we did:** short fire names made some list entries look identical. For example, two different fires named BAXTER were both on the list on 2025-06-15. Now, when two scars on screen share a name, each one also shows its containment date ("INC-2025-BAXTER · JUN 04" and "INC-2025-BAXTER · MAY 16"). The date is only added where two names actually clash, so most rows stay short. "On screen" means that day's list, plus the selected scar and any search results. If two scars ever had the same name *and* the same containment date, the full ID would show instead. A check of the data found this never happens: 466 daily lists have a shared name, 0 have the same name and the same date. The full ID still shows on hover.
- **What broke and how we fixed it:** in the narrow Live Map list, the longer name was cut off at the end, which hid the date, the one part that tells the two scars apart. The name now shortens first and the date always stays visible ("INC-2025-BAX… · JUN 04").
- **Checked:** `node --check` passes. Headless screenshots at 1920×1080 of every view: 0 console lines. BAXTER checked on 2025-06-15 in Live Map (list, drawer and callout) and in a Scars search.
- **What we learned:** shortening labels makes them easier to read, but it can remove the very detail that tells two things apart. Any change like that needs a check for clashes.
- **Team Leader support:** 

### 2026-12-12 — Dashboard: phone layout (≤ 768 px)
- **Who:** Ansh (set the layout rules and checked them), Claude Code (wrote and tested the code).
- **What we did:** the live site now works on phones. The layout changes only on screens 768 px wide or less; every number and every word is the same.
  - **Top bar and menu:** the sidebar becomes a top bar with the ZOMBIEWATCH wordmark and a MENU button. The menu opens a sheet with the six views, the data date and "Advisory only — decisions by fire agency". The safety strip stays at the bottom of every view, wrapped as one paragraph.
  - **One column:** every card is full width, and the four Overview numbers are a 2×2 grid.
  - **Maps:** the Overview, Live Map and Case Study maps are 55% of the screen height. On Live Map, the timeline, the scar detail, the ranked list and the legend come below the map instead of floating on top of it. On Case Study, the title is above the map and the day stepper and the "what happened" column are below it.
  - **Scars:** the table becomes stacked rows: rank, name and score, then the status tag, then "Day N · gust · RH".
  - **Wide pieces scroll sideways:** the timeline and the results bar chart scroll sideways instead of shrinking their text; the timeline keeps the selected day in the middle.
  - **Laptop only:** presentation mode (P) is hidden on phones, because it is for the laptop and the video.
- **What broke and how we fixed it:**
  - Headless Chrome will not open a window narrower than 500 px, so the first "375 px" screenshots were really 500 px. We now load the page inside a frame of the exact phone size.
  - The map's callout card ran off the right edge of the narrow map. On phones the selected scar is now framed in the left part of the map, and the card is narrower and wraps.
  - On Case Study, the three event labels needed three levels of height at 600 px, so two labels overlapped. The day strip is now 740 px wide (it scrolls), and the labels fit on two levels. A script checked every label box for overlaps at both phone sizes and at 1920.
  - Tapping a row in the list opened the detail above the list, and the browser kept the row on screen, so the map scrolled away. The view now jumps back to the map with the detail just below it.
  - Comparing the laptop screenshots before and after showed the map framed up to 6 px differently on some runs. This was an old timing issue: the map was sometimes framed before the safety strip was measured. The strip is now measured just before framing, so the map is framed the same way every time.
  - The 7-day satellite chart and the results bar chart had tiny text on phones, because they were drawn at laptop size and then shrunk. The 7-day chart is now drawn at the phone's real width, and the bar chart scrolls sideways.
- **Checked:**
  - Every view at 375×812 and 390×844, scrolled top to bottom, with the menu open, a scar selected, and a search: 0 console lines.
  - The menu closes after you pick a view.
  - Crossing 768 px in both directions moves the map to the right place and keeps the selected scar.
  - 1920×1080 and 1440×900 compared pixel by pixel with the previous version: the same apart from animations, tiles still loading, the map framing noted above and a 2-pixel antialiasing difference on one chip.
  - `node --check` passes.
- **What we learned:** a "layout only" change can still touch the code that measures the screen. The map framing and callout placement assumed panels float over the map, so they had to learn that on phones the panels sit below it. Comparing old and new screenshots pixel by pixel also turned up an older timing issue.
- **Team Leader support:** 

### 2026-12-12 — Dashboard: advisory tag and a one-line safety strip on phones
- **Who:** Ansh (asked for the change and checked it), Claude Code (wrote and tested the code).
- **What we did (phones only, ≤ 768 px):**
  - **Advisory tag:** a small "ADVISORY ONLY" tag now sits in the top bar next to the wordmark, so the advisory line is on screen in every view again. Before, on phones it was only inside the menu.
  - **Safety strip:** it now starts as one line, "NOT FOR EVACUATION DECISIONS · ADVISORY ONLY · tap for details". A tap shows the full, unchanged safety text, followed by "tap to close". It also works with the keyboard (it is a button with `aria-expanded`). Folded, the strip is 30 px tall instead of 87 px, so the views get more room.
- **What broke and how we fixed it:** the summary line did not fit on one line in the strip's monospace font: it needs about 397 px, and a 375 px phone has 351. We measured several fonts in the browser. The line now uses the UI font at 10.5 px, slightly smaller on narrower screens. It fits on one line at 360, 375 and 390 px.
- **Checked:**
  - Every view at 375×812 and 390×844: 0 console lines.
  - The strip opens on a tap and closes on a second tap, and `aria-expanded` follows.
  - The tag sits clear of the menu button.
  - 1920×1080 and 1440×900 compared pixel by pixel with the previous commit: only animations differ (the number count-up and the map's pulse rings), plus the same 2-pixel antialiasing difference on one chip.
  - `node --check` passes.
- **What we learned:** shortening a safety message for a small screen works only if the full text is one tap away and the most important limits are still in the short version.
- **Team Leader support:** 

### 2026-12-12 — Paper figures captured from the live site
- **Who:** Ansh (picked the views and the settings), Claude Code (wrote the capture script, took and checked the shots).
- **What we did:** we captured six figures from the live site (zombiewatch-dashboard.vercel.app). It serves exactly the same `index.html` and data as the repo: the build time is the same and the default day is Sep 7 2025. The figures are in `submission/figures/` and the submission folder's "3 Figures".
  - **Laptop figures:** 1920×1080 at 2× scale, which makes 3840×2160 images:
    - fig4_case_study: Case Study on Jan 6 (Day 6/8)
    - fig2_overview: Overview on the default day
    - fig5_results_view: Model & Results
    - fig6_livemap_detail: Live Map with the #1 scar, GOLD, selected and the detail panel open
    - fig1_pipeline: the pipeline card on its own, 3232×390
  - **Phone figure:** fig7_phone_case_study is the Case Study at 390×844, 3× scale, 1170×2532.
  - **Before each shot,** the script waited for the fonts and for every visible map tile layer's "load" event, then 2 s more. It checked that no tile was still loading or broken (0 broken in every shot), hid the mouse cursor, and did not use presentation mode.
- **What broke and how we fixed it:**
  - Playwright is not installed, so the script drives the Mac's own Chrome directly through its DevTools protocol instead of downloading a library.
  - Full-size screenshots of the map views never came back from Chrome. Tests showed this was the image size, not the page: anything over a few MB stalled, and small captures and JPEGs worked.
  - So each laptop and phone figure is taken as four quarters at full resolution, with animations paused so the quarters show the same instant. A small Swift program joins the quarters and checks every row of the result against its source (0 rows differed in every figure).
- **What we noticed:**
  - **Tile seams:** on high-density screens (2× and 3×), the Overview map and the phone map show faint one-pixel lines along the map-tile edges. A row-by-row scan found them only there, not on the large Live Map or Case Study maps. This is how the live site looks on Retina screens, not a loading problem.
  - **Cut-off content:** the Live Map's detail panel scrolls, so in fig6 its daily-status chart is cut at the bottom of the panel. On Results, the last two cards end just below the window, but all their text is visible.
- **What we learned:** check figures at the scale they will be printed. The tile seams are invisible at 1×, and a capture tool can fail in ways that have nothing to do with the page.
- **Team Leader support:** 

### 2026-12-13 — Stepper label, tile seams fixed, capture script in the repo, figures retaken
- **Who:** Ansh (asked for the changes), Claude Code (made them, retook and checked the figures).
- **What we did:**
  - **Case Study stepper:** it now reads "JAN 06 · 6 OF 8" instead of "DAY 6/8". The old label clashed with the callout's "Day 5", which counts days since containment. On laptops the label sits on its own line under the buttons. On phones it sits next to them, and moves below them when the screen is too narrow (360 px).
  - **Tile seams:** each map tile is now drawn 0.4% larger around its center, so neighboring tiles overlap by about half a pixel on each side. This removes the hairline seams on 2× and 3× screens. Imagery moves by at most half a pixel.
  - **Capture script:** the script that takes the paper figures is now in the repo as `src/11_capture_figures.mjs`, with `src/stitch_png.swift` (it joins the pieces of each figure and checks every row). Run it with `make figures`. It is not part of `make all`, because it shoots the deployed site. Set `SITE=http://localhost:8000/` to shoot a local copy instead.
  - **New figure:** fig6b_drawer is the full scar-detail drawer from fig6 (GOLD, Sep 7 2025), with nothing scrolled away. The script makes the window just tall enough that the drawer doesn't scroll, then shoots only the drawer.
  - **Retaken after Vercel redeployed:** fig2, fig4 and fig7. The live page matched the repo byte for byte first. Copied to `submission/figures/` and to the submission folder's "3 Figures".
  - **Renamed:** in the submission folder, fig4_lachman_replay_chart.png is now fig4b_lachman_chart.png, so there are no longer two "fig4" files. The folder's README line was updated to the new name.
- **What broke and how we fixed it:**
  - "JAN 06 · 6 OF 8" is wider than the Case Study's control column, so on a laptop it ran into the CONTAINED pin. It now gets its own line there.
  - The first test run could not find the stitcher, because the space in the folder name was encoded as %20 in the script's own path. Fixed by converting the path properly.
- **Checked:**
  - **Seam scan:** in the new fig2 and fig7, the seam rows found before (fig2 rows 942/1454, fig7 rows 821/1589) are gone. The other dark lines the scan finds are the same before and after the fix, so they are features in the imagery or the callout's text.
  - **Every shot:** 0 tiles broken or still loading, and 0 rows differing after stitching.
  - **Case Study layout:** the stepper was checked at 1920×1080, 1440×900, 390, 375 and 360 px wide.
  - **Syntax:** `node --check` passes on the page script and the capture script.
- **What we learned:** a label that's clear on its own can still clash with a similar label nearby ("Day 6" vs "Day 5" meant two different counts). Also, keep the figure script in the repo, so every figure can be retaken the same way after a change.
- **Team Leader support:** 
