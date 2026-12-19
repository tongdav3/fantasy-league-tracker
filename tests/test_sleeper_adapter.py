from platforms.sleeper.adapter import build_matchup_tables, build_transaction_tables, sleeper_window

LEAGUE = {"season": "2026", "status": "in_season", "settings": {"start_week": 1, "playoff_week_start": 15}}


def test_sleeper_window():
    w = sleeper_window({"season": "2026", "week": 15, "season_type": "regular"}, LEAGUE)
    assert (w.final_through, w.current_week, w.regular_season_end) == (13, 15, 14)
    assert sleeper_window({"season": "2027", "week": 1}, LEAGUE).is_final(18)


def test_matchup_tables_handle_empty_slot():
    entry = {"roster_id": 1, "matchup_id": 1, "points": 10.0, "starters": ["A", "0"],
             "starters_points": [10.0, 0.0], "players": ["A", "B"], "players_points": {"A": 10.0, "B": 3.0}}
    w = sleeper_window({"season": "2026", "week": 5}, LEAGUE)
    m, l, rp = build_matchup_tables({1: [entry]}, ["QB", "FLEX", "BN", "BN"], w, 15)
    assert l.player_id.isna().tolist() == [False, True]
    assert rp.set_index("player_id").slot.to_dict() == {"A": "QB", "B": "BN"}
    assert m.phase.iloc[0] == "regular" and bool(m.is_final.iloc[0])


def test_trade_moves_and_picks():
    t = {"transaction_id": "9", "leg": 3, "type": "trade", "status": "complete", "roster_ids": [1, 2],
         "adds": {"A": 2, "B": 1}, "drops": {"A": 1, "B": 2},
         "draft_picks": [{"season": "2027", "round": 2, "roster_id": 1, "previous_owner_id": 1, "owner_id": 2}],
         "waiver_budget": [{"sender": 2, "receiver": 1, "amount": 5}]}
    tx, mv, pk, fb = build_transaction_tables({3: [t]})
    assert sorted(mv[mv.action == "add"][["player_id", "team_id"]].values.tolist()) == [["A", 2], ["B", 1]]
    assert pk.to_team_id.tolist() == [2] and fb.amount.tolist() == [5]


def test_resolve_raises_several_leagues():
    import pytest
    from platforms.sleeper.adapter import SeveralLeagues, SleeperAdapter, LeagueNotFound
    a = SleeperAdapter.__new__(SleeperAdapter)
    a.list_leagues = lambda user, season: [{"league_id": "11", "name": "Yards of Fun", "teams": 16},
                                           {"league_id": "22", "name": "Work League", "teams": 12}]
    with pytest.raises(SeveralLeagues) as e:
        a.resolve_league("davidt0ng", "2026")
    assert (e.value.user, e.value.season) == ("davidt0ng", "2026")
    assert [(l["league_id"], l["name"]) for l in e.value.leagues] == [("11", "Yards of Fun"), ("22", "Work League")]
    a.list_leagues = lambda user, season: []
    with pytest.raises(LeagueNotFound) as e:
        a.resolve_league("davidtong", "2026")
    assert (e.value.league, e.value.season) == ("davidtong", "2026")
