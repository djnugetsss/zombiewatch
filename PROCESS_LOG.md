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
- **How we fixed it:** Not fixed yet. Plan: `brew install python@3.11`, then `make setup`.
- **What we learned:** Putting the definitions (375 m buffer, C+1 to C+30 window, 72 h horizon, year split) in one config file means changing a rule is a one-line edit. We can point to it when judges ask how we defined a reignition.
- **Team Leader support:** 
