---
name: Fantasy League Tracker
description: Season analytics for Sleeper and ESPN fantasy-football leagues, set as a station departures board.
colors:
  sheet: "#f3f3f0"
  sheet-dark: "#0d1118"
  rail: "#ebebe6"
  rail-dark: "#0a0d13"
  panel: "#ebebe6"
  panel-dark: "#141a24"
  ink: "#121417"
  ink-dark: "#e8ebef"
  ink-secondary: "#5a6068"
  ink-secondary-dark: "#929cab"
  hairline: "#d8d9d3"
  hairline-dark: "#232a36"
  board: "#0e1a2e"
  board-dark: "#172032"
  board-ink: "#f1f0ea"
  board-ink-secondary: "#8f9bb0"
  board-ink-secondary-dark: "#8d99ac"
  tile: "#16243c"
  tile-dark: "#222d42"
  seam: "#0a1322"
  seam-dark: "#0a0f18"
  signal-yellow: "#ffd45c"
  signal-ink: "#1b1500"
  accent: "#2a62d6"
  accent-dark: "#5b8cff"
  warn: "#8a5a00"
  warn-dark: "#e3b341"
  out: "#b42318"
  out-dark: "#ff7b72"
  line-home: "#2a62d6"
  line-home-dark: "#5b8cff"
  line-scores: "#0f8b8d"
  line-scores-dark: "#2bb3b5"
  line-lineups: "#4b8f2f"
  line-lineups-dark: "#6db34a"
  line-draft: "#7350d8"
  line-draft-dark: "#977cff"
  line-moves: "#e0662b"
  line-moves-dark: "#f08650"
  line-odds: "#c2407e"
  line-odds-dark: "#e0679f"
typography:
  display:
    fontFamily: "Barlow Semi Condensed, Barlow, sans-serif"
    fontSize: "76px"
    fontWeight: 600
    lineHeight: 1
    fontFeature: "\"tnum\" 1"
  headline:
    fontFamily: "Barlow, sans-serif"
    fontWeight: 600
    letterSpacing: "-0.01em"
  board-figure:
    fontFamily: "Barlow Semi Condensed, Barlow, sans-serif"
    fontSize: "34px"
    fontWeight: 600
    lineHeight: 1.1
    fontFeature: "\"tnum\" 1"
  title:
    fontFamily: "Barlow, sans-serif"
    fontSize: "17px"
    fontWeight: 600
  body:
    fontFamily: "Barlow, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    fontFeature: "\"tnum\" 1"
  flap:
    fontFamily: "Barlow, sans-serif"
    fontSize: "14px"
    fontWeight: 600
  label:
    fontFamily: "Barlow, sans-serif"
    fontSize: "13px"
    fontWeight: 500
  section-label:
    fontFamily: "Barlow, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    letterSpacing: "0"
  small:
    fontFamily: "Barlow, sans-serif"
    fontSize: "12px"
    fontWeight: 500
rounded:
  board: "10px"
  tile: "6px"
  control: "6px"
  flap: "5px"
  pill: "4px"
spacing:
  tile-gap: "5px"
  xs: "8px"
  sm: "14px"
  md: "16px"
  lg: "24px"
  board-x: "28px"
  cell-x: "32px"
  section: "32px"
components:
  board-halves:
    backgroundColor: "{colors.board}"
    textColor: "{colors.board-ink}"
    rounded: "{rounded.board}"
    padding: "26px 32px 28px"
  split-flap-tile:
    backgroundColor: "{colors.tile}"
    textColor: "{colors.board-ink}"
    typography: "{typography.display}"
    rounded: "{rounded.tile}"
    width: "58px"
    height: "96px"
  flip-cell:
    backgroundColor: "{colors.board}"
    textColor: "{colors.board-ink}"
    typography: "{typography.flap}"
    rounded: "{rounded.flap}"
    padding: "0 14px"
    height: "34px"
  flip-cell-back:
    backgroundColor: "{colors.signal-yellow}"
    textColor: "{colors.signal-ink}"
  flip-cell-quiet:
    textColor: "{colors.ink}"
  result-pill:
    backgroundColor: "{colors.signal-yellow}"
    textColor: "{colors.signal-ink}"
    typography: "{typography.small}"
    rounded: "{rounded.pill}"
    padding: "3px 9px"
  verdict-tag:
    backgroundColor: "{colors.board}"
    textColor: "{colors.board-ink}"
    rounded: "{rounded.flap}"
    padding: "4px 10px"
  verdict-tag-quiet:
    textColor: "{colors.ink}"
    rounded: "{rounded.flap}"
    padding: "4px 10px"
  nav-link:
    textColor: "{colors.ink-secondary}"
  nav-link-current:
    textColor: "{colors.ink}"
