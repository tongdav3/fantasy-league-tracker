# Site-wide Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the audit's findings across every page: losing bookmarked leagues, slow and failed pulls, opening errors, settings and forget/undo, jargon, accessibility, pick-only trades, and the Home polish items deferred by the Home review.

**Architecture:** Behaviour that can be pure lives in small functions with unit tests (`ui/deploy.py` error and progress helpers, `ui/common.py` settings and escaping helpers, `metrics/trades.py`/`ui/tier3.py` table rows, `metrics/matchup.py` and `ui/home.py` polish). `app.py` wiring is tested with `AppTest`. Site-wide wording and accessibility rules are pinned by scan tests that render every page for every stored league and fail on forbidden strings or patterns.

**Tech Stack:** Python 3.13, Streamlit 1.68 (`AppTest`, `st.html`), pandas, Altair, pytest.

**Spec:** `docs/design/evaluation-live-site.md`, `docs/design/copy-fantasy-league-tracker.md` (Errors, Plain-language fixes, Home and sidebar states), `docs/design/states-fantasy-league-tracker.md` (Every page, Trades & moves, Edge Case Catalog), `docs/design/accessibility-fantasy-league-tracker.md`, `docs/design/decisions.md` (deferred items of 2026-12-19).

## Global Constraints

- Streamlit components only; no custom JavaScript. CSS through `st.html` is allowed.
- Never commit `.streamlit/secrets.toml`. Work on a branch; merging to `main` redeploys the public site.
- Locked metric definitions do not change: only labels, captions and presentation.
- Copy comes verbatim from the copy deck; sentence case; no all-caps.
- Kept terms: all-play, par, points above replacement, PF, PA, ADP, Elo (with column help). Spelled out: SD → "Spread (pts)", CV → "Spread ÷ average", VOR → "over replacement", "Proj. wins" → "Projected wins", "Boom rate"/"Bust rate" → "Top-quarter weeks"/"Bottom-quarter weeks", "Elo K" → "Elo sensitivity".
- Settings defaults: close-game margin 10.0, Elo sensitivity 20, playoff weeks excluded.
- Display times use `ui.home.data_time` (US Eastern).
- Public mode never mentions ESPN cookies or environment variables to visitors.

## Review Focus

- A bookmarked page with two leagues where one platform fails: the other league works and the failed one stays in the URL. Test in Task 1.
- A pull that never returns: after 120 s the page stops waiting, says so and offers Try again, and a second click doesn't start a parallel pull for the same league. Test in Task 2.
- A Sleeper username in exactly one league opens it directly; in none gives the not-found copy; in several gives the picker. Test in Task 3.
- A league name containing `$`, `*`, `_` or `[x](y)` shows literally on every page title and caption. Test in Task 7.
- The forbidden-jargon scan covers chart titles and tooltips (Vega-Lite specs), not only markdown. Test in Task 5.

Not fixed, by decision of this plan: `/home` opening "Page not found". Streamlit 1.68 serves the default page only at `/`, and the only fixes are a second visible nav entry or a JavaScript redirect; the app never links to `/home`. Task 8 logs it.

---

### Task 1: Keep a league that fails to reload

**Files:** Modify `app.py`. Test `tests/test_app_smoke.py`.

