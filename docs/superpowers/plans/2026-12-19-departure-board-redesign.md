# Departure Board Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle all six pages in the owner-approved "departure board" world: a dark board for each page's focal numbers, a line colour per page, and verdict cells that flip on hover or focus to show the number behind them.

**Architecture:** One token module (`ui/theme.py`) is the single source of colours for both themes. A site-wide stylesheet (`ui/site.css`, injected by `ui/site.py`) restyles Streamlit's own components through their `data-testid` attributes and sets the page's line colour. A shared board component (`ui/board.py`) replaces each tab's `st.metric` headline row with escaped HTML rendered by `st.html`. Home's scoreboard and verdicts move onto the same component vocabulary. CSS only, no JavaScript.

**Tech Stack:** Python 3.13, Streamlit 1.68.0 (pinned), Altair 6.4, pytest, Playwright (pre-installed Chromium) for screenshots.

**Spec:** `.impeccable/surfaces/app-py.md` (direction contract and surface brief). The approved sketch is `.impeccable/mocks/decision/board.html` (light) and `board-dark.html`; the build matches its composition, type and motion.

## Global Constraints

- Streamlit stays `==1.68.0`; no new runtime dependency in `requirements.txt`.
- No JavaScript anywhere: no `<script`, no `on*=` attributes, no `javascript:` URLs in any HTML or CSS the app emits.
- Fonts are self-hosted from `static/fonts/` (no font service). Barlow 400/500/600/700 and Barlow Semi Condensed 600, from github.com/google/fonts `ofl/barlow` and `ofl/barlowsemicondensed`, with their `OFL.txt`.
- Every string from league data goes through `html.escape` before it joins HTML.
- Copy follows `docs/design/copy-fantasy-league-tracker.md`: sentence case, numbers first, verdicts describe results not people, no all-caps.
- Locked metric definitions are not touched; boards only display numbers the pages already compute.
- Owner's focal-board rule: a page or tab focused on one team shows that team's headline; a page or tab focused on the league shows the league's headline.
- Motion: flips 450 ms, lifts 250 ms; everything under `@media (prefers-reduced-motion: reduce)` swaps instantly (`transition: none`, flip shown as a plain face swap).
- Laptop-first; at ≤ 640 px wide, no board or table forces sideways scrolling.
- Before every push to `main`: full `pytest`, plus light and dark Playwright screenshots of all six pages.

## Review Focus

1. **Keyboard and touch users can't hover.** A flip cell must also turn on `:focus-visible`/`:focus-within` (it carries `tabindex="0"`), and its back-face text is in the DOM for screen readers. Tested in Task 3.
2. **Long team and player names** (40+ characters, emoji, `<`/`&`) inside board cells and split-flap tiles must wrap or truncate with the full text kept, never overflow the board, and stay escaped. Tested in Tasks 3 and 4.
3. **Missing data on a board:** no trades, no playoff bracket yet, a bye week, a tie, an unscored week, a projection-only (not started) matchup. The board shows the existing empty message or omits the cell; it never shows "nan" or raises. Tested in Tasks 4–6.
4. **Theme switch mid-session:** colours come from `theme_mode()` at render time; dark-theme text keeps ≥ 4.5:1 and line-colour marks ≥ 3:1 against their ground. Tested in Task 1.
5. **Streamlit markup drift:** the site CSS targets `data-testid` names. A test pins the exact set of test ids the stylesheet uses, so a Streamlit bump fails loudly instead of silently unstyling. Tested in Task 2.

---

### Task 1: Theme tokens, fonts and Streamlit theme

**Files:**
- Create: `ui/theme.py`, `static/fonts/Barlow-{Regular,Medium,SemiBold,Bold}.ttf`, `static/fonts/BarlowSemiCondensed-SemiBold.ttf`, `static/fonts/OFL-Barlow.txt`, `tests/test_tokens.py`
- Modify: `.streamlit/config.toml`, `tests/test_theme.py`, `ui/home.py` (drop its own `THEME` dict and use `ui.theme.TOKENS`)
- Delete: `static/fonts/Geist-Variable.ttf`, `static/fonts/OFL-Geist.txt` (after nothing references them)

