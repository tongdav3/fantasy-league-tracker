# Home Matchup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Home's league list with your team's weekly matchup (scoreboard, luck and lineup verdicts, both starting lineups, your bench), in the approved minimal visual style.

**Architecture:** A pure module `metrics/matchup.py` turns the stored tables into one `Matchup` value for a team and week (status, scores, verdicts, lineups, bench marks). `ui/home.py` renders that value as escaped HTML through `st.html`, styled by `ui/home.css`. `app.py` keeps the chosen team per league in session state and in the URL (`t=`), and shows the welcome form, the team picker or the matchup depending on state. Theme colours and the self-hosted Geist font move into `.streamlit/config.toml`.

**Tech Stack:** Python 3.13, Streamlit 1.68 (`st.html`, `AppTest`), pandas, pytest.

**Spec:** `docs/design/ia-weekly-summary.md`, `docs/design/wireframes-weekly-summary.html` (screens 2–5), `docs/design/copy-fantasy-league-tracker.md` (Home sections), `docs/design/states-fantasy-league-tracker.md` (Home rows), `docs/design/accessibility-fantasy-league-tracker.md` (Home table, verdict links), `docs/design/visual-direction.md`, `docs/design/visual-home.html`.

## Global Constraints

- Streamlit components only; no custom JavaScript. CSS through `st.html` is allowed.
- Never commit `.streamlit/secrets.toml`.
- Every push to `main` redeploys the public site: run the full `pytest` suite and light and dark Playwright screenshots of Home before pushing.
- Locked definitions are unchanged: all-play, luck in wins, greedy optimal lineup with exact repair (`metrics.lineups.optimal_lineups`).
- Weekly luck verdict: a loss is "Unlucky loss" when the team beat at least half the other teams that week (all-play share ≥ 0.5); a win is "Lucky win" when it beat fewer than half; otherwise "Expected win" / "Expected loss". Regular-season weeks only.
- Copy comes verbatim from the copy deck. Sentence case; no all-caps; Home captions join parts with commas, not middle dots.
- Palette, light / dark: page `#f6f7f8` / `#12151a`; sidebar `#eff1f3` / `#0e1115`; panel `#eceef1` / `#1a1e25`; ink `#15181c` / `#e7eaee`; secondary ink `#5b636d` / `#98a1ac`; line `#dfe2e6` / `#272c34`; accent `#2d5bd7` / `#7da2ff`.
- Font: Geist, self-hosted from `static/fonts/Geist-Variable.ttf`; tabular figures on.
- The Home matchup and bench are HTML `<table>` elements with `<th>` header cells (not `st.dataframe`).
- All team and player names pass through `html.escape` before going into HTML.

## Review Focus

- A team or player name containing `<`, `&` or quotes: shows literally, never breaks the HTML. Test in Task 3.
- A `t=` value in the URL for a team that isn't in the league, or malformed (`t=abc`): Home shows the team picker with the stale-team line, no exception. Test in Task 4.
- The opponent's roster has more or fewer starters than yours (empty slot on one side): the table pads the short side with "Empty slot" rows, no misaligned rows. Test in Task 1.
- A week with no matchup row at all for the team (eliminated in the playoffs): "season is over" message, no exception. Test in Task 1.
- An ESPN league (one-team playoff-bye matchup, different slot names such as `RB/WR/TE`): renders without exception. Test in Task 4 (smoke test over every stored league).

Deferred, by decision of this plan: the "consolation" heading (Sleeper's losers bracket isn't stored in a form that marks it per matchup); playoff weeks show "Week ⟨n⟩ · playoffs" for every team. Logged in `docs/design/decisions.md` in Task 5.

---

### Task 1: Matchup model

**Files:**
- Create: `metrics/matchup.py`
- Test: `tests/test_matchup.py`

**Interfaces:**
- Consumes: `metrics.team_scores.games(matchups, weeks)`; `metrics.lineups.optimal_lineups(roster_players, players, meta, weeks)`.
- Produces:
  - `default_week(meta: dict) -> int`: `meta["current_week"]` if it is in `meta["weeks_with_matchups"]`, else the largest week in that list.
  - `week_status(week: int, meta: dict, nfl_schedule: pd.DataFrame, now_ms: int) -> str` returning one of `"not_started"`, `"in_progress"`, `"stats_pending"`, `"final"`. Not started: every kickoff that week is after `now_ms`. In progress: at least one kickoff before and one after, or the last kickoff less than 4 hours before `now_ms`. Otherwise `"final"` if `week <= meta["final_through_week"]`, else `"stats_pending"`.
  - `@dataclass(frozen=True) PlayerLine(name: str, position: str, slot: str, points: float | None, projected: float | None, note: str | None)`. `points` is `None` when the player hasn't played yet; `note` is `"Yet to play"`, `"Bye"`, `"Empty slot"` or a bench mark.
  - `@dataclass(frozen=True) Verdict(tag: str, line: str, quiet: bool)`
  - `@dataclass(frozen=True) Matchup(kind: str, week: int, phase: str, status: str, team: str, team_record: str, opp: str | None, opp_record: str | None, score: float | None, opp_score: float | None, result: str, luck: Verdict | None, lineup: Verdict | None, starters: list[tuple[PlayerLine, PlayerLine | None]], bench: list[PlayerLine])`. `kind` is `"game"`, `"bye"` (regular-season, no game), `"playoff_bye"` (one-team matchup in a playoff week), `"season_over"` (no row in a playoff week) or `"before_week_1"`.
  - `build_matchup(tables: dict, meta: dict, team_id: int, week: int, now_ms: int) -> Matchup`

