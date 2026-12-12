# ZombieWatch: Video Script (target 3:50, hard max 4:00)

Shoot horizontally. Turn captions on. Judges stop at 4:00, so if it runs long, cut from section 4, never from 1 or 3.
Every number below comes from `results/paper_numbers.md`.
**Must include ≥1 thing that isn't in the PDF.** In this script that's the team on camera hand-checking a satellite detection and a reignition pair (0:55–1:15).

---

### 1. Cold open (0:00–0:25)
**SCREEN:** Dashboard in LACHMAN REPLAY, zoomed on the Lachman scar. The timeline scrubs from Jan 1 to Jan 7.
**VO ([NAME]):**
"January 1st, 2025. Firefighters contain a small fire near Skull Rock in the Santa Monica Mountains. It's declared contained at 4:46 in the morning.
Six days later, the wind picks up, and the same ground explodes into the Palisades Fire. Twelve people died. About seven thousand structures were lost."

### 2. The problem (0:25–0:55)
**SCREEN:** Satellite detection dots appear while Lachman burns, then disappear. Text on screen: "0 DETECTIONS IN SCAR · CONTAINMENT → IGNITION".
**VO ([NAME]):**
"This is called a holdover: fire that survives underground after it's 'out.' LAFD said holdovers are 'nearly impossible to detect with infrared imaging.'
We checked three NASA satellites. Between containment and the Palisades ignition, they saw nothing in that scar. Zero.
So if you can't see the fire, how do you know which scar to go back to?"

### 3. Our build: the team on camera (0:55–1:15) ← not in the PDF
**SCREEN:** Team at a laptop with FIRMS points and a fire outline on screen, checking one reignition pair by hand.
**VO ([NAME]):**
"We're [NAMES], high schoolers from the San Fernando Valley. We built ZombieWatch from public data: almost four thousand California fires, a hundred thousand federal incident records, and nearly a million NASA satellite heat detections.
Here we're hand-checking one of our reignitions: where the new fire actually started versus where the old scar was."

### 4. How it works: live demo (1:15–2:20)
**SCREEN:** Daily view. Pick a day in 2024 with pulsing Send-crew scars. Click one and show the detail panel.
**VO ([NAME]):**
"ZombieWatch answers two questions.
First, *which* scars are risky. An SI model scores every newly contained fire using its size, how long it burned, the season, its location and nearby scars. It learned from fires we know came back.
Second, *when* to act. Every morning, the top five scars statewide are checked against the next 72 hours of wind and humidity. Top five plus red-flag weather means Send crew.
And every score comes with its reasons, in plain English, so a fire official can see *why*."
**SCREEN:** Hover a satellite dot, then point to the "ADVISORY ONLY" line.
"Satellite heat shows up when there is any, but the decision always stays with the fire agency."

### 5. The Lachman replay (2:20–2:55)
**SCREEN:** LACHMAN REPLAY. Scrub Jan 1 → Jan 7 slowly. The status strip turns from amber to red on Jan 5, and the pulse starts.
**VO ([NAME]):**
"Here's the Lachman week, replayed. We never trained or tested on it.
January 1 through 4: Recheck. Then on January 5th, the weather data shows gusts over 50 miles an hour and humidity at 11 percent, falling to 6 percent on the 6th and 7th.
ZombieWatch says Send crew on January 5th, 6th and 7th, two days before the Palisades Fire started.
The satellites saw nothing. The risk and the weather were enough."

### 6. Results, told honestly (2:55–3:30)
**SCREEN:** `caught_vs_missed.png`, then a simple table on screen.
**VO ([NAME]):**
"We tested on 955 fires from 2023 to 2025 that the model never saw.
'Contained equals safe' caught zero of twenty reignitions. ZombieWatch caught nine, a median of seventeen days before the new fire. That's about twice what random guessing gets.
It's not perfect. Most flagged scars don't come back, and we tell you exactly where it falls short. But it gives crews a short, ranked list instead of nothing."

### 7. Safety and close (3:30–3:50)
**SCREEN:** Pan across the safety strip and "LOWER RISK — STILL VERIFY". End on the team.
**VO ([NAME]):**
"ZombieWatch is advisory only: no personal data, never for evacuations, and 'lower risk' never means safe.
Next, we want to test it with a real fire agency for a full season.
Contained shouldn't mean forgotten. We're ZombieWatch."

---

## Shot list
- [ ] Dashboard Lachman replay, zoom 14, scrub Jan 1→7 (screen recording, 1920×1080, browser zoom 100%)
- [ ] Daily view with Send-crew pulses + detail panel click
- [ ] Hover on a satellite point
- [ ] Team hand-check clip (real, not staged text)
- [ ] caught_vs_missed.png full screen
- [ ] Team closing shot
- [ ] Final length ≤ 3:55 · upload unlisted · test the link logged out on a phone and a school Chromebook
