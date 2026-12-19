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


def test_efficiency_omits_the_bench_cell_when_nobody_lost_that_way():
    c = efficiency_cells(_eff().assign(losses_optimal_would_win=[0, 0]))
    assert [x.label for x in c] == ["Most efficient", "Least efficient"]


def test_inspector_cells():
    e = pd.Series({"actual": 101.234, "optimal": 120.0, "bench_left": 18.766, "result": "L",
                   "opp_points": 110.5, "optimal_would_win": True})
    c = inspector_cells(e)
    assert [x.label for x in c] == ["Actual", "Optimal", "Left on bench", "Result"]
    assert [x.value for x in c] == ["101.23", "120.00", "18.77", "L vs 110.50"]
    assert [x.tiles for x in c] == [True, True, True, False]
    assert c[3].detail == "Optimal would have won"
    assert inspector_cells(e.copy().replace({True: False}))[3].detail == ""


# ---- Draft, Trades & moves, Odds & history ---------------------------------------------------
from ui.draft import draft_overview_cells, draft_profile_cells  # noqa: E402
from ui.tier3 import trades_cells  # noqa: E402
from ui.tier4 import playoff_cells, title_cells  # noqa: E402

LABELS = {1: "Alpha", 2: "Bravo", 3: "Charlie", 4: "Delta"}


def test_draft_overview_cells():
    g = pd.DataFrame({"verdict": ["Hit", "Bust", "Fair", "Hit"], "player": ["A", "B", "C", "D"],
                      "round": [1, 2, 6, 9], "vop": [10.0, -30.0, 0.0, 201.4], "steal_score": [1.0, 0.0, 0.0, 9.0]})
    teams = pd.DataFrame({"vop": [252.4, -10.0], "hits": [5, 1], "busts": [2, 6]}, index=[3, 1])
    c = draft_overview_cells(g, teams, LABELS)
    assert [x.label for x in c] == ["Best draft (points over par)", "League hit rate", "League bust rate",
                                    "Biggest steal"]
    assert [x.value for x in c] == ["Charlie", "50%", "25%", "D"]
    assert c[0].detail == "+252 pts" and c[0].back == "5 hits, 2 busts"
    assert [x.tiles for x in c] == [False, True, True, False]
    assert c[3].detail == "Round 9 · 201 points over par"


def test_draft_profile_cells():
    s = pd.Series({"vop_rank": 3, "vop": -12.6, "hits": 4, "busts": 3, "started_for_drafter": 1210.4,
                   "points_missed": 340.2})
    c = draft_profile_cells(s, 16)
    assert [x.value for x in c] == ["3 of 16", "-13", "4 / 3", "1210", "340"]
    assert [x.tiles for x in c] == [False, True, False, True, True]
    assert draft_profile_cells(s.drop("started_for_drafter"), 16)[3].value == "—"
    assert draft_profile_cells(s.drop("started_for_drafter"), 16)[3].tiles is False


def _sides():
    return pd.DataFrame({"transaction_id": [10, 10, 11, 11, 12, 12], "week": [3, 3, 7, 7, 1, 1],
                         "team_id": [1, 2, 1, 3, 2, 4], "won": [True, False, False, True, False, False],
                         "margin": [40.2, -40.2, -5.0, 5.0, 0.0, 0.0],
                         "note": ["", "", "", "", "picks only", "picks only"]})


def test_trades_cells():
    c = trades_cells(_sides(), LABELS)
    assert [x.label for x in c] == ["Most net from trades", "Least net from trades", "Biggest single trade"]
    assert [x.value for x in c] == ["Alpha", "Bravo", "Alpha"]
    assert c[0].detail == "+35.2 pts over 2 trades" and c[1].detail == "-40.2 pts over 1 trade"
    assert c[2].detail == "Week 3 · won by 40.2 pts"


def test_trades_cells_empty_when_nothing_scored():
    assert trades_cells(_sides().assign(note="picks only"), LABELS) == []
    assert trades_cells(_sides().iloc[0:0], LABELS) == []


def _odds(p):
    return pd.DataFrame({"p_playoffs": p, "exp_wins": [9.0, 8.0, 7.0, 6.0]}, index=[1, 2, 3, 4])


def _scen():
    return pd.DataFrame({"p_if_win": [1.0, 0.9, 0.6, 0.1], "p_if_lose": [1.0, 0.5, 0.2, 0.0]}, index=[1, 2, 3, 4])


def test_playoff_cells_with_games_left():
    c = playoff_cells(_odds([1.0, 0.71, 0.42, 0.05]), _scen(), LABELS, n_po=2, left=2)
    assert [x.label for x in c] == ["Last team in", "First team out"]
    assert [x.value for x in c] == ["Bravo", "Charlie"]
    assert c[0].detail == "71% to make the playoffs" and c[0].back == "90% if they win next, 50% if they lose"
    assert c[1].back == "60% if they win next, 20% if they lose"


def test_playoff_favorite_shown_when_not_the_bubble_team():
    c = playoff_cells(_odds([0.97, 0.71, 0.42, 0.05]), _scen(), LABELS, n_po=2, left=2)
    assert [(x.label, x.value) for x in c] == [("Playoff favorite", "Alpha"), ("Last team in", "Bravo"),
                                               ("First team out", "Charlie")]


def test_playoff_bye_next_week_never_prints_nan():
    s = _scen()
    s.loc[3, "p_if_win"] = float("nan")
    c = playoff_cells(_odds([1.0, 0.71, 0.42, 0.05]), s, LABELS, n_po=2, left=2)
    assert c[1].back == "No game next week" and "nan" not in " ".join(x.back for x in c)


def test_playoff_cells_when_the_field_is_set():
    tb = _odds([1.0, 1.0, 0.0, 0.0]).assign(p_top_seed=[0.0, 1.0, 0.0, 0.0])
    c = playoff_cells(tb, _scen(), LABELS, n_po=2, left=0)
    assert [(x.label, x.value, x.detail) for x in c] == [("Playoff field set", "2", "teams in"), ("1 seed", "Bravo", "")]
    assert c[0].tiles is True


def test_playoff_cells_without_playoff_spots():
    assert playoff_cells(_odds([0.0, 0.0, 0.0, 0.0]), _scen(), LABELS, n_po=0, left=3) == []


def test_title_cells():
    d = pd.DataFrame({"team": ["Alpha", "Bravo"], "p_title": [0.31, 0.44], "p_final": [0.62, 0.58]})
    c = title_cells(d)
    assert [(x.label, x.value, x.detail) for x in c] == [("Title favorite", "Bravo", "44% to win the title"),
                                                          ("Most likely in the title game", "Alpha", "62%")]
    assert title_cells(d.iloc[0:0]) == []
