# Owner Logic Changes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the owner's 2026-12-19 changes: win probability on Home, a realistic draft "best available", round-weighted steals and busts, a waiver floor in trade impact, "Power rankings", and a team-based trade analyzer.

**Architecture:** Each rule lives in its metrics module as a pure function with unit tests (`metrics/odds.py`, `metrics/draft.py`, `metrics/trades.py`, `metrics/values.py`); `metrics/matchup.py` and the `ui/` pages consume them. Method tabs state each new rule in plain words.

**Tech Stack:** Python 3.13, pandas, Streamlit 1.68 (`AppTest`), pytest.

**Spec:** `docs/design/decisions.md`, the six 2026-12-19 entries from "Home shows win probability" to "Power ratings renamed"; `docs/design/copy-fantasy-league-tracker.md` for wording style.

## Global Constraints

- Only the definitions named in the spec change; every other locked rule (fill factor 0.75, post-trade games only, schedule luck in points, greedy + exact lineup) stays.
- Every changed rule is written into its page's Method tab in the same commit.
- Sentence case, numbers first, verdicts describe results (copy deck).
- Work on a branch; merging to `main` redeploys the public site and needs a reboot afterwards (DEPLOY.md).

## Review Focus

- Week 1 (no earlier games): pre-game win probability has no history; Home shows none rather than 50%. Test in Task 1.
- A live week where every player has played: the live estimate equals the actual leader at 100% / 0%, not a normal-curve guess. Test in Task 1.
- A draft pick with no league-drafted alternatives in range and no ADP data: the no-ADP branch keeps working. Test in Task 2.
- A traded player whose position has no waiver baseline (QB in a league without QB baseline rows): floor is 0, his points stand. Test in Task 3.
- The analyzer with a player who's a free agent: selectable under "Free agents". Test in Task 4.

---

### Task 1: Win probability on Home

**Files:** Modify `metrics/odds.py`, `metrics/matchup.py`, `ui/home.py`, `docs/design/copy-fantasy-league-tracker.md`. Test `tests/test_tier4.py`, `tests/test_matchup.py`, `tests/test_home_render.py`.

