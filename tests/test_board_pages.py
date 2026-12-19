"""Headline boards on the league pages: the owner's focal-board rule (league tabs show the league's
headline, team-focused tabs that team's), built by pure functions so no Streamlit run is needed."""
import math

import pandas as pd

from ui.tier1 import standings_cells
from ui.tier2 import efficiency_cells, inspector_cells


def _summary():
    return pd.DataFrame({"team": ["Alpha", "Bravo", "Charlie"], "luck": [1.5, -2.25, 0.0],
                         "W": [9, 4, 7], "T": [0, 0, 0], "expected_wins": [7.5, 6.25, 7.0],
                         "ap_win_pct": [0.61, 0.52, 0.70]}, index=[1, 2, 3])


def test_standings_cells_name_the_league_leaders():
    c = standings_cells(_summary())
    assert [x.label for x in c] == ["Luckiest team", "Unluckiest team", "Best all-play"]
    assert [x.value for x in c] == ["Alpha", "Bravo", "Charlie"]
    assert c[0].detail == "+1.50 wins vs. all-play" and c[0].back == "9 wins, 7.5 expected"
    assert c[1].detail == "-2.25 wins vs. all-play" and c[1].back == "4 wins, 6.2 expected"
    assert c[2].detail == "70.0% all-play win%"


def test_standings_half_wins_shown():
    s = _summary().assign(W=[8, 4, 7], T=[1, 0, 0])
    assert standings_cells(s)[0].back == "8.5 wins, 7.5 expected"


def test_standings_single_team_and_nan():
    s = _summary().iloc[:1].assign(luck=[math.nan], ap_win_pct=[math.nan])
    c = standings_cells(s)
    assert all("nan" not in (x.value + x.detail + x.back).lower() for x in c)


def _eff():
    return pd.DataFrame({"team": ["Alpha", "Bravo"], "efficiency": [0.951, 0.873], "bench_left": [120.4, 301.9],
                         "losses_optimal_would_win": [1, 4]}, index=[1, 2])


def test_efficiency_cells():
    c = efficiency_cells(_eff())
    assert [x.label for x in c] == ["Most efficient", "Least efficient", "Most losses the bench would have won"]
    assert [x.value for x in c] == ["Alpha", "Bravo", "Bravo"]
    assert c[0].detail == "95.1% of optimal" and c[0].back == "120.4 pts left on the bench"
    assert c[2].detail == "4 losses"


def test_efficiency_one_loss_is_singular():
    assert efficiency_cells(_eff().assign(losses_optimal_would_win=[1, 0]))[2].detail == "1 loss"


def test_inspector_cells():
    e = pd.Series({"actual": 101.234, "optimal": 120.0, "bench_left": 18.766, "result": "L",
                   "opp_points": 110.5, "optimal_would_win": True})
    c = inspector_cells(e)
    assert [x.label for x in c] == ["Actual", "Optimal", "Left on bench", "Result"]
    assert [x.value for x in c] == ["101.23", "120.00", "18.77", "L vs 110.50"]
    assert c[3].detail == "Optimal would have won"
    assert inspector_cells(e.copy().replace({True: False}))[3].detail == ""
