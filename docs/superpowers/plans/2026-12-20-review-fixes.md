# Fresh-User Review Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix every Major, Minor and Cosmetic finding and every logic inconsistency in the 2026-12-20 fresh-user review, plus the owner's own changes to trade ties, steal weighting and bust consistency, on branch `fix/espn-trades-errors`.

**Architecture:** Metric changes live in `metrics/` with fixture tests; page changes in `ui/` with pure helpers tested directly and smoke-tested through AppTest; copy follows `docs/design/copy-fantasy-league-tracker.md`. Deep links use Streamlit 1.68's `bind="query-params"` on tabs and selects, so Home's links can open a tab with a team and week chosen. No JavaScript.

**Tech Stack:** Python 3.13, Streamlit 1.68.0, pandas, Altair, pytest.

**Spec:** the review at `/tmp/claude-0/s/592337716591/scratchpad/review/fresh-user-review.md` (findings, logic table L1–L16) plus the owner's message of 2026-12-20 (recorded verbatim in the decision-log entries each task adds).

## Global Constraints

- Never commit to or push `main`; work on `fix/espn-trades-errors`. Ask the owner before merging.
- Owner-approved definition changes only: (a) a trade is a tie when its margin rounds to 0.0, or when every player on both sides scored at or below the waiver floor (so both sides are counted at the floor); (b) steal score = points above par with no round weight (bust weighting unchanged); (c) "Biggest busts" lists only Bust-verdict picks and a team's "Worst pick" is its worst Bust, falling back to its worst pick of any verdict only when it has no Bust; symmetric for steals/Hits and "Best pick". Every other locked definition stays.
- The "your team" sentence (feature idea 1) is NOT built: the owner judged the conflicting signals fair and asked for hover explanations instead. The review's "Feature ideas" list is out of scope except where a finding's "Change" requires it.
- Copy: sentence case, numbers first, no "optimal" in visible text, no code names, no raw error text, no commands.
- Precision: points to one decimal, odds and rates to whole percents, unless a reconciliation view needs two decimals (Trade inspector's weekly rows keep two).

## Review Focus

1. A tie must read "—" in Winner and count as neither won nor lost everywhere (Trades table, Net from trades, paper-vs-reality agreement).
2. Deep links with a team or week that no longer exists (renamed team, week out of range) must fall back to the default, not error.
3. A visitor with no team chosen: every "defaults to your team" path must still work and fall back to today's default.
4. ESPN leagues (no bracket data, no projections) must not break bracket labels or the win-chance explanation.
5. Hidden raw error text: warnings from adapters must still tell the owner something in the logs.

---

### Task 1: Trade ties
Files: `metrics/trades.py`, `ui/tier3.py`, tests `tests/test_tier3.py` (fixtures), decisions.md.
- Tests: margin of ±1e-14 → no winner, counted in neither won nor lost; all players floored on both sides → tie even when baselines differ by position; Trades table Winner "—" for ties; Net from trades has a "Tied" column; margin column shown signed from the chosen team's side when it is in the trade; Won/Lost/Net columns carry help text explaining why wins and net can disagree.
- Implement: compare values rounded to 0.01; floored-tie rule in the scoring step; signed margin helper in ui/tier3.

### Task 2: Draft steals, busts, best and worst picks
Files: `metrics/draft.py`, `ui/draft.py`, `tests/test_draft.py`, README/Method text, decisions.md.
- Tests: steal score equals points above par (no round weight), so +50 in round 2 outranks +30 in round 14; Biggest busts contains only Bust verdicts; Biggest steals only Hits; worst pick is the worst Bust when the team has one, else worst of any verdict; best pick likewise with Hits; lists show a Verdict column; +/- par and Hit rate carry help text explaining why they can disagree.

### Task 3: Your team everywhere
Files: `ui/draft.py`, `ui/tier2.py`, `ui/tier3.py`, `ui/tier4.py`, `ui/tier1.py`, `ui/tables.py` (expose `my_team()`), tests.
- Tests: Draft Team profiles, Lineup inspector, Players, Regret log, Trade inspector (a trade involving your team), Trade finder default to the chosen team; Odds and Elo charts include the chosen team among highlights; no team chosen → today's defaults.
- Bind those selects and each page's tabs to query params (key names stable) so links can preselect them.

### Task 4: Home
Files: `ui/home.py`, `metrics/matchup.py`, `app.py`, tests.
- Tests: records shown as they stood after the shown week; "· you" only when the visitor chose the team (not from a shared link); "More in Lineups" links to Lineups with the Lineup inspector tab, team and week preselected, "More in Scores & luck" to Weekly awards with the week; live win chance shows its basis and the pre-game chance, with a hover explanation of each number's method; playoff weeks labelled winners bracket or consolation from the stored bracket; copy that points to controls that exist (no "sidebar" form); opening a league by username preselects that user's team; sidebar picker placeholder "Choose your team".

### Task 5: Odds & history
Files: `ui/tier4.py`, `metrics/odds.py` (labels only), tests.
- Tests: opens on Championship odds once the regular season is over; Playoff odds sorted by seed order; caption pluralises weeks; the in-progress week is said to be not counted yet; the by-week chart's last point matches "After week N"; Win probability games labelled winners bracket / consolation; column help explaining Elo vs score-model chances; whole-percent odds; History shows team names with the manager underneath/alongside, tints your team, and never shows a command.

### Task 6: Scores & luck and Lineups copy and colour
Files: `ui/tier1.py`, `ui/tier2.py`, copy deck, tests.
- Tests: "Sched. luck (pts)" renamed to say what it measures; "True rec." renamed to say it adds median games; no visible "optimal"/"Optimal" outside Method formulas, using the copy deck's "best possible lineup" terms; bench-points heatmap no longer uses the blue "good" scale.

### Task 7: Internal words, nan, precision
Files: all ui pages' METHOD/captions, `ui/tier3.py` inspector, tests (extend `tests/test_wording.py`).
- Tests: no "Tier 1/2", "spec", "config.py", "python ", "VOE"/draft-retrospective paragraph, or "nan" in any rendered page text; points one decimal, odds whole percents in the listed tables.

### Task 8: Phone columns and truncation
Files: page modules' `table()` core orders and column widths, tests.
- Tests: each main table's core columns put the key (heat) column right after the team; name columns get width "medium"/"large" so Winner and team names aren't cut at 1366 px. Investigate the phone page switcher hidden behind "»"; fix with CSS if possible, otherwise rule and report.

### Task 9: Errors and /home
Files: `platforms/espn/adapter.py`, `platforms/sleeper/adapter.py`, `core/nfl_schedule.py`, `ui/tier4.py`, `app.py`, tests.
- Tests: warnings stored in meta carry no exception text (details logged); History note has no command; opening /home lands on Home without the "Page not found" dialog (or, if Streamlit can't do that, with an explanation), verified in a browser.

### Task 10: Docs, verification, review
- decisions.md entries for each owner decision; DESIGN/copy deck updates; full pytest; light/dark screenshots; fresh reviewer on the branch; ask before merging.

## Added by the owner, 2026-12-20 (mid-build): feature ideas 2, 3, 4, 5, 6, 7, 8
Ideas 4 (pickers start on your team), 5 (Home verdicts link to the exact week and team) and 7 (opening by username preselects your team) are already Tasks 3 and 4.

### Task 11: Your path through the bracket (idea 2)
Files: `metrics/odds.py` (bracket path helper), `ui/tier4.py`, tests.
- On Championship odds, for the chosen team: this week's opponent with the win chance, the possible next opponents with the chance of meeting each, and "win and you play…". Built from the stored playoff bracket the championship odds already read. No bracket or eliminated: a plain line saying so. No team chosen: not shown.

### Task 12: Season strip on Home (idea 3)
Files: `metrics/matchup.py` (season results per team), `ui/home.py`, `ui/home.css`, tests.
- Under Home's matchup board, one small mark per completed week for the chosen team: W or L, flagged lucky or unlucky by the same weekly luck verdict Home uses; hover shows the week, score, opponent and verdict; the shown week is marked. CSS only.

### Task 13: "Only my trades" (idea 6)
Files: `ui/tier3.py`, tests.
- A checkbox on the Trades tab (shown when a team is chosen): filters to that team's trades, puts your side in Team A, and shows the margin signed from your side.

### Task 14: Your team marked in charts (idea 8)
Files: `ui/tier1.py`, `ui/tier2.py`, `ui/draft.py`, `ui/tier4.py`, `ui/common.py` (one shared highlight encoding), tests.
- The luck bars, efficiency dots, draft scatter, Elo and odds lines mark the chosen team (bold label, outline or stronger colour, same rule everywhere); no team chosen: unchanged.
