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
