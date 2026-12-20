# Fantasy League Tracker (Sleeper + ESPN)

Personal, read-only analytics for one fantasy football league-season at a time.
Works for any Sleeper or ESPN league.

```bash
pip install -r requirements.txt
python ingest.py --platform sleeper --league <league_id | username> --season 2026
python ingest.py --platform espn    --league <league_id>            --season 2026
streamlit run app.py      # UI: pick or pull a league in the sidebar
pytest -q
```

**Website:** see [DEPLOY.md](DEPLOY.md) to run it on Streamlit Community Cloud (free).

Sleeper accepts a username if that user has exactly one league that season (otherwise it
lists them). ESPN needs the numeric `leagueId` from the league URL.

**Private ESPN leagues** need two browser cookies, `espn_s2` and `SWID`. Put them in the
`ESPN_S2` / `ESPN_SWID` environment variables, or in `.secrets/espn.json`
(`{"espn_s2": "...", "SWID": "{...}"}`; the folder is gitignored). They are sent with
requests only and never cached, logged or stored. Public leagues need nothing.

## Working on the site

- **Before styling, adding a table or chart, or touching navigation:** read
  [docs/streamlit-notes.md](docs/streamlit-notes.md), the Streamlit 1.68 behaviours this app depends on and the
  traps already found. Design rules are in [DESIGN.md](DESIGN.md); decisions and their reasons in
  [docs/design/decisions.md](docs/design/decisions.md).
- **Screenshots and a smoke check of every page** (light and dark), with the app running:
  `FL_QUERY='l=...&t=...' node tools/shots.js`. `--pages`, `--tab`, `--clip` and `--phone` narrow it; see the top
  of [tools/shots.js](tools/shots.js). PNGs go to `shots/` (git-ignored). Needs Playwright with Chromium.

## Architecture

```
config.py               paths, rate limits, cache lifetimes, metric parameters
core/http.py            rate-limited HTTP + disk cache (platform-agnostic)
core/schema.py          the canonical data model + validation + week-finality rule
core/positions.py       canonical positions, lineup slots, slot eligibility
core/store.py           read/write canonical tables per league-season
platforms/base.py       adapter interface
platforms/sleeper/      Sleeper client (+ undocumented stats/projections) and adapter
platforms/espn/         ESPN client and adapter
ingest.py               CLI: adapter -> canonical tables -> store
metrics/team_scores.py  Tier 1: pure functions over the canonical matchups table
metrics/lineups.py      Tier 2: optimal lineups, efficiency, regret, dead slots, projections
metrics/acquisitions.py Tier 3: waiver baseline, how teams were built, draft, waivers, FAAB
metrics/trades.py       Tier 3: trade impact (locked spec), paper-vs-reality grades
metrics/values.py       Tier 3: replacement-level values, roster value ranking, analyzer, trade finder
metrics/odds.py         Tier 4: playoff / championship odds (Monte Carlo), clinch bounds, win probability
metrics/history.py      Tier 4: multi-season records, finishes, head-to-head by manager
core/nfl_schedule.py    NFL kickoff times (trade windows)
fantasycalc.py          FantasyCalc fetch, daily cache, dated snapshots, id join (sleeperId / espnId)
metrics/draft.py        Draft grading: drafted-as vs finished-as, par (misses from 1.5x the rank), hit/bust, alternatives
                        that the league took within a round, busts weighted by round, steals unweighted
metrics/matchup.py      Home: one team's week (status, scores, luck and lineup verdicts, lineups, bench marks)
ui/                     Streamlit pages (home, tier1-4, draft), theme-aware palette, compact tables, site settings
app.py                  Streamlit entry point: Home is your weekly matchup; your team travels in the URL (t=)
static/fonts/           Self-hosted Barlow (SIL OFL), served at app/static/ so no font service is contacted
```

Every adapter produces the same canonical tables (`core/schema.py`), and they are
validated before they are saved. Metrics and the UI read only these tables, so each
metric works for both platforms. Platform-only tables are prefixed (`sleeper_*`).

| Canonical table | Contents |
|---|---|
| teams | team_id, manager_ids/names, team_name, platform standings |
| matchups | week, matchup_period, team_id, matchup_id, points, is_final, phase |
| lineups | week, team_id, slot_index, slot, player_id, points (starters, league slot order) |
| roster_players | every rostered player per week, with slot (incl. BN/IR) |
| transactions / transaction_moves | trades, waivers, free agents (add/drop per player) |
| transaction_picks / transaction_faab | picks and FAAB that moved in trades |
| draft_picks | round, pick_no, draft_slot, team_id, player_id |
| players | canonical position, eligible positions, NFL team, sleeper_id / espn_id |
| player_points / player_projections | league-scored actual/projected points for every available player |