- [ ] **Step 1: Write the failing tests** with a synthetic 4-team league (2 starter slots, `QB` and `FLEX`, one bench player each) built in a fixture:

```python
def test_default_week_prefers_current_week(): assert default_week({"current_week": 15, "weeks_with_matchups": [1, 15]}) == 15
def test_default_week_falls_back_to_last_week(): assert default_week({"current_week": 16, "weeks_with_matchups": [1, 15]}) == 15
def test_status_not_started_before_first_kickoff(league): assert week_status(3, league.meta, league.sched, now_ms=KICK - 1) == "not_started"
def test_status_in_progress_between_kickoffs(league): assert week_status(3, ..., now_ms=KICK + 1) == "in_progress"
def test_status_stats_pending_after_week_until_final(league): ...  # week 3 > final_through_week 2 -> "stats_pending"
def test_status_final(league): ...  # week 2 -> "final"
def test_unlucky_loss(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert (m.result, m.luck.tag) == ("Lost by 15.0", "Unlucky loss")   # team 1 scores 2nd of 4, loses
    assert "you'd have gone 2–1" in m.luck.line
def test_lucky_win(league): ...      # team 3 scores 3rd of 4, wins -> "Lucky win"
def test_expected_win_and_loss(league): ...
def test_perfect_lineup(league): assert build_matchup(...).lineup == Verdict("Perfect", "You started your best possible lineup.", quiet=True)
def test_lineup_cost_the_win(league):
    v = build_matchup(... team_id=2 ...).lineup
    assert v.tag == "Cost you the win" and v.line.startswith("Your best possible lineup would have scored")
def test_bench_mark_names_the_starter(league):
    m = build_matchup(... team_id=2 ...)
    assert m.bench[0].note == "Scored 3.1 more than Alpha Two"
def test_in_progress_verdicts_and_yet_to_play(league):
    m = build_matchup(..., week=3, now_ms=KICK + 1)
    assert m.luck.tag == "Not final" and m.starters[0][0].note == "Yet to play" and m.starters[0][0].points is None
def test_not_started_uses_projections(league):
    m = build_matchup(..., week=3, now_ms=KICK - 1)
    assert m.status == "not_started" and m.luck.tag == "Not started" and m.starters[0][0].projected == 14.2
def test_playoff_week_luck_is_regular_season_only(league):
    assert build_matchup(..., week=4, ...).luck == Verdict("Regular season only", "Luck is judged on regular-season weeks, as on Scores & luck.", quiet=True)
def test_playoff_bye(league): assert build_matchup(..., team_id=4, week=4, ...).kind == "playoff_bye"
def test_season_over(league): assert build_matchup(..., team_id=3, week=5, ...).kind == "season_over"
def test_regular_season_bye(league): assert build_matchup(..., team_id=4, week=1, ...).kind == "bye"
def test_uneven_starters_pad_with_empty_slot(league): ...  # opponent missing a FLEX row -> pair (PlayerLine, PlayerLine(note="Empty slot"))
def test_nfl_bye_player_note(league): ...  # starter whose nfl_team has no schedule row that week -> note "Bye"
```

- [ ] **Step 2: Run** `pytest tests/test_matchup.py -v`. Expected: FAIL, `ModuleNotFoundError: metrics.matchup`.

- [ ] **Step 3: Implement `metrics/matchup.py`** with the interfaces above. Result strings: `"Won by ⟨m⟩"`, `"Lost by ⟨m⟩"`, `"Tied"`, and while in progress `"Leading by ⟨m⟩"` / `"Trailing by ⟨m⟩"` (one decimal). Ordinal rank text: `1st`, `2nd`, `3rd`, `4th`… Luck and lineup lines use the copy deck's Home rows verbatim with values filled in. Bench mark: for each bench player, the largest positive difference to a starter whose slot the bench player is eligible for (`meta["slot_eligibility"]`); note `"Scored ⟨x⟩ more than ⟨starter name⟩"`. Before week 1 (no matchup week has started and `week == min(weeks_with_matchups)` with status `"not_started"` and no games in any earlier week) gives `kind="before_week_1"`.

