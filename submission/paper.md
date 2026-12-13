<!--
DRAFT v1 — written 2026-12-12 from results/paper_numbers.md, PROCESS_LOG.md, CLAUDE.md and submission/references.md.
RULES FOR EDITING
- Every number here comes from results/paper_numbers.md. If you change a number, change it there first (by rerunning the script), never only here.
- Anything in [BRACKETS] must be filled in or confirmed before export.
- Target: title page + 10 pages max at 12-pt font. Export to PDF and check the page count. If it runs long, cut words, never shrink the font.
- Figures go where marked. Use the PNGs in results/ and the dashboard screenshots in submission/figures/.
-->

# ZombieWatch: Satellite-Informed Prediction of Holdover Wildfire Reignition in California

**Presidential SI Challenge 2027 · High School · Standard Track**

**Team members:**
- [NAME], [SCHOOL], Grade [X]
- [NAME], [SCHOOL], Grade [X]
- [NAME], [SCHOOL], Grade [X]
- [NAME], [SCHOOL], Grade [X]

**Team Leader:** [NAME], [SCHOOL / GROUP]

**Video (no password):** [YOUTUBE UNLISTED LINK]
**Live dashboard (no login):** [HOSTED LINK]
**Code:** [GITHUB LINK — optional]

<div style="page-break-after: always;"></div>

## 1. Summary

**Goal.** On January 1, 2025, firefighters contained the 8-acre Lachman Fire near Skull Rock in the Santa Monica Mountains [CONFIRM 8 acres: ref 7]. Six days later, Santa Ana winds brought fire back up from the same ground. That was the Palisades Fire. It killed 12 people and destroyed about 7,000 structures [ref 14]. This kind of fire is called a **holdover**: it survives underground after crews declare it contained, then comes back. LAFD later said holdover fires "can be nearly impossible to detect with infrared imaging" [ref 13]. ZombieWatch asks: **can SI tell fire agencies which "contained" burn scars are most likely to come back, and when, so crews know where to go first?**

**Who it helps.** Homes next to fresh burn scars, and the mop-up crews who decide which scars to recheck when they can't recheck all of them.

**How SI helps.** ZombieWatch is a two-step system:
1. **Which scars are risky.** A logistic-regression model scores every newly contained California fire. We trained it on 2,233 fires (2014–2021) and tested it on 955 fires (2023–2025) that it never saw.
2. **When to act.** Each day, a statewide ranking combines that score with the next 72 hours of wind and humidity. The top scars move to "Send crew" when fire weather is coming.

A public dashboard shows the ranked list, why each scar scored high, NASA satellite heat detections, and a day-by-day replay of the Lachman → Palisades week.

**SI methods and data.** Supervised machine learning (logistic regression, with XGBoost for comparison) and a rule-based daily ranking. All data is public:
- 3,891 CAL FIRE fire outlines
- 112,210 NIFC incident records for fire start points
- 935,159 NASA VIIRS satellite heat detections
- hourly weather reanalysis

**Main result.** On 2023–2025 fires the model never saw, ZombieWatch flagged 22% of scars and **caught 9 of 20 reignitions (45%)**, a median of **17 days** before the new fire. "Contained = safe," the status quo, catches 0. Random flagging at the same rate would catch about 4.4 (p = 0.017). For Lachman, three NASA satellites saw **no heat at all** in the scar during the six days before Palisades. ZombieWatch's daily rule would still have said **"Send crew" on January 5, 6 and 7**, because a risky fresh scar was facing 53 mph gusts (observed weather standing in for the forecast).

**What we learned about responsible SI.** We learned that a good-looking number can be fake. Our first satellite model seemed to jump from 9 to 12 catches, until we found that two of those catches came from the new fire's own heat. We report the honest number (10). ZombieWatch is built to **support** fire officials, not replace them. Every screen says so.

## 2. The Objective

**The problem: "contained" is not "out."** Containment means the line around a fire is holding. Underground, roots and duff can keep smoldering for days or months. When dry, windy weather arrives, that heat can come back to the surface. This has happened before with deadly results:
- **Oakland, 1991.** A small grass fire rekindled into a firestorm that killed 25 people and destroyed more than 3,300 structures [ref 15].
- **Palisades, 2025.** The Palisades Fire was a holdover of the Lachman Fire [refs 9, 13]. Reporting describes crews being told to leave the Lachman scene the day after it started, while the ground was still smoldering [ref 8].

**Why it's hard.** Holdovers hide underground, and the tools we have look at the surface:
- Thermal drones and handheld infrared cameras scan for hotspots during mop-up.
- Satellites pass over a few times a day at 375 m resolution [ref 12].

