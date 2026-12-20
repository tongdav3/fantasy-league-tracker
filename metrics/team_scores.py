"""Tier 1 metrics: everything derivable from weekly team scores.

All functions are pure (DataFrame in, DataFrame out) and read only the
canonical ``matchups`` table, so they work for every platform.

Conventions (shown in the UI):
- Window: completed regular-season weeks (weeks 1 .. playoff_week_start-1 that
  are not in progress). Playoff weeks are excluded unless asked for.
- Ties: an equal score counts as half a win everywhere (head-to-head, all-play,
  median record). Win% = (W + 0.5*T) / games.
- Median record: a win if the team scored above that week's median (for an
  even team count, the midpoint of the two middle scores); exactly equal = tie.
- Weekly all-play share: fraction of the other teams a team outscored that
  week (ties half). Boom = share >= 0.75, bust = share <= 0.25.
- Elo: start 1500, K=20, win/loss/tie only (no margin-of-victory
  multiplier), reset every season. Each week's updates use the ratings from
  before that week, so processing order within a week cannot matter.
- Points rating: 100 * sqrt(PF index * all-play index), where PF index =
  team PF / league-average PF and all-play index = all-play win% / 0.5.
  100 = exactly league average. A geometric mean avoids hand-picked weights.
- Schedule luck (points): how far below average a team's opponents scored,
  = mean over weeks of (average score of the *other* teams that week) minus
  (the opponent's score). Positive = faced weaker-than-average opponents.
  Win-based "average record over all N swap schedules" is NOT used: with
  weekly pairings it is identically (N-1)/N x luck (each week the N schedules
  face the real opponent twice and every other team once), so it adds nothing.
  The swap matrix instead reports each team's best and worst possible record.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

GAME_COLS = ["week", "team_id", "points", "opp_id", "opp_points", "margin", "result"]


# ----------------------------------------------------------------------------
# Window and game table
# ----------------------------------------------------------------------------
def completed_weeks(matchups: pd.DataFrame, meta: dict, include_playoffs: bool = False) -> list[int]:
    """Weeks whose games are over. The current NFL week is in progress."""
    m = matchups if include_playoffs else matchups[matchups.phase == "regular"]
    weeks = sorted(int(w) for w in m.week.unique())
    cur = meta.get("current_week")
    return [w for w in weeks if cur is None or w < cur]


def games(matchups: pd.DataFrame, weeks: list[int] | None = None) -> pd.DataFrame:
    """One row per team per week with its opponent (opp_id NaN = bye/no game)."""
    m = matchups if weeks is None else matchups[matchups.week.isin(weeks)]
    m = m[["week", "team_id", "matchup_id", "points"]].copy()
    paired = m.dropna(subset=["matchup_id"])
    opp = paired.merge(paired, on=["week", "matchup_id"], suffixes=("", "_o"))
    opp = opp[opp.team_id != opp.team_id_o][["week", "team_id", "team_id_o", "points_o"]]
    g = m.merge(opp, on=["week", "team_id"], how="left").rename(
        columns={"team_id_o": "opp_id", "points_o": "opp_points"})
    g["margin"] = g.points - g.opp_points
    g["result"] = np.select([g.margin > 0, g.margin < 0, g.margin == 0], ["W", "L", "T"], default=None)
    return g[GAME_COLS].sort_values(["week", "team_id"]).reset_index(drop=True)


def _wlt(results: pd.Series) -> dict:
    w, l, t = (results == "W").sum(), (results == "L").sum(), (results == "T").sum()
    n = w + l + t
    return {"W": int(w), "L": int(l), "T": int(t), "win_pct": (w + 0.5 * t) / n if n else np.nan}


def record_str(w, l, t=0) -> str:
    return f"{w}-{l}" + (f"-{t}" if t else "")


# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------
def actual_record(g: pd.DataFrame) -> pd.DataFrame:
    played = g.dropna(subset=["opp_id"])
    rec = played.groupby("team_id").result.apply(_wlt).unstack()
    pts = g.groupby("team_id").agg(PF=("points", "sum"), PA=("opp_points", "sum"), weeks=("week", "nunique"))
    out = rec.join(pts, how="outer")
    out["games"] = out[["W", "L", "T"]].sum(axis=1)
    return out


def weekly_allplay(g: pd.DataFrame) -> pd.DataFrame:
    """Per team-week: all-play W/L/T against every other team's score."""
    rows = []
    for week, wk in g.groupby("week"):
        s = wk.set_index("team_id").points
        for tid, p in s.items():
            others = s.drop(tid)
            w, l = int((p > others).sum()), int((p < others).sum())
            t = len(others) - w - l
            rows.append({"week": week, "team_id": tid, "ap_W": w, "ap_L": l, "ap_T": t,
                         "ap_share": (w + 0.5 * t) / len(others) if len(others) else np.nan})
    return pd.DataFrame(rows)


