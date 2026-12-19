"""Tier 3 acquisition metrics: waiver baseline, how teams were built, draft,
waiver pickups and FAAB. Pure functions over canonical tables.

Conventions (shown in the UI):
- Waiver replacement baseline (locked spec), per week w and position p: the
  mean weekly projection (league scoring) of the top 5 players at p who were
  not on any roster in week w. Projections of 0 are not stored, so when fewer
  than 5 have a projection the rest count as 0 (sum / 5), e.g. on bye weeks.
- Acquisition source of a starter in week w: the latest completed add of that
  player by that team at or before week w (trade / waiver / free_agent /
  commissioner). No such add and the team drafted him -> "draft". Otherwise
  "other" (keepers, pre-draft adds, data gaps).
- Pickup / FAAB value: starting points the acquiring team got from the player
  while the add was his latest route onto the team, through the end of the
  regular season. Points per dollar only for bids of $1 or more.
- Draft expectation: least-squares fit points = a + b*ln(pick number) across
  every pick of the draft. Value over expectation (VOE) = player's
  regular-season points (league scoring, for any team) - expected.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SOURCES = ["draft", "trade", "waiver", "free_agent", "commissioner", "other"]


# ----------------------------------------------------------------------------
# Waiver replacement baseline (reused by trades and anywhere a replacement is needed)
# ----------------------------------------------------------------------------
def waiver_baseline(projections: pd.DataFrame, roster_players: pd.DataFrame, players: pd.DataFrame,
                    weeks: list[int], top_n: int = 5) -> pd.DataFrame:
    """week, position, baseline, n_used, players (ids used)."""
    pos = players.set_index("player_id").position
    rostered = roster_players.groupby("week").player_id.apply(set).to_dict()
    p = projections[projections.week.isin(weeks)].copy()
    p["position"] = p.player_id.map(pos)
    p = p[[pid not in rostered.get(w, set()) for w, pid in zip(p.week, p.player_id)]]
    p = p.dropna(subset=["position"]).sort_values(["week", "position", "projected_points", "player_id"],
                                                  ascending=[True, True, False, True])
    top = p.groupby(["week", "position"]).head(top_n)
    out = top.groupby(["week", "position"]).agg(total=("projected_points", "sum"),
                                                 n_used=("player_id", "size"),
                                                 players=("player_id", list)).reset_index()
    # Divide by top_n, not by the players found: projections of 0 are not stored,
    # so a short list means the rest of the top 5 were projected 0 (e.g. on bye).
    out["baseline"] = out.total / top_n
    return out.drop(columns="total")


def baseline_lookup(baseline: pd.DataFrame) -> dict[tuple[int, str], float]:
    return {(int(w), p): float(b) for w, p, b in zip(baseline.week, baseline.position, baseline.baseline)}


# ----------------------------------------------------------------------------
# How each team was built
# ----------------------------------------------------------------------------
def acquisition_routes(moves: pd.DataFrame) -> pd.DataFrame:
    """Completed adds, one per (transaction, team, player), ordered in time."""
    a = moves[(moves.action == "add") & (moves.status == "complete")].copy()
    a["created"] = a.created.fillna(0)
    return a.sort_values(["week", "created", "transaction_id"])[
        ["transaction_id", "week", "created", "type", "waiver_bid", "team_id", "player_id"]]


def attribute_sources(roster_players: pd.DataFrame, moves: pd.DataFrame, draft_picks: pd.DataFrame,
                      weeks: list[int]) -> pd.DataFrame:
    """roster_players rows (weeks given) + source and transaction_id of the route."""
    rp = roster_players[roster_players.week.isin(weeks)].copy().sort_values("week")
    adds = acquisition_routes(moves).rename(columns={"week": "add_week"})
    adds = adds.sort_values("add_week")
    rp = pd.merge_asof(rp, adds[["add_week", "team_id", "player_id", "type", "transaction_id", "waiver_bid"]],
                       left_on="week", right_on="add_week", by=["team_id", "player_id"], direction="backward")
    drafted = set(zip(draft_picks.team_id.astype(int), draft_picks.player_id.astype(str)))
    is_draft = [(int(t), str(p)) in drafted for t, p in zip(rp.team_id, rp.player_id)]
    rp["source"] = np.where(rp.type.notna(), rp.type, np.where(is_draft, "draft", "other"))
    return rp.drop(columns=["type"])


def team_building(attributed: pd.DataFrame) -> pd.DataFrame:
    """Starting points by source per team (wide), with shares."""
    s = attributed[attributed.is_starter].pivot_table(index="team_id", columns="source", values="points",
                                                      aggfunc="sum", fill_value=0.0)
    s = s.reindex(columns=[c for c in SOURCES if c in s.columns])
    total = s.sum(axis=1)
    shares = s.div(total, axis=0).add_suffix("_share")
    return pd.concat([s, shares], axis=1).assign(total=total)


# ----------------------------------------------------------------------------
# Draft retrospective
# ----------------------------------------------------------------------------
def draft_retrospective(draft_picks: pd.DataFrame, player_points: pd.DataFrame, attributed: pd.DataFrame,
                        players: pd.DataFrame, weeks: list[int]) -> tuple[pd.DataFrame, dict]:
    pts = player_points[player_points.week.isin(weeks)].groupby("player_id").points.sum()
    d = draft_picks.dropna(subset=["player_id"]).copy()
    d["season_points"] = d.player_id.map(pts).fillna(0.0)
    started = attributed[attributed.is_starter & (attributed.source == "draft")] \
        .groupby(["team_id", "player_id"]).points.sum()
    d["started_for_drafter"] = [started.get((t, p), 0.0) for t, p in zip(d.team_id, d.player_id)]
    b, a = np.polyfit(np.log(d.pick_no.astype(float)), d.season_points, 1)
    d["expected"] = a + b * np.log(d.pick_no.astype(float))
    d["voe"] = d.season_points - d.expected
    info = players.set_index("player_id")[["full_name", "position"]]
    d = d.join(info, on="player_id")
    fit = {"a": float(a), "b": float(b),
           "r2": float(np.corrcoef(np.log(d.pick_no.astype(float)), d.season_points)[0, 1] ** 2)}
    return d.sort_values("pick_no").reset_index(drop=True), fit


def draft_by_team(d: pd.DataFrame) -> pd.DataFrame:
    g = d.groupby("team_id")
    return pd.DataFrame({"picks": g.size(), "season_points": g.season_points.sum(),
                         "expected": g.expected.sum(), "voe": g.voe.sum(),
                         "started_for_drafter": g.started_for_drafter.sum()}).sort_values("voe", ascending=False)


# ----------------------------------------------------------------------------
# Waiver pickups and FAAB
# ----------------------------------------------------------------------------
def pickups(attributed: pd.DataFrame, moves: pd.DataFrame, players: pd.DataFrame) -> pd.DataFrame:
    """One row per completed waiver / free-agent add with the value it returned."""
    adds = acquisition_routes(moves)
    adds = adds[adds.type.isin(["waiver", "free_agent"])]
    a = attributed.dropna(subset=["transaction_id"])
    # A transaction can add several players: attribute by (transaction, player).
    st = a[a.is_starter].groupby(["transaction_id", "player_id"])
    started, weeks_started = st.points.sum(), st.week.nunique()
    rostered = a.groupby(["transaction_id", "player_id"]).points.sum()
    key = list(zip(adds.transaction_id, adds.player_id))
    out = adds.assign(started_points=[started.get(k, 0.0) for k in key],
                      rostered_points=[rostered.get(k, 0.0) for k in key],
                      weeks_started=[int(weeks_started.get(k, 0)) for k in key])
    out = out.join(players.set_index("player_id")[["full_name", "position"]], on="player_id")
    bid = out.waiver_bid.fillna(0)
    out["points_per_dollar"] = np.where(bid >= 1, out.started_points / bid.where(bid >= 1), np.nan)
    return out.sort_values("started_points", ascending=False).reset_index(drop=True)


def waiver_value_by_team(p: pd.DataFrame) -> pd.DataFrame:
    g = p.groupby("team_id")
    out = pd.DataFrame({"adds": g.size(), "started_points": g.started_points.sum(),
                        "faab_spent": g.waiver_bid.sum(),
                        "best_pickup_points": g.started_points.max()})
    paid = p[p.waiver_bid.fillna(0) >= 1].groupby("team_id")
    out["paid_started_points"] = paid.started_points.sum()
    out["points_per_dollar"] = out.paid_started_points / out.faab_spent.where(out.faab_spent > 0)
    return out.sort_values("started_points", ascending=False)
