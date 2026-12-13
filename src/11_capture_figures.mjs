// 11_capture_figures.mjs: take the paper's dashboard figures from the live site, the same way every time.
//
// What it does, in plain English:
//   1. Starts Google Chrome without a window (headless) and controls it over Chrome's own DevTools protocol,
//      so nothing has to be installed beyond Node 24 and Chrome (no Playwright or Puppeteer).
//   2. Opens each view of the dashboard at 1920x1080 with 2x pixels (the phone shot: 390x844 with 3x pixels).
//   3. Before each shot it waits for the page's data, the fonts, and every map tile layer's "load" event,
//      then 2 s more, then checks again. A shot whose tiles are broken or still loading is taken again
//      (up to 3 tries) and the script fails if it never loads.
//   4. Hides the mouse cursor, pauses animations so every piece of a shot shows the same instant, never uses
//      presentation mode (P).
//   5. Chrome stalls when it has to return one very large screenshot, so each figure is taken as a grid of pieces
//      (at most about 1920x1300 pixels each) and joined by src/stitch_png.swift, which checks every row.
//
// Figures (all PNG, written to the output folder):
//   fig1_pipeline.png          #data, just the pipeline card
//   fig2_overview.png          #overview on the default day
//   fig4_case_study.png        #lachman on Jan 6 2025 (JAN 06 · 6 OF 8)
//   fig5_results_view.png      #results
//   fig6_livemap_detail.png    #map with the #1 scar of the default day selected, drawer open
//   fig6b_drawer.png           the full scar-detail drawer from fig6, with nothing scrolled away
//   fig7_phone_case_study.png  #lachman on a 390x844 phone screen
//
// usage:  make figures                                  (builds the stitcher, writes submission/figures/)
//         node src/11_capture_figures.mjs OUTDIR [fig names...]
// env:    SITE=http://localhost:8000/ to shoot a local copy; CHROME=path to Chrome; STITCH=path to the stitcher.
import { spawn, execFileSync } from "node:child_process";
import { writeFileSync, mkdtempSync, mkdirSync, unlinkSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SITE = process.env.SITE || "https://zombiewatch-dashboard.vercel.app/";
const OUT = resolve(process.argv[2] || join(ROOT, "submission/figures"));
const ONLY = process.argv.slice(3).map((s) => s.replace(/\.png$/, ""));
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const STITCH = process.env.STITCH || join(ROOT, "build/stitch_png");
const PORT = 9333;
const PIECE_W = 1920, PIECE_H = 1300;   // largest piece Chrome reliably returns, in screen pixels
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const T0 = Date.now(), log = (...a) => console.log(((Date.now() - T0) / 1000).toFixed(1).padStart(6) + "s", ...a);
mkdirSync(OUT, { recursive: true });

// a watchdog: if anything hangs, stop Chrome and exit with an error instead of waiting forever
const WATCH = +(process.env.WATCH || 600);
setTimeout(() => { console.log(`WATCHDOG: gave up after ${WATCH} s`); quit(2); }, WATCH * 1000).unref();

const profile = mkdtempSync(join(tmpdir(), "zwcap-"));
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, "--no-first-run",
  "--hide-scrollbars", "--window-size=1920,1080", "about:blank"], { stdio: "ignore" });
function quit(code) {
  try { ws && ws.close(); } catch {}
  try { chrome.kill(); } catch {}
  setTimeout(() => { try { rmSync(profile, { recursive: true, force: true }); } catch {} process.exit(code); }, 500);
}

// ---------- talking to Chrome ----------
let targets = [];
for (let i = 0; i < 80 && !targets.some((t) => t.type === "page"); i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); } catch {}
  await sleep(250);
}
const page = targets.find((t) => t.type === "page");
if (!page) { console.log("Chrome did not start (looked for it at " + CHROME + ")"); quit(1); await new Promise(() => {}); }
log("chrome up; site", SITE);
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let seq = 0; const pending = new Map(), waiters = [];
let pageErrors = 0;
ws.addEventListener("message", (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); }
  else if (m.method) for (const w of [...waiters]) if (w.method === m.method) { waiters.splice(waiters.indexOf(w), 1); w.res(m.params); }
  if (m.method === "Runtime.exceptionThrown") { pageErrors++; console.log("PAGE ERROR", m.params.exceptionDetails.exception?.description?.slice(0, 200) || m.params.exceptionDetails.text); }
  if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") { pageErrors++; console.log("CONSOLE ERROR", m.params.args.map((a) => a.value ?? a.description).join(" ").slice(0, 200)); }
});
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pending.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const once = (method) => new Promise((res) => waiters.push({ method, res }));
async function evaluate(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error("in page: " + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
  return r.result.value;
}
await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });

// ---------- in the page: wait until everything is drawn ----------
// data ready, fonts loaded, cursor hidden, every visible Leaflet tile layer finished ('load' event), 2 s more, re-check
const SETTLE = `(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 300 && !(typeof ready !== "undefined" && ready); i++) await sleep(100);
  await document.fonts.ready;
  if (!document.getElementById("zwcap-nocursor")) {
    const s = document.createElement("style"); s.id = "zwcap-nocursor"; s.textContent = "*, *::before, *::after { cursor: none !important; }"; document.head.appendChild(s);
  }
  const maps = () => [map, typeof omap !== "undefined" ? omap : null].filter(m => m && m.getContainer().offsetParent !== null);
  const layers = () => maps().flatMap(m => { const a = []; m.eachLayer(l => { if (l instanceof L.GridLayer) a.push(l); }); return a; });
  for (let k = 0; k < 3; k++) {
    await Promise.all(layers().map(l => l.isLoading() ? new Promise(r => { l.once("load", r); setTimeout(r, 30000); }) : null));
    await sleep(2000);
    if (!layers().some(l => l.isLoading())) break;
  }
  const imgs = [...document.querySelectorAll(".leaflet-tile-container img.leaflet-tile")].filter(i => i.closest(".leaflet-container").offsetParent !== null);
  return { view, tileLayers: layers().length, loading: layers().filter(l => l.isLoading()).length, tiles: imgs.length,
           broken: imgs.filter(i => !i.complete || i.naturalWidth === 0 || !i.classList.contains("leaflet-tile-loaded")).length };
})()`;
async function settle(label) {
  const st = await evaluate(SETTLE);
  log(`${label}: ${st.tiles} tiles in ${st.tileLayers} layer(s), ${st.loading} still loading, ${st.broken} broken`);
  if (st.loading || st.broken) throw new Error("map tiles did not finish loading");
  return st;
}

let VW = 1920, VH = 1080, DSF = 2;
async function open(hash, w, h, dsf, mobile = false) {
  VW = w; VH = h; DSF = dsf;
  await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: dsf, mobile });
  await send("Page.navigate", { url: "about:blank" }); await sleep(300);
  const loaded = once("Page.loadEventFired");
  await send("Page.navigate", { url: SITE + hash });
  await Promise.race([loaded, sleep(30000)]);
  log(`opened ${SITE}${hash} at ${w}x${h}, ${dsf}x pixels`);
}

// ---------- taking a shot ----------
// split a box (page pixels) into a grid whose pieces are at most PIECE_W x PIECE_H screen pixels; every edge on a whole page pixel
function grid(x, y, w, h) {
  const cols = Math.ceil(w * DSF / PIECE_W), rows = Math.ceil(h * DSF / PIECE_H);
  const cut = (a, n, k) => a + Math.round(n * k);
  const xs = [...Array(cols + 1)].map((_, i) => cut(x, w / cols, i)), ys = [...Array(rows + 1)].map((_, i) => cut(y, h / rows, i));
  const pieces = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) pieces.push({ x: xs[c], y: ys[r], width: xs[c + 1] - xs[c], height: ys[r + 1] - ys[r] });
  return { cols, pieces };
}
async function shoot(name, box) {
  box = box || { x: 0, y: 0, width: VW, height: VH };
  // whole page pixels, rounded outward, so the pieces line up exactly
  const x = Math.floor(box.x), y = Math.floor(box.y), w = Math.ceil(box.x + box.width) - x, h = Math.ceil(box.y + box.height) - y;
  await evaluate(`(document.getAnimations().forEach(a => a.pause()), 1)`);
  const { cols, pieces } = grid(x, y, w, h), files = [];
  for (const clip of pieces) {
    const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false, clip: { ...clip, scale: 1 } });
    const f = join(OUT, `.${name}.piece${files.length}.png`); writeFileSync(f, Buffer.from(r.data, "base64")); files.push(f);
  }
  await evaluate(`(document.getAnimations().forEach(a => a.play()), 1)`);
  try { log("  " + execFileSync(STITCH, [join(OUT, name + ".png"), String(cols), ...files]).toString().trim()); }
  finally { for (const f of files) unlinkSync(f); }
}