LAFD's own conclusion was that the Lachman holdover was "undetectable" [refs 7, 13]. Our data agrees: none of the three VIIRS satellites recorded heat in the Lachman scar between containment and the Palisades ignition (Section 5).

**Who is affected.** Each year California has hundreds of fires large enough to be mapped. We count 3,891 of 10 acres or more from 2012 to 2025. Every one leaves a scar that agencies must decide when to "release." A missed holdover puts the neighborhoods around that scar at risk. With limited crews, checking every scar every day isn't realistic.

**Our motivation.** We live in the San Fernando Valley [EDIT: personal sentence from the team]. The January 2025 fires burned our region. We wanted to know whether public data could have pointed crews back to the Lachman scar before January 7.

**Evidence of need.**
- LAFD's after-action review [ref 9] and reporting on the Lachman mop-up [ref 8] show that the decision to leave a scar was made without a tool that weighs scar risk against the coming weather.
- In our 2023–2025 test data, the status quo ("contained = safe") gives no warning for any of the 20 reignitions.

## 3. The Solution

[FIGURE 1: architecture diagram — public data → labels → features → model → daily ranking + fire-weather check → dashboard. File: submission/figures/architecture.png]

### 3.1 What's new

The closest research to ours is on **overwintering ("zombie") fires in Alaska**. Researchers combined fire managers' records with satellite data to build an algorithm that detects fires that survive the winter and come back in spring [ref 16]. That work covers months-long holdovers in boreal peat. Thermal drones are also used to find hotspots during mop-up, but they give one snapshot, one fire at a time.

We found no tool that predicts **short-term (days-to-weeks) holdover reignition across all of California's fresh burn scars** and turns it into a daily, crew-sized list. ZombieWatch is new in three ways:

1. **A new label built from public data.** We built a labeled history of reignitions. A reignition is a new fire whose **starting point** is within 2 km of an earlier scar, 1–30 days after that scar was contained.
2. **Risk plus timing.** The model decides *which* scars are risky. The weather check decides *when* to act. A satellite-only approach would have missed Lachman entirely.
3. **Built for real crews.** The output isn't a probability map. It's a ranked daily list of five scars with plain-English reasons, sized to what a crew can actually recheck.

### 3.2 Data (all public, all free)

| Data | What we used it for |
|---|---|
| CAL FIRE FRAP fire perimeters (1878–2025) [ref 1] | 3,891 California fires ≥10 acres, 2012–2025, with alarm and containment dates and outlines |
| NIFC WFIGS incident locations [ref 3] | Where each new fire *started* (112,210 California incidents, 2014+) |
| NASA FIRMS VIIRS 375 m active fire detections [ref 11] | 935,159 S-NPP heat detections in California, 2012–2025 |
| Open-Meteo historical weather (ERA5) [refs 4, 5] | Hourly gusts, wind direction, humidity at each scar |

### 3.3 How it works

**Step 1 — Clean the fires.** We kept California wildfires of 10 acres or more from 2012 to 2025. We dropped escaped prescribed burns, managed "resource-benefit" fires, and records with missing or impossible dates. That left 3,891 fires.

**Step 2 — Label which scars reignited.** Our first rule matched any new fire whose final outline came near an old scar. Then it matched Palisades to the wrong scar (Franklin), because Palisades grew to more than 23,000 acres. A holdover is about where a new fire **starts**, so we switched to each new fire's reported **point of origin**, from federal incident records.
- Origins are only accurate to about 1 km, so we use **2 km** as our main distance and report 0.5 km and 1 km as stricter checks.
- We start in 2014, when federal incident IDs begin. Before that, a "0" means "we couldn't check," not "it didn't reignite."
- Result: **54 reignitions** across the years we use. 26 for training (2014–2021), 8 for validation (2022), 20 for testing (2023–2025).

**Step 3 — Score each scar at containment.** Logistic regression uses:
- fire size and how long it burned
- season (month)
- location
- distance to the nearest recent scar
- the first 72 hours of wind and humidity after containment

We chose logistic regression over XGBoost because with few positive examples, a simpler model is less likely to memorize noise, and we can explain every weight. Alert cutoffs were set on 2022 data only, never on the test years.

**Step 4 — The daily ranking and fire-weather check.** Every day, each scar from its containment day to 30 days later goes on one statewide list, ranked by score.
- **SEND CREW** = in today's top 5 **and** fire weather in the next 72 hours (gust > 40 mph or humidity < 15%). This is our own fire-weather check, not an official NWS Red Flag Warning.
- **RECHECK** = top 5, no fire weather.
- **LOWER RISK — STILL VERIFY** = everything else.