**Interfaces:**
- Produces: `ss["failed"]: dict[str, str]` (league label → platform name that didn't respond). A failed league stays in `my_leagues()` and in `l=`.

- [ ] **Step 1: Write the failing tests** (use `monkeypatch.setattr(deploy, "ensure_fresh", ...)` raising `RuntimeError` for one label):
  - `test_failed_reload_keeps_league_in_url`: `l=<sleeper>,<espn>`, ESPN raises → `at.query_params["l"]` still lists both; the Sleeper league renders Home.
  - `test_failed_league_page_offers_try_again`: selecting the failed league shows the warning `"Couldn't reload ⟨league⟩: ESPN didn't respond. It's still saved in this page's address."` and a button "Try again"; the sidebar league option label ends with `" (couldn't reload)"`.
  - `test_try_again_clears_failure`: patch restored, click "Try again" → no warning, `ss["failed"] == {}`.
- [ ] **Step 2: Run** `pytest tests/test_app_smoke.py -k "failed or try_again" -v`. Expected: 3 FAIL.
- [ ] **Step 3: Change `restore_session()`** so both failure paths (first URL load and the "server restarted" re-pull) record `ss["failed"][label]` and keep the league instead of calling `forget_league`. `home()` and `league_page()` show the failed state before loading data. Until the league loads, its label in the sidebar is the stored label (`ref.label`) plus `" (couldn't reload)"`.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Keep a league that fails to reload; offer Try again"`

### Task 2: Progress messages for slow pulls

**Files:** Modify `ui/deploy.py`, `app.py`. Test `tests/test_deploy.py` (create).

**Interfaces:**
- Produces: `pull_with_progress(fn: Callable[[], T], platform: str, show: Callable[[str], None], *, clock=time.monotonic, sleep=time.sleep, poll: float = 0.5) -> T | None`. Runs `fn` in a thread. Calls `show(...)` with the copy deck strings: at start `"Loading ⟨league⟩…"` is the caller's; at 30 s `"Taking longer than usual. ESPN can take up to two minutes the first time."`; at 120 s `"⟨Platform⟩ hasn't answered after two minutes."` and returns `None` (the thread keeps running and the ingest lock keeps a second pull of the same league from starting in parallel). Re-raises `fn`'s exception if it fails before 120 s.

- [ ] **Step 1: Write the failing tests** with a fake clock and `sleep` that advances it:
  - `test_fast_pull_returns_result_without_messages`
  - `test_slow_pull_shows_30s_message` (fn returns after fake 45 s → messages `["Taking longer than usual. ESPN can take up to two minutes the first time."]`, result returned)
  - `test_stuck_pull_gives_up_at_120s` (fn blocks on an Event → returns `None`, last message `"Sleeper hasn't answered after two minutes."`)
  - `test_pull_error_is_raised`
- [ ] **Step 2: Run** `pytest tests/test_deploy.py -v`. Expected: FAIL, import error.
- [ ] **Step 3: Implement**, and use it in `app.open_spec` and the reload paths with an `st.empty()` placeholder's `.info` as `show`; on `None` record the league as failed (Task 1) and show Try again.
- [ ] **Step 4: Run** `pytest tests/test_deploy.py tests/test_app_smoke.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Say when a pull is slow; stop waiting after two minutes"`

### Task 3: Opening errors in plain words, and a picker for several Sleeper leagues

**Files:** Modify `platforms/sleeper/adapter.py`, `platforms/espn/client.py`, `ui/deploy.py`, `app.py`. Test `tests/test_deploy.py`, `tests/test_sleeper_adapter.py`.

**Interfaces:**
- Produces in `platforms/sleeper/adapter.py`: `class LeagueNotFound(ValueError)` with `.league: str, .season: str`; `class SeveralLeagues(ValueError)` with `.user: str, .season: str, .leagues: list[dict]` (each `{"league_id", "name", "teams"}`), raised where the two `ValueError`s are raised today (messages unchanged for the CLI).
- Produces in `platforms/espn/client.py`: `EspnAccessError.status: int` (401/403 private, 404 not found).
- Produces in `ui/deploy.py`: `friendly_error(exc: Exception, spec: LeagueSpec, public_mode: bool) -> str` returning the copy deck's "Errors when opening a league" strings; anything unrecognised returns `"⟨Platform⟩ didn't respond. Your leagues are still saved in this page's address; try again in a minute."`.

- [ ] **Step 1: Write the failing tests**:
  - `test_friendly_sleeper_not_found` → `'We couldn\'t find a Sleeper user or league called "davidtong" in 2026. Check the spelling, or paste the league ID from your league\'s web address (sleeper.com/leagues/⟨ID⟩).'` with `⟨ID⟩` literal as in the deck.
  - `test_friendly_espn_private_public_mode` → `"ESPN league 123 is private. This site can open public ESPN leagues only. A league manager can make it public in ESPN's league settings."` and no `ESPN_S2` substring.
  - `test_friendly_espn_not_found`, `test_friendly_espn_text_id`, `test_friendly_espn_before_2018`, `test_friendly_unknown_error`.
  - `test_resolve_raises_several_leagues` in `tests/test_sleeper_adapter.py` (stub `list_leagues` → 2 leagues) asserting `.leagues` names and ids.
  - AppTest `test_several_leagues_shows_picker`: patch `deploy.run_ingest` to raise `SeveralLeagues` → the copy `"⟨user⟩ is in 2 Sleeper leagues in 2026. Which one?"`, a selectbox "League" with options `"⟨name⟩ · ⟨id⟩"`, and an "Open league" button that calls `open_spec` with the chosen id.
- [ ] **Step 2: Run** `pytest tests/test_deploy.py tests/test_sleeper_adapter.py tests/test_app_smoke.py -k "friendly or several" -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** `open_spec` shows `friendly_error(...)` via `st.error`; on `SeveralLeagues` it stores the choices in `ss["choose_league"]` and the form area renders the picker.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Plain-language opening errors; pick among several Sleeper leagues"`

### Task 4: Settings flag, reset, and undo for forgetting a league

**Files:** Modify `ui/common.py`, `app.py`. Test `tests/test_common.py` (create), `tests/test_app_smoke.py`.

**Interfaces:**
- Produces: `DEFAULT_SETTINGS = {"close_margin": 10.0, "elo_k": 20.0, "include_playoffs": False}`; `settings_note(params: dict) -> str | None` → e.g. `"Your settings: close games ≤ 5 pts, Elo sensitivity 30, playoffs included"` listing only changed ones, `None` when all default.
- Sidebar widgets get keys `set_close_margin`, `set_elo_k`, `set_include_playoffs`; labels per copy deck ("Close game: decided by (points) or less", "Elo sensitivity" with help "How far one game moves a rating. Default 20.", "Include playoff weeks").

- [ ] **Step 1: Write the failing tests**:
  - `test_settings_note_none_at_defaults`, `test_settings_note_lists_only_changes`.
  - AppTest `test_changed_setting_shows_note_and_reset`: set `ss["set_close_margin"] = 5.0`, open a league page → a caption containing `"Your settings: close games ≤ 5 pts"` and a button "Reset settings"; clicking it → no note.
  - AppTest `test_forget_offers_undo`: click "Forget this league on this device" → league gone from `my_leagues`, sidebar markdown `"Removed ⟨league name⟩ from this page."` and button "Undo"; click Undo → league back in `my_leagues` and `l=`.
- [ ] **Step 2: Run** `pytest tests/test_common.py tests/test_app_smoke.py -k "settings or forget" -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** The note goes in `league_page()`'s data caption area and on Home under the caption. The "Forget" button becomes `type="tertiary"`, below "Open another league". The undo notice lasts until the next open or forget.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Flag changed settings with a reset; undo for forgetting a league"`

### Task 5: Plain-language labels on every page

**Files:** Modify `app.py`, `ui/tier1.py`, `ui/tier2.py`, `ui/tier3.py`, `ui/tier4.py`, `ui/draft.py`. Test `tests/test_wording.py` (create).

**Interfaces:**
- Consumes: `ui.home.data_time`.

- [ ] **Step 1: Write the failing scan test** `test_no_jargon_on_any_page[label-page]`: render each league page with `AppTest` (reuse `_render_page` from `tests/test_app_smoke.py`), then collect text from `markdown`, `caption`, `subheader`, `metric` labels and values, `dataframe` column names, `expander` labels, `selectbox`/`number_input` labels and help, and every `arrow_vega_lite_chart` spec serialised to JSON. Assert none of these substrings occur: `"spec greedy"`, `"playoff_week_start"`, `"league_id"`, `"VOR"`, `"Proj. wins"`, `"Elo K"`, `"Boom rate"`, `"Bust rate"`, `"Weekly SD"`, `'"SD"'`, `'"CV"'`, `"data pulled"`, `"(+/- par)"`. Also `test_data_caption_reads_data_from`: the league page caption contains `"data from "`.
- [ ] **Step 2: Run** `pytest tests/test_wording.py -v`. Expected: FAIL, listing the strings found.
- [ ] **Step 3: Apply the copy deck's "Plain-language fixes on the other pages" table row by row.** Column help through `st.column_config.*(help=...)`: PF "Points for", PA "Points against", Elo rating "Chess-style rating from wins and losses. 1500 is average.", ADP "Average draft position before the season". The data caption on every league page reads `⟨Platform⟩, season ⟨s⟩, ⟨n⟩ teams, lineup ⟨slots⟩, data from ⟨data_time⟩`.
- [ ] **Step 4: Run** `pytest -q`. Expected: all PASS (existing page tests may need updated column names; update only names, never metric values).
- [ ] **Step 5: Commit** `git commit -am "Plain-language labels and data times on every page"`

### Task 6: Accessibility fixes

**Files:** Modify `app.py`, `ui/tier1.py`, `ui/tier2.py`, `ui/tier4.py`, `ui/draft.py`, `ui/tier3.py`. Test `tests/test_accessibility.py` (create).

- [ ] **Step 1: Write the failing tests**:
  - `test_no_coloured_caption_spans`: parse `ui/*.py` with `ast`; no `st.caption(...)` or `st.markdown(..., unsafe_allow_html=True)` call contains `P.ink2`.
  - `test_descriptive_metrics_have_no_arrow`: `ast` scan; every `.metric(...)` call with `delta_color="off"` also passes `delta_arrow="off"`.
  - `test_draft_chart_encodes_verdict_by_shape`: render the draft page; the "Every pick" chart spec has `encoding.shape.field == "verdict"` and the Fair colour is `"#8a8a8a"`.
  - `test_draft_charts_have_table_views`: the draft page has at least 3 expanders labelled starting "Table view".
  - `test_top_nav_focus_rule`: `AppTest` of `app.py`; an `html` element body contains `[data-testid="stTopNavLink"]:focus-visible` and `outline: 2px solid`.
- [ ] **Step 2: Run** `pytest tests/test_accessibility.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** per the accessibility audit: plain `st.caption` for the three captions; `delta_arrow="off"`; verdict shapes circle/square/triangle for Hit/Fair/Bust and Fair `#8a8a8a`; table views with the plotted rows (Every pick: Pick, Player, Team, Season points, Verdict); one `st.html` style rule in `app.py`: `[data-testid="stTopNavLink"]:focus-visible { outline: 2px solid ⟨primary⟩; outline-offset: 2px; }` with `#2d5bd7` (light) / `#3f6be0` (dark) from `ui.common.theme_mode()`.
- [ ] **Step 4: Run** `pytest -q`. Expected: PASS. Then Playwright: Tab from "Skip to main content" through the top bar shows the 2 px outline in both themes.
- [ ] **Step 5: Commit** `git commit -am "Fix caption contrast, verdict shapes, chart tables, arrows and nav focus"`

### Task 7: Pick-only trades and Home polish

**Files:** Modify `ui/tier3.py`, `metrics/matchup.py`, `ui/home.py`, `ui/common.py`, `app.py`. Test `tests/test_tier3.py`, `tests/test_matchup.py`, `tests/test_home_render.py`, `tests/test_common.py`.

**Interfaces:**
- Produces: `md_escape(text: str) -> str` in `ui/common.py` (backslash-escapes `\ ` `` ` `` `* _ { } [ ] ( ) # + - . ! | $ < > ~`), used for every league and team name passed to `st.title`, `st.caption`, `st.markdown`, `st.subheader`.

- [ ] **Step 1: Write the failing tests**:
  - `test_pick_only_trade_row` (`_trade_table` on a side pair with note `"no players moved (picks/FAAB only): not scored"`, picks `["2027 round 2"]` and FAAB 15) → each side's "received" cell lists what it got: its `picks_received` strings joined with ", ", then `"$15 FAAB"` when `faab_received` > 0; `Winner == "Picks or FAAB only: not scored"`; `Margin` is NA.
  - `test_tie_with_points_left_cost_the_win` → tag `"Cost you the win"` when best > opponent score on a tied game.
  - `test_empty_slot_shows_zero` → `PlayerLine.points == 0.0` for an empty slot whose lineup row has 0.0.
  - `test_not_started_player_note_yet_to_play` → `note == "Yet to play"`.
  - `test_last_week_line_only_for_real_verdict` → previous week in progress gives `line == ""`.
  - `test_playoff_bye_uses_round_length` → with `playoff_round_weeks=2`, `"Bye: through to week 17"` for week 15.
  - `test_before_week_1_links_to_draft` → `"Your draft is in: see it on Draft."` with `href="draft?…"` when the league has draft picks.
  - `test_verdict_link_capitalised` → `"More in Scores &amp; luck"`.
  - `test_duplicate_team_names_distinct_in_picker` (AppTest with `team_labels`) → two options end `"(#⟨id⟩)"`.
  - `test_md_escape` (`"$5 *bet* [x](y)"` → `"\\$5 \\*bet\\* \\[x\\]\\(y\\)"`) and AppTest `test_league_name_shows_literally` (patched `meta["name"] = "$x$ *y*"` → title value equals the escaped string).
- [ ] **Step 2: Run** `pytest tests/test_tier3.py tests/test_matchup.py tests/test_home_render.py tests/test_common.py tests/test_app_smoke.py -k "pick_only or tie_with or empty_slot or yet_to_play or last_week or round_length or draft or capitalised or duplicate or md_escape or literally" -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** `Matchup` gains `has_draft: bool` for the draft link; `scoreboard_html` reads `playoff_round_weeks` through a new `Matchup.next_round_week: int | None`.
- [ ] **Step 4: Run** `pytest -q`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Label pick-only trades; Home polish from review"`

### Task 8: Verify, record and ship

**Files:** Modify `docs/design/decisions.md`, `docs/design/evaluation-live-site.md` (mark each finding fixed or not fixed with its commit).

- [ ] **Step 1:** Start the app; Playwright screenshots in light and dark at 1440 px and 390 px of: Home, Scores & luck (Consistency tab), Draft (Overview with the shape legend), Trades & moves (a pick-only row in the Sleeper league if one exists), a failed reload (patch the ESPN host off with an invalid league in `l=`), and the settings note. Expected: no jargon from Task 5's list visible; focus outline on the top bar; no text overflow.
- [ ] **Step 2:** Append to `decisions.md`: `/home` not fixed (reason in this plan's header).
- [ ] **Step 3: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 4: Commit.** Merge to `main` only after the owner chooses at finish.
