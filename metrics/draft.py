"""Draft analysis: every pick graded, team profiles, rounds, hit/bust rates, alternatives.

Definitions (shown in the UI):
- Season points: regular-season fantasy points in league scoring, for any team.
- Drafted-as: the pick's order among same-position picks in this draft (RB7 =
  the 7th running back taken). Finished-as: the player's rank at his position
  by season points among all players with points.
- Par: the season points of the player who *finished* at the drafted-as rank
  (e.g. the RB7 finisher's points for the 7th RB taken). Value over par (VOP),
  shown as +/- par: gains count from par; misses count from the finisher at
  1.5x the drafted-as rank (miss_par), a grace zone that grows with the rank;
  only points above the floor (the first finisher past twice the
  starter line) count (see par_diff). Comparing within a position removes the bias of raw points,
  where late QBs look like steals because QBs score the most.
- Verdict:
    Hit  = finished at or better than drafted-as (returned his draft cost).
    Bust = finished worse than twice his drafted-as rank AND outside the
           league's starter range at that position (teams x starting slots,
           flex counted by how this league used it).
    Fair = everything else.
- Points above replacement (PAR): points minus the replacement level at the
  player's position = the points of the first finisher outside the league's
  starter range there. It makes positions comparable (a QB's raw points are
  inflated by the QB replacement level, which every team can get for free).
- Alternatives "within reason": at each pick, players still on the board whose
  ADP was no later than half a round after the pick (pick + teams/2) and, if this
  league drafted them, who went within one round after it (taken <= pick + teams). ADP is the platform's pre-season ADP (Sleeper)
  or pre-season draft rank (ESPN). Players without an ADP (mostly K/DEF) count
  as reachable only for K/DEF picks. The best alternative is the reachable
  player with the most PAR; points missed = his PAR minus the pick's PAR
  (floored at 0). The best alternative at the same position is shown too.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

VERDICTS = ["Hit", "Fair", "Bust"]
# Owner, 2026-12-19: +/- par counts only points above the floor (the first finisher past twice the
# league's starter line at the position), and a miss is measured from the finisher at 1.5x the
# drafted-as rank (a grace zone that grows with the rank).
FLOOR_STARTERS = 2.0
MISS_GRACE = 1.5


def season_points(player_points: pd.DataFrame, weeks: list[int]) -> pd.Series:
    return player_points[player_points.week.isin(weeks)].groupby("player_id").points.sum()


def finish_ranks(points: pd.Series, players: pd.DataFrame) -> pd.DataFrame:
    pos = players.set_index("player_id").position
    df = pd.DataFrame({"points": points}).join(pos.rename("position"))
    df = df.dropna(subset=["position"])
    df["finish_rank"] = df.groupby("position").points.rank(ascending=False, method="first").astype(int)
    return df


def grade_picks(draft_picks: pd.DataFrame, points: pd.Series, players: pd.DataFrame, adp: pd.DataFrame,
                starters_per_pos: dict[str, float], num_teams: int, started: pd.Series | None = None) -> pd.DataFrame:
    """One row per pick with drafted-as / finished-as / par / VOP / verdict / best alternatives."""
    d = draft_picks.dropna(subset=["player_id"]).copy().sort_values("pick_no")
    info = players.set_index("player_id")[["full_name", "position"]]
    d = d.join(info, on="player_id")
    d["position"] = d.position.fillna("?")
    d["points"] = d.player_id.map(points).fillna(0.0)
    d["drafted_as"] = d.groupby("position").cumcount() + 1
    fin = finish_ranks(points, players)
    d["finished_as"] = d.player_id.map(fin.finish_rank)
    # par = points of the k-th best finisher at the position
    by_pos = {p: g.sort_values("points", ascending=False).points.tolist() for p, g in fin.groupby("position")}
    d["par"] = [by_pos.get(p, [])[k - 1] if k - 1 < len(by_pos.get(p, [])) else 0.0
                for p, k in zip(d.position, d.drafted_as)]
    d["miss_par"] = [by_pos.get(p, [])[miss_rank(k) - 1] if miss_rank(k) - 1 < len(by_pos.get(p, [])) else 0.0
                     for p, k in zip(d.position, d.drafted_as)]
    repl = replacement_points(fin, starters_per_pos, num_teams)
    floor = floor_points(fin, starters_per_pos, num_teams)
    d["vop"] = [par_diff(pt, pr, mp, floor.get(pos, 0.0))
                for pt, pr, mp, pos in zip(d.points, d.par, d.miss_par, d.position)]
    worst = len(fin) + 1
    fa = d.finished_as.fillna(worst)
    starter_range = d.position.map(lambda p: starters_per_pos.get(p, num_teams))
    d["verdict"] = np.where(fa <= d.drafted_as, "Hit",
                            np.where((fa > 2 * d.drafted_as) & (fa > starter_range), "Bust", "Fair"))
    if started is not None:
        d["started_for_drafter"] = [started.get((t, p), 0.0) for t, p in zip(d.team_id, d.player_id)]
    d["par_points"] = d.points - d.position.map(repl).fillna(0.0)
    d = d.join(adp.set_index("player_id").adp, on="player_id")
    d = capital_scores(d, rounds=int(d["round"].max()) if len(d) else 1)
    return add_alternatives(d, points, players, adp, num_teams, repl)


def floor_points(fin: pd.DataFrame, starters_per_pos: dict[str, float], num_teams: int) -> dict[str, float]:
    """The +/- par floor: points of the first finisher past twice the starter line (WR50 -> WR101)."""
    return replacement_points(fin, starters_per_pos, num_teams, mult=FLOOR_STARTERS)


def miss_rank(drafted_as: int) -> int:
    """The finish rank a miss is measured from: 1.5x the drafted-as rank, rounded up (WR1 -> WR2, WR4 -> WR6)."""
    return int(math.ceil(MISS_GRACE * int(drafted_as)))


def par_diff(points: float, par: float, miss_par: float, floor: float) -> float:
    """+/- par above the floor. Gains count from par; misses count from miss_par (the finisher at
    miss_rank); anything between the two is on par (0)."""
    c = floor
    above = max(points - c, 0.0)
    gain = above - max(par - c, 0.0)
    miss = above - max(miss_par - c, 0.0)
    return gain if gain > 0 else min(miss, 0.0)


def pick_by_verdict(g: pd.DataFrame, by: str, verdict: str, score: str, best: bool) -> pd.Series:
    """Per group, the best (or worst) pick by `score`, chosen among picks with `verdict` when the group has
    any, so "Best pick" is a Hit and "Worst pick" a Bust whenever there is one (owner, 2026-12-20); a group
    with none falls back to all its picks."""
    def one(x: pd.DataFrame):
        pool = x[x.verdict == verdict] if (x.verdict == verdict).any() else x
        return pool.loc[pool[score].idxmax() if best else pool[score].idxmin(), "player_id"]
    return g.groupby(by)[["verdict", score, "player_id"]].apply(one)


def biggest_busts(g: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The n Bust-verdict picks with the lowest bust score."""
    return g[g.verdict == "Bust"].nsmallest(n, "bust_score")


