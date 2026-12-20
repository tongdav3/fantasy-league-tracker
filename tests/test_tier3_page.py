"""Trades & moves page (ui/tier3.py) on hand-built trade sides, without an ingested league."""
from streamlit.testing.v1 import AppTest


def _trades_tab_with_one_sided_trade() -> None:
    """Runs inside AppTest. ESPN can send an accepted trade without its player legs (the adapter
    warns); the trade then has one side, the team that accepted it."""
    import sys
    import pandas as pd
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    from ui.tier3 import inspector_tab, trades_tab
    sides = pd.DataFrame([{"transaction_id": "x", "week": 10, "team_id": 6, "players": [], "n_players": 0,
                           "window": "", "player_points": 0.0, "floor_points": 0.0, "baseline_points": 0.0,
                           "value": 0.0, "fills": [], "note": "no players moved (picks/FAAB only): not scored",
                           "picks_received": [], "faab_received": 0.0, "won": False, "margin": 0.0,
                           "value_basis": "today's values"}])
    r = {"sides": sides, "detail": pd.DataFrame(columns=["transaction_id", "team_id", "week", "points"])}
    trades_tab(r, {6: "Team six"}, str)
    inspector_tab(r, {6: "Team six"}, str, [9, 10, 11])


def test_one_sided_trade_does_not_break_trades_tab():
    at = AppTest.from_function(_trades_tab_with_one_sided_trade, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("No two-team trades yet" in i.value for i in at.info)


def _three_team_trade_only() -> None:
    """Runs inside AppTest: the league's only scored trade has three teams."""
    import sys
    import pandas as pd
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    from ui.tier3 import inspector_tab, trades_tab
    side = {"transaction_id": "y", "week": 6, "n_players": 1, "window": "6–7", "player_points": 10.0,
            "floor_points": 0.0, "baseline_points": 0.0, "value": 10.0, "fills": [], "note": "",
            "picks_received": [], "faab_received": 0.0, "won": False, "margin": 0.0, "value_basis": "today's values"}
    sides = pd.DataFrame([{**side, "team_id": t, "players": [p]} for t, p in [(1, "p3"), (2, "p1"), (3, "p2")]])
    detail = pd.DataFrame([{"transaction_id": "y", "team_id": t, "week": 6, "points": 10.0, "kind": "player",
                            "player_id": p, "position": "RB", "raw_points": 10.0}
                           for t, p in [(1, "p3"), (2, "p1"), (3, "p2")]])
    r = {"sides": sides, "detail": detail}
    trades_tab(r, {1: "One", 2: "Two", 3: "Three"}, str)
    inspector_tab(r, {1: "One", 2: "Two", 3: "Three"}, str, [6, 7])


def test_three_team_trade_does_not_break_trades_tabs():
    at = AppTest.from_function(_three_team_trade_only, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
