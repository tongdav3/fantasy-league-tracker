"""Tier 3 trade metrics: trade impact (locked spec) and paper-vs-reality grades.

Trade impact (locked spec, a HINDSIGHT result, not a measure of trade skill):
- Scope: every completed trade. Window: games played after the trade, through
  the last regular-season week (completed weeks only). Revision 2026-12-19: in
  the trade week, a player's game counts only if it kicked off after the trade
  (kickoff times from core.nfl_schedule); a baseline fill counts in the trade
  week only if the trade came before that week's first kickoff.
- Each player's value = his total fantasy points (league scoring) over the
  window, whether or not he was started, dropped or traded again. Weeks with
  no game count as 0.
- Uneven trades: the side receiving fewer players gets empty slot(s), each
  filled every week of the window with the waiver replacement baseline at the
  position of an "extra" player on the larger side.
  Revision (2026-12-19, at the league owner's request):
  * Which players are extras: positions are grouped. RB/WR/TE form one
    interchangeable flex group; every other position (QB, K, DEF, IDP...) is its
    own group. Comparing the two sides group by group, extras come only from
    groups where the larger side has more players. QB+WR for QB -> the surplus
    is in the flex group, so the fill is a WR (an even QB+WR vs QB+WR trade);
    2 QB for 1 QB -> the fill is a QB. Within a surplus group the extras are the
    larger side's lowest scorers over the window (ties by player id); if the
    surplus groups hold more candidates than empty slots, the lowest scorers win.
  * Fills count at ``fill_factor`` (default 0.75) x the baseline projection,
    because projections ignore the injuries and byes a real fill-in suffers.
- Waiver floor (revision 2026-12-19, at the league owner's request): a received
  player who scores less over his counted weeks than ``fill_factor`` x the waiver
  baseline for his position over the same weeks counts at that floor, because his
  manager would have dropped him for a waiver pickup. Compared over the whole
  window, not week by week. A position with no baseline has a floor of 0.
- Side value = its players' window points (floored) + its baseline fills.
  Winner = the higher side; margin = the difference.
- Ties (revision 2026-12-20, at the league owner's request): sides are compared at display precision
  (0.01 points), so a margin that rounds to 0.0 is a tie. A trade is also a tie when no player on either
  side beat his waiver floor: both managers would have replaced everyone with waiver pickups, so a gap that
  comes only from the positions' different waiver baselines doesn't count. A tie has no winner and margin 0.
- Draft picks and FAAB that moved in the trade are listed, not valued.

Paper vs reality:
- Realized = trade impact above. Paper = FantasyCalc value of the players each
  side received. FantasyCalc serves current values only, so for past trades
  this uses today's values (approximate) unless a dated snapshot from on or
  before the trade date exists. Empty slots are worth 0 on paper.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from core.nfl_schedule import canon_team
from metrics.acquisitions import baseline_lookup

FLEX_GROUP = {"RB", "WR", "TE"}  # interchangeable flex positions; every other position is its own group


def position_group(position: str | None) -> str:
    return "FLEX" if position in FLEX_GROUP else (position or "?")


def pick_extras(larger: list[str], smaller: list[str], n_needed: int, pos: dict, wp: dict) -> list[str]:
    """Players on the larger side whose positions the smaller side has no counterpart for.

    Groups: RB/WR/TE together, every other position alone. Candidates are, per
    group with a surplus s > 0, the s lowest window scorers of the larger side
    in that group; the n_needed lowest scorers among the candidates are the extras.
    """
    def by_group(ids):
        g: dict[str, list[str]] = {}
        for p in ids:
            g.setdefault(position_group(pos.get(p)), []).append(p)
        return g
    big, small = by_group(larger), by_group(smaller)
    cands = []
    for grp, ids in big.items():
        surplus = len(ids) - len(small.get(grp, []))
        if surplus > 0:
            cands += sorted(ids, key=lambda p: (wp[p], p))[:surplus]
    return sorted(cands, key=lambda p: (wp[p], p))[:n_needed]


def completed_trades(transactions: pd.DataFrame, moves: pd.DataFrame) -> pd.DataFrame:
    t = transactions[(transactions.type == "trade") & (transactions.status == "complete")]
    return t.sort_values(["week", "created", "transaction_id"]).reset_index(drop=True)


def trade_sides(trade_id: str, moves: pd.DataFrame) -> dict[int, list[str]]:
    """team_id -> players that team received."""
    m = moves[(moves.transaction_id == trade_id) & (moves.action == "add")]
    return {int(t): sorted(g.player_id.astype(str)) for t, g in m.groupby("team_id")}


def trade_impact(transactions: pd.DataFrame, moves: pd.DataFrame, picks: pd.DataFrame, faab: pd.DataFrame,
                 player_points: pd.DataFrame, baseline: pd.DataFrame, players: pd.DataFrame,
                 reg_weeks: list[int], fill_factor: float = 0.75,
                 schedule: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(one row per trade side, per-week detail rows for the trade inspector).

    schedule (week, team, kickoff_ms): when given, only games that kicked off
    after the trade count. In the trade week a player's game counts only if it
    kicked off after the trade; a baseline fill counts in the trade week only if
    the trade came before that week's first kickoff. Without a schedule (or a
    trade timestamp) every game of the trade week counts.
    """
    pts = player_points.set_index(["week", "player_id"]).points
    base = baseline_lookup(baseline)
    pos = players.set_index("player_id").position
    team_of = players.set_index("player_id").nfl_team.map(canon_team)
    kick = {} if schedule is None or schedule.empty else \
        {(int(w), tm): int(k) for w, tm, k in zip(schedule.week, schedule.team, schedule.kickoff_ms)}
    first_kick = {} if schedule is None or schedule.empty else \
        schedule.groupby("week").kickoff_ms.min().astype(int).to_dict()
    last = max(reg_weeks) if reg_weeks else 0
    sides_out, detail = [], []
    for t in completed_trades(transactions, moves).itertuples():
        teams = [int(x) for x in t.team_ids]
        received = trade_sides(t.transaction_id, moves)
        for tm in teams:
            received.setdefault(tm, [])
        window = [w for w in reg_weeks if w >= int(t.week)]
        if not any(received.values()):
            for tm in teams:
                sides_out.append({"transaction_id": t.transaction_id, "week": int(t.week), "team_id": tm,
                                  "players": [], "n_players": 0, "window": "", "player_points": 0.0, "floor_points": 0.0,
                                  "baseline_points": 0.0, "value": 0.0, "fills": [],
                                  "note": "no players moved (picks/FAAB only): not scored"})
            continue
        if not window:
            for tm in teams:
                sides_out.append({"transaction_id": t.transaction_id, "week": int(t.week), "team_id": tm,
                                  "players": received[tm], "n_players": len(received[tm]), "window": "",
                                  "player_points": 0.0, "floor_points": 0.0, "baseline_points": 0.0,
                                  "value": 0.0, "fills": [], "note": f"traded after week {last}: no regular-season window"})
            continue
        ts_ms = int(t.created) if pd.notna(t.created) and t.created else None

        def counts(w, p):
            """Did player p's week-w game kick off after the trade?"""
            if w > int(t.week) or ts_ms is None:
                return True
            ko = kick.get((w, team_of.get(p)))
            return True if ko is None else ko > ts_ms

        def fill_counts(w):
            if w > int(t.week) or ts_ms is None or w not in first_kick:
                return True
            return first_kick[w] > ts_ms

        raw_wp = {p: sum(float(pts.get((w, p), 0.0)) for w in window if counts(w, p))
                  for ps in received.values() for p in ps}
        floor = {p: fill_factor * sum(float(base.get((w, pos.get(p)), 0.0)) for w in window if counts(w, p))
                 for p in raw_wp}
        # no player beat his waiver floor: everyone would have been replaced by a waiver pickup
        all_floored = bool(raw_wp) and all(floor[p] > 0 and raw_wp[p] <= floor[p] for p in raw_wp)
        wp = {p: max(raw_wp[p], floor[p]) for p in raw_wp}       # each player counts at least his floor
        for w in window:
            for tm, ps in received.items():
                for p in ps:
                    raw = float(pts.get((w, p), 0.0))
                    ok = counts(w, p)
                    floored = wp[p] > raw_wp[p]
                    # one row per player per week: his own points, or the waiver pickup's points for that week
                    shown = (fill_factor * float(base.get((w, pos.get(p)), 0.0)) if floored else raw) if ok else 0.0
                    detail.append({"transaction_id": t.transaction_id, "team_id": tm, "week": w, "kind": "player",
                                   "player_id": p, "position": pos.get(p), "points": shown,
                                   "raw_points": raw if ok else 0.0, "floored": floored,
                                   "before_trade_points": 0.0 if ok else raw})
        n_max = max(len(ps) for ps in received.values())
        for tm in teams:
            ps = received[tm]
            fills, extra = [], []
            if len(ps) < n_max:
                larger = max((o for o in teams if o != tm), key=lambda o: len(received[o]))
                extra = pick_extras(received[larger], ps, n_max - len(ps), pos, wp)
                fills = [pos.get(p) for p in extra]
            fill_pts = 0.0
            for k, fp in enumerate(fills):
                for w in [w for w in window if fill_counts(w)]:
                    raw = base.get((w, fp), 0.0)
                    b = fill_factor * raw
                    fill_pts += b
                    detail.append({"transaction_id": t.transaction_id, "team_id": tm, "week": w,
                                   "kind": "baseline", "player_id": None, "position": fp, "points": b,
                                   "baseline_raw": raw, "fill_for": extra[k]})
            p_pts = sum(raw_wp[p] for p in ps)
            floor_pts = sum(wp[p] - raw_wp[p] for p in ps)
            sides_out.append({"transaction_id": t.transaction_id, "week": int(t.week), "team_id": tm,
                              "players": ps, "n_players": len(ps), "window": f"{window[0]}–{window[-1]}",
                              "player_points": p_pts, "floor_points": floor_pts, "baseline_points": fill_pts,
                              "value": p_pts + floor_pts + fill_pts,
                              "fills": fills, "note": "", "all_floored": all_floored})
    sides = pd.DataFrame(sides_out)
    if sides.empty:
        return sides, pd.DataFrame(detail)
    sides = decide_winners(sides)
    pk = picks.groupby(["transaction_id", "to_team_id"]).apply(
        lambda g: [f"{s} R{r}" for s, r in zip(g.pick_season, g["round"])], include_groups=False).to_dict() \
        if len(picks) else {}
    fb = faab.groupby(["transaction_id", "to_team_id"]).amount.sum().to_dict() if len(faab) else {}
    sides["picks_received"] = [pk.get((t, tm), []) for t, tm in zip(sides.transaction_id, sides.team_id)]
    sides["faab_received"] = [fb.get((t, tm), 0) for t, tm in zip(sides.transaction_id, sides.team_id)]
    return sides, pd.DataFrame(detail)