N = 5 stands for a realistic statewide daily recheck capacity. We fixed it before computing any results.

**Step 5 — The dashboard.** The dashboard is an operations-center map:
- the daily ranked list
- each scar's score with an uncertainty band
- the top 3 reasons, written as plain sentences
- the next 72 hours of wind and humidity
- NASA satellite detections as glowing points
- a replay mode that steps through January 1–8, 2025

[FIGURE 2: dashboard screenshot, daily view. File: submission/figures/dashboard_daily.png]

### 3.4 Why this beats what exists

| Approach | Weakness | ZombieWatch |
|---|---|---|
| "Contained = safe" | Caught 0 of 20 test reignitions | Caught 9 of 20 |
| One-time thermal scan (drone/IR) | A snapshot; misses deep smoldering; LAFD called Lachman "undetectable" | Uses scar risk + coming weather; doesn't need to see heat |
| Satellite heat alone | Only 1 of 20 test reignitions showed any heat before the new fire; 0 for Lachman | Satellite heat is one input, not the trigger |
| Wind alone (gust > 35 mph) | Caught 1 of 20 | Wind decides *when*, the model decides *where* |

**What's creative.** ZombieWatch doesn't try to see the invisible. It ranks the scars most likely to hide a holdover, then raises the alarm when the weather that wakes holdovers is on its way.

## 4. Safety

ZombieWatch could cause harm if people trusted it too much, so we built safety into the design:

- **Advisory only.** Every screen says "ADVISORY ONLY — DECISIONS BY FIRE AGENCY." The tool ranks; a human fire official decides. It never dispatches anyone.
- **"Lower risk" never means "safe."** The lowest status reads "LOWER RISK — STILL VERIFY." Every score shows an uncertainty band (for Lachman: 9.4, band 0.6–21.9).
- **Not for evacuations.** The dashboard says it is not for evacuation decisions and points people to official alerts (LAFD, CAL FIRE, Watch Duty).
- **Honest limits on every screen.** Satellites see 375 m pixels and miss small and underground smolders. The detail panel says "none seen ≠ no heat."
- **No personal data.** We use only public fire, weather and satellite data. No names, addresses or locations of people.
- **Physical safety.** We never collected data in the field or near a fire. ZombieWatch tells crews where to look; it never asks anyone to go anywhere unsafe.
- **Emotional safety.** The Palisades and Eaton fires caused real loss in our community. We don't show graphic images or name victims. We describe the fires with facts from official sources only.
- **Data security.** The dashboard is a static page with no logins, no user accounts and no data collection.

## 5. Learning Achievements

### 5.1 Roles

| Member | Role | What they did |
|---|---|---|
| [NAME] | Data lead | Downloaded and cleaned FRAP, WFIGS and FIRMS; built the labels |
| [NAME] | Model lead | Features, model, validation, statistical tests |
| [NAME] | Product lead | Dashboard, Lachman replay visual, video |
| [NAME] | Research & writing lead | Sources, Safety section, process log, this paper |

**Team Leader support:** [NAME] [EDIT: e.g., reviewed our plan, checked our SI use and safety, connected us with…].

### 5.2 How we tested accuracy

We split by **time**, never at random: we trained on 2014–2021, set cutoffs on 2022, and tested once on 2023–2025. That is the only honest way to answer "would this have worked on fires it hadn't seen?"

| Method (test 2023–2025, 20 reignitions) | Caught | Scars flagged |
|---|---|---|
| **ZombieWatch (logistic regression)** | **9 of 20 (45%, 95% CI 26–66%)** | 208 of 955 |
| XGBoost (comparison) | 6 of 20 | 149 |
| Wind-only rule (gust > 35 mph) | 1 of 20 | 101 |
| "Contained = safe" (status quo) | 0 of 20 | 0 |
| Random flagging, same rate (expected) | about 4.4 | 208 |

- **Better than chance:** p = 0.017 (one-sided binomial test against random flagging at the same rate).
- **Early warning:** median lead time of 17 days for the reignitions it caught.
- **Daily rule (N = 5):** a crew is sent before the new fire on 6 of 20 scars (30%), with about 2 "Send crew" scars per day statewide. Random rankings catch about 2.9 (p = 0.034).
- **Stricter 1 km label:** 4 of 11.

[FIGURE 3: caught vs. missed chart. File: results/caught_vs_missed.png]

