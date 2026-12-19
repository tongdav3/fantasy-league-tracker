"""Tier 3 trade metrics: trade impact (locked spec) and paper-vs-reality grades.

Trade impact (locked spec, a HINDSIGHT result, not a measure of trade skill):
- Scope: every completed trade. Window: the trade week through the last
  regular-season week (completed weeks only).
- Each player's value = his total fantasy points (league scoring) over the
  window, whether or not he was started, dropped or traded again. Weeks with
  no game count as 0.
- Uneven trades: the side receiving fewer players gets empty slot(s). Each
  empty slot, each week of the window, is filled with the waiver replacement
  baseline at the position of an "extra" player on the larger side. Which
  players are the extras is not fixed by the spec; we take the larger side's
  lowest-scoring players over the window (the throw-ins), ties by player id.
- Side value = its players' window points + its baseline fills. Winner = the
  higher side; margin = the difference.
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

from metrics.acquisitions import baseline_lookup


def completed_trades(transactions: pd.DataFrame, moves: pd.DataFrame) -> pd.DataFrame:
    t = transactions[(transactions.type == "trade") & (transactions.status == "complete")]
    return t.sort_values(["week", "created", "transaction_id"]).reset_index(drop=True)


def trade_sides(trade_id: str, moves: pd.DataFrame) -> dict[int, list[str]]:
    """team_id -> players that team received."""
    m = moves[(moves.transaction_id == trade_id) & (moves.action == "add")]
    return {int(t): sorted(g.player_id.astype(str)) for t, g in m.groupby("team_id")}


def trade_impact(transactions: pd.DataFrame, moves: pd.DataFrame, picks: pd.DataFrame, faab: pd.DataFrame,
                 player_points: pd.DataFrame, baseline: pd.DataFrame, players: pd.DataFrame,
                 reg_weeks: list[int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(one row per trade side, per-week detail rows for the trade inspector)."""
    pts = player_points.set_index(["week", "player_id"]).points
    base = baseline_lookup(baseline)
    pos = players.set_index("player_id").position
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
                                  "players": [], "n_players": 0, "window": "", "player_points": 0.0,
                                  "baseline_points": 0.0, "value": 0.0, "fills": [],
                                  "note": "no players moved (picks/FAAB only): not scored"})
            continue
        if not window:
            for tm in teams:
                sides_out.append({"transaction_id": t.transaction_id, "week": int(t.week), "team_id": tm,
                                  "players": received[tm], "n_players": len(received[tm]), "window": "",
                                  "player_points": 0.0, "baseline_points": 0.0, "value": 0.0,
                                  "fills": [], "note": f"traded after week {last}: no regular-season window"})
            continue
        wp = {p: sum(float(pts.get((w, p), 0.0)) for w in window) for ps in received.values() for p in ps}
        for w in window:
            for tm, ps in received.items():
                for p in ps:
                    detail.append({"transaction_id": t.transaction_id, "team_id": tm, "week": w, "kind": "player",
                                   "player_id": p, "position": pos.get(p), "points": float(pts.get((w, p), 0.0))})
        n_max = max(len(ps) for ps in received.values())
        for tm in teams:
            ps = received[tm]
            fills = []
            if len(ps) < n_max:
                # Extras come from the larger side(s): its lowest window scorers.
                larger = max((o for o in teams if o != tm), key=lambda o: len(received[o]))
                extra = sorted(received[larger], key=lambda p: (wp[p], p))[: n_max - len(ps)]
                fills = [pos.get(p) for p in extra]
            fill_pts = 0.0
            for k, fp in enumerate(fills):
                for w in window:
                    b = base.get((w, fp), 0.0)
                    fill_pts += b
                    detail.append({"transaction_id": t.transaction_id, "team_id": tm, "week": w,
                                   "kind": "baseline", "player_id": None, "position": fp, "points": b,
                                   "fill_for": extra[k]})
            p_pts = sum(wp[p] for p in ps)
            sides_out.append({"transaction_id": t.transaction_id, "week": int(t.week), "team_id": tm,
                              "players": ps, "n_players": len(ps), "window": f"{window[0]}–{window[-1]}",
                              "player_points": p_pts, "baseline_points": fill_pts, "value": p_pts + fill_pts,
                              "fills": fills, "note": ""})
    sides = pd.DataFrame(sides_out)
    if sides.empty:
        return sides, pd.DataFrame(detail)
    # winner / margin per trade (two-team trades: margin = difference; n-team: vs runner-up)
    best = sides.groupby("transaction_id").value.transform("max")
    n_best = sides.groupby("transaction_id").value.transform(lambda v: (v == v.max()).sum())
    scored = sides.note == ""
    sides["won"] = scored & (sides.value == best) & (n_best == 1)  # an exact tie has no winner
    # margin = own value - the other side's (all trades in scope are two-team; for
    # three-team trades this is own minus the sum of the others)
    sides["margin"] = sides.value - (sides.groupby("transaction_id").value.transform("sum") - sides.value)
    pk = picks.groupby(["transaction_id", "to_team_id"]).apply(
        lambda g: [f"{s} R{r}" for s, r in zip(g.pick_season, g["round"])], include_groups=False).to_dict() \
        if len(picks) else {}
    fb = faab.groupby(["transaction_id", "to_team_id"]).amount.sum().to_dict() if len(faab) else {}
    sides["picks_received"] = [pk.get((t, tm), []) for t, tm in zip(sides.transaction_id, sides.team_id)]
    sides["faab_received"] = [fb.get((t, tm), 0) for t, tm in zip(sides.transaction_id, sides.team_id)]
    return sides, pd.DataFrame(detail)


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
