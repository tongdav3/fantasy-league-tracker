# Metrics Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pin the metrics to the platforms' own numbers with regression tests, and test the paths the stored leagues can't exercise (ESPN trades and FAAB, ESPN multi-season history) on fixtures shaped like ESPN's responses.

**Architecture:** Two kinds of test. Reconciliation tests run over every stored league in `data/` and compare our computed numbers with what the platform reports (skipped when no league is stored). Fixture tests feed ESPN-shaped transaction and season payloads through the adapter's build functions and on into `metrics.trades`, `metrics.acquisitions`, `core.store.lineage` and `metrics.history`. Any bug a test finds is fixed in the module that owns it.

**Tech Stack:** Python 3.13, pandas, pytest.

**Spec:** `docs/design/context-fantasy-league-tracker.md` (Settled answers: Learning focus), `docs/design/decisions.md` (2026-12-19 · Harden existing metrics before adding new ones), the handoff's open items (FAAB inside trades not valued; ESPN trades and FAAB untested; multi-season history tested only on synthetic data).

## Global Constraints

- Locked definitions don't change (trade impact, fill factor 0.75, post-trade games only, schedule luck in points, greedy lineup with exact repair). Tests pin them; they don't redefine them.
- FAAB inside trades stays listed, not valued.
- Real-league checks run only on leagues already stored; no probing of platforms for other people's league IDs.
- Every push to `main` redeploys the public site; work on a branch.

## Review Focus

- The same ESPN transaction appearing in two weekly feeds (a trade proposed one week and executed the next): one trade, one set of moves. Test in Task 2.
- A three-team ESPN trade: each team's side holds what it received. Test in Task 2.
- A failed ESPN waiver bid: no FAAB spent, no player added. Test in Task 2.
- ESPN seasons of one league stored under the same id: history treats them as one league, oldest first. Test in Task 3.
- A stored league whose platform totals and our totals differ: the test names the team and the field. Task 1.

---

### Task 1: Reconciliation with the platforms

**Files:** Test `tests/test_reconciliation.py` (create).

- [ ] **Step 1: Write the tests**, parametrized over `store.list_ingested(config.Config())` (skip when empty):
  - `test_records_match_platform[label]`: for completed regular-season weeks (`team_scores.completed_weeks`), wins, losses, ties, points for and points against from `team_scores.games` equal the `teams` table's `wins`, `losses`, `ties`, `points_for`, `points_against` (points to 0.01). On mismatch, the message lists `team_id` and field.
  - `test_sleeper_scoring_engine_matches[label]` (Sleeper only): `meta["scoring_validation"]["mismatches"] == 0` and `checked > 0`.
  - `test_espn_lineups_sum_to_scores[label]` (ESPN only): `platforms.espn.adapter.check_lineups_vs_scores(lineups, matchups) == []`.
- [ ] **Step 2: Run** `pytest tests/test_reconciliation.py -v`. Expected: PASS on both stored leagues (today's check found 0 differences). These are regression guards: a later change that breaks them is the finding.
- [ ] **Step 3: Commit** `git commit -m "Pin metrics to the platforms' own records and scores"`

### Task 2: ESPN trades and FAAB, end to end

**Files:** Modify `platforms/espn/adapter.py` only where a test fails. Test `tests/test_espn_adapter.py`, `tests/test_tier3.py`.

- [ ] **Step 1: Write the failing tests** with ESPN-shaped payloads (`{"transactions": [...]}` per scoring period, items with `type`, `playerId`, `fromTeamId`, `toTeamId`):
  - `test_trade_repeated_across_weeks_counts_once`: the same `TRADE_ACCEPT` id in the week 4 and week 5 feeds → one row in transactions and two move rows (one add, one drop) for that player, not four.
  - `test_three_team_trade_sides`: players 1→2, 2→3, 3→1 → `team_ids == [1, 2, 3]` and each team's add is the player it received.
  - `test_failed_waiver_spends_nothing`: `WAIVER` with `status "FAILED_INVALIDPLAYERSOURCE"` and `bidAmount 12` → status `"failed"`, and `metrics.acquisitions` FAAB spent for that team is 0.
  - `test_espn_trade_through_trade_impact`: build transactions, moves and a two-team weekly lineup history from ESPN-shaped data, run `metrics.trades.trade_impact(...)` with the arguments the Trades page uses, and assert the side that received the higher-scoring player after the trade week wins, with points only from weeks after the trade's kickoff.
- [ ] **Step 2: Run** `pytest tests/test_espn_adapter.py tests/test_tier3.py -v`. Expected: the repeated-trade test FAILs (moves aren't de-duplicated today); the others PASS or show a real bug.
- [ ] **Step 3: Fix what failed** in `build_transactions` (de-duplicate moves by `transaction_id`, `player_id`, `team_id`, `action`). Any other failure is fixed in its own module.
- [ ] **Step 4: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Test ESPN trades and FAAB end to end; count repeated trades once"`

### Task 3: ESPN multi-season history

**Files:** Test `tests/test_tier4.py`.

- [ ] **Step 1: Write the tests**:
  - `test_espn_lineage_same_id_across_seasons(tmp_path)`: stored ESPN metas for league 77 in 2024, 2025, 2026 and league 88 in 2026 → `lineage` for (77, 2025) returns the three 77 seasons oldest first; (88, 2026) returns only itself.
  - `test_espn_previous_seasons_list`: `ingest.previous_seasons(cfg, meta)` for `{"platform": "espn", "league_id": "77", "previous_seasons": [2016, 2024, 2025]}` → `[("77", "2025"), ("77", "2024")]` (2016 dropped, before 2018).
  - `test_history_with_espn_owner_ids`: two ESPN-shaped seasons where managers are identified by ESPN member ids and team ids change between seasons → `history.all_time` attributes each record to the manager, as `test_history_across_two_seasons` does for Sleeper.
- [ ] **Step 2: Run** `pytest tests/test_tier4.py -v`. Expected: PASS, or a failure naming a real bug, fixed in its module.
- [ ] **Step 3: Commit** `git commit -m "Test ESPN multi-season lineage and history"`

### Task 4: Record and ship

**Files:** Modify `docs/design/decisions.md`, `README.md` (Platform caveats).

- [ ] **Step 1:** Append to `decisions.md`: what is now pinned by tests, and that real-league checks for ESPN trades and multi-season history wait for a league that has them (none of the owner's stored or known leagues do).
- [ ] **Step 2: Run** `pytest -q`. Expected: all pass.
- [ ] **Step 3: Commit.** Merge to `main` only after the owner chooses at finish.
