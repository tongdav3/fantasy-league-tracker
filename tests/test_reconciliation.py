"""Data checks on ingested leagues: our numbers against the platforms' own.

They run on whatever is in data/ (git-ignored), so they're skipped in a fresh clone. Run them after
each ingest. The scoring check re-runs the current scoring engine on the stored raw stats.
"""
import json

import pandas as pd
import pytest

import config
from core import store
from metrics import team_scores as ts

LEAGUES = [l["ref"] for l in store.list_ingested(config.Config())]


def _load(ref):
    d = store.league_dir(config.Config(), ref)
    meta = json.loads((d / "meta.json").read_text())
    tables = {p.stem: pd.read_parquet(p) for p in (d / "tables").glob("*.parquet")}
    return meta, tables


def records_comparable(meta: dict) -> str | None:
    """Why platform records can't be compared with head-to-head games, or None when they can."""
    if meta.get("median_game"):
        return "platform records include median games; games() counts head-to-head only"
    return None


def test_median_game_leagues_are_not_compared():
    assert records_comparable({"median_game": True}) is not None
    assert records_comparable({"median_game": False}) is None


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("ref", LEAGUES, ids=lambda r: r.label)
def test_records_match_platform(ref):
    meta, t = _load(ref)
    if records_comparable(meta):
        pytest.skip(records_comparable(meta))
    g = ts.games(t["matchups"], ts.completed_weeks(t["matchups"], meta))
    ours = g.groupby("team_id").agg(wins=("result", lambda r: (r == "W").sum()),
                                    losses=("result", lambda r: (r == "L").sum()),
                                    ties=("result", lambda r: (r == "T").sum()),
                                    points_for=("points", "sum"), points_against=("opp_points", "sum"))
    theirs = t["teams"].set_index("team_id")[["wins", "losses", "ties", "points_for", "points_against"]].fillna(0)
    bad = []
    for tid, row in theirs.iterrows():
        for field in theirs.columns:
            a, b = float(row[field]), float(ours.loc[tid, field]) if tid in ours.index else 0.0
            if abs(a - b) > 0.01:
                bad.append(f"team {tid} {field}: platform {a} vs ours {b}")
    assert not bad, bad


@pytest.mark.parametrize("ref", [r for r in LEAGUES if r.platform == "sleeper"], ids=lambda r: r.label)
def test_sleeper_scoring_engine_matches(ref):
    from platforms.sleeper import scoring as engine
    meta, t = _load(ref)
    stats = t.get("sleeper_player_stats")
    if stats is None or stats.empty:
        pytest.skip("no raw stats stored")
    computed = engine.compute_points(stats, meta["scoring_settings"])
    final = {w for w in range(1, int(meta.get("final_through_week") or 0) + 1)}
    summary, mismatches, _ = engine.validate(computed, t["roster_players"], final)
    assert summary["checked"] > 0 and summary["mismatches"] == 0, mismatches.head()


@pytest.mark.parametrize("ref", [r for r in LEAGUES if r.platform == "espn"], ids=lambda r: r.label)
def test_espn_lineups_sum_to_scores(ref):
    from platforms.espn.adapter import check_lineups_vs_scores
    _, t = _load(ref)
    assert check_lineups_vs_scores(t["lineups"], t["matchups"]) == []
