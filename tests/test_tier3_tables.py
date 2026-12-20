"""Trades page tables: ties read as ties; your own result is signed from your side (review 2026-12-20)."""
import pandas as pd

from ui.tier3 import _trade_table, my_margin

LABELS = {1: "Alpha", 2: "Bravo"}


def _sides(won_a, won_b, margin_a, tie=False):
    return pd.DataFrame({"transaction_id": ["t", "t"], "week": [6, 6], "team_id": [1, 2], "players": [["p1"], []],
                         "value": [34.7, 34.7], "won": [won_a, won_b], "tie": [tie, tie],
                         "margin": [margin_a, -margin_a], "note": ["", ""], "picks_received": [[], []],
                         "faab_received": [0, 0]})


def test_a_tie_has_no_winner_in_the_table():
    t = _trade_table(_sides(False, False, 0.0, tie=True), LABELS, str)
    assert t.Winner.iloc[0] == "Tie" and t.Margin.iloc[0] == 0.0


def test_your_margin_is_signed_from_your_side():
    t = _trade_table(_sides(False, True, -12.5), LABELS, str)
    assert my_margin(t, "Alpha").tolist() == [-12.5]
    assert my_margin(t, "Bravo").tolist() == [12.5]
    assert my_margin(t, "Nobody").isna().all()


def _table():
    return pd.DataFrame({"transaction_id": ["t1", "t2", "t3"], "Week": [1, 2, 3],
                         "Team A": ["Alpha", "Bravo", "Bravo"], "A received": ["x", "y", "z"],
                         "Team B": ["Bravo", "Alpha", "Charlie"], "B received": ["q", "r", "s"],
                         "A value": [10.0, 20.0, 30.0], "B value": [5.0, 25.0, 1.0],
                         "Winner": ["Alpha", "Alpha", "Bravo"], "Margin": [5.0, 5.0, 29.0],
                         "A margin": [5.0, -5.0, 29.0], "Note": ["", "", ""], "Picks/FAAB": ["", "", ""]})


def test_only_my_trades_keeps_mine_with_my_side_first():
    from ui.tier3 import mine_first
    t = mine_first(_table(), "Alpha")
    assert t.transaction_id.tolist() == ["t1", "t2"] and (t["Team A"] == "Alpha").all()
    assert t["A received"].tolist() == ["x", "r"] and t["A value"].tolist() == [10.0, 25.0]
    assert t["A margin"].tolist() == [5.0, 5.0] and t["Team B"].tolist() == ["Bravo", "Bravo"]


def test_tables_exposes_my_team():
    import streamlit as st
    from ui import tables
    tables.set_context("Alpha", "moves")
    assert tables.my_team() == "Alpha"
