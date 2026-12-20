#!/usr/bin/env node
/*
 * Screenshots of the running app (streamlit run app.py) in light and dark, for the pre-push check and for design
 * work. Needs Playwright with Chromium (npm i playwright && npx playwright install chromium; preinstalled in Claude
 * cloud sessions).
 *
 *   node tools/shots.js                                 every page, both themes, first screen of each
 *   node tools/shots.js --pages scores,odds --tab "Power rankings" --clip stDataFrame
 *   node tools/shots.js --pages home --phone --full
 *
 * Options
 *   --pages a,b      home, scores, lineups, draft, moves, odds (default: all six)
 *   --tab NAME       open this tab on each page (sets <page>_tab=NAME; Home has no tabs)
 *   --theme T        light, dark or both (default both)
 *   --clip SEL       shoot only the first visible element matching SEL; a bare Streamlit test id
 *                    (stDataFrame, stVegaLiteChart) is turned into [data-testid="..."]
 *   --full           whole page instead of the first screen
 *   --phone          iPhone 13 instead of a 1440x900 window
 *   --wait MS        wait after load (default 9000; league pages compute on first load)
 *   --base URL       app address (default http://localhost:8501)
 *   --out DIR        where PNGs go (default ./shots, git-ignored)
 *   --scale N        device scale factor (default 1: cheap for an agent to read; use 2 for people)
 *
 * The league comes from FL_QUERY, the query string Home shows in the address bar, e.g.
 *   FL_QUERY='l=sleeper:<league id>:2026&t=<league id>:<roster id>' node tools/shots.js
 * Without it the app shows the welcome screen.
 *
 * Each page also reports any error box or notice it shows, so a sweep doubles as a smoke test; the exit code is 1
 * if a page showed a Streamlit exception.
 */
const fs = require("fs");
const path = require("path");
const { chromium, devices } = require("playwright");

const ALL = ["home", "scores", "lineups", "draft", "moves", "odds"];

function args(argv) {
  const o = { pages: ALL, theme: "both", wait: 9000, base: "http://localhost:8501", out: "shots", scale: 1 };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    const v = () => argv[++i];
    if (k === "--pages") o.pages = v().split(",").map((s) => s.trim()).filter(Boolean);
    else if (k === "--tab") o.tab = v();
    else if (k === "--theme") o.theme = v();
    else if (k === "--clip") o.clip = v();
    else if (k === "--full") o.full = true;
    else if (k === "--phone") o.phone = true;
    else if (k === "--wait") o.wait = Number(v());
    else if (k === "--base") o.base = v();
    else if (k === "--out") o.out = v();
    else if (k === "--scale") o.scale = Number(v());
    else if (k === "-h" || k === "--help") { console.log(fs.readFileSync(__filename, "utf8").split("*/")[0]); process.exit(0); }
    else { console.error(`unknown option ${k}`); process.exit(2); }
  }
  const bad = o.pages.filter((p) => !ALL.includes(p));
  if (bad.length) { console.error(`unknown page ${bad.join(", ")}; pages are ${ALL.join(", ")}`); process.exit(2); }
  if (o.clip && /^st[A-Z]\w*$/.test(o.clip)) o.clip = `[data-testid="${o.clip}"]`;
  return o;
}

function url(o, page) {
  const q = new URLSearchParams(process.env.FL_QUERY || "");
  if (o.tab && page !== "home") q.set(`${page}_tab`, o.tab);
  const s = q.toString();
  return `${o.base}/${page === "home" ? "" : page}${s ? "?" + s : ""}`;
}

(async () => {
  const o = args(process.argv.slice(2));
  fs.mkdirSync(o.out, { recursive: true });
  const themes = o.theme === "both" ? ["light", "dark"] : [o.theme];
  const browser = await chromium.launch();
  let crashed = false;
  for (const scheme of themes) {
    const ctx = await browser.newContext(o.phone ? { ...devices["iPhone 13"], colorScheme: scheme }
      : { viewport: { width: 1440, height: 900 }, deviceScaleFactor: o.scale, colorScheme: scheme });
    const p = await ctx.newPage();
    for (const page of o.pages) {
      await p.goto(url(o, page));
      await p.waitForTimeout(o.wait);
      const file = path.join(o.out, `${page}${o.tab && page !== "home" ? "-" + o.tab.replace(/\W+/g, "_") : ""}` +
        `${o.phone ? "-phone" : ""}-${scheme}.png`);
      let target = null;
      if (o.clip) {
        for (const el of await p.$$(o.clip)) {
          const box = await el.boundingBox();
          if (box && box.height > 20) { target = el; break; }
        }
        if (!target) console.warn(`${page}: nothing visible matches ${o.clip}; shooting the page`);
      }
      if (target) { await target.scrollIntoViewIfNeeded(); await target.screenshot({ path: file }); }
      else await p.screenshot({ path: file, fullPage: !!o.full });
      const notes = await p.$$eval('[data-testid="stException"], [data-testid="stAlertContainer"]',
        (els) => els.map((e) => `${e.dataset.testid === "stException" ? "EXCEPTION" : "notice"}: ${e.innerText.slice(0, 140)}`));
      if (notes.some((n) => n.startsWith("EXCEPTION"))) crashed = true;
      console.log(`${file}${notes.length ? "  " + JSON.stringify(notes) : ""}`);
    }
    await ctx.close();
  }
  await browser.close();
  process.exit(crashed ? 1 : 0);
})();