def all_play(g: pd.DataFrame) -> pd.DataFrame:
    w = weekly_allplay(g).groupby("team_id")[["ap_W", "ap_L", "ap_T"]].sum()
    w["ap_win_pct"] = (w.ap_W + 0.5 * w.ap_T) / (w.ap_W + w.ap_L + w.ap_T)
    return w


def weekly_median(g: pd.DataFrame) -> pd.DataFrame:
    med = g.groupby("week").points.median().rename("median")  # even n: midpoint of middle two
    out = g[["week", "team_id", "points"]].join(med, on="week")
    out["med_result"] = np.select([out.points > out["median"], out.points < out["median"]], ["W", "L"], "T")
    return out


def median_record(g: pd.DataFrame) -> pd.DataFrame:
    r = weekly_median(g).groupby("team_id").med_result.apply(_wlt).unstack()
    r = r.rename(columns={"W": "med_W", "L": "med_L", "T": "med_T", "win_pct": "med_win_pct"})
    return r


def combined_record(g: pd.DataFrame) -> pd.DataFrame:
    """'True' record: head-to-head plus the median game (two results a week)."""
    a, m = actual_record(g), median_record(g)
    out = pd.DataFrame({"W": a.W + m.med_W, "L": a.L + m.med_L, "T": a["T"] + m.med_T})
    out["win_pct"] = (out.W + 0.5 * out["T"]) / (out.W + out.L + out["T"])
    return out


# ----------------------------------------------------------------------------
# Luck and schedule
# ----------------------------------------------------------------------------
def schedule_swap(g: pd.DataFrame) -> pd.DataFrame:
    """Long table: team i's record had it played team j's schedule.

    For each week, i faces j's opponent; if j's opponent was i itself, i faces j.
    The diagonal (i == j) is i's real record.
    """
    pts = g.set_index(["week", "team_id"]).points
    opp = g.dropna(subset=["opp_id"]).set_index(["week", "team_id"]).opp_id.astype(int)
    teams = sorted(g.team_id.unique())
    rows = []
    for i in teams:
        for j in teams:
            w = l = t = 0
            for (week, jj), o in opp.xs(j, level="team_id", drop_level=False).items():
                if (week, i) not in pts.index:
                    continue
                faced = j if o == i else o
                diff = pts[(week, i)] - pts[(week, faced)]
                w, l, t = w + (diff > 0), l + (diff < 0), t + (diff == 0)
            rows.append({"team_id": i, "schedule_of": j, "W": int(w), "L": int(l), "T": int(t),
                         "wins": w + 0.5 * t})
    return pd.DataFrame(rows)


