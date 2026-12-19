"""NFL schedule parsing: kickoff, opponent, home/away (core/nfl_schedule.py)."""
from core import nfl_schedule as ns


def test_espn_rows_carry_opponent_and_home():
    game = {"awayProTeamId": 33, "homeProTeamId": 11, "date": 1_789_318_800_000, "startTimeTBD": False}
    data = {"settings": {"proTeams": [
        {"id": 11, "abbrev": "Ind", "proGamesByScoringPeriod": {"1": [game]}},
        {"id": 33, "abbrev": "Bal", "proGamesByScoringPeriod": {"1": [game]}},
        {"id": 28, "abbrev": "Wsh", "proGamesByScoringPeriod": {"2": [dict(game, homeProTeamId=28, startTimeTBD=True)]}},
    ]}}
    df = ns._from_espn(data).set_index("team")
    assert (df.loc["IND", "opponent"], bool(df.loc["IND", "home"])) == ("BAL", True)
    assert (df.loc["BAL", "opponent"], bool(df.loc["BAL", "home"])) == ("IND", False)
    assert bool(df.loc["IND", "time_known"]) and not bool(df.loc["WAS", "time_known"])   # WSH -> WAS


def test_sleeper_rows_carry_opponent_and_home_but_no_time():
    df = ns._from_sleeper([{"week": 1, "date": "2026-09-13", "home": "KC", "away": "BUF"}]).set_index("team")
    assert (df.loc["KC", "opponent"], bool(df.loc["KC", "home"])) == ("BUF", True)
    assert (df.loc["BUF", "opponent"], bool(df.loc["BUF", "home"])) == ("KC", False)
    assert not df.time_known.any()
