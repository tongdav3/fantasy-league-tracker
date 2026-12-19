"""Tier 4: multi-season history across a league's seasons.

A league's seasons are linked by Sleeper's previous_league_id chain, or for
ESPN by the same league id in other seasons (see core.store.lineage). Managers
are identified by their platform user id (the team's first manager), never by
name, so a renamed team keeps its history.

- Season row per manager: record, points, all-play %, luck, regular-season
  finish (wins then points for), made playoffs, final place, champion.
- Final place comes from the playoff bracket's placement games once played
  (champion = winner of the place-1 game), or the platform's final rank.
- Head-to-head counts every game the two managers played (regular season and
  playoffs, all seasons), shown with and without playoffs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from metrics import team_scores as ts


def final_places(bracket: pd.DataFrame, matchups: pd.DataFrame, meta: dict) -> dict[int, int]:
    """{team_id: final place} for playoff placement games that have been decided."""
    if bracket is None or bracket.empty:
        return {}
    pws, rw = int(meta["playoff_week_start"]), int(meta.get("playoff_round_weeks") or 1)
    done_weeks = set(ts.completed_weeks(matchups, meta, include_playoffs=True))
    win, lose = {}, {}
    places = {}
    for row in bracket.sort_values(["round", "game"]).to_dict("records"):
        def team(k):
            if pd.notna(row[f"t{k}"]):
                return int(row[f"t{k}"])
            src, g = row[f"t{k}_from"], row[f"t{k}_from_game"]
            return (win if src == "w" else lose).get(int(g)) if pd.notna(g) else None
        a, b = team(1), team(2)
        w = int(row["winner"]) if pd.notna(row.get("winner")) else None
        weeks = [pws + (int(row["round"]) - 1) * rw + i for i in range(rw)]
        if w is None and a is not None and b is not None and all(x in done_weeks for x in weeks):
            m = matchups[matchups.week.isin(weeks) & matchups.team_id.isin([a, b])].groupby("team_id").points.sum()
            if len(m) == 2 and m[a] != m[b]:
                w = a if m[a] > m[b] else b
        if w is not None and a is not None and b is not None:
            win[row["game"]], lose[row["game"]] = w, (b if w == a else a)
            if pd.notna(row.get("place")):
                places[w], places[lose[row["game"]]] = int(row["place"]), int(row["place"]) + 1
    return places


def season_rows(meta: dict, tables: dict) -> pd.DataFrame:
    """One row per team for one season."""
    m, teams = tables["matchups"], tables["teams"]
    reg = ts.completed_weeks(m, meta)
    g = ts.games(m, reg)
    if g.empty:
        return pd.DataFrame()
    a, ap, lk = ts.actual_record(g), ts.all_play(g), ts.luck(g)
    rank = (a.W + 0.5 * a["T"]).mul(1e7).add(a.PF).rank(ascending=False, method="first").astype(int)
    places = final_places(tables.get("playoff_bracket"), m, meta)
    if "final_rank" in teams:
        for t, r in zip(teams.team_id, teams.final_rank):
            if pd.notna(r) and int(t) not in places:
                places[int(t)] = int(r)
    season_over = meta.get("current_week") is None
    rows = []
    for t in teams.itertuples():
        tid = int(t.team_id)
        mids = list(t.manager_ids) if t.manager_ids is not None else []
        rows.append({
            "season": str(meta["season"]), "platform": meta["platform"], "league_id": meta["league_id"],
            "league_name": meta["name"], "team_id": tid,
            "manager_id": mids[0] if mids else f"team{tid}",
            "manager_name": (list(t.manager_names)[0] if t.manager_names is not None and len(t.manager_names)
                             else t.team_name),
            "team_name": t.team_name,
            "W": int(a.W.get(tid, 0)), "L": int(a.L.get(tid, 0)), "T": int(a["T"].get(tid, 0)),
            "PF": float(a.PF.get(tid, 0)), "PA": float(a.PA.get(tid, 0)),
            "ap_win_pct": float(ap.ap_win_pct.get(tid, np.nan)), "luck": float(lk.luck.get(tid, np.nan)),
            "reg_rank": int(rank.get(tid, 0)) or None,
            "made_playoffs": bool(rank.get(tid, 99) <= int(meta.get("playoff_teams") or 0)),
            "final_place": places.get(tid), "champion": places.get(tid) == 1,
            "season_complete": season_over,
        })
    return pd.DataFrame(rows)


def all_time(seasons: pd.DataFrame) -> pd.DataFrame:
    if seasons.empty:
        return seasons
    s = seasons.sort_values("season")
    g = s.groupby("manager_id")
    out = pd.DataFrame({
        "manager": g.manager_name.last(), "seasons": g.season.nunique(),
        "W": g.W.sum(), "L": g.L.sum(), "T": g["T"].sum(), "PF": g.PF.sum(),
        "pf_per_season": g.PF.mean(), "ap_win_pct": g.ap_win_pct.mean(), "luck": g.luck.sum(),
        "playoffs": g.made_playoffs.sum().astype(int), "titles": g.champion.sum().astype(int),
        "best_finish": g.final_place.min(), "avg_reg_rank": g.reg_rank.mean(),
    })
    out["win_pct"] = (out.W + 0.5 * out["T"]) / (out.W + out.L + out["T"])
    return out.sort_values(["titles", "win_pct"], ascending=False)


def head_to_head(season_data: list[tuple[dict, dict]], include_playoffs: bool = True) -> pd.DataFrame:
    """Long: manager_a, manager_b, W, L, T, games (from a's side), across seasons."""
    rows = []
    for meta, tables in season_data:
        m = tables["matchups"]
        weeks = ts.completed_weeks(m, meta, include_playoffs=include_playoffs)
        g = ts.games(m, weeks).dropna(subset=["opp_id"])
        mgr = {int(t): (list(ids)[0] if ids is not None and len(ids) else f"team{t}")
               for t, ids in zip(tables["teams"].team_id, tables["teams"].manager_ids)}
        for r in g.itertuples():
            rows.append({"manager_a": mgr.get(int(r.team_id)), "manager_b": mgr.get(int(r.opp_id)),
                         "result": r.result, "margin": r.margin, "season": str(meta["season"])})
    df = pd.DataFrame(rows, columns=["manager_a", "manager_b", "result", "margin", "season"])
    if df.empty:
        return pd.DataFrame(columns=["manager_a", "manager_b", "W", "L", "T", "games", "avg_margin"])
    out = df.groupby(["manager_a", "manager_b"]).agg(
        W=("result", lambda x: int((x == "W").sum())), L=("result", lambda x: int((x == "L").sum())),
        T=("result", lambda x: int((x == "T").sum())), games=("result", "size"), avg_margin=("margin", "mean"))
    return out.reset_index()