- [ ] **Step 4: Run** `pytest tests/test_matchup.py -v`. Expected: all PASS.

- [ ] **Step 5: Run against real data**: `python -c "from metrics.matchup import build_matchup; ..."` for Sleeper team 3, week 14, `now_ms` = 2026-12-19. Expected: `result == "Lost by 15.0"`, `luck.tag == "Unlucky loss"`, `lineup.tag == "Perfect"`, ten starter pairs, six bench lines.

- [ ] **Step 6: Commit** `git add metrics/matchup.py tests/test_matchup.py && git commit -m "Add matchup model for Home"`

### Task 2: Theme and font

**Files:**
- Modify: `.streamlit/config.toml`
- Modify: `ui/common.py` (no palette change; only if a chart reads `secondaryBackgroundColor`)
- Test: `tests/test_theme.py`

**Interfaces:**
- Produces: theme values every later task's screenshots rely on.

- [ ] **Step 1: Write the failing test** `test_theme_matches_visual_direction`: load `.streamlit/config.toml` with `tomllib`; assert `server.enableStaticServing is True`; `theme.font == "Geist, sans-serif"`; one `theme.fontFaces` entry with `family == "Geist"`, `url == "app/static/fonts/Geist-Variable.ttf"`, `weight == "100 900"`; `theme.light.backgroundColor == "#f6f7f8"`, `theme.light.primaryColor == "#2d5bd7"`, `theme.dark.backgroundColor == "#12151a"`, `theme.dark.primaryColor == "#7da2ff"`, and the sidebar, text, border and secondary colours from Global Constraints.
- [ ] **Step 2: Run** `pytest tests/test_theme.py -v`. Expected: FAIL on the first assertion.
- [ ] **Step 3: Edit `.streamlit/config.toml`** to those values; keep `[browser] gatherUsageStats = false`. Remove `baseRadius = "0.5rem"` only if it conflicts; keep `showSidebarBorder = true`.
- [ ] **Step 4: Run** `pytest tests/test_theme.py -v`, then start the app and confirm in a Playwright screenshot that body text renders in Geist (compare `getComputedStyle(document.body).fontFamily` contains `Geist` and the font request to `/app/static/fonts/Geist-Variable.ttf` returns 200). Expected: PASS and 200.
- [ ] **Step 5: Commit** `git commit -am "Apply minimal theme and self-hosted Geist"`

### Task 3: Home renderer

**Files:**
- Create: `ui/home.py`, `ui/home.css`
- Test: `tests/test_home_render.py`

**Interfaces:**
- Consumes: `Matchup`, `PlayerLine`, `Verdict` from Task 1.
- Produces:
  - `scoreboard_html(m: Matchup) -> str`
  - `verdicts_html(m: Matchup) -> str`. Each row is an `<a>` with `href` to the page's URL path (`scores`, `lineups`) plus the current query string, and visible link text ending with the destination, e.g. `Unlucky loss: more in Scores & luck` (accessibility audit, Robust).
  - `lineup_table_html(m: Matchup, team: str, opp: str | None) -> str` and `bench_table_html(m: Matchup) -> str`
  - `render_matchup(m: Matchup) -> None`: one `st.html` call with the stylesheet and the four fragments.

- [ ] **Step 1: Write the failing tests** on the HTML strings (parse with `html.parser` or assert substrings):

```python
def test_winning_score_marked(): assert 'class="score win">167.7<' in scoreboard_html(M)
def test_losing_score_not_marked(): assert 'class="score">152.7<' in scoreboard_html(M)
def test_names_escaped():
    m = replace(M, team="<b>&co</b>")
    assert "&lt;b&gt;&amp;co&lt;/b&gt;" in scoreboard_html(m) and "<b>&co" not in scoreboard_html(m)
def test_lineup_table_has_header_cells(): assert lineup_table_html(M, "davidt0ng", "zoooowie").count("<th") == 5
def test_row_winner_bold(): ...  # the higher of each pair carries class "pt win"
def test_yet_to_play_shown_instead_of_points(): ...
def test_verdict_link_names_destination(): assert "more in Scores &amp; luck" in verdicts_html(M)
def test_bye_and_season_over_messages(): ...  # copy deck strings for kind="bye" and "season_over"
def test_not_started_column_head_is_proj(): ...  # status "not_started" -> head "Proj."
def test_status_texts(): ...  # "Final", "Final, stats may still change", "In progress", "Not started · first game ⟨day⟩"
```