**Where player points come from:**
- **Sleeper:** only gives league-scored points for rostered players. The scoring engine
  (step 2) computes everyone's points from raw stats and `scoring_settings`, and checks
  them against Sleeper's own numbers.
- **ESPN:** returns league-scored points (`appliedTotal`) for every player, so its numbers
  are used directly. ESPN's numbers are checked instead: each team's starters must add up
  to its ESPN score.

## Sleeper scoring engine (`platforms/sleeper/scoring.py`)

Points = Σ raw stat × `scoring_settings[stat]`. Sleeper's stat keys and scoring keys
use the same names (`pass_yd`, `bonus_rec_te`, `fgm_40_49`, `pts_allow_7_13`, ...).

- **Validation:** each ingest recomputes every rostered player-week and compares it
  with Sleeper's own `players_points`. Any difference over 0.01 in a final week stops
  the ingest (`ScoringValidationError`), and nothing is saved. In live weeks it only
  warns, since stats and matchups are fetched moments apart. Results go into
  `meta.json` under `scoring_validation`.
- **Projections:** some kicker stats are projected in coarser groups than a league may
  score, so missing scored keys are filled in: 50+ yard FGs are scored at the 50–59
  rate, and distance-split misses are summed into `fgmiss`. Actual points are never
  filled in.
- **What's stored:** `player_points` covers every player with a stat line at a position
  the league can start, rostered or not. A missing row means 0 points (bye or
  inactive). `player_projections` leaves out zero projections.
- **Fallback:** if the raw stats endpoint fails, `player_points` falls back to Sleeper's
  own points for rostered players only, and free-agent features are skipped.

## Home: your weekly matchup (`metrics/matchup.py`, `ui/home.py`)

Home opens on the chosen team's matchup for the current week (between weeks, the coming one).
It shows the scoreboard, a luck verdict (a loss is an *Unlucky loss* when your score beat at least half
the other teams that week; a win is a *Lucky win* when it beat fewer than half; regular-season weeks
only), a lineup verdict (best possible lineup vs. what you started), both starting lineups slot by slot,
and your bench, with any bench player who outscored a starter he could have replaced marked. It also
shows a win chance: pre-game (the score model on earlier regular-season weeks), live during games
(points so far plus remaining projections, spread shrinking with the share of starters still to play),
and the pre-game number after the game. Before
kickoff it shows projections; while games are on, players who haven't played read *Yet to play*.

## Tier 1 metrics (`metrics/team_scores.py`)

All Tier 1 metrics come from weekly team scores only. The full definitions are in the
module docstring and the app's **Method** tab. In short:
- **Window:** completed regular-season weeks; the week in progress is excluded.
- **Ties:** count as half a win everywhere.
- **Median record:** win if above that week's median; for an even team count, the
  median is the midpoint of the two middle scores.
- **Luck:** actual wins − all-play win% × games played.
- **Schedule luck:** measured in points: the league's average score (excluding the
  team) minus what its opponents actually scored. A win-based version (average record
  across all swap schedules) is always exactly (N−1)/N × luck, so it adds nothing;
  `tests/test_team_scores.py` proves this.
- **Boom/bust:** a team's weekly all-play share ≥ 0.75 or ≤ 0.25.
- **Elo:** 1500 start, K=20, win/loss only (no margin-of-victory adjustment), reset
  each season, weekly updates use the ratings from before that week.
- **Points rating:** 100 × √(PF index × all-play index), where 100 = league average.

## Tier 2 metrics (`metrics/lineups.py`)

Full definitions are in the module docstring and the Tier 2 **Method** tab.
- **Optimal lineup:** the spec's greedy method: fixed slots first, then flex slots, most
  restrictive first. Every team-week is also solved exactly as an assignment problem
  (`scipy`). Greedy can only fall short when a player is eligible at two positions; then
  the exact lineup is used and counted. On both test leagues greedy was exact in all
  364 team-weeks.
- **Candidate pool:** every rostered player except IR/taxi. It's hindsight: a mid-week
  pickup is in the pool even if his game had already started.
- **Regret log:** splits each week's bench gap into swaps ("started X over Y"). A week's
  swaps add up exactly to its points left on the bench.
- **Dead slot:** an empty slot, or a starter with no game. Sleeper: no `gp`/`gms_active`.
  ESPN: no games-played stat (210); ESPN keeps empty stat lines for players who didn't
  play. Labeled bye vs. inactive by whether his NFL team had any stat lines that week.

## Tier 3 metrics

Full definitions are in each module's docstring and the Tier 3 **Method** tab.
- **Waiver baseline** (locked spec): mean projection of the top 5 unrostered players at a
  position that week. Missing (zero) projections count as 0.
