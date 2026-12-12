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
