"""Tier 2 metrics: player-level box scores, lineups and start/sit decisions.

Pure functions over canonical tables (lineups, roster_players, players,
player_points, player_projections, matchups). Works for every platform.

Conventions (shown in the UI):
- Every slot is filled when an eligible player exists, even if he scored
  negative points (a real lineup can't bench its DEF to dodge -1).
- Optimal lineup (spec): fill fixed single-position slots with the
  highest-scoring eligible players, then fill flex slots greedily from the
  best remaining eligible players, most restrictive flex first (e.g.
  REC_FLEX before FLEX before SUPER_FLEX). Ties broken by player_id so
  results are deterministic. Every team-week is also solved exactly as an
  assignment problem; greedy can only fall short with multi-position players,
  and then the exact lineup is used (counted in the solver check).
- Candidate pool: every player on the team's roster that week except IR and
  taxi slots (they cannot be started without a roster move). It is a
  hindsight pool: a player picked up after his game had kicked off is in
  the pool though he could not have been started.
- Eligibility: a player's eligible_positions (platform data) intersected
  with the slot's eligible positions.
- Efficiency = actual starter points / optimal points. Points left on the
  bench = optimal - actual. "Optimal would have won": a loss where the
  optimal score beats the opponent's actual score (opponent unchanged).
- Regret log: each week's gap (optimal - actual) split into individual
  swaps "started X, should have started Y". The swaps of a team-week add
  up exactly to its points left on the bench.
- Dead slot: a starting slot left empty, or filled by a player with no game
  that week (no stat line, or a stat line marked not played). "Bye" if no
  player of his NFL team (current team in the player table) has a stat
  line that week, otherwise "inactive".
- Projected points: the platform's weekly projection in league scoring
  (Sleeper projections scored by our engine; ESPN's own). Missing = 0.
- Positional strength: season starting points by the *player's* position
  (a WR in a FLEX slot counts as WR), ranked 1 = most.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NOT_IN_POOL = {"IR", "TAXI"}


# ----------------------------------------------------------------------------
# Optimal lineup
# ----------------------------------------------------------------------------
def slot_fill_order(starter_slots: list[str], slot_eligibility: dict[str, list[str]]) -> list[int]:
    """Indices of starter_slots in fill order: single-position slots first (league
    order), then flex slots from fewest to most eligible positions."""
    idx = list(range(len(starter_slots)))
    return sorted(idx, key=lambda i: (len(slot_eligibility.get(starter_slots[i], [])) > 1,
                                      len(slot_eligibility.get(starter_slots[i], [])), i))


def optimal_lineup(pool: pd.DataFrame, starter_slots: list[str],
                   slot_eligibility: dict[str, list[str]]) -> pd.DataFrame:
    """pool: player_id, points, positions (list). Returns one row per slot:
    slot_index, slot, player_id (None = nobody eligible), points."""
    cand = pool.sort_values(["points", "player_id"], ascending=[False, True])
    cand = list(zip(cand.player_id, cand.points, cand.positions))
    used: set[str] = set()
    picks: dict[int, tuple[str | None, float]] = {}
    for i in slot_fill_order(starter_slots, slot_eligibility):
        ok = set(slot_eligibility.get(starter_slots[i], []))
        choice = next(((pid, pts) for pid, pts, pos in cand if pid not in used and ok.intersection(pos)), None)
        if choice:
            used.add(choice[0])
            picks[i] = choice
        else:
            picks[i] = (None, 0.0)
    return pd.DataFrame([{"slot_index": i, "slot": starter_slots[i], "player_id": picks[i][0],
                          "points": float(picks[i][1])} for i in range(len(starter_slots))])


def exact_optimal_lineup(pool: pd.DataFrame, starter_slots: list[str],
                         slot_eligibility: dict[str, list[str]]) -> pd.DataFrame:
    """True optimum via the assignment problem (scipy). Same output as optimal_lineup.

    A slot is left empty only when nobody eligible is left (heavy penalty), so
    a negative-scoring DEF/K is still started, as in a real lineup.
    """
    from scipy.optimize import linear_sum_assignment
    cand = pool.sort_values(["points", "player_id"], ascending=[False, True])
    players = list(zip(cand.player_id, cand.points, cand.positions))
    n_s, n_p = len(starter_slots), len(players)
    empty_penalty = 1e6
    cost = np.full((n_s, n_p + n_s), empty_penalty)   # last n_s columns = "empty"
    for i, slot in enumerate(starter_slots):
        ok = set(slot_eligibility.get(slot, []))
        for j, (_, pts, pos) in enumerate(players):
            cost[i, j] = -pts if ok.intersection(pos) else 1e9
    rows, cols = linear_sum_assignment(cost)
    out = []
    for i, j in zip(rows, cols):
        filled = j < n_p and cost[i, j] < empty_penalty / 2
        out.append({"slot_index": i, "slot": starter_slots[i],
                    "player_id": players[j][0] if filled else None,
                    "points": float(players[j][1]) if filled else 0.0})
    return pd.DataFrame(out).sort_values("slot_index").reset_index(drop=True)


def exact_optimal_points(pool: pd.DataFrame, starter_slots: list[str],
                         slot_eligibility: dict[str, list[str]]) -> float:
    return float(exact_optimal_lineup(pool, starter_slots, slot_eligibility).points.sum())


def build_pools(roster_players: pd.DataFrame, players: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    """Candidate pool per team-week with each player's eligible positions."""
    pos = players.set_index("player_id")
    elig = pos.eligible_positions.apply(lambda x: list(x) if x is not None and len(x) else [])
    fallback = pos.position.apply(lambda p: [p] if p else [])
    positions = elig.where(elig.str.len() > 0, fallback)
    rp = roster_players[roster_players.week.isin(weeks) & ~roster_players.slot.isin(NOT_IN_POOL)].copy()
    rp["positions"] = rp.player_id.map(positions).apply(lambda x: x if isinstance(x, list) else [])
    return rp