**Interfaces:**
- Produces in `metrics/odds.py`:
  - `pregame_win_prob(matchups: pd.DataFrame, team_a: int, team_b: int, week: int) -> float | None`: `team_distributions` over regular-season weeks before `week` with games; P(A > B) from the normal difference of means (`sqrt(sd_a² + sd_b²)` spread), as the Odds page's score model. `None` when either team has no earlier game.
  - `live_win_prob(now_a: float, left_a: float, now_b: float, left_b: float, sd_a: float, sd_b: float, frac_a: float, frac_b: float) -> float`: expected finals `now + left` (left = remaining starters' projections); spread `sqrt((sd_a·√frac_a)² + (sd_b·√frac_b)²)` where `frac` = share of the team's starters still to play; spread 0 → 1.0, 0.0 or 0.5 by the expected finals.
- `Matchup` gains `win_prob: float | None = None` and `win_prob_kind: str | None = None` (`"pregame"` or `"live"`); set for `kind == "game"`: not started and final/stats pending → pregame; in progress → live.
- Copy (add to the deck): not started `"Win chance: {p}%"`; in progress `"Live win chance: {p}%"`; final `"Win chance before kickoff: {p}%"`. Shown in the scoreboard's centre column under the result, rounded to whole percent, the team's own probability.

- [ ] **Step 1: Write the failing tests**: `test_pregame_win_prob_matches_score_model` (two teams, three earlier weeks, assert equals `win_probabilities`' `p_a_score` for the same inputs), `test_pregame_win_prob_none_in_week_1`, `test_live_win_prob_all_played_is_certain` (`frac` 0 for both, A ahead → 1.0), `test_live_win_prob_even` (equal expected finals → 0.5), `test_matchup_carries_win_prob` (fixture week 2 final → `win_prob_kind == "pregame"`; week 3 at `KICK + 1` → `"live"`), `test_scoreboard_shows_win_chance` (`"Win chance before kickoff: 38%"` for `win_prob=0.38`, kind pregame, status final).
- [ ] **Step 2: Run** `pytest tests/test_tier4.py tests/test_matchup.py tests/test_home_render.py -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement**, then **Step 4: Run** the same. Expected: PASS. **Step 5: Commit.**

### Task 2: Draft — realistic best available, round-weighted steals and busts

**Files:** Modify `metrics/draft.py`, `ui/draft.py`. Test `tests/test_draft.py`.

**Interfaces:**
- `add_alternatives`: with ADP data, reachable = `adp <= pick_no + num_teams / 2` AND (`taken_at` is NA OR `taken_at <= pick_no + num_teams`); the K/DEF no-ADP exception and the no-ADP branch are unchanged.
- `grade_picks` adds `steal_score = max(vop, 0) × round / rounds` and `bust_score = min(vop, 0) × (rounds − round + 1) / rounds` (`rounds` = the draft's last round).
- Overview: "Biggest steals" = top 10 by `steal_score`, "Biggest busts" = bottom 10 by `bust_score`, each with a "Weighted" column; the "Biggest steal" headline uses `steal_score`. Method tab: both rules in one paragraph each.

- [ ] **Step 1: Write the failing tests**: `test_alternative_needs_league_agreement` (candidate with ADP 143 taken at 201, pick 127, 16 teams → not reachable; same player taken at 140 → reachable), `test_alternative_adp_half_round` (ADP pick + 9 in a 16-team league → not reachable), `test_no_adp_branch_unchanged`, `test_round_weights` (2 rounds: round-2 bust of −100 → bust_score −50; round-1 bust −100 → −100; round-2 steal +100 → +100; round-1 steal +100 → +50).
- [ ] **Steps 2–5:** run (FAIL), implement, run `pytest -q` (PASS), commit.

### Task 3: Trade impact waiver floor

**Files:** Modify `metrics/trades.py` (docstring spec, scoring, detail rows), `ui/tier3.py` (Method text, inspector caption). Test `tests/test_tier3.py`.

**Interfaces:**
- For each received player p: `floor_p = fill_factor × Σ base[(w, position_p)]` over the weeks his points count (`counts(w, p)`); his value = `max(points_p, floor_p)`. Used everywhere `wp[p]` is used (side totals and `pick_extras`).
- Detail gains a row per floored player: `kind "floor"`, `points = floor_p − points_p`, `position`, `player_id`, `week` = the last window week, so a side's detail rows sum to its value.
- Locked-spec numbers change (owner's decision): in the existing fixture, wr1 (4 points; WR baseline 6 + 5) counts 8.25, so team 2 = 25 + 8.25 = 33.25, team 1 = 53.25 unchanged, margin 20.0.

- [ ] **Step 1: Update the locked-spec test to the new numbers and add** `test_floor_replaces_a_zero` (player scoring 0 over a window with baseline 10/week × 2 weeks → counts 15.0), `test_floor_missing_baseline_is_zero` (QB with no baseline rows → his points stand), `test_detail_sums_to_value`. Update `tests/test_tier3.py::test_espn_trade_through_trade_impact` to 33.25 / 53.25.
- [ ] **Steps 2–5:** run (FAIL), implement, run `pytest -q` (PASS), commit.

### Task 4: Power rankings and the team-based trade analyzer

**Files:** Modify `ui/tier1.py`, `metrics/values.py`, `ui/tier3.py`. Test `tests/test_tier3.py`, `tests/test_app_smoke.py`.

**Interfaces:**
- `ui/tier1.py`: tab and subheader "Power ratings" → "Power rankings".
- `metrics/values.py`: `team_players(rosters: pd.DataFrame, values: pd.DataFrame, team_id: int | None) -> list[str]` (`None` = free agents: valued players on no roster), sorted by value descending; `side_totals(values: pd.DataFrame, sides: list[list[str]]) -> list[dict]` (`value`, `vor`, `unvalued` per side).
- Analyzer UI: one column per side (2 by default, "Add another team" adds up to 4), each with a "Team" selectbox (league teams plus "Free agents") and a "Gives" multiselect restricted to that team's players; totals per side; the difference line stays for two sides; for 3+ sides, each side's total and its share.

- [ ] **Step 1: Write the failing tests**: `test_team_players_filters_and_sorts`, `test_free_agents_are_valued_unrostered`, `test_side_totals_three_sides`; AppTest `test_power_rankings_label` (Scores page tab labels include "Power rankings") and `test_analyzer_restricts_to_team` (render the Trades page values tab; pick a team in "Team" → the "Gives" options are exactly that team's valued players).
- [ ] **Steps 2–5:** run (FAIL), implement, run `pytest -q` (PASS), commit.

### Task 5: Verify and record

- [ ] **Step 1:** Live check with Playwright: Home shows the win chance (week 15 live, week 14 "before kickoff"); Draft's busts no longer list Tom Brady near the top and Jordan Love isn't pick 127's alternative; a trade with a floored player shows the floor row in the inspector; analyzer team pickers work.
- [ ] **Step 2:** `pytest -q` → all pass. Update README's metric sections for the changed rules. Commit.