---

# Design System: Fantasy League Tracker

## Overview

**Creative North Star: "The Departures Board"**

The site reads like a station departures board. Home puts this week's matchup on a dark navy board in split-flap tiles; the league pages carry the same world through type, line colours, hairline tables and the navigation, with no board of their own (the owner removed them on 2026-12-19: they read as a banner). Everything around the board stays a quiet timetable: hairlines, small secondary labels and tabular figures on an off-white sheet in light, or blue-black night in dark. The board is the only loud object, so the eye lands there first, then follows the timetable down.

Pages are lines on a transit map. Each of the six pages owns one line colour, which appears only as a mark: the dot before its name in the navigation, the edge of Home's board, the indicator under its selected tab, the underline of its links. Signal yellow is the one remark colour: the result pill and the back face of a flip cell, the place where the board answers "so what was the number?". Motion is mechanical and small: tiles lift a few pixels in a staggered ripple, verdict cells flip on their hinge to show the number behind them, and both become a plain swap when the visitor asks for reduced motion.

The world refuses the category default for sports dashboards: white cards, KPI tiles, coloured chips, team-logo gamification and stadium gradients. It is also not the old Geist minimal look it replaced; hierarchy now comes from the one dark board against a pale sheet, not from type size alone.

**Key Characteristics:**
- One dark board, on Home only: the week's matchup; every other surface is hairline timetable.
- Split-flap number tiles with a seam across the middle, read by screen readers as the whole number.
- Flip cells: a verdict on the front, the number behind it on a signal-yellow back, flipped by hover, focus or tap.
- Six line colours, one per page, used only as marks, never as text or fills.
- Barlow throughout, self-hosted; figures in Barlow Semi Condensed; tabular figures everywhere.
- CSS and `st.html` only; no JavaScript. Colours are `light-dark()` pairs, so a theme switch recolours without a rerun.

## Colors

A pale timetable sheet (or blue-black night) around near-black navy boards, three steps of ink, one signal yellow and six transit line colours. Every token in `ui/theme.py` is a light and dark pair emitted as `light-dark(light, dark)`; tokens listed once (board ink, signal yellow and its ink) are the same in both themes.

