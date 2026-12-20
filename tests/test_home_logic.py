"""Home's facts follow the shown week (review 2026-12-20): records as they stood, bracket labels, both chances."""
import pandas as pd

from metrics.matchup import playoff_label, record_through


def _m():
    # Team 1: W wk1, L wk2, W wk3 (in progress). Team 2 the opposite. Week 4 is a playoff week.
    rows = []
    for w, (a, b) in enumerate([(100, 90), (80, 95), (110, 60)], start=1):
        rows += [{"week": w, "team_id": 1, "matchup_id": 1, "points": a, "phase": "regular"},
                 {"week": w, "team_id": 2, "matchup_id": 1, "points": b, "phase": "regular"}]
    rows += [{"week": 4, "team_id": 1, "matchup_id": 1, "points": 0, "phase": "playoff"},
             {"week": 4, "team_id": 2, "matchup_id": 1, "points": 0, "phase": "playoff"}]
    return pd.DataFrame(rows)


def test_record_after_the_shown_week():
    m, meta = _m(), {"current_week": 3}
    assert record_through(m, meta, 1, 1) == "1–0"
    assert record_through(m, meta, 1, 2) == "1–1"
    assert record_through(m, meta, 2, 2) == "1–1"


def test_record_leaves_out_a_game_still_being_played():
    assert record_through(_m(), {"current_week": 3}, 1, 3) == "1–1"


def test_playoff_weeks_show_the_regular_season_record():
    assert record_through(_m(), {"current_week": 5}, 1, 4) == "2–1"


BRACKET = pd.DataFrame({"round": [1, 1, 2, 2], "game": [1, 2, 3, 4], "t1": [1, 3, None, None],
                        "t2": [2, 4, None, None], "t1_from": [None, None, "w", "l"],
                        "t1_from_game": [None, None, 1, 1], "t2_from": [None, None, "w", "l"],
                        "t2_from_game": [None, None, 2, 2], "winner": [1, 4, None, None],
                        "loser": [2, 3, None, None]})
META = {"playoff_week_start": 15, "playoff_round_weeks": 1}


def test_first_round_teams_are_in_the_winners_bracket():
    assert playoff_label(BRACKET, META, 1, 15) == "winners bracket"
    assert playoff_label(BRACKET, META, 7, 15) == "consolation"


def test_after_a_loss_a_bracket_team_plays_for_placement():
    assert playoff_label(BRACKET, META, 1, 16) == "winners bracket"
    assert playoff_label(BRACKET, META, 2, 16) == "placement game"


def test_no_bracket_no_label():
    assert playoff_label(None, META, 1, 15) is None
    assert playoff_label(pd.DataFrame(), META, 1, 15) is None


def test_team_for_user_finds_the_managers_team():
    from ui.common import team_for_user
    teams = pd.DataFrame({"team_id": [1, 2], "manager_names": [["alice"], ["Bob", "carol"]]})
    assert team_for_user(teams, "bob") == 2 and team_for_user(teams, "Alice") == 1
    assert team_for_user(teams, "123456") is None and team_for_user(teams, "") is None
    assert team_for_user(teams.drop(columns="manager_names"), "bob") is None


def test_opening_by_username_preselects_the_team():
    import config
    src = (config.PROJECT_ROOT / "app.py").read_text()
    assert "team_for_user(" in src