// ---------- the figures ----------
const FIGS = {
  async fig1_pipeline() {
    await open("#data", 1920, 1080, 2);
    await settle("fig1");
    const box = await evaluate(`(() => { const b = document.querySelector("#v-data .pipe").closest(".card").getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; })()`);
    await shoot("fig1_pipeline", box);
  },
  async fig2_overview() {
    await open("#overview", 1920, 1080, 2);
    await settle("fig2");
    log("  day", JSON.stringify(await evaluate(`[document.querySelector("#v-overview .daychip").textContent, meta.default_day.day]`)));
    await shoot("fig2_overview");
  },
  async fig4_case_study() {
    await open("#lachman", 1920, 1080, 2);
    await settle("fig4 (first load)");
    log("  day", JSON.stringify(await evaluate(`(() => { const i = replay.days.indexOf("2025-01-06"); if (replayIdx !== i) { replayIdx = i; render(); } return [replay.days[replayIdx], document.getElementById("tlday").textContent]; })()`)));
    await settle("fig4");
    await shoot("fig4_case_study");
  },
  async fig5_results_view() {
    await open("#results", 1920, 1080, 2);
    await settle("fig5");
    await shoot("fig5_results_view");
  },
  async fig6_livemap_detail() { await livemapDetail(); await shoot("fig6_livemap_detail"); },
  async fig6b_drawer() {
    await livemapDetail();
    // make the window just tall enough that the drawer shows everything without scrolling, then shoot only the drawer
    const extra = await evaluate(`(() => { const d = document.getElementById("detail"); return Math.ceil(d.scrollHeight - d.clientHeight); })()`);
    VH = 1080 + extra + 8;
    await send("Emulation.setDeviceMetricsOverride", { width: VW, height: VH, deviceScaleFactor: DSF, mobile: false });
    await evaluate(`(dispatchEvent(new Event("resize")), 1)`);
    await sleep(1500);
    await settle("fig6b");
    const box = await evaluate(`(() => { const d = document.getElementById("detail"); if (d.scrollHeight > d.clientHeight + 1) throw new Error("drawer still scrolls");
      const b = document.getElementById("drawer").getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; })()`);
    log(`  window ${VW}x${VH}; drawer ${box.width}x${box.height}`);
    await shoot("fig6b_drawer", box);
  },
  async fig7_phone_case_study() {
    await open("#lachman", 390, 844, 3, true);
    await settle("fig7");
    log("  day", JSON.stringify(await evaluate(`[replay.days[replayIdx], document.getElementById("tlday").textContent, innerWidth, isPhone()]`)));
    await shoot("fig7_phone_case_study");
  },
};
// Live Map with the #1 scar of the default day picked from the list, drawer open
async function livemapDetail() {
  await open("#map", 1920, 1080, 2);
  await settle("live map");
  const id = await evaluate(`(() => { const row = document.querySelector("#list .row"); row.click(); return row.dataset.id; })()`);
  await sleep(2500);   // the drawer slides in, then the map frames the scar
  await settle("live map, scar selected");
  const info = await evaluate(`[selected && selected.properties.inc_id, document.body.classList.contains("drawer-open"), iso(curDay())]`);
  log("  selected", id, JSON.stringify(info));
  if (!info[1]) throw new Error("the drawer did not open");
}

let failed = 0;
try {
  for (const [name, fn] of Object.entries(FIGS)) {
    if (ONLY.length && !ONLY.includes(name)) continue;
    for (let attempt = 1; ; attempt++) {
      try { log(`--- ${name}`); await fn(); log(`saved ${join(OUT, name + ".png")}`); break; }
      catch (e) {
        log(`${name}, try ${attempt}: ${e.message}`);
        if (attempt === 3) { failed++; break; }
      }
    }
  }
} finally {
  if (pageErrors) log(`${pageErrors} page error(s), see above`);
  log(failed ? `${failed} figure(s) FAILED` : "all figures saved");
  quit(failed || pageErrors ? 1 : 0);
}