### Primary
- **Departure Navy** (#0e1a2e light, #172032 dark): the board itself. Only the focal board, flip-cell fronts and the solid verdict tag use it.
- **Tile Navy** (#16243c light, #222d42 dark): split-flap tiles sitting on the board, one step lighter than it.
- **Seam** (#0a1322 light, #0a0f18 dark): the 2px line across every tile, the hinge notches on flip cells and the 2px divider between Home's halves.
- **Board Ink** (#f1f0ea, both themes) and **Board Ink Secondary** (#8f9bb0 light, #8d99ac dark): figures and names on the board, then row labels, records and detail lines (6.2:1 and 5.7:1 on the board).

### Secondary
- **Signal Yellow** (#ffd45c, both themes) with **Signal Ink** (#1b1500): remarks only. The result pill under your score ("Lost by 15.0"), the back face of every flip cell, and the underline of a link on a solo board. 12.8:1 ink on yellow.

### Tertiary
- **Line colours**, one per page, in the order of the navigation: Home blue (#2a62d6 / #5b8cff), Scores & luck teal (#0f8b8d / #2bb3b5), Lineups green (#4b8f2f / #6db34a), Draft violet (#7350d8 / #977cff), Trades & moves orange (#e0662b / #f08650), Odds & history magenta (#c2407e / #e0679f). Each is at least 3:1 against both the sheet and the board in both themes, which is the floor for a non-text mark. `ui/site.py` exposes them as `--fl-c-<page>` and the current page's as `--fl-page`.
- **Accent** (#2a62d6 / #5b8cff): Streamlit's `primaryColor` and `linkColor`, so widgets, sliders and toggles carry Home's blue. Also the fallback focus colour where no page colour is set.
- **Charts** keep their own validated data palette in `ui/common.py` (series, diverging and sequential scales per theme); it is not part of this token set and line colours never encode data.

### Neutral
- **Timetable Sheet** (#f3f3f0) / **Night Sheet** (#0d1118): page background.
- **Rail** (#ebebe6 / #0a0d13): the sidebar. **Panel** (#ebebe6 / #141a24): Streamlit's secondary background (inputs, table heads).
- **Ink** (#121417 / #e8ebef, 16.6:1 and 15.8:1): text, winning lineup points, the selected tab and nav link.
- **Ink Secondary** (#5a6068 / #929cab, 5.7:1 and 6.8:1): labels, captions, section labels, positions, slots, losing points.
- **Hairline** (#d8d9d3 / #232a36): row rules in tables and timetables, quiet tag and quiet flip outlines, expander borders.
- **Warn** (#8a5a00 / #e3b341) and **Out** (#b42318 / #ff7b72): injury tags only (Q and DTD warn; D, O, IR and the rest out).

### Named Rules
**The Line Colour Rule.** A page's line colour is a mark, never a fill and never text: the nav dot, the board's 1.5px edge, the 3px tab indicator, the link underline, the focus ring and the 7% row-hover tint. Text stays ink.

**The Signal Yellow Rule.** Yellow is the board's remark: a result, or the number behind a verdict. It never decorates, never fills a board and never marks a page.

## Typography

**Display Font:** Barlow Semi Condensed SemiBold (fallback Barlow, sans-serif), for every figure on a board.
**Body Font:** Barlow at 400, 500, 600 and 700 (fallback sans-serif), for everything else.

Both are self-hosted from `static/fonts/` under the SIL Open Font License and declared as `[[theme.fontFaces]]` in `.streamlit/config.toml`, so no visitor contacts a font service. Barlow's slightly rounded, signage-born shapes suit station lettering without imitating a dot-matrix display. Tabular figures (`font-feature-settings: "tnum" 1`) are on for the whole app.

### Hierarchy
- **Display** (Semi Condensed 600, 76px, line-height 1): Home's scores, one character per split-flap tile. Steps to 60px when the board is 761–1000px wide and 44px at 760px and under.
- **Headline** (Barlow 600, Streamlit's own h1 size, −0.01em): the page title, one per page.
- **Board figure** (Semi Condensed 600, 34px, line-height 1.1): a figure in a board cell when it is not tiled.
- **Title** (Barlow 600, 17px): team names on Home's board.
- **Body** (Barlow 400, 15px): verdict backing lines; Streamlit's own text keeps its default size. Lineup points are 16px, ink at 700 for the higher score in the row and ink secondary at 400 for the lower.
- **Flap** (Barlow 600, 14px): flip-cell faces. Verdict questions are 14px ink secondary.
- **Label** (Barlow 500, 13px): board row labels, records, details, tails, captions, status strip, tabs and nav at their own size.
- **Section label** (Barlow 600, 13px, ink secondary, no tracking): Home's section headings ("This week's verdicts", "Season so far", "Starting lineups").
- **Section heading** (Barlow 600, 17px, ink): Streamlit subheaders on league pages, the tab's question.
- **Small** (Barlow 500–600, 12px): table heads, positions, slots, the result pill, the time-zone note. Injury tags are 11px at 700 with 0.02em tracking.

### Named Rules
**The Condensed Figure Rule.** A figure on a board is Barlow Semi Condensed 600 with tabular figures; words on the board stay Barlow. Off the board, figures are Barlow and line up by tabular spacing, not by a second face.

## Layout

Streamlit's wide layout with top navigation and a sidebar; the main block starts at 3rem from the top so Home's board rises into the first viewport. The board spans the full content width (`margin: 4px 0 20px`).

- **Home:** a status strip (status left, win chance right, 13px ink secondary), the matchup board in two mirrored halves (`1fr 2px 1fr`) around a fixed centre seam, the verdict timetable (columns `96px 190px 1fr auto`: question, fixed-width flip cell, backing line, destination link), then the starting lineups mirrored about the same centre (`name | 64px points | 64px slot | 64px points | name`, `table-layout: fixed`), then the bench.
- **Rhythm:** 5px between tiles, 8px small gaps, 14px row padding, 16px gaps between grid columns and before tiles, 24–32px board cell padding, 32px above each section label.
- **Responsive:** the board's own width decides its layout through container queries on `.fl-bw` (the sidebar can leave anywhere from 450 to 1000px). Under 480px Home's halves stack (the seam becomes horizontal and the second half left-aligns); from 481 to 760px they stay side by side with 34px tiles, and from 761 to 1000px tiles are 46px. Home's verdict rows restack under 760px of content. Home's timetable and lineup columns narrow by viewport at 640px (points 44px, slot 40px; the backing line and destination wrap under the cell).

### Named Rules
**The One Board Rule.** The site has one dark board: Home's matchup. League pages get no headline board; their focal data stays in the charts and tables, set in the timetable grammar.

## Elevation & Depth

Flat. Depth comes from tone alone: the near-black board sits on the pale or night sheet, and tiles sit one step lighter on the board. There are no drop shadows and no gradients that imitate light.

**Shadow Vocabulary** (`box-shadow` is used only as drawn line, never as lift):
- `inset 0 0 0 1px var(--line)`: the outline of a quiet verdict tag or quiet flip cell.
- `0 0 0 2px var(--bg), 0 0 0 4px var(--fl-page)`: the focus ring on a flip cell, a 2px gap then 2px of the page's line colour.

### Named Rules
**The Flat Station Rule.** Nothing floats. If an element needs to stand out it moves onto the board; it never gains a shadow.

## Shapes

Gently rounded and mechanical. The board has 10px corners and clips its contents; tiles 6px (4px in row boards), flip cells and verdict tags 5px, the result pill and destination link focus box 4px, and Streamlit controls, expanders and tables 6px (`baseRadius = "0.375rem"`). Nav dots and destination dots are circles (10px and 8px). The board's edge is a 1.5px outline in the page's line colour, inset so it never changes the board's size. The nav and tabs carry a 3px bar underneath, with square ends.

### Named Rules
**The Seam Rule.** Board objects are split-flap hardware and show their seam: a 2px seam across every tile at mid-height, 5px hinge notches at both ends of every flip cell, and a 2px seam between Home's halves. Punctuation in a tiled number (the decimal point, a comma) is a narrow blank slot with no seam.

## Components

### Departure board
The page's focal point, a navy slab with a line-coloured edge. Home's matchup, in two forms: **halves** (exactly two cells around the centre seam, the second right-aligned; the losing score's tiles drop to board ink secondary) and **solo** (Home's no-game states as one cell with a 15px message). Built by `ui/board.py` (`Cell`, `board_html`) and `ui/home.py`, escaped HTML; the section carries `aria-label="Scoreboard"`.

### Split-flap tiles
One tile per character, 58 by 96px at full width, Semi Condensed 76px board ink on tile navy with a 2px seam across the middle. The group has `role="img"` and an `aria-label` of the whole number; each tile is `aria-hidden`. Hovering the group lifts every tile 3px with a 30ms stagger (250ms, `cubic-bezier(.22,1,.36,1)`).

### Flip cell
A focusable (`tabindex="0"`) split-flap module, 34px tall and at least 170px wide: the verdict on a navy front with hinge notches, the number behind it on a signal-yellow back. Hover, keyboard focus or tap rotates it 180° on its horizontal axis (450ms); on Home, hovering anywhere in the verdict row flips it too. Both faces stay in the DOM so screen readers read both; a hidden sizer keeps the width of the longer face. A **quiet** cell (a neutral verdict such as "Not final") has a transparent front outlined by a 1px hairline and ink text. Focus shows the two-step ring in the page's line colour. With reduced motion, the faces swap by opacity instead of rotating.

### Verdict timetable (Home)
Rows ruled by hairlines above and below: question (14px ink secondary), flip cell or static tag, backing line (15px ink), destination link. The **destination link** is 13px 600 ink with an 8px dot in the destination page's line colour; hovering the row nudges its trailing mark 4px right, hovering the link underlines it in that line colour, and focus draws a 2px accent outline. A static **verdict tag** is the flip cell's front without the flip: navy and board ink, or quiet with a hairline.

### Result pill
12px 600 signal ink on signal yellow, 3px by 9px, 4px corners, at the bottom left of your half of the board. States the result in words, so the win or loss never rests on colour.

### Top navigation
Streamlit's top navigation with its Material icons hidden. Each link is 500 weight ink secondary, preceded by a 10px dot in its page's line colour; hover turns the text ink and scales the dot to 1.4×; the current page is ink with a 3px underline in its line colour; focus is a 2px outline in the current page's colour.

On phones the navigation moves into the sidebar with the same dots and colours; the current page gets a 3px bar in its colour instead of a filled pill. Narrow windows fold the last pages into "N more ▾", styled as one more nav item. Once a league is open the sidebar starts collapsed.

### Tabs
Inactive tabs are 500 ink secondary; hover turns ink; the selected tab is 600 ink with a 3px indicator in the page's line colour.

### Focus and press
One focus ring everywhere: 2px in the page's line colour, 2px offset, keyboard focus only; selects and inputs get the same colour as a border plus a 1px ring. Buttons, expanders and nav links sink 1px for 80ms when pressed.

### Season strip (Home)
"Season so far" under the board: a 26 by 30px mark per finished week, a board tile for a win (bink letter) and a hairline outline for a loss (ink secondary). A 6px corner dot flags a lucky win (accent) or an unlucky loss (out red); the key lists only the flags present. The week on show carries a 2px accent ring; hover or focus rings it in ink secondary and shows the week's detail as a board-coloured line under the strip.

### Welcome board
With no league open, the welcome screen is a solo board: the site name as the page's h1 in board ink, "Season" and the season in split-flap tiles, then what the site is for. The open-league form follows below on the page.

### Lineup table (Home)
Hairline-ruled, mirrored about the slot column: names 500 with a 12px ink-secondary position, game and kickoff line; points centred in fixed 64px columns, the higher of each pair ink 700; slots 12px ink secondary. A row tints to 7% of the page's line colour on hover. A starters total row closes it without a rule. Injury tags follow the name as 11px 700 abbreviations in warn or out, with the full status in a visually hidden span.

### Chart tooltips
A line on the board: board navy with board ink, 13px, keys in board ink secondary and values at 600 with tabular figures, 5px corners and no shadow.

### Streamlit elements
Subheaders are 17px 600 ink section headings on league pages; captions are ink secondary at full opacity; `st.metric` values use Semi Condensed 600 with ink-secondary labels; expanders sit on hairline borders with 6px corners; links in markdown are ink with a 1px underline in the page's line colour that thickens to 3px on hover. Every Streamlit 1.68 `data-testid` the stylesheet targets is pinned in `ui/site.py` `TESTIDS`.

### Tables
Every league-page table goes through `ui/tables.py` (treatment B, owner 2026-12-20), because Streamlit draws `st.dataframe` on a canvas that CSS can't reach. Values never change, so sorting and search work as before.
- **Your team:** the visitor's row is tinted in the page's line colour (12% light, 18% dark) and set in 600.
- **Signed numbers:** any column whose format shows a sign (`%+`) is coloured from the validated diverging palette: blue when positive, red when negative, ink at zero.
- **Heat scale:** one key column per table. Diverging (blue to red, symmetric about zero; the near-zero middle is left unfilled) for good-or-bad measures such as luck, +/- par and net points; sequential (light to deep blue) for ratings and rates such as efficiency, Elo and playoff odds. Strong cells switch to the palette's strong cell text. In dark mode the lowest sequential step is left unfilled, and a column with two or fewer distinct values gets no heat at all.
- **Bars:** a thin ProgressColumn behind totals and shares (PF, bench points, started points, projected wins); a rate (every value between 0 and 1) fills only at 100%.
- Columns without an explicit format keep Streamlit's tidy display (whole numbers bare, others to four decimals).
- **Sparklines:** week-by-week shapes (weekly scores, Elo by week, odds by week) are LineChartColumns in the neutral slate, on one y-scale per column so teams compare.
- **Spotlight:** on Standings, Efficiency and Draft rankings a row can be selected; the tab's chart then highlights and names that team instead of yours.
- The pinned identifying column stays in Streamlit's faded style (it can't be overridden); see decisions.md.

## Do's and Don'ts

### Do:
- **Do** keep the dark board to Home's matchup; don't add headline boards or banners to the league pages.
- **Do** send every league-page table through `ui/tables.py` and give it at most one heat column; bars only on totals and shares.
- **Do** build boards, tiles and flip cells through `ui/board.py` and colour them from `ui/theme.py` tokens emitted as `light-dark()` pairs; never hard-code a hex in CSS.
- **Do** set board figures in Barlow Semi Condensed 600 with tabular figures, and give every tiled number an `aria-label` of the whole value.
- **Do** put the number behind a verdict on a flip cell's signal-yellow back, keep both faces in the DOM, and make the cell focusable.
- **Do** use a page's line colour only as a mark: nav dot, 1.5px board edge, 3px tab indicator, link underline, focus ring, 7% row tint.
- **Do** keep every motion under 0.5s on `cubic-bezier(.22,1,.36,1)` and give it a `prefers-reduced-motion` fallback that swaps instead of moving.
- **Do** let the board's own width drive its layout with container queries (480px, 760px and 1000px).

### Don't:
- **Don't** use white cards, KPI tiles, coloured chips or stat badges: the category default this world refuses.
- **Don't** put a second dark board on a page, or a board below a chart.
- **Don't** set text in a line colour, fill a surface with one, or use signal yellow for anything but a result or the number behind a verdict.
- **Don't** add drop shadows or gradients; `box-shadow` draws only inset hairlines and focus rings.
- **Don't** add JavaScript or a font service; styling is CSS through `st.html` and fonts come from `static/fonts/`.
- **Don't** let win or loss rest on colour alone: pair it with words (the result pill) or weight (700 for the higher lineup score).
- **Don't** target a Streamlit `data-testid` without adding it to `TESTIDS` in `ui/site.py`.
