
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