def biggest_steals(g: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The n Hit-verdict picks with the highest steal score (points above par)."""
    return g[g.verdict == "Hit"].nlargest(n, "steal_score")


def capital_scores(d: pd.DataFrame, rounds: int) -> pd.DataFrame:
    """Bust score weighted by draft capital: an early bust counts most.
    bust weight = 0.5 + 0.5 x (rounds - round + 1) / rounds (half as aggressive as the plain round weight,
    owner 2026-12-19). Steal score = points above par, unweighted (owner 2026-12-20: a high-end starter found
    early is worth more than a late flex steal, so +50 in round 2 outranks +30 in round 14)."""
    rounds = max(int(rounds), 1)
    d = d.copy()
    # owner, 2026-12-19: half as aggressive as the plain round weight -> 0.5 + 0.5 x weight
    d["bust_score"] = d.vop.clip(upper=0) * (0.5 + 0.5 * (rounds - d["round"] + 1) / rounds)
    d["steal_score"] = d.vop.clip(lower=0)
    return d


def replacement_points(fin: pd.DataFrame, starters_per_pos: dict[str, float], num_teams: int,
                       mult: float = 1.0) -> dict[str, float]:
    """Points of the first finisher outside the starter range (x mult) at each position."""
    out = {}
    for p, g in fin.groupby("position"):
        k = int(np.ceil(starters_per_pos.get(p, num_teams) * mult))
        pts = g.sort_values("points", ascending=False).points.tolist()
        out[p] = pts[k] if k < len(pts) else (pts[-1] if pts else 0.0)
    return out


def add_alternatives(d: pd.DataFrame, points: pd.Series, players: pd.DataFrame, adp: pd.DataFrame,
                     num_teams: int, repl: dict[str, float], top_k: int = 3) -> pd.DataFrame:
    pos = players.set_index("player_id").position
    a = adp.set_index("player_id").adp if len(adp) else pd.Series(dtype=float)
    drafted_at = d.set_index("player_id").pick_no
    # the pool: every player with points (drafted or not)
    pool = pd.DataFrame({"points": points}).join(pos.rename("position")).join(a.rename("adp"))
    pool["taken_at"] = pool.index.map(drafted_at)
    pool = pool.dropna(subset=["position"])
    pool["par_points"] = pool.points - pool.position.map(repl).fillna(0.0)
    has_adp = len(a) > 0
    last_pick = int(d.pick_no.max()) if len(d) else 0
    best_any, best_same, missed, alts = [], [], [], []
    for r in d.itertuples():
        avail = pool[(pool.taken_at.isna()) | (pool.taken_at > r.pick_no)]
        avail = avail[avail.index != r.player_id]
        if has_adp:
            # realistic, not hindsight: the market expected him within half a round, and if this league
            # drafted him, it did so within a round of this pick
            # an undrafted player counts as taken after the last pick: the league passed on him all draft
            taken = avail.taken_at.fillna(last_pick + 1)
            reach = (avail.adp <= r.pick_no + num_teams / 2) & (taken <= r.pick_no + num_teams)
            if r.position in ("K", "DEF"):
                reach |= avail.adp.isna() & avail.position.isin(["K", "DEF"])
        else:   # no ADP at all: the league's own draft is the market (taken within the next round)
            reach = avail.taken_at <= r.pick_no + num_teams
        cand = avail[reach].sort_values("par_points", ascending=False)
        same = cand[cand.position == r.position].sort_values("points", ascending=False)
        b_any = cand.index[0] if len(cand) else None
        b_same = same.index[0] if len(same) else None
        best_any.append(b_any)
        best_same.append(b_same)
        missed.append(max(0.0, (cand.par_points.iloc[0] if len(cand) else 0.0) - r.par_points))
        alts.append([(pid, float(cand.points[pid]), cand.adp.get(pid), cand.taken_at.get(pid))
                     for pid in cand.index[:top_k]])
    d["best_alt"] = best_any
    d["best_alt_same_pos"] = best_same
    d["best_alt_points"] = [float(points.get(x, 0.0)) if x else np.nan for x in best_any]
    d["best_alt_same_pos_points"] = [float(points.get(x, 0.0)) if x else np.nan for x in best_same]
    d["points_missed"] = missed
    d["alternatives"] = alts
    return d.reset_index(drop=True)


def team_summary(g: pd.DataFrame) -> pd.DataFrame:
    t = g.groupby("team_id")
    out = pd.DataFrame({
        "picks": t.size(), "points": t.points.sum(), "vop": t.vop.sum(),
        "hits": t.verdict.apply(lambda v: int((v == "Hit").sum())),
        "busts": t.verdict.apply(lambda v: int((v == "Bust").sum())),
        "points_missed": t.points_missed.sum(),
    })
    if "started_for_drafter" in g:
        out["started_for_drafter"] = t.started_for_drafter.sum()
    out["hit_rate"] = out.hits / out.picks
    out["bust_rate"] = out.busts / out.picks
    out["vop_rank"] = out.vop.rank(ascending=False, method="min").astype(int)
    hi, lo = ("steal_score", "bust_score") if "steal_score" in g else ("vop", "vop")
    out["best_pick"] = pick_by_verdict(g, "team_id", "Hit", hi, best=True)
    out["worst_pick"] = pick_by_verdict(g, "team_id", "Bust", lo, best=False)
    return out.sort_values("vop", ascending=False)


def round_summary(g: pd.DataFrame) -> pd.DataFrame:
    r = g.groupby("round")
    out = pd.DataFrame({
        "picks": r.size(), "avg_points": r.points.mean(), "avg_vop": r.vop.mean(),
        "hit_rate": r.verdict.apply(lambda v: (v == "Hit").mean()),
        "bust_rate": r.verdict.apply(lambda v: (v == "Bust").mean()),
        "best_pick": pick_by_verdict(g, "round", "Hit", "vop", best=True),
        "worst_pick": pick_by_verdict(g, "round", "Bust", "vop", best=False),
    })
    mix = g.pivot_table(index="round", columns="position", values="pick_no", aggfunc="count", fill_value=0)
    out["mix"] = [", ".join(f"{p} {int(n)}" for p, n in row.sort_values(ascending=False).items() if n)
                  for _, row in mix.iterrows()]
    return out


def rates_by(g: pd.DataFrame, key: str) -> pd.DataFrame:
    """Hit / fair / bust shares by a column (position, round band, team)."""
    t = pd.crosstab(g[key], g.verdict, normalize="index").reindex(columns=VERDICTS, fill_value=0.0)
    t["picks"] = g.groupby(key).size()
    return t
