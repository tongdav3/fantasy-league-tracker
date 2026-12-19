"""Tier 3 value metrics: FantasyCalc comparator, roster value ranking, trade finder.

Conventions (shown in the UI):
- Value = FantasyCalc trade value (redraft, league parameters). Players
  FantasyCalc doesn't list (deep bench, K, DEF) are worth 0.
- Replacement-level adjustment: FantasyCalc returns identical values for 12
  and 16 teams, so deep leagues need their own replacement level. Starters per
  position = teams x (fixed slots at that position + flex slots x the share of
  this league's flex starts that position actually took). Replacement value =
  the FantasyCalc value of the next player at that position after that many
  starters (0 if the list runs out). Value over replacement (VOR) =
  max(value - replacement, 0).
- Current roster = each team's roster in the latest week in the data.
- Trade finder (hindsight-based, a suggestion engine): each player's weekly
  strength is his regular-season points per game played. A team's lineup
  strength is its optimal lineup of those per-game numbers (same solver as
  Tier 2). Candidate trades are 1-for-1 swaps where both teams' lineup
  strength rises by at least ``min_gain`` points/week and the FantasyCalc
  values are within ``fairness`` of each other.
"""
from __future__ import annotations

import math

import pandas as pd

from metrics import lineups as lu


# ----------------------------------------------------------------------------
# Replacement level
# ----------------------------------------------------------------------------
def flex_shares(lineups: pd.DataFrame, players: pd.DataFrame, slot_eligibility: dict) -> dict[str, dict[str, float]]:
    """{flex slot: {position: share of that slot's starts}} from actual lineups."""
    pos = players.set_index("player_id").position
    out = {}
    for slot, elig in slot_eligibility.items():
        if len(elig) < 2:
            continue
        s = lineups[(lineups.slot == slot)].dropna(subset=["player_id"]).player_id.map(pos)
        s = s[s.isin(elig)]
        out[slot] = (s.value_counts(normalize=True).to_dict() if len(s)
                     else {p: 1 / len(elig) for p in elig})
    return out


def starters_per_position(meta: dict, shares: dict) -> dict[str, float]:
    n = int(meta["num_teams"])
    per: dict[str, float] = {}
    for slot in meta["starter_slots"]:
        elig = meta["slot_eligibility"].get(slot, [])
        if len(elig) == 1:
            per[elig[0]] = per.get(elig[0], 0) + 1
        elif slot in shares:
            for p, s in shares[slot].items():
                per[p] = per.get(p, 0) + s
    return {p: n * c for p, c in per.items()}


def replacement_values(values: pd.DataFrame, starters: dict[str, float]) -> dict[str, float]:
    out = {}
    for p, n in starters.items():
        vals = values[values.fc_position == p].value.sort_values(ascending=False).tolist()
        k = int(math.ceil(n))  # the (k+1)-th best is the first non-starter
        out[p] = float(vals[k]) if k < len(vals) else 0.0
    return out


def add_vor(values: pd.DataFrame, repl: dict[str, float]) -> pd.DataFrame:
    v = values.copy()
    v["replacement"] = v.fc_position.map(repl).fillna(0.0)
    v["vor"] = (v.value - v.replacement).clip(lower=0.0)
    return v


# ----------------------------------------------------------------------------
# Rosters and the comparator
# ----------------------------------------------------------------------------
def current_rosters(roster_players: pd.DataFrame) -> pd.DataFrame:
    last = roster_players.week.max()
    return roster_players[roster_players.week == last][["team_id", "player_id", "slot"]]


def roster_values(rosters: pd.DataFrame, values: pd.DataFrame, players: pd.DataFrame, meta: dict) -> pd.DataFrame:
    """Per team: total value, total VOR, and the value of its best lineup by value."""
    v = values.set_index("player_id")
    pools = lu.build_pools(rosters.assign(week=0, points=0.0), players, [0])
    rows = []
    for tid, pool in pools.groupby("team_id"):
        pool = pool.assign(points=pool.player_id.map(v.value).fillna(0.0))
        start = lu.optimal_lineup(pool, meta["starter_slots"], meta["slot_eligibility"])
        ids = pool.player_id
        rows.append({"team_id": tid, "players": len(ids),
                     "valued_players": int(ids.isin(v.index).sum()),
                     "total_value": float(ids.map(v.value).fillna(0).sum()),
                     "total_vor": float(ids.map(v.vor).fillna(0).sum()) if "vor" in v else float("nan"),
                     "starter_value": float(start.points.sum())})
    out = pd.DataFrame(rows).set_index("team_id")
    out["rank_total"] = out.total_value.rank(ascending=False, method="min").astype(int)
    out["rank_vor"] = out.total_vor.rank(ascending=False, method="min").astype(int)
    return out.sort_values("total_value", ascending=False)