**Limits we found and report:**
- **Precision is low.** About 4% of flagged scars reignite. That's expected when only about 2% of scars reignite, but it means the ranking matters more than any single flag.
- **Validation (2022) was weak.** The model caught 2 of 8. The intervals are wide, and more data would help.
- **The fire-weather check is loose.** 866 of 955 test scars meet "gust > 40 mph OR humidity < 15%" at some point in their 30 days. A stricter wind-AND-dryness rule is a next step.
- **Wind didn't help the containment-day score.** The 72 hours of weather right after containment don't predict a fire that comes back weeks later. That's why we made wind the timing layer instead.

### 5.3 The Lachman replay (never used in training or testing)

Lachman isn't in CAL FIRE's dataset, because it was too small. We found it in federal incident records: record 2025-CALFD-000042, discovered 00:17 and contained 04:46 PT on January 1, 2025, 0.16 km from the Skull Rock trailhead. Its outline is shown as a simple 8-acre circle, clearly labeled "schematic," because the real burn shape isn't public.

| Day | Rank statewide | Next-72 h weather | Status |
|---|---|---|---|
| Jan 1–4 | #4 of 8–9 | gusts ≤ 25 mph, humidity ≥ 17% | RECHECK |
| **Jan 5** | #5 of 10 | **gusts 53.5 mph, humidity 11%** | **SEND CREW** |
| **Jan 6** | #5 of 10 | gusts 53.5 mph, humidity 6% | **SEND CREW** |
| **Jan 7** | #5 of 10 | gusts 53.5 mph, humidity 6% | **SEND CREW** → Palisades ignites 10:30 PT |

- **Satellites:** VIIRS saw Lachman while it burned (5 S-NPP detections from 01:57 PT on January 1). It then saw **zero detections in the scar** from containment until Palisades. NOAA-20 and NOAA-21 also saw zero. The first Palisades detection in the scar came at 13:04 PT on January 7.
- **What triggered the alert:** the weather, not satellite heat.
- **Honest caveats:**
  - Lachman's score is low (9.4), and it is smaller than every fire we trained on.
  - With a top-3 list instead of top-5, it would not have reached "Send crew."
  - We used the weather that actually happened as a stand-in for the forecast crews would have seen.

[FIGURE 4: Lachman replay timeline. File: results/lachman_replay.png]

### 5.4 Challenges we overcame

1. **Our first idea already existed.** We started with thermal drones that scan burn scars, then found that LAFD and Ventura County already fly drones for mop-up hotspots. We pivoted to what nobody was doing: a statewide prediction from public data, with no fieldwork needed.
2. **Our label caught the wrong fires.** The first rule counted big fires that burned *over* old scars. It even blamed Palisades on the Franklin scar. Switching to each fire's point of origin fixed our own hook case: 14 of the 28 suspicious big-fire matches were removed under the final 2 km rule (7 more were dropped because they had no reliable origin).
3. **The "official" origin field was the worse one.** The metadata said `InitialLatitude`/`InitialLongitude` were the point of origin. When we tested both options against each fire's own outline, the record's point location was within 1 km 78% of the time, while the "official" fields managed 43%. We used the one that tested better.
4. **A satellite result that was too good.** Adding satellite heat seemed to raise catches from 9 to 12. Two of those turned out to be the new fire's own heat landing inside our 375 m buffer. When we counted only detections from before each new fire started, the honest result was 10 of 20 at the same precision.
5. **Engineering problems.** We dealt with a Python version that wouldn't install, a 109 MB file that was too big for GitHub (we simplified outlines to within 30 m, changing burned area by about 0.05%), broken geometries from a file writer, and a cut-off safety line that only showed up at true 1080p. We documented each fix in our process log.

### 5.5 What each member learned

- **[NAME]:** [EDIT — e.g., how to join datasets by location and why the coordinate system matters]
- **[NAME]:** [EDIT — e.g., why you split by time, not randomly, and how to test against chance]
- **[NAME]:** [EDIT — e.g., designing for people under pressure: plain reasons, clear statuses, honest uncertainty]
- **[NAME]:** [EDIT — e.g., checking every claim against a source and writing about a tragedy with care]

**How we used SI tools responsibly.** We used Claude (Anthropic) to research the challenge and data sources, and Claude Code to help write and check our code. Every use is logged in our disclosure table (Section 7). SI tools proposed things we rejected or changed, such as an early headline that oversold the satellite result. We verified every number by rerunning our own scripts. The SI wrote code; the team made every design decision.

## 6. Next Steps