def optimal_lineups(roster_players: pd.DataFrame, players: pd.DataFrame, meta: dict,
                    weeks: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(optimal lineup rows per team-week, solver check per team-week).

    The spec's greedy fill is computed first. It can fall short when a player
    is eligible at two positions (e.g. RB/WR) and the greedy fill spends him
    on the wrong slot; whenever the exact assignment scores higher, it is
    used instead and the check table records it (used_exact=True).
    """
    slots, elig = meta["starter_slots"], meta["slot_eligibility"]
    pools = build_pools(roster_players, players, weeks)
    out, checks = [], []
    for (week, tid), pool in pools.groupby(["week", "team_id"]):
        greedy = optimal_lineup(pool, slots, elig)
        exact = exact_optimal_lineup(pool, slots, elig)
        use_exact = exact.points.sum() > greedy.points.sum() + 0.005
        out.append((exact if use_exact else greedy).assign(week=week, team_id=tid))
        checks.append({"week": week, "team_id": tid, "greedy": greedy.points.sum(),
                       "exact": exact.points.sum(), "used_exact": bool(use_exact)})
    cols = ["week", "team_id", "slot_index", "slot", "player_id", "points"]
    opt = pd.concat(out, ignore_index=True)[cols] if out else pd.DataFrame(columns=cols)
    chk = pd.DataFrame(checks, columns=["week", "team_id", "greedy", "exact", "used_exact"])
    chk["gap"] = (chk.exact - chk.greedy).round(4)
    return opt, chk


# ----------------------------------------------------------------------------
# Efficiency
# ----------------------------------------------------------------------------
def efficiency(games: pd.DataFrame, optimal: pd.DataFrame) -> pd.DataFrame:
    """Per team-week: actual, optimal, bench points left, efficiency, and
    whether the optimal lineup would have flipped a loss.
    games: metrics.team_scores.games() output."""
    opt = optimal.groupby(["week", "team_id"]).points.sum().rename("optimal")
    e = games.join(opt, on=["week", "team_id"]).rename(columns={"points": "actual"})
    e["optimal"] = np.maximum(e.optimal, e.actual)  # guard: optimal can never be below actual
    e["bench_left"] = e.optimal - e.actual
    e["efficiency"] = np.where(e.optimal > 0, e.actual / e.optimal, np.nan)
    e["optimal_would_win"] = (e.result == "L") & (e.optimal > e.opp_points)
    e["optimal_would_tie"] = (e.result == "L") & (e.optimal == e.opp_points)
    return e


def efficiency_summary(eff: pd.DataFrame) -> pd.DataFrame:
    g = eff.groupby("team_id")
    out = pd.DataFrame({
        "actual": g.actual.sum(), "optimal": g.optimal.sum(), "bench_left": g.bench_left.sum(),
        "avg_bench_left": g.bench_left.mean(), "weeks": g.week.nunique(),
        "perfect_weeks": g.bench_left.apply(lambda x: int((x < 0.005).sum())),
        "losses_optimal_would_win": g.optimal_would_win.sum().astype(int),
    })
    out["efficiency"] = out.actual / out.optimal
    return out.sort_values("efficiency", ascending=False)


# ----------------------------------------------------------------------------
# Regret log
# ----------------------------------------------------------------------------
def regret_log(lineups: pd.DataFrame, optimal: pd.DataFrame, eff: pd.DataFrame,
               players: pd.DataFrame, slot_eligibility: dict[str, list[str]]) -> pd.DataFrame:
    """Split each team-week's bench gap into swaps.

    Starters missing from the optimal set ("benched-out") are paired with
    optimal players who were not started ("should have started"). Pairing:
    each should-have-started player (highest points first) replaces the
    lowest-scoring benched-out starter whose slot he could fill; if none (a
    chain of moves through flex), the lowest-scoring remaining one. An empty
    slot counts as a 0-point starter. Sum of points_lost == bench_left.
    """
    pos = players.set_index("player_id")
    positions = pos.eligible_positions.apply(lambda x: list(x) if x is not None and len(x) else [])
    rows = []
    res = eff.set_index(["week", "team_id"])
    for (week, tid), act in lineups.groupby(["week", "team_id"]):
        if (week, tid) not in res.index:
            continue
        opt = optimal[(optimal.week == week) & (optimal.team_id == tid)]
        opt_ids = set(opt.player_id.dropna())
        act_ids = set(act.player_id.dropna())
        out_starters = [(r.player_id, r.points, r.slot) for r in act.itertuples()
                        if r.player_id is None or pd.isna(r.player_id) or r.player_id not in opt_ids]
        should = sorted([(r.player_id, r.points) for r in opt.itertuples()
                         if r.player_id is not None and not pd.isna(r.player_id) and r.player_id not in act_ids],
                        key=lambda x: -x[1])
        r = res.loc[(week, tid)]
        for (s_pid, s_pts, s_slot), (pid, pts), eligible in _pair_swaps(out_starters, should, positions,
                                                                        slot_eligibility):
            lost = pts - s_pts
            if abs(lost) <= 0.005:
                continue  # equal swap: no regret (negative ones kept so the sum stays exact)
            rows.append({"week": week, "team_id": tid, "slot": s_slot,
                         "started_id": None if s_pid is None or pd.isna(s_pid) else s_pid,
                         "started_points": s_pts, "benched_id": pid, "benched_points": pts,
                         "points_lost": lost, "direct_swap": eligible, "result": r.result,
                         "margin": r.margin, "optimal_would_win": bool(r.optimal_would_win)})
    cols = ["week", "team_id", "slot", "started_id", "started_points", "benched_id", "benched_points",
            "points_lost", "direct_swap", "result", "margin", "optimal_would_win"]
    return pd.DataFrame(rows, columns=cols).sort_values("points_lost", ascending=False).reset_index(drop=True)


def _pair_swaps(out_starters, should, positions, slot_eligibility):
    """Pair should-have-started players with benched-out starters.

    Assignment that (1) uses only direct swaps (benched player eligible for
    the starter's slot) whenever possible and (2) pairs high scorers with low
    scorers (minimising the sum of products, rearrangement inequality), so
    the biggest regrets read as the obvious swaps. Pairs that need a chain of
    moves through flex are marked direct_swap=False.
    """
    from scipy.optimize import linear_sum_assignment
    if not out_starters or not should:
        return []
    lo = min([p for _, p in should] + [p for _, p, _ in out_starters])
    cost = np.zeros((len(should), len(out_starters)))
    ok = np.zeros_like(cost, dtype=bool)
    for i, (pid, pts) in enumerate(should):
        for j, (_, s_pts, s_slot) in enumerate(out_starters):
            ok[i, j] = bool(set(slot_eligibility.get(s_slot, [])).intersection(positions.get(pid, [])))
            cost[i, j] = (pts - lo) * (s_pts - lo) + (0 if ok[i, j] else 1e9)
    rows, cols = linear_sum_assignment(cost)
    return [(out_starters[j], should[i], bool(ok[i, j])) for i, j in zip(rows, cols)]


# ----------------------------------------------------------------------------
# Dead / empty slots
# ----------------------------------------------------------------------------
def dead_slots(lineups: pd.DataFrame, player_points: pd.DataFrame, players: pd.DataFrame,
               weeks: list[int]) -> pd.DataFrame:
    l = lineups[lineups.week.isin(weeks)].copy()
    played = player_points[["week", "player_id", "played"]]
    l = l.merge(played, on=["week", "player_id"], how="left")
    team_of = players.set_index("player_id").nfl_team
    pp = player_points[player_points.played].assign(nfl_team=lambda x: x.player_id.map(team_of))
    team_weeks = set(zip(pp.week, pp.nfl_team))
    empty = l.player_id.isna()
    no_game = ~empty & (l.played.isna() | (l.played == False))  # noqa: E712
    d = l[empty | no_game].copy()
    d["nfl_team"] = d.player_id.map(team_of)
    d["reason"] = np.where(d.player_id.isna(), "Empty slot",
                           np.where([(w, t) in team_weeks for w, t in zip(d.week, d.nfl_team)],
                                    "Inactive (team played)", "Bye (team had no game)"))
    return d[["week", "team_id", "slot", "player_id", "nfl_team", "reason"]].reset_index(drop=True)


# ----------------------------------------------------------------------------
# Actual vs projected, positional strength, player totals
# ----------------------------------------------------------------------------
def actual_vs_projected(lineups: pd.DataFrame, projections: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    l = lineups[lineups.week.isin(weeks)].merge(
        projections[["week", "player_id", "projected_points"]], on=["week", "player_id"], how="left")
    l["projected_points"] = l.projected_points.fillna(0.0)
    w = l.groupby(["week", "team_id"]).agg(actual=("points", "sum"), projected=("projected_points", "sum"))
    w["diff"] = w.actual - w.projected
    return w.reset_index()


def positional_strength(lineups: pd.DataFrame, players: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    """Long: team_id, position, points, rank (1 = most starting points at that position)."""
    pos = players.set_index("player_id").position
    l = lineups[lineups.week.isin(weeks)].dropna(subset=["player_id"]).copy()
    l["position"] = l.player_id.map(pos).fillna("?")
    t = l.groupby(["team_id", "position"]).points.sum().unstack(fill_value=0.0)
    teams = sorted(lineups.team_id.unique())
    t = t.reindex(teams, fill_value=0.0)
    long = t.stack().rename("points").reset_index()
    long["rank"] = long.groupby("position").points.rank(ascending=False, method="min").astype(int)
    return long


def points_by_player(roster_players: pd.DataFrame, players: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    rp = roster_players[roster_players.week.isin(weeks)]
    g = rp.groupby(["team_id", "player_id"])
    out = pd.DataFrame({
        "weeks_rostered": g.week.nunique(),
        "weeks_started": g.is_starter.sum().astype(int),
        "started_points": rp[rp.is_starter].groupby(["team_id", "player_id"]).points.sum(),
        "bench_points": rp[~rp.is_starter & (rp.slot != "IR")].groupby(["team_id", "player_id"]).points.sum(),
        "total_points": g.points.sum(),
    }).fillna({"started_points": 0.0, "bench_points": 0.0}).reset_index()
    info = players.set_index("player_id")[["full_name", "position", "nfl_team"]]
    return out.join(info, on="player_id")


def points_by_position(roster_players: pd.DataFrame, players: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    rp = roster_players[roster_players.week.isin(weeks)].copy()
    rp["position"] = rp.player_id.map(players.set_index("player_id").position).fillna("?")
    rp["kind"] = np.where(rp.is_starter, "started", np.where(rp.slot == "IR", "ir", "bench"))
    return rp.pivot_table(index=["team_id", "position"], columns="kind", values="points",
                          aggfunc="sum", fill_value=0.0).reset_index()