def luck(g: pd.DataFrame) -> pd.DataFrame:
    """Primary luck = actual wins - all-play expected wins.
    Schedule luck is in points (see module docstring) plus best/worst swap record."""
    a, ap = actual_record(g), all_play(g)
    out = pd.DataFrame(index=a.index)
    out["actual_wins"] = a.W + 0.5 * a["T"]
    out["expected_wins"] = ap.ap_win_pct * a.games
    out["luck"] = out.actual_wins - out.expected_wins

    played = g.dropna(subset=["opp_id"]).copy()
    wk = g.groupby("week").points.agg(["sum", "count"])
    played = played.join(wk, on="week")
    played["others_avg"] = (played["sum"] - played.points) / (played["count"] - 1)
    out["opp_ppg"] = played.groupby("team_id").opp_points.mean()
    out["league_ppg_excl_self"] = played.groupby("team_id").others_avg.mean()
    out["schedule_luck_pts"] = out.league_ppg_excl_self - out.opp_ppg

    swap = schedule_swap(g)
    best = swap.loc[swap.groupby("team_id").wins.idxmax()].set_index("team_id")
    worst = swap.loc[swap.groupby("team_id").wins.idxmin()].set_index("team_id")
    out["best_schedule_record"] = [record_str(r.W, r.L, r.T) for r in best.reindex(out.index).itertuples()]
    out["best_schedule_of"] = best.schedule_of.reindex(out.index)
    out["worst_schedule_record"] = [record_str(r.W, r.L, r.T) for r in worst.reindex(out.index).itertuples()]
    out["worst_schedule_of"] = worst.schedule_of.reindex(out.index)
    return out


# ----------------------------------------------------------------------------
# Close games and consistency
# ----------------------------------------------------------------------------
def close_games(g: pd.DataFrame, margin: float = 10.0) -> pd.DataFrame:
    played = g.dropna(subset=["opp_id"])
    close = played[played.margin.abs() <= margin]
    r = close.groupby("team_id").result.apply(_wlt).unstack()
    r = r.reindex(sorted(played.team_id.unique())).fillna({"W": 0, "L": 0, "T": 0})
    r = r.rename(columns={"W": "close_W", "L": "close_L", "T": "close_T", "win_pct": "close_win_pct"})
    r["close_games"] = r.close_W + r.close_L + r.close_T
    r["avg_win_margin"] = played[played.result == "W"].groupby("team_id").margin.mean()
    r["avg_loss_margin"] = played[played.result == "L"].groupby("team_id").margin.mean()
    return r


def consistency(g: pd.DataFrame) -> pd.DataFrame:
    s = g.groupby("team_id").points
    out = pd.DataFrame({"mean": s.mean(), "sd": s.std(ddof=1), "min": s.min(), "max": s.max()})
    out["cv"] = out.sd / out["mean"]
    share = weekly_allplay(g).groupby("team_id").ap_share
    out["boom_rate"] = share.apply(lambda x: (x >= 0.75).mean())
    out["bust_rate"] = share.apply(lambda x: (x <= 0.25).mean())
    return out


# ----------------------------------------------------------------------------
# Power ratings
# ----------------------------------------------------------------------------
def elo(g: pd.DataFrame, k: float = 20.0, start: float = 1500.0) -> pd.DataFrame:
    """Weekly Elo history: one row per team per week (incl. a week-0 start row)."""
    teams = sorted(g.team_id.unique())
    rating = {t: start for t in teams}
    first = int(g.week.min()) if len(g) else 1
    hist = [{"week": first - 1, "team_id": t, "elo": start} for t in teams]
    for week, wk in g.sort_values(["week", "team_id"]).groupby("week"):
        before = dict(rating)
        for r in wk.dropna(subset=["opp_id"]).itertuples():
            opp = int(r.opp_id)
            expected = 1.0 / (1.0 + 10 ** ((before[opp] - before[r.team_id]) / 400.0))
            score = {"W": 1.0, "L": 0.0, "T": 0.5}[r.result]
            rating[r.team_id] = before[r.team_id] + k * (score - expected)
        hist += [{"week": int(week), "team_id": t, "elo": rating[t]} for t in teams]
    return pd.DataFrame(hist)


def points_rating(g: pd.DataFrame) -> pd.DataFrame:
    a, ap = actual_record(g), all_play(g)
    ppg = a.PF / a.weeks
    pf_index = ppg / ppg.mean()
    ap_index = ap.ap_win_pct / 0.5
    out = pd.DataFrame({"ppg": ppg, "pf_index": pf_index, "ap_index": ap_index})
    out["points_rating"] = 100 * np.sqrt(out.pf_index * out.ap_index)
    return out


