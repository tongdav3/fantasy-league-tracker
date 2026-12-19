---
version: 1
slug: "app-py"
primary_target: "app.py"
related_targets: ["ui/home.py","ui/tier1.py","ui/tier2.py","ui/draft.py","ui/tier3.py","ui/tier4.py"]
---

# Surface brief: site-wide redesign (all six pages)

- Scope: every page of the Streamlit app (Home, Scores & luck, Lineups, Draft, Trades & moves, Odds & history), through one site-wide stylesheet plus custom HTML for each page's focal view. Replacement world; replaces docs/design/visual-direction.md.
- Mode: Operate. Weekly laptop check by the owner; leaguemates on phones via shared links.
- Job: answer a weekly question in under a minute; every page's focal point stands out; hover reveals the number behind a verdict and gives tactile feedback.
- Constraints: Streamlit 1.68 pinned; CSS and st.html only, no custom JavaScript; self-hosted fonts (no font service); off-white light theme, dark blue/grey/black dark theme; not gamey, busy or corporate; numbers reconcile; locked metric definitions untouched.
- Focal boards (owner, 2026-12-19): a page or tab focused on one team shows that team's headline on its board; a page or tab focused on the league shows the league's headline.
- Open decisions: exact line colour per page checked for contrast in both themes.

## Direction contract

THESIS: The site reads like a station departures board: each page has one dark board for its focal number, and everything else stays a quiet hairline timetable. It refuses the category default of white cards, KPI tiles and coloured chips.

OWN-WORLD: Off-white timetable sheet (light) or blue-black night (dark), near-black navy boards, Barlow with tabular figures, split-flap digit tiles with a seam, one signal yellow for remarks, and six line colours, one per page, used on its nav dot, its focal board's edge and its links. Three ink values plus hairlines; state is shown by shape and position as well as colour.

STORY: The visitor sees this week's result on the board, reads two verdict rows (luck, lineup) whose cells flip over on hover or focus to show the number behind them, follows a line-coloured link to the page that explains it, and finds that page's own board for its focal number.

FIRST VIEWPORT: Home at 1440: top text navigation with line-colour dots; a week/status strip; the matchup as one full-width dark board split into two mirrored halves around a fixed centre line, scores in 76px split-flap tiles, result pill bottom-left; the verdict timetable (question, fixed-width flap cell, backing line, line-coloured destination) as the primary action; the starting lineups mirrored about the same centre line below.

FORM: Departure board, position 5 of the grounded list in the first roll; seed:8e3fdaffc2b97c11 (re-rolled once; the owner kept this direction over the second hand).

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