- [ ] **Step 2: Run** `pytest tests/test_home_render.py -v`. Expected: FAIL, `ModuleNotFoundError: ui.home`.
- [ ] **Step 3: Implement `ui/home.py` and `ui/home.css`**. The stylesheet is the `<style>` block of `docs/design/visual-home.html` scoped under a `.home` wrapper, minus the page chrome (`.app`, `.side`, `.nav`, `body`), with colours read from Streamlit's theme CSS variables where they exist and the palette's values otherwise, and a `@media (prefers-color-scheme: dark)` fallback replaced by the theme type: `ui.common.theme_mode()` picks the light or dark variable block. Escape every name with `html.escape`.
- [ ] **Step 4: Run** `pytest tests/test_home_render.py -v`. Expected: all PASS.
- [ ] **Step 5: Commit** `git add ui/home.py ui/home.css tests/test_home_render.py && git commit -m "Render Home matchup as escaped HTML"`

### Task 4: Home page, team choice and URL

**Files:**
- Modify: `app.py`
- Test: `tests/test_app_smoke.py` (add tests)

**Interfaces:**
- Consumes: `build_matchup`, `default_week` (Task 1); `render_matchup` (Task 3).
- Produces: session key `ss["teams"]: dict[str, int]` (league label → team id); URL param `t` = comma-separated `⟨league_id⟩:⟨team_id⟩` pairs, written by `sync_url()` next to `l`.

- [ ] **Step 1: Write the failing tests** with `AppTest.from_file(app.py)` and the stored Sleeper league:

```python
def test_home_asks_which_team_when_none_chosen():   # league open, no team -> "Which team is yours?" in markdown
def test_home_shows_matchup_for_chosen_team():     # ss["teams"] = {label: 3} -> heading "Week 15 · playoffs" (current_week is 15) and an html element containing "davidt0ng"
def test_team_param_in_url_restores_team():        # at.query_params["l"], ["t"] = "<lid>:3" -> matchup shown, no picker
def test_stale_team_param_shows_picker_with_line(): # t="<lid>:99" and t="abc" -> "The team in this link isn't in" , no exception
def test_week_picker_defaults_to_default_week():   # selectbox "Week" value == default_week(meta)
def test_home_route_has_no_page_not_found():       # AppTest with path "home" -> no "Page not found" (audit finding)
@pytest.mark.parametrize("label", ALL_STORED) def test_home_renders_for_every_league(label): ...  # Review Focus: ESPN
```

- [ ] **Step 2: Run** `pytest tests/test_app_smoke.py -v -k home`. Expected: the new tests FAIL.
- [ ] **Step 3: Change `app.py`**:
  - Home with no league: the welcome copy and the only open form; the sidebar's "Open a league" expander appears only once a league is open (labelled "Open another league").
  - Home with a league and no team: the "Which team is yours?" card (copy deck), a `Your team` selectbox with "Choose your team" first, and a "Show my team" button.
  - Home with a team: heading `Week ⟨n⟩ matchup` (or `Week ⟨n⟩ · playoffs`), caption `⟨League⟩, final scores, data from ⟨time⟩` per status, `Your team` and `Week` selectboxes in two columns beside it (options `weeks_with_matchups`, the latest labelled `Week ⟨n⟩ (latest)`), then `render_matchup`.
  - Sidebar: a `Your team` selectbox under League bound to the same `ss["teams"]` entry.
  - `restore_session()` reads `t`; `sync_url()` writes it. Unknown or malformed pairs are dropped and flag the stale-team line for that league.
  - `now_ms` comes from `time.time()`; tests pass a fixed value through `ss["now_ms"]` when present.
  - `/home` without the "Page not found" dialog: drop `url_path="home"` from the Home `st.Page` (it stays `default=True`), and in `restore_session()` treat a request for `home` as the default page with `st.switch_page(PAGES["home"])` only if `test_home_route_has_no_page_not_found` still fails.
- [ ] **Step 4: Run** `pytest -q`. Expected: all tests pass (79 existing + new).
- [ ] **Step 5: Commit** `git commit -am "Home shows your weekly matchup; team saved in the URL"`

### Task 5: Verify, record and ship

**Files:**
- Modify: `docs/design/decisions.md`, `README.md` (Home section)

- [ ] **Step 1:** Start the app; with Playwright, screenshot Home for Sleeper team 3 at 1440 px and 390 px in light and dark (`colorScheme`), plus the team-picker state and an ESPN league. Expected: matches `docs/design/visual-home.html` in structure; no text overflow; tab order reaches the week selectbox and each verdict link with a visible focus ring.
- [ ] **Step 2:** Append to `decisions.md`: the deferred consolation heading (reason above). Update `README.md`'s page list: Home is your weekly matchup.
- [ ] **Step 3: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 4: Commit and push** `git commit -am "Document Home matchup" && git push origin main`. Expected: the site redeploys; open it and confirm Home loads.