- **Trade impact** (locked spec, hindsight): each player's total points from games played
  after the trade through the regular season. Trade-week games count only if they kicked off
  after the trade (ESPN's public NFL schedule, `core/nfl_schedule.py`). Empty slots on the smaller side are filled with the waiver
  baseline. *Revised 2026-12-19:* RB/WR/TE are one interchangeable group and every other
  position is its own. The fill uses the position of a larger-side player with no counterpart
  in its group (QB + WR for QB fills a WR; 2 QB for 1 QB fills a QB), and fills count at
  0.75× their projection (`trade_fill_factor`). *Waiver floor (owner, 2026-12-19):* a traded
  player who scores less than 0.75× his position's waiver baseline over his post-trade weeks counts
  at that floor (whole window, not week by week). Picks and FAAB are listed, not valued. The
  **Trade inspector** tab shows every number week by week.
- **Paper vs. reality:** FantasyCalc value of each side. Past trades use today's values
  (approximate). Each ingest saves a dated snapshot under `data/fantasycalc/snapshots/`,
  so trades after a snapshot are graded on the value from on or before the trade date.
- **FantasyCalc:** tested 2026-12-19. `numTeams` 12 and 16 return identical values (10
  differs), and `ppr` 1 and 0.5 are identical for redraft. So the tool sets its own
  replacement level: teams × (dedicated slots + flex slots × this league's flex share per
  position). Only ~190 players are valued; K and DEF aren't.
- **Trade finder:** 1-for-1 swaps that raise both teams' optimal lineup (points per game)
  within a FantasyCalc value tolerance.

## Tier 4 (`metrics/odds.py`, `metrics/history.py`)

- **Score model:** each team's weekly score ~ Normal(mean, SD) over the regular-season
  weeks played. With fewer than 3 games, the league-wide SD is used.
- **Playoff odds:** 10,000 simulations of the remaining real schedule. Standings = wins
  (+ median game if the league has one), then points for. Divisions aren't modeled (the
  app warns when a league has them). Also: week-by-week replay, guaranteed clinch and
  elimination bounds, and win/lose-next-week what-ifs.
- **Championship odds:** the winners bracket is played out (Sleeper's own bracket; ESPN's
  is rebuilt from the seeds as a fixed bracket). Played games use real results.
- **Win probability:** Elo next to the score model, for the upcoming week.
- **History:** `python ingest.py ... --history` pulls earlier seasons (team scores only)
  via Sleeper's `previous_league_id` or ESPN's `previousSeasons`. Managers are keyed by
  user id. Shows all-time standings, manager by season, and head-to-head. Tested on
  synthetic data only; neither test league has an earlier season.
- **Not built:** the LLM weekly recap (left out by request).

## Data layout and caching
- `data/raw/<platform>/...`: raw responses (the disk cache). ESPN responses are trimmed
  before saving (rankings and outlook text removed).
- `data/raw/_final_manifest.json`: responses fetched after they became final.
- `data/leagues/<platform>/<league_id>/<season>/`: `meta.json` + `tables/*.parquet`.

| Data | Re-fetched |
|---|---|
| Week N matchups, rosters, transactions, stats, projections | every 15 min until final; once more when final; then never |
| League settings, teams, rosters, drafts, brackets | every 6 h |
| Player lists (`/players/nfl`, ESPN players) | at most daily |
| FantasyCalc values | at most daily (+ a dated snapshot per day) |
| NFL / ESPN state | hourly |

A week is **final** once the NFL is at least 2 weeks past it (1 week of grace for stat
corrections), or the league season is over. `--refresh` ignores TTLs for non-final data.
Rate limits: Sleeper 240/min (their cap is 1000), ESPN 60/min.

## Platform caveats
- **ESPN's whole API is undocumented.** It is isolated in `platforms/espn/client.py`.
- **ESPN trades:** the transaction feed can leave out the players in trades the viewer
  isn't part of. Executed trades with no players listed produce a warning.
- **ESPN repeated transactions:** one transaction can appear in several weekly feeds;
  it is counted once (moves are de-duplicated). Trades, failed waiver bids and
  multi-season history are tested on ESPN-shaped fixtures, not yet on a real ESPN league
  that has them.
- **ESPN multi-week matchups:** a playoff matchup can span two weeks. Tables are
  per week, and `matchup_period` keeps ESPN's grouping.
- **ESPN unusual slots:** DT/DE/CB/S slots are treated as DL/DB. Head coach, team QB
  and rookie slots are not supported and produce a warning.
- **ESPN free agents:** points for non-rostered players cover the top 500 players by
  % owned each week (`ESPN_PLAYER_POOL_SIZE`). That covers every rostered player plus
  the best free agents.
- **ESPN old seasons:** seasons before 2018 use a different endpoint and are not supported.
- **Sleeper:** weekly stats/projections are undocumented. They are isolated in
  `UndocumentedSleeper`; if they fail, features that need them are skipped.