def compare_sides(values: pd.DataFrame, side_a: list[str], side_b: list[str]) -> dict:
    v = values.set_index("player_id")
    def tot(ids, col):
        return float(sum(v[col].get(p, 0.0) for p in ids)) if col in v else float("nan")
    a, b = tot(side_a, "value"), tot(side_b, "value")
    return {"a_value": a, "b_value": b, "diff": a - b,
            "a_vor": tot(side_a, "vor"), "b_vor": tot(side_b, "vor"),
            "unvalued": [p for p in side_a + side_b if p not in v.index]}


def team_players(rosters: pd.DataFrame, values: pd.DataFrame, team_id: int | None) -> list[str]:
    """A team's current players by value, highest first (unvalued last); team_id None = free agents
    (valued players on no roster)."""
    v = values.set_index("player_id").value
    if team_id is None:
        ids = [p for p in v.index if p not in set(rosters.player_id)]
    else:
        ids = list(rosters[rosters.team_id == team_id].player_id)
    return sorted(ids, key=lambda p: (-float(v.get(p, 0.0)), str(p)))


def side_totals(values: pd.DataFrame, sides: list[list[str]]) -> list[dict]:
    """Value and value over replacement each side gives; players without a value count 0."""
    v = values.set_index("player_id")
    def tot(ids, col):
        return float(sum(v[col].get(p, 0.0) for p in ids)) if col in v else float("nan")
    return [{"value": tot(s, "value"), "vor": tot(s, "vor"), "unvalued": [p for p in s if p not in v.index]}
            for s in sides]


# ----------------------------------------------------------------------------
# Trade finder
# ----------------------------------------------------------------------------
def per_game(player_points: pd.DataFrame, weeks: list[int]) -> pd.DataFrame:
    p = player_points[player_points.week.isin(weeks) & player_points.played]
    g = p.groupby("player_id").points
    return pd.DataFrame({"ppg": g.mean(), "games": g.size()})


def _lineup_score(cands: list[tuple[str, float, list[str]]], order: list[tuple[str, set]]) -> float:
    used, total = set(), 0.0
    for _, ok in order:
        best = None
        for pid, pts, pos in cands:  # cands are sorted by points desc
            if pid not in used and ok.intersection(pos):
                best = (pid, pts)
                break
        if best:
            used.add(best[0])
            total += best[1]
    return total


def trade_finder(rosters: pd.DataFrame, players: pd.DataFrame, ppg: pd.DataFrame, values: pd.DataFrame,
                 meta: dict, min_gain: float = 0.5, fairness: float = 0.2, min_games: int = 4,
                 team: int | None = None) -> pd.DataFrame:
    slots, elig = meta["starter_slots"], meta["slot_eligibility"]
    order = [(slots[i], set(elig.get(slots[i], []))) for i in lu.slot_fill_order(slots, elig)]
    pools = lu.build_pools(rosters.assign(week=0, points=0.0), players, [0])
    pp, games = ppg.ppg, ppg.games
    val = values.set_index("player_id").value
    team_cands = {}
    for tid, pool in pools.groupby("team_id"):
        c = [(p, float(pp.get(p, 0.0)), pos) for p, pos in zip(pool.player_id, pool.positions)]
        team_cands[int(tid)] = sorted(c, key=lambda x: (-x[1], x[0]))
    base = {t: _lineup_score(c, order) for t, c in team_cands.items()}

    def tradeable(p):
        return val.get(p, 0) > 0 and games.get(p, 0) >= min_games

    rows = []
    teams = sorted(team_cands)
    for i, a in enumerate(teams):
        for b in teams[i + 1:]:
            if team is not None and team not in (a, b):
                continue
            for pa in [x for x in team_cands[a] if tradeable(x[0])]:
                for pb in [x for x in team_cands[b] if tradeable(x[0])]:
                    va, vb = val[pa[0]], val[pb[0]]
                    if abs(va - vb) > fairness * max(va, vb):
                        continue
                    new_a = sorted([x for x in team_cands[a] if x[0] != pa[0]] + [pb], key=lambda x: (-x[1], x[0]))
                    da = _lineup_score(new_a, order) - base[a]
                    if da < min_gain:
                        continue
                    new_b = sorted([x for x in team_cands[b] if x[0] != pb[0]] + [pa], key=lambda x: (-x[1], x[0]))
                    db = _lineup_score(new_b, order) - base[b]
                    if db < min_gain:
                        continue
                    rows.append({"team_a": a, "a_gives": pa[0], "team_b": b, "b_gives": pb[0],
                                 "a_gain": da, "b_gain": db, "min_gain": min(da, db),
                                 "a_gives_value": va, "b_gives_value": vb})
    cols = ["team_a", "a_gives", "team_b", "b_gives", "a_gain", "b_gain", "min_gain", "a_gives_value", "b_gives_value"]
    return pd.DataFrame(rows, columns=cols).sort_values("min_gain", ascending=False).reset_index(drop=True)