# ----------------------------------------------------------------------------
# Weekly awards
# ----------------------------------------------------------------------------
def weekly_awards(g: pd.DataFrame) -> pd.DataFrame:
    """Top score, biggest blowout, closest game, luckiest win (won with a
    below-median score), toughest loss (lost with a top-quartile score, i.e.
    weekly all-play share >= 0.75). Rows only where an award applies."""
    med = weekly_median(g)[["week", "team_id", "median"]]
    share = weekly_allplay(g)[["week", "team_id", "ap_share"]]
    x = g.merge(med, on=["week", "team_id"]).merge(share, on=["week", "team_id"])
    rows = []
    for week, wk in x.groupby("week"):
        top = wk.loc[wk.points.idxmax()]
        rows.append({"week": week, "award": "Top score", "team_id": top.team_id, "opp_id": top.opp_id,
                     "value": top.points, "detail": f"{top.points:.1f} pts"})
        winners = wk[wk.result == "W"]
        if len(winners):
            b = winners.loc[winners.margin.idxmax()]
            rows.append({"week": week, "award": "Biggest blowout", "team_id": b.team_id, "opp_id": b.opp_id,
                         "value": b.margin, "detail": f"{b.points:.1f}–{b.opp_points:.1f} (+{b.margin:.1f})"})
            c = winners.loc[winners.margin.idxmin()]
            rows.append({"week": week, "award": "Closest game", "team_id": c.team_id, "opp_id": c.opp_id,
                         "value": c.margin, "detail": f"{c.points:.1f}–{c.opp_points:.1f} (+{c.margin:.2f})"})
        lucky = wk[(wk.result == "W") & (wk.points < wk["median"])]
        if len(lucky):
            r = lucky.loc[lucky.points.idxmin()]
            rows.append({"week": week, "award": "Luckiest win", "team_id": r.team_id, "opp_id": r.opp_id,
                         "value": r.points, "detail": f"won with {r.points:.1f} (median {r['median']:.1f})"})
        tough = wk[(wk.result == "L") & (wk.ap_share >= 0.75)]
        if len(tough):
            r = tough.loc[tough.points.idxmax()]
            rows.append({"week": week, "award": "Toughest loss", "team_id": r.team_id, "opp_id": r.opp_id,
                         "value": r.points, "detail": f"lost with {r.points:.1f} "
                                                      f"(beat {r.ap_share:.0%} of the league)"})
    return pd.DataFrame(rows, columns=["week", "award", "team_id", "opp_id", "value", "detail"])


# ----------------------------------------------------------------------------
# One-call summary for the UI
# ----------------------------------------------------------------------------
def season_summary(g: pd.DataFrame, k: float = 20.0, start: float = 1500.0,
                   close_margin: float = 10.0) -> pd.DataFrame:
    a, ap, med, lk = actual_record(g), all_play(g), median_record(g), luck(g)
    cg, cons, pr = close_games(g, close_margin), consistency(g), points_rating(g)
    el = elo(g, k, start)
    final_elo = el[el.week == el.week.max()].set_index("team_id").elo
    out = pd.concat([a, ap, med, lk[["expected_wins", "luck", "opp_ppg", "schedule_luck_pts",
                                                   "best_schedule_record", "worst_schedule_record"]],
                     cg[["close_W", "close_L", "close_T"]], cons[["sd", "cv", "boom_rate", "bust_rate"]],
                     pr[["points_rating"]]], axis=1)
    out["elo"] = final_elo
    tr = combined_record(g)
    out["true_record"] = [record_str(int(w), int(l), int(t)) for w, l, t in zip(tr.W, tr.L, tr["T"])]
    out["record"] = [record_str(int(w), int(l), int(t)) for w, l, t in zip(out.W, out.L, out["T"])]
    out["all_play"] = [record_str(int(w), int(l), int(t)) for w, l, t in zip(out.ap_W, out.ap_L, out.ap_T)]
    out["median_record"] = [record_str(int(w), int(l), int(t))
                            for w, l, t in zip(out.med_W, out.med_L, out.med_T)]
    out["close_record"] = [record_str(int(w), int(l), int(t))
                           for w, l, t in zip(out.close_W, out.close_L, out.close_T)]
    return out.sort_values(["win_pct", "PF"], ascending=False)


def elo_win_prob(r_a: float, r_b: float) -> float:
    return 1.0 / (1.0 + math.pow(10, (r_b - r_a) / 400.0))