**Interfaces:**
- Produces: `TOKENS: dict[str, dict[str, str]]` keyed `"light"`/`"dark"`; `PAGE_COLOURS: dict[str, dict[str, str]]` keyed by page key (`home`, `scores`, `lineups`, `draft`, `moves`, `odds`) then mode; `tokens() -> dict[str, str]` (current mode's tokens, from `ui.common.theme_mode()`); `css_vars(scope: str) -> str` returning `"<scope>{--k:v;...}"` for the current mode; `contrast(a: str, b: str) -> float` (WCAG ratio).

Token values (light / dark), copied from the approved sketch:

| key | light | dark |
|---|---|---|
| bg | `#f3f3f0` | `#0d1118` |
| rail | `#ebebe6` | `#0a0d13` |
| ink | `#121417` | `#e8ebef` |
| ink2 | `#5a6068` | `#929cab` |
| line | `#d8d9d3` | `#232a36` |
| field | `#ffffff` | `#141a24` |
| board | `#0e1a2e` | `#05080d` |
| bink | `#f1f0ea` | `#f1f0ea` |
| bink2 | `#8f9bb0` | `#7d899c` |
| tile | `#16243c` | `#101824` |
| seam | `#0a1322` | `#020407` |
| hot | `#ffd45c` | `#ffd45c` |
| hotink | `#1b1500` | `#1b1500` |
| warn | keep Home's current value | keep Home's current value |
| out | keep Home's current value | keep Home's current value |

Page colours (light / dark): home `#2f6fe4`/`#5b8cff`, scores `#0f8b8d`/`#2bb3b5`, lineups `#4b8f2f`/`#6db34a`, draft `#7350d8`/`#977cff`, moves `#e0662b`/`#f08650`, odds `#c2407e`/`#e0679f`. If a colour fails the 3:1 test below, darken it (light) or lighten it (dark) in steps of 4% lightness until it passes, and record the final value in the commit message.

- [ ] **Step 1: Write the failing tests** in `tests/test_tokens.py`

```python
from ui.theme import TOKENS, PAGE_COLOURS, contrast

def test_text_contrast_both_themes():
    for mode, t in TOKENS.items():
        assert contrast(t["ink"], t["bg"]) >= 7, mode
        assert contrast(t["ink2"], t["bg"]) >= 4.5, mode
        assert contrast(t["bink"], t["board"]) >= 7, mode
        assert contrast(t["bink2"], t["board"]) >= 4.5, mode
        assert contrast(t["hotink"], t["hot"]) >= 7, mode

def test_page_colours_are_visible_marks():
    for page, modes in PAGE_COLOURS.items():
        for mode, c in modes.items():
            assert contrast(c, TOKENS[mode]["bg"]) >= 3, (page, mode)

def test_six_pages_have_colours():
    assert set(PAGE_COLOURS) == {"home", "scores", "lineups", "draft", "moves", "odds"}
```

Update `tests/test_theme.py`: `PALETTE` becomes light `backgroundColor #f3f3f0, secondaryBackgroundColor #ebebe6, textColor #121417, borderColor #d8d9d3, primaryColor #2f6fe4, linkColor #2f6fe4` and dark `#0d1118, #141a24, #e8ebef, #232a36, #5b8cff, #5b8cff`; `SIDEBAR` light `#ebebe6`, dark `#0a0d13`; `font == "Barlow, sans-serif"`; `fontFaces` lists the five TTFs with weights 400, 500, 600, 700 (family `Barlow`) and 600 (family `Barlow Semi Condensed`); `test_font_file_is_in_the_repo` checks each file is over 50 000 bytes.

- [ ] **Step 2: Run them to verify they fail**

Run: `python -m pytest tests/test_tokens.py tests/test_theme.py -v`
Expected: FAIL (`ModuleNotFoundError: ui.theme`, palette mismatch)

- [ ] **Step 3: Implement** `ui/theme.py` (tables above; `contrast` uses the WCAG relative-luminance formula), download the fonts with `curl` from `raw.githubusercontent.com/google/fonts/main/ofl/...`, update `config.toml` (`[theme] font = "Barlow, sans-serif"`, `baseRadius = "0.375rem"`, five `[[theme.fontFaces]]`, both palettes and sidebars from the tokens) and point `ui/home.py`'s `_vars()` at `css_vars(".home")`. Remove Geist files and every reference to them (`grep -rn Geist` returns only docs history).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `python -m pytest -q`
Expected: all pass (no new failures in `test_home_render.py`)

- [ ] **Step 5: Commit**

```bash
git add ui/theme.py static/fonts .streamlit/config.toml tests/test_tokens.py tests/test_theme.py ui/home.py
git commit -m "Departure board tokens, Barlow fonts and Streamlit theme"
```

### Task 2: Site-wide stylesheet and page line colour

**Files:**
- Create: `ui/site.css`, `ui/site.py`, `tests/test_site_css.py`
- Modify: `app.py` (replace the inline focus-ring `st.html` near the end with `site.inject()`; call `site.page_accent(key)` at the top of `home()` and of `league_page(...).run`), `ui/common.py` (`chart()` font becomes `"Barlow, system-ui, sans-serif"`)

**Interfaces:**
- Consumes: `ui.theme.tokens`, `ui.theme.css_vars`, `ui.theme.PAGE_COLOURS`
- Produces: `site.inject() -> None` (one `st.html("<style>…</style>")` with `:root` variables `--fl-*` for the current mode plus `site.css`); `site.page_accent(page: str) -> None` (one `st.html` setting `--fl-page` to that page's colour); `site.TESTIDS: frozenset[str]` listing every `data-testid` the stylesheet targets.

What the stylesheet does (selectors are Streamlit 1.68's; confirm each in the running app with the browser's inspector):
- Top nav (`stTopNavLink`): Barlow 500 15 px; a 10 px dot before each link in its page colour (`:nth-of-type(1..6)` in the `PAGES` order of `app.py`); the current link (`[aria-current="page"]` or the active class Streamlit sets) gets a 3 px underline in `--fl-page`; the dot scales to 1.4 on hover (250 ms); keeps the existing 2 px focus ring, now in `--fl-page`.
- Headings (`st.title` → `h1`): Barlow 600 30 px, −0.01em. `st.subheader` → 13 px, 600, `--fl-ink2` (section label style); captions 13 px `--fl-ink2`.
- Tabs (`stTabs`): the selected tab's highlight bar and text in `--fl-page`; tab text Barlow 500 14 px.
- Dataframes (`stDataFrame`): header row `--fl-rail` with 12 px 500 labels; row hover tint `color-mix(in srgb, var(--fl-page) 7%, transparent)` where Streamlit's grid allows it (if not, leave it and note it).
- Remaining `st.metric` (`stMetric`): value in Barlow Semi Condensed 600; label 13 px `--fl-ink2`.
- Expanders, selects and inputs: 1 px `--fl-line` border, 6 px radius, `--fl-field` fill.
- Links in `stMarkdown`: ink with a `--fl-page` underline that thickens on hover.

- [ ] **Step 1: Write the failing tests** in `tests/test_site_css.py`

```python
import re
from ui import site

CSS = site.CSS

def test_no_javascript():
    assert "<script" not in CSS.lower() and "javascript:" not in CSS.lower() and "expression(" not in CSS

def test_testids_pinned():
    used = set(re.findall(r'data-testid="([^"]+)"', CSS))
    assert used == set(site.TESTIDS)

def test_every_page_has_a_nav_dot():
    for n in range(1, 7):
        assert f":nth-of-type({n})" in CSS

def test_reduced_motion_disables_transitions():
    assert "@media (prefers-reduced-motion: reduce)" in CSS
```

Also a render test: `AppTest.from_file("app.py").run()` produces no exception and its first `html` element contains `--fl-page`.

- [ ] **Step 2: Run to verify they fail** — `python -m pytest tests/test_site_css.py -v` → FAIL (`ImportError`)

- [ ] **Step 3: Implement** `ui/site.py` (reads `site.css` once at import as `CSS`; `TESTIDS` literal) and `ui/site.css`; wire `app.py`.

- [ ] **Step 4: Run** `python -m pytest -q` → all pass. Then start `streamlit run app.py --server.headless true` and take a light and a dark screenshot of Home and Scores & luck to confirm the nav dots, underline and tab colour land (fix selectors that don't match before committing).

- [ ] **Step 5: Commit** — `git commit -m "Site-wide stylesheet: line colour per page, nav, tabs, tables"`

### Task 3: Board component with split-flap tiles and flip cells

**Files:**
- Create: `ui/board.py`, `ui/board.css`, `tests/test_board.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Cell: label: str; value: str; detail: str = ""; back: str = ""; tiles: bool = False; win: bool | None = None`
  - `board_html(cells: list[Cell], aria_label: str, halves: bool = False) -> str`. With `halves=True` it draws exactly two cells mirrored about a 2 px centre seam (Home's matchup); otherwise 1–4 cells in equal columns.
  - `flap_html(front: str, back: str, quiet: bool = False) -> str`: the verdict flip cell (`<span class="flap" tabindex="0">` with a front and a back face; both faces in the DOM).
  - `tiles_html(value: str) -> str`: one `<span class="d" aria-hidden="true">` per character, `.` rendered as the narrow point tile, wrapped in `<span class="tiles" aria-label="{value}">`.
  - `render_board(cells, aria_label, halves=False) -> None`: `st.html` of `<style>{css_vars(".fl-board-wrap")}{BOARD_CSS}</style>` plus the board.
- Look (from the sketch): board fill `--board`, text `--bink`/`--bink2`, 10 px radius, 26 px × 32 px padding per cell; tiles 76 px Barlow Semi Condensed 600 on `--tile` with a 2 px `--seam` line at 50 % height, lifting 3 px on hover with a 30 ms stagger; the flap's front is `--board` with a 4 px `--hot` edge, its back `--hot` with `--hotink` text; at ≤ 640 px, tiles shrink to 44 px and `halves` stack vertically.

- [ ] **Step 1: Write the failing tests**

```python
from ui.board import Cell, board_html, flap_html, tiles_html

def test_values_and_labels_escaped():
    out = board_html([Cell("<b>", "A&B", detail="x<y", back="'q'")], "Board")
    assert "&lt;b&gt;" in out and "A&amp;B" in out and "x&lt;y" in out and "<b>" not in out

def test_flap_is_focusable_and_keeps_both_faces():
    out = flap_html("Unlucky loss", "12–3 vs everyone")
    assert 'tabindex="0"' in out and "Unlucky loss" in out and "12–3 vs everyone" in out

def test_no_flap_without_back_text():
    assert "flap" not in board_html([Cell("Luck", "+1.4")], "Board")

def test_tiles_are_read_as_one_number():
    out = tiles_html("112.4")
    assert 'aria-label="112.4"' in out and out.count('aria-hidden="true"') == 5

def test_halves_needs_two_cells():
    import pytest
    with pytest.raises(ValueError):
        board_html([Cell("a", "1")], "Board", halves=True)

def test_long_names_wrap():
    out = board_html([Cell("Team", "x" * 60)], "Board")
    assert "overflow-wrap" in __import__("ui.board", fromlist=["BOARD_CSS"]).BOARD_CSS

def test_no_javascript():
    from ui.board import BOARD_CSS
    out = board_html([Cell("a", "1", back="b")], "B") + BOARD_CSS
    assert "<script" not in out and " on" not in out.replace(" one", "")
```

- [ ] **Step 2: Run to verify they fail** — `python -m pytest tests/test_board.py -v` → FAIL (`ImportError`)
- [ ] **Step 3: Implement** `ui/board.py` and `ui/board.css` (flip: `.flap:hover .card, .flap:focus-visible .card, .flap:focus-within .card { transform: rotateX(-180deg) }`; reduced motion swaps faces with `opacity` and no transform).
- [ ] **Step 4: Run** `python -m pytest tests/test_board.py -q` → PASS
- [ ] **Step 5: Commit** — `git commit -m "Board component: split-flap tiles and focusable flip cells"`

### Task 4: Home on the board

**Files:**
- Modify: `metrics/matchup.py` (add `back: str = ""` to `Verdict`), `ui/home.py`, `ui/home.css`
- Test: `tests/test_matchup.py`, `tests/test_home_render.py`

**Interfaces:**
- Consumes: `board_html(..., halves=True)`, `flap_html`, `tiles_html` from Task 3; `css_vars` from Task 1.
- Produces: `Verdict.back` — the luck verdict's back text is `f"{_record(w, l, t)} vs everyone"`; the lineup verdict's is `"0.0 on the bench"` for Perfect, otherwise `f"{left:.1f} on the bench"`.

Home's layout (from the sketch): week/status strip (`Week 15 · Final · …` left, win-chance text right); the matchup as `board_html(halves=True)`: team, record ("· you" on the visitor's side), score as tiles, under the visitor's half a `--hot` pill with the result text (`m.result`) and the week rank; the verdict rows as a four-column grid (`110px 190px 1fr 170px`): question, `flap_html(tag, back, quiet)`, backing line, destination link with the target page's colour dot and an arrow that nudges 4 px on row hover; the lineup and bench tables with `table-layout: fixed` so the two points columns and the slot column sit on the page's centre line, the opponent's points left-aligned. The solo (bye) and not-started states keep their current content inside the same board.

- [ ] **Step 1: Write the failing tests** — in `tests/test_matchup.py`, assert the existing unlucky-loss fixture's verdict has `back == "13–2 vs everyone"` (use the fixture's own numbers) and a lineup "Cost you the win" fixture has `back == "12.2 on the bench"` (use its numbers). In `tests/test_home_render.py`, replace the two score assertions with `'class="score win"' in out and 'aria-label="167.7"' in out` and `'aria-label="152.7"' in out`; add `test_verdict_flap_present` (both the tag and the back text are in `verdicts_html(M)`, and `tabindex="0"` appears twice) and `test_lineup_table_fixed_layout` (`"table-layout: fixed"` in `ui.home.CSS`).
- [ ] **Step 2: Run** `python -m pytest tests/test_matchup.py tests/test_home_render.py -v` → the new assertions FAIL
- [ ] **Step 3: Implement** the `Verdict.back` values, the new Home markup and `home.css`
- [ ] **Step 4: Run** `python -m pytest -q` → PASS; screenshot Home light and dark at 1440 × 900 and 390 × 844 against `.impeccable/mocks/decision/board.html`
- [ ] **Step 5: Commit** — `git commit -m "Home on the departure board: split-flap scores, flip verdicts, centred lineups"`

### Task 5: Boards on Scores & luck and Lineups

**Files:**
- Modify: `ui/tier1.py` (`standings_tab`), `ui/tier2.py` (`efficiency_tab`, `inspector_tab`)
- Test: `tests/test_board_pages.py` (new)

**Interfaces:**
- Consumes: `Cell`, `render_board` (Task 3).
- Produces: `standings_cells(s: pd.DataFrame) -> list[Cell]`, `efficiency_cells(s: pd.DataFrame) -> list[Cell]` and `inspector_cells(e) -> list[Cell]`, each a pure function next to its tab, so tests need no Streamlit.

Board content (replaces the `st.metric` row in place; the rest of each tab is unchanged):
- Standings & luck (league): Luckiest team (value = team, detail = `f"{luck:+.2f} wins vs. all-play"`, back = `f"{actual_wins:g} wins, {expected_wins:.1f} expected"`); Unluckiest team (same form); Best all-play (detail = `f"{ap_win_pct:.1%} all-play win%"`).
- Efficiency (league): Most efficient, Least efficient (detail = `f"{efficiency:.1%} of optimal"`, back = `f"{bench_left:.1f} pts left on the bench"`), Most losses the bench would have won (detail = `f"{n} losses"`).
- Inspector (one team-week, team-focused): Actual, Optimal, Left on bench, Result (values exactly as today's metrics, with Actual and Optimal as tiles).

- [ ] **Step 1: Write the failing tests** — build a three-team `summary` frame by hand and assert `standings_cells` returns labels `["Luckiest team", "Unluckiest team", "Best all-play"]` with the right team in each and the details formatted as above; the same for `efficiency_cells`; a single-team league returns cells without raising; a NaN luck never prints "nan".
- [ ] **Step 2: Run** `python -m pytest tests/test_board_pages.py -v` → FAIL
- [ ] **Step 3: Implement** the cell builders and swap `st.columns`/`st.metric` for `render_board`
- [ ] **Step 4: Run** `python -m pytest -q` → PASS (the smoke tests render both pages on the ingested league)
- [ ] **Step 5: Commit** — `git commit -m "Scores & luck and Lineups headline boards"`

### Task 6: Boards on Draft, Trades & moves, and Odds & history

**Files:**
- Modify: `ui/draft.py` (`overview`, `profiles`), `ui/tier3.py` (`trades_tab`), `ui/tier4.py` (`playoff_tab`, `title_tab`)
- Test: `tests/test_board_pages.py`

**Interfaces:**
- Produces: `draft_overview_cells(g, teams, labels) -> list[Cell]`, `draft_profile_cells(s, n_teams) -> list[Cell]`, `trades_cells(sides, labels) -> list[Cell]`, `playoff_cells(tb, labels, n_po, left) -> list[Cell]`, `title_cells(d) -> list[Cell]`.

Board content:
- Draft overview (league): today's four metrics (best draft, league hit rate, league bust rate, biggest steal), with back on Best draft = `f"{hits} hits, {busts} busts"`.
- Draft team profile (team-focused): today's five metrics; Draft rank as tiles.
- Trades (league, new board above the table, from `tr.net_by_team(sides)`): Most net from trades (team, detail `f"{net:+.1f} pts over {trades} trades"`); Fewest net (same form); Biggest single trade (detail `f"Week {week} · margin {margin:.1f}"`). Omitted when there are no scored trades (the existing "No completed trades." stays).
- Playoff odds (league): Playoff favourite outside the clinched teams (highest `p_playoffs` < 1, detail as a percentage); Last team in (seed `n_po` by today's sort) and First team out (seed `n_po + 1`), each with `p_playoffs`, and while `left > 0` back = `f"{p_if_win:.0%} if they win next, {p_if_lose:.0%} if they lose"`. When every spot is decided, one cell: "Playoff field set".
- Championship odds (league): Title favourite (`p_title`), Most likely title game (`p_final`).

- [ ] **Step 1: Write the failing tests** — hand-built frames: trades with no scored rows → `[]`; a 4-team odds table with `n_po = 2` → labels `["Playoff favourite", "Last team in", "First team out"]` and the right teams; all-clinched → one cell "Playoff field set"; percentages never print "nan%".
- [ ] **Step 2: Run** → FAIL
- [ ] **Step 3: Implement** the builders and swap the metric rows (or add the board where there was none)
- [ ] **Step 4: Run** `python -m pytest -q` → PASS
- [ ] **Step 5: Commit** — `git commit -m "Draft, Trades and Odds headline boards"`

### Task 7: Verification, review, docs and deploy

**Files:**
- Create: `DESIGN.md`, `.impeccable/design.json` (by the Impeccable documenter), `.impeccable/review/*.png`
- Modify: `docs/design/visual-direction.md` (replaced by a pointer to `DESIGN.md`), `docs/design/decisions.md` (new entry), `docs/design/copy-fantasy-league-tracker.md` ("Power ratings" → "Power rankings", a deferred minor in this path)

- [ ] **Step 1:** Run `.claude/skills/impeccable/scripts/impeccable detect --json` on the changed UI files and fix mechanical findings.
- [ ] **Step 2:** Capture every page, light and dark, at 1440 × 900 and 390 × 844, plus hover and focus states of a flap, a tile and a nav link, into `.impeccable/review/` (`impeccable first-viewport` for Home).
- [ ] **Step 3:** Fresh finish review (`impeccable-finish-reviewer`) with the contract, captures and sketch; batch its fixes, recapture, verdict pass.
- [ ] **Step 4:** Fresh code reviewer on the whole branch (superpowers:requesting-code-review); fix findings.
- [ ] **Step 5:** Documenter writes `DESIGN.md` and the sidecar; add the decisions entry ("Departure board world replaces Geist minimal", decided by the owner, 2026-12-19).
- [ ] **Step 6:** Full `python -m pytest -q` → all pass. Ask the owner before merging to `main`, since a push redeploys; after the push, tell them to Reboot the app (`DEPLOY.md`).