def decide_winners(sides: pd.DataFrame) -> pd.DataFrame:
    """won / tie / margin per side. Values are compared at display precision (0.01), so float noise is
    never a win; a trade where no player beat his waiver floor is a tie (owner, 2026-12-20). Margin =
    own value minus the other sides' (two-team: the difference); 0 for a tie."""
    sides = sides.copy()
    scored = sides.note == ""
    v = sides.value.round(2)
    best = v.groupby(sides.transaction_id).transform("max")
    n_best = v.groupby(sides.transaction_id).transform(lambda x: (x == x.max()).sum())
    floored = sides.get("all_floored", pd.Series(False, index=sides.index)).fillna(False).astype(bool)
    sides["tie"] = scored & ((n_best > 1) | floored)
    sides["won"] = scored & (v == best) & ~sides.tie
    margin = sides.value - (sides.groupby("transaction_id").value.transform("sum") - sides.value)
    sides["margin"] = margin.where(~sides.tie, 0.0)
    return sides


def net_by_team(sides: pd.DataFrame) -> pd.DataFrame:
    """Per team, over scored trades: trades, won, lost, and net points (sum of its margins: what it got
    minus what it gave, in post-trade points with the waiver floor and fills)."""
    s = sides[sides.note == ""] if len(sides) else sides
    if s.empty:
        return pd.DataFrame(columns=["team_id", "trades", "won", "lost", "tied", "net"])
    lost = s.groupby("transaction_id").won.transform("any") & ~s.won
    tied = s.tie if "tie" in s else pd.Series(False, index=s.index)
    out = s.assign(lost=lost, tied=tied).groupby("team_id").agg(
        trades=("transaction_id", "nunique"), won=("won", "sum"), lost=("lost", "sum"), tied=("tied", "sum"),
        net=("margin", "sum"))
    return out.astype({"won": int, "lost": int, "tied": int}).reset_index().sort_values("net", ascending=False)


def paper_vs_reality(sides: pd.DataFrame, transactions: pd.DataFrame, values_for) -> pd.DataFrame:
    """values_for(date) -> (values DataFrame, label). Adds paper value per side."""
    if sides.empty:
        return sides
    created = transactions.set_index("transaction_id").created
    out = []
    for tid, g in sides.groupby("transaction_id", sort=False):
        ts = created.get(tid)
        date = dt.datetime.fromtimestamp(ts / 1000).date() if pd.notna(ts) and ts else None
        vals, label = values_for(date)
        v = vals.set_index("player_id").value
        for r in g.itertuples():
            out.append({"transaction_id": tid, "team_id": r.team_id, "trade_date": date,
                        "paper_value": float(sum(v.get(p, 0.0) for p in r.players)), "value_basis": label})
    pv = pd.DataFrame(out)
    m = sides.merge(pv, on=["transaction_id", "team_id"])
    m["paper_margin"] = m.paper_value - m.groupby("transaction_id").paper_value.transform(lambda v: v.sum() - v)
    m["paper_won"] = m.paper_margin > 0
    m["agree"] = m.paper_won == m.won
    return m
