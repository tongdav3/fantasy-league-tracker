"""Odds & history page details from the fresh-user review (2026-12-20)."""
import pandas as pd

from ui.tier4 import default_tab, game_label, seed_order, team_names_for_managers, weeks_left_text, whole_percent

BRACKET = pd.DataFrame({"round": [1, 1], "game": [1, 2], "t1": [1, 3], "t2": [2, 4], "loser": [None, None]})
META = {"playoff_week_start": 15, "playoff_round_weeks": 1}


def test_weeks_left_pluralises():
    assert weeks_left_text(0) == "0 regular-season weeks left"
    assert weeks_left_text(1) == "1 regular-season week left"
    assert weeks_left_text(3) == "3 regular-season weeks left"


def test_playoff_odds_listed_in_seed_order():
    tb = pd.DataFrame({"p_playoffs": [1.0, 1.0, 0.0], "p_top_seed": [0.0, 1.0, 0.0], "exp_wins": [11.0, 11.0, 7.0],
                       "pf_now": [1768.0, 1988.0, 1500.0]}, index=[3, 4, 9])
    assert seed_order(tb).index.tolist() == [4, 3, 9]


def test_opens_on_championship_odds_once_the_season_is_over():
    assert default_tab(games_left=0, has_bracket=True) == "Championship odds"
    assert default_tab(games_left=2, has_bracket=True) is None
    assert default_tab(games_left=0, has_bracket=False) is None


def test_games_are_labelled_by_bracket():
    assert game_label("playoff", BRACKET, META, 1, 15) == "Winners bracket"
    assert game_label("playoff", BRACKET, META, 7, 15) == "Consolation"
    assert game_label("playoff", None, META, 1, 15) == "Playoffs"
    assert game_label("regular", BRACKET, META, 1, 10) == "Regular season"


def test_whole_percent_display():
    df, fmt = whole_percent(pd.DataFrame({"p": [0.2961, 0.4281]}), ["p"])
    assert df.p.round(2).tolist() == [29.61, 42.81] and fmt["p"]["type_config"]["format"] == "%.0f%%"


def test_history_uses_team_names_with_the_manager():
    rows = pd.DataFrame({"manager_id": ["m1", "m1", "m2"], "manager_name": ["ericsji", "ericsji", "bob"],
                         "team_name": ["Old name", "$hi-money", "Bobcats"], "season": ["2025", "2026", "2026"]})
    assert team_names_for_managers(rows) == {"ericsji": "$hi-money", "bob": "Bobcats"}