**With three more weeks:**
- **A real daily model.** Score each scar every day using satellite heat seen *so far*. This is the leakage-free way to use FIRMS.
- **Real forecasts and official warnings.** Replace observed weather with archived NWS forecasts and official Red Flag Warnings, and test a stricter wind-AND-dryness rule.
- **More data.** Add LANDFIRE fuel types (chaparral vs. grass vs. timber), terrain slope, and GOES satellite data every 10 minutes for faster heat detection.
- **Better origins.** Use each new fire's first satellite detections as an origin when the incident record has none. This could recover up to 46 pairs we had to drop.

**For regionals:** we'll present the daily model and the forecast-based Lachman replay. We'll also bring a hand-check of every labeled reignition, and ideally feedback from a fire agency or a mop-up crew member.

**To deploy it:** partner with a fire agency (CAL FIRE, LAFD) to:
1. get the full incident list, including small fires like Lachman
2. run ZombieWatch as a morning briefing during fire-weather season
3. compare its list with which scars crews actually recheck

The pipeline already runs from public data with one command (`make all`). Hosting costs almost nothing, since the dashboard is a static page.

**What it would take to prove it works:** one full fire season of side-by-side use, tracking every reignition and whether ZombieWatch had flagged it first.

## 7. References, Acknowledgements and SI Disclosure

**Data and software**
1. CAL FIRE FRAP. *California Historic Fire Perimeters* (1878–2025). fire.ca.gov/what-we-do/fire-resource-assessment-program/fire-perimeters
2. CAL FIRE FRAP. *Fire Perimeters* field metadata (ds396). filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/metadata/DS0396.html
3. NIFC WFIGS. *Wildland Fire Incident Locations*. services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations
4. Zippenfenig, P. (2023). *Open-Meteo.com Weather API*. doi.org/10.5281/zenodo.7970649
5. Hersbach, H., et al. (2020). The ERA5 global reanalysis. *QJRMS* 146(730). doi.org/10.1002/qj.3803
6. NIFC WFIGS record 2025-CALFD-000042 (Lachman) and 2025-CALFD-000738 (Palisades).
11. NASA FIRMS, VIIRS 375 m active fires: VNP14IMG (doi.org/10.5067/VIIRS/VNP14IMG.002), VJ114IMG (doi.org/10.5067/VIIRS/VJ114IMG.002), VJ214IMG (doi.org/10.5067/VIIRS/VJ214IMG.002). We acknowledge the use of data from NASA's Fire Information for Resource Management System (FIRMS), part of NASA's ESDIS.
12. Schroeder, W., et al. (2014). The New VIIRS 375 m active fire detection data product. *Remote Sensing of Environment* 143, 85–96. doi.org/10.1016/j.rse.2013.12.008
- Leaflet; Esri World Imagery / Dark Gray Canvas; scikit-learn (Pedregosa et al., 2011); XGBoost (Chen & Guestrin, 2016).

**Reporting and research**
7. ABC7 Los Angeles. "LAFD says remnants of New Year's Day blaze were 'undetectable'…" abc7.com/post/…/17981114/
8. Fire Engineering / Firehouse reporting on LAFD testimony about the Lachman mop-up.
9. LAFD. *Palisades Fire After-Action Review Report* (Oct 8, 2025). lafd.org/sites/default/files/pdf_files/Palisades_AARR_10_08_2025_final.pdf
10. Hikespeak. "Skull Rock in the Santa Monica Mountains."
13. NBC Los Angeles. "Holdover fires 'extremely difficult to detect,' LAFD says." nbclosangeles.com/news/california-wildfires/holdover-fires-extremely-difficult-to-detect-lafd-says/3789871/
14. Fox News. "LA firefighters ordered to leave fire that exploded into Palisades Fire days later: report." foxnews.com/us/la-firefighters-ordered-leave-fire-exploded-palisades-fire-days-later-report
15. Los Angeles Times (via AOL). "'A personal embarrassment': Why fire agencies keep failing to put out blazes that later turn disastrous." aol.com/news/personal-embarrassment-why-fire-agencies-212633549.html
16. Scholten, R., & Veraverbeke, S. "Spatiotemporal patterns of overwintering fire in Alaska." Wildfire Today / Alaska Fire Science Consortium. wildfiretoday.com/page/193

**Acknowledgements.** [EDIT: Team Leader, anyone who reviewed the work, family support.]

**SI tool disclosure.** [PASTE the full table from AI_DISCLOSURE.md, or a condensed version: date · tool · what it was used for · by whom.]

**Originality statement.** All content in this project was created by our team specifically for the Presidential SI Challenge after August 1, 2026. Every SI tool we used and every source we relied on is credited above.
