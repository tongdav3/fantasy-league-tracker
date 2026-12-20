"""Your path through the bracket on Championship odds (feature idea 2; 2026-12-20)."""
import pandas as pd
import pytest

from metrics import odds as od

META = {"playoff_week_start": 15, "playoff_round_weeks": 1, "current_week": 15}
DIST = pd.DataFrame({"mean": [100.0, 100.0, 130.0, 70.0], "sd": [10.0, 10.0, 10.0, 10.0]}, index=[1, 2, 3, 4])
NO_GAMES = pd.DataFrame({"week": pd.Series(dtype=int), "team_id": pd.Series(dtype=int),
                         "points": pd.Series(dtype=float)})


def _bracket(winner_g1=None):
    return pd.DataFrame([
        {"round": 1, "game": 1, "t1": 1.0, "t2": 2.0, "t1_from": None, "t1_from_game": None, "t2_from": None,
         "t2_from_game": None, "winner": winner_g1, "loser": None, "place": None},
        {"round": 1, "game": 2, "t1": 3.0, "t2": 4.0, "t1_from": None, "t1_from_game": None, "t2_from": None,
         "t2_from_game": None, "winner": None, "loser": None, "place": None},
        {"round": 2, "game": 3, "t1": None, "t2": None, "t1_from": "w", "t1_from_game": 1.0, "t2_from": "w",
         "t2_from_game": 2.0, "winner": None, "loser": None, "place": 1.0},
        {"round": 2, "game": 4, "t1": None, "t2": None, "t1_from": "l", "t1_from_game": 1.0, "t2_from": "l",
         "t2_from_game": 2.0, "winner": None, "loser": None, "place": 3.0}])


def test_path_runs_from_this_week_to_the_title_game():
    path = od.title_path(_bracket(), NO_GAMES, META, DIST, team_id=1, n_sims=4000)
    assert [p["game"] for p in path] == [1, 3]                          # the 3rd-place game isn't on the way
    now, final = path
    assert now["p_play"] == 1 and now["opponents"] == [(2, 1.0)] and now["p_win"] == pytest.approx(0.5, abs=0.04)
    assert now["weeks"] == [15] and now["to_title"] == 1 and not now["decided"]
    assert final["title_game"] and final["p_play"] == pytest.approx(0.5, abs=0.04)
    opp = dict(final["opponents"])
    assert opp[3] > 0.95 and sum(opp.values()) == pytest.approx(1)     # the strong side almost always gets there


def test_matches_the_championship_odds():
    t = od.championship_odds(_bracket(), NO_GAMES, META, DIST, n_sims=4000)
    path = od.title_path(_bracket(), NO_GAMES, META, DIST, team_id=1, n_sims=4000)
    assert path[-1]["p_play"] == pytest.approx(t.p_final[1]) and \
        path[-1]["p_play"] * path[-1]["p_win"] == pytest.approx(t.p_title[1])


def test_a_known_loss_ends_the_path():
    path = od.title_path(_bracket(winner_g1=2.0), NO_GAMES, META, DIST, team_id=1, n_sims=500)
    assert [(p["game"], p["decided"], p["p_win"]) for p in path] == [(1, True, 0.0)]


def test_no_bracket_or_unknown_team_has_no_path():
    assert od.title_path(None, NO_GAMES, META, DIST, 1) == []
    assert od.title_path(_bracket(), NO_GAMES, META, DIST, 99) == []


# ---- The words on Championship odds
from ui.tier4 import path_lines   # noqa: E402

LABELS = {1: "Alpha", 2: "Bravo", 3: "Charlie", 4: "Delta"}


def test_path_lines_read_this_week_then_win_and_you_play():
    path = od.title_path(_bracket(), NO_GAMES, META, DIST, team_id=1, n_sims=4000)
    lines = path_lines(path, LABELS, "Alpha")
    assert lines[0].startswith("**Semifinal** (week 15): vs Bravo, ") and lines[0].endswith("% to win.")
    assert lines[1] == "**Title game** (week 16): win and you play Charlie."   # Delta never gets past Charlie


def test_path_lines_when_out_or_not_in_the_bracket():
    out = od.title_path(_bracket(winner_g1=2.0), NO_GAMES, META, DIST, team_id=1, n_sims=200)
    assert path_lines(out, LABELS, "Alpha") == ["Alpha is out of the title race."]
    assert path_lines([], LABELS, "Alpha") == ["Alpha isn't in the winners bracket, so there's no path to the title."]


def test_team_names_are_escaped_and_a_sure_opponent_has_no_percent():
    from ui.tier4 import _who
    from ui.common import md_escape
    assert _who([(1, 1.0)], {1: "$hi-money"}) == md_escape("$hi-money")
    assert _who([(1, 0.6), (2, 0.4)], {1: "A", 2: "B"}) == "A (60%) or B (40%)"
