"""ESPN adapter on small hand-built payloads shaped like the live API."""
from core.schema import make_window
from platforms.espn.adapter import (build_lineups, build_matchups, build_transactions,
                                    check_lineups_vs_scores, starter_slot_list)

W = make_window(start_week=1, regular_season_end=1, season_over=False, current_week=3,
                last_league_week=3, final_after=2)


def entry(pid, slot, pts, week=1):
    return {"playerId": pid, "lineupSlotId": slot,
            "playerPoolEntry": {"player": {"stats": [
                {"scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1, "appliedTotal": pts},
                {"scoringPeriodId": week, "statSourceId": 1, "statSplitTypeId": 1, "appliedTotal": 99}]}}}


def test_slot_list_canonical_order():
    starters, roster = starter_slot_list({"0": 1, "2": 2, "4": 2, "6": 1, "23": 1, "16": 1, "17": 1,
                                          "20": 6, "21": 1, "7": 0})
    assert starters == ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "K", "DEF"]
    assert roster.count("BN") == 6 and roster.count("IR") == 1


def test_lineups_fill_slots_and_flag_empty():
    data = {1: {"teams": [{"id": 1, "roster": {"entries": [
        entry(10, 0, 20.0), entry(11, 2, 5.5), entry(12, 20, 30.0)]}}]}}
    lineups, rp, _ = build_lineups(data, ["QB", "RB", "RB"])
    assert [None if x != x or x is None else x for x in lineups.player_id] == ["10", "11", None]
    assert lineups.points.sum() == 25.5          # actual (source 0), not projection
    assert rp.set_index("player_id").slot.to_dict() == {"10": "QB", "11": "RB", "12": "BN"}


def test_matchups_from_schedule_with_bye_and_phase():
    league = {"settings": {"scheduleSettings": {"matchupPeriodCount": 1}}, "schedule": [
        {"id": 1, "matchupPeriodId": 1, "home": {"teamId": 1, "pointsByScoringPeriod": {"1": 100}},
         "away": {"teamId": 2, "pointsByScoringPeriod": {"1": 90}}},
        {"id": 2, "matchupPeriodId": 2, "home": {"teamId": 1, "pointsByScoringPeriod": {"2": 50, "3": 60}}},
    ]}
    m = build_matchups(league, W)
    assert m[["week", "matchup_period", "phase"]].drop_duplicates().values.tolist() == \
        [[1, 1, "regular"], [2, 2, "playoff"], [3, 2, "playoff"]]
    fin = m.groupby("week").is_final.first()
    assert bool(fin[1]) and not bool(fin[3])


def test_consistency_check_reports_mismatch():
    import pandas as pd
    l = pd.DataFrame({"week": [1, 1], "team_id": [1, 1], "points": [10.0, 5.0]})
    m = pd.DataFrame({"week": [1], "team_id": [1], "points": [16.0]})
    assert check_lineups_vs_scores(l, m) and not check_lineups_vs_scores(l, m.assign(points=15.0))


def test_transactions_mapping():
    warns = []
    data = {4: {"transactions": [
        {"id": "a", "type": "WAIVER", "status": "EXECUTED", "teamId": 3, "bidAmount": 7, "scoringPeriodId": 4,
         "items": [{"type": "ADD", "playerId": 5, "fromTeamId": 0, "toTeamId": 3},
                   {"type": "DROP", "playerId": 6, "fromTeamId": 3, "toTeamId": 0}]},
        {"id": "b", "type": "ROSTER", "status": "EXECUTED", "teamId": 3, "items": []},
        {"id": "c", "type": "TRADE_PROPOSAL", "status": "CANCELED", "teamId": 3, "items": []},
        {"id": "d", "type": "TRADE_ACCEPT", "status": "EXECUTED", "teamId": 1, "scoringPeriodId": 4,
         "items": [{"type": "TRADE", "playerId": 8, "fromTeamId": 1, "toTeamId": 2}]},
        {"id": "e", "type": "TRADE_ACCEPT", "status": "EXECUTED", "teamId": 1, "scoringPeriodId": 4, "items": []},
    ]}}
    t, mv = build_transactions(data, warns)
    assert t.set_index("transaction_id").type.to_dict() == {"a": "waiver", "d": "trade", "e": "trade"}
    assert t.set_index("transaction_id").waiver_bid["a"] == 7
    assert sorted(mv[mv.transaction_id == "d"][["action", "team_id"]].values.tolist()) == [["add", 2], ["drop", 1]]
    assert len(warns) == 1 and "trade e" in warns[0]


def test_played_flag_uses_games_played_stat():
    from platforms.espn.adapter import build_points
    def player(week, stats, pts):
        return {"stats": [{"scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1,
                           "appliedTotal": pts, "stats": stats}]}
    seen = {3: [("bye", player(3, {}, 0.0)), ("dud", player(3, {"210": 1.0}, 0.0)),
                ("star", player(3, {"210": 1.0, "42": 100.0}, 10.0))]}
    p, _ = build_points({}, seen)
    assert p.set_index("player_id").played.to_dict() == {"bye": False, "dud": True, "star": True}
