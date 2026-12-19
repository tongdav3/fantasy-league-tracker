"""Our numbers against the platforms' own, for every stored league (regression guards)."""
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


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("ref", LEAGUES, ids=lambda r: r.label)
def test_records_match_platform(ref):
    meta, t = _load(ref)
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
    v = _load(ref)[0]["scoring_validation"]
    assert v["checked"] > 0 and v["mismatches"] == 0, v


@pytest.mark.parametrize("ref", [r for r in LEAGUES if r.platform == "espn"], ids=lambda r: r.label)
def test_espn_lineups_sum_to_scores(ref):
    from platforms.espn.adapter import check_lineups_vs_scores
    _, t = _load(ref)
    assert check_lineups_vs_scores(t["lineups"], t["matchups"]) == []
