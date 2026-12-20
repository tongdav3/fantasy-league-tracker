"""Tier 3 metrics on hand-built cases."""
import pandas as pd
import pytest

from core.positions import eligibility_for
from metrics import acquisitions as aq
from metrics import trades as tr
from metrics import values as vl

PLAYERS = pd.DataFrame({
    "player_id": ["qb1", "rb1", "rb2", "wr1", "fa_rb1", "fa_rb2", "fa_wr", "qb2"],
    "full_name": ["QB1", "RB1", "RB2", "WR1", "FA RB1", "FA RB2", "FA WR", "QB2"],
    "position": ["QB", "RB", "RB", "WR", "RB", "RB", "WR", "QB"],
    "eligible_positions": [["QB"], ["RB"], ["RB"], ["WR"], ["RB"], ["RB"], ["WR"], ["QB"]],
    "nfl_team": ["AAA", "BBB", "BBB", "BBB", "CCC", "CCC", "CCC", "AAA"],
})


def test_waiver_baseline_excludes_rostered_and_pads_to_top_n():
    proj = pd.DataFrame({"week": [1] * 4, "player_id": ["rb1", "fa_rb1", "fa_rb2", "fa_wr"],
                         "projected_points": [20.0, 8.0, 6.0, 9.0]})
    roster = pd.DataFrame({"week": [1], "team_id": [1], "player_id": ["rb1"], "points": [0.0],
                           "is_starter": [True], "slot": ["RB"]})
    b = aq.waiver_baseline(proj, roster, PLAYERS, [1], top_n=5).set_index("position").baseline
    assert b["RB"] == pytest.approx((8 + 6) / 5)      # rb1 rostered; 3 more top-5 spots projected 0
    assert b["WR"] == pytest.approx(9 / 5)
    assert aq.waiver_baseline(proj, roster, PLAYERS, [1], top_n=2).set_index("position").baseline["RB"] == 7.0


# --- trade impact ------------------------------------------------------------
# Week 2: team 1 sends rb1 + wr1 to team 2 for qb1. Regular season = weeks 1-3.
TX = pd.DataFrame([
    ("t1", 2, "trade", "complete", 0, [1, 2], None),
    ("t2", 1, "trade", "complete", 0, [1, 2], None),   # picks only
], columns=["transaction_id", "week", "type", "status", "created", "team_ids", "waiver_bid"])
MOVES = pd.DataFrame([
    ("t1", 2, "trade", "complete", 0, None, "rb1", 2, "add"), ("t1", 2, "trade", "complete", 0, None, "wr1", 2, "add"),
    ("t1", 2, "trade", "complete", 0, None, "qb1", 1, "add"),
    ("t1", 2, "trade", "complete", 0, None, "rb1", 1, "drop"), ("t1", 2, "trade", "complete", 0, None, "wr1", 1, "drop"),
    ("t1", 2, "trade", "complete", 0, None, "qb1", 2, "drop"),
], columns=["transaction_id", "week", "type", "status", "created", "waiver_bid", "player_id", "team_id", "action"])
PICKS = pd.DataFrame([("t2", 1, "2027", 2, 1, 1, 2)], columns=["transaction_id", "week", "pick_season", "round",
                                                              "original_team_id", "from_team_id", "to_team_id"])
FAAB = pd.DataFrame(columns=["transaction_id", "week", "from_team_id", "to_team_id", "amount"])
PTS = pd.DataFrame([  # wk1 is before the trade and must not count; wr1 has no game in wk3 (=0)
    (1, "qb1", 99.0), (2, "qb1", 20.0), (3, "qb1", 25.0),
    (1, "rb1", 99.0), (2, "rb1", 15.0), (3, "rb1", 10.0),
    (1, "wr1", 99.0), (2, "wr1", 4.0),
], columns=["week", "player_id", "points"])
BASE = pd.DataFrame({"week": [2, 3, 2, 3], "position": ["WR", "WR", "RB", "RB"], "baseline": [6.0, 5.0, 7.0, 7.0]})


def test_trade_impact_locked_spec():
    sides, detail = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    s = sides.set_index(["transaction_id", "team_id"])
    # Team 2 received rb1 (15+10) + wr1 (4+0) = 29 over weeks 2-3. Waiver floor (owner, 2026-12-19):
    # wr1's 4 is below 0.75 x WR baseline (6+5) = 8.25, so he counts 8.25 -> 33.25.
    assert s.loc[("t1", 2), "player_points"] == 29.0 and s.loc[("t1", 2), "floor_points"] == 4.25
    assert s.loc[("t1", 2), "value"] == 33.25 and s.loc[("t1", 2), "fills"] == []
    # Team 1 received qb1 (20+25) plus one empty slot. RB+WR for QB: the surplus is in the
    # flex group, lowest scorer there is wr1 -> WR baseline (6 + 5) x 0.75 = 8.25.
    assert s.loc[("t1", 1), "player_points"] == 45.0 and s.loc[("t1", 1), "fills"] == ["WR"]
    assert s.loc[("t1", 1), "baseline_points"] == 8.25 and s.loc[("t1", 1), "value"] == 53.25
    assert bool(s.loc[("t1", 1), "won"]) and s.loc[("t1", 1), "margin"] == 20.0
    assert s.loc[("t1", 2), "margin"] == -20.0
    assert detail[(detail.transaction_id == "t1")].points.sum() == 53.25 + 33.25
    # picks-only trade is listed, not scored
    assert not s.loc[("t2", 1), "won"] and "picks/FAAB only" in s.loc[("t2", 1), "note"]
    assert s.loc[("t2", 2), "picks_received"] == ["2027 R2"]
    # full baseline when the factor is 1
    s1 = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3], fill_factor=1.0)[0]
    assert s1.set_index(["transaction_id", "team_id"]).loc[("t1", 1), "baseline_points"] == 11.0


def test_only_games_after_the_trade_count():
    # Trade t1 (week 2) goes through at t=1000. In week 2, qb1's team (AAA) kicked off at
    # 500 (before: not counted); rb1/wr1's team (BBB) at 2000 (after: counted). The week's
    # first kickoff (500) was before the trade, so the WR fill starts in week 3.
    tx = TX.copy()
    tx.loc[tx.transaction_id == "t1", "created"] = 1000
    sched = pd.DataFrame({"week": [2, 2, 3, 3], "team": ["AAA", "BBB", "AAA", "BBB"],
                          "kickoff_ms": [500, 2000, 9000, 9000], "source": "test"})
    sides, detail = tr.trade_impact(tx, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3], schedule=sched)
    s = sides.set_index(["transaction_id", "team_id"])
    assert s.loc[("t1", 1), "player_points"] == 25.0          # qb1 week 3 only
    assert s.loc[("t1", 1), "baseline_points"] == 0.75 * 5.0   # WR fill week 3 only
    assert s.loc[("t1", 2), "player_points"] == 29.0          # BBB played after the trade
    pre = detail[detail.before_trade_points > 0]
    assert pre[["player_id", "week", "before_trade_points"]].values.tolist() == [["qb1", 2, 20.0]]


def test_extras_respect_special_positions():
    pos = {"qbA": "QB", "qbB": "QB", "wr": "WR", "rb": "RB", "te": "TE", "k": "K"}
    wp = {"qbA": 50.0, "qbB": 300.0, "wr": 80.0, "rb": 10.0, "te": 5.0, "k": 1.0}
    # QB + WR for QB: the WR is extra even though the QB scored less.
    assert tr.pick_extras(["qbA", "wr"], ["qbB"], 1, pos, wp) == ["wr"]
    # 2 QB for 1 QB: a QB is extra (the lower-scoring one).
    assert tr.pick_extras(["qbA", "qbB"], ["qbB"], 1, pos, wp) == ["qbA"]
    # Flex positions are interchangeable: RB + WR for TE -> the lower flex scorer is extra.
    assert tr.pick_extras(["rb", "wr"], ["te"], 1, pos, wp) == ["rb"]
    # QB + K for WR: both QB and K have a surplus; the lowest scorer (K) is the extra.
    assert tr.pick_extras(["qbA", "k"], ["wr"], 1, pos, wp) == ["k"]


def test_paper_vs_reality_uses_value_source():
    sides, _ = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    vals = pd.DataFrame({"player_id": ["qb1", "rb1", "wr1"], "value": [100.0, 80.0, 50.0]})
    pvr = tr.paper_vs_reality(sides[sides.transaction_id == "t1"], TX, lambda d: (vals, "test"))
    s = pvr.set_index("team_id")
    assert (s.loc[1, "paper_value"], s.loc[2, "paper_value"]) == (100.0, 130.0)
    # realized: team 1 wins 53.25-33.25; on paper team 2 wins 130-100 -> they disagree
    assert bool(s.loc[2, "paper_won"]) and not bool(s.loc[1, "paper_won"])
    assert not s.agree.any() and s.value_basis.eq("test").all()


# --- acquisitions --------------------------------------------------------------
def test_attribute_sources_uses_latest_route():
    roster = pd.DataFrame([(w, 1, "rb1", 10.0, True, "RB") for w in (1, 2, 3)] + [(3, 1, "rb2", 5.0, True, "RB")],
                          columns=["week", "team_id", "player_id", "points", "is_starter", "slot"])
    moves = pd.DataFrame([("w1", 2, "waiver", "complete", 5, 12.0, "rb1", 1, "add"),
                          ("x", 3, "free_agent", "failed", 0, None, "rb2", 1, "add")],
                         columns=["transaction_id", "week", "type", "status", "created", "waiver_bid",
                                  "player_id", "team_id", "action"])
    draft = pd.DataFrame({"round": [1], "pick_no": [1], "draft_slot": [1], "team_id": [1], "player_id": ["rb1"],
                          "is_keeper": [False], "amount": [None]})
    a = aq.attribute_sources(roster, moves, draft, [1, 2, 3]).set_index(["week", "player_id"]).source
    assert a[(1, "rb1")] == "draft" and a[(2, "rb1")] == "waiver" and a[(3, "rb1")] == "waiver"
    assert a[(3, "rb2")] == "other"   # failed add doesn't count
    att = aq.attribute_sources(roster, moves, draft, [1, 2, 3])
    p = aq.pickups(att, moves, PLAYERS)
    assert p.started_points.tolist() == [20.0] and p.points_per_dollar.tolist() == [20.0 / 12.0]


def test_draft_retrospective_voe_sums_to_zero():
    draft = pd.DataFrame({"round": [1, 1, 2, 2], "pick_no": [1, 2, 3, 4], "draft_slot": [1, 2, 2, 1],
                          "team_id": [1, 2, 2, 1], "player_id": ["qb1", "rb1", "rb2", "wr1"],
                          "is_keeper": False, "amount": None})
    pts = pd.DataFrame({"week": [1] * 4, "player_id": ["qb1", "rb1", "rb2", "wr1"], "points": [50.0, 10.0, 30.0, 5.0]})
    att = pd.DataFrame(columns=["team_id", "player_id", "points", "is_starter", "source"])
    d, fit = aq.draft_retrospective(draft, pts, att, PLAYERS, [1])
    assert d.voe.sum() == pytest.approx(0.0, abs=1e-9)   # least squares residuals sum to 0
    assert d.set_index("player_id").season_points["rb2"] == 30.0


# --- values --------------------------------------------------------------------
def test_replacement_and_vor():
    meta = {"num_teams": 2, "starter_slots": ["RB", "FLEX"], "slot_eligibility": eligibility_for(["RB", "FLEX"])}
    shares = {"FLEX": {"RB": 0.5, "WR": 0.5}}
    spp = vl.starters_per_position(meta, shares)
    assert spp == {"RB": 3.0, "WR": 1.0}
    vals = pd.DataFrame({"player_id": list("abcdef"), "fc_position": ["RB"] * 4 + ["WR"] * 2,
                         "value": [100.0, 80.0, 60.0, 40.0, 90.0, 30.0]})
    repl = vl.replacement_values(vals, spp)
    assert repl == {"RB": 40.0, "WR": 30.0}   # 4th RB, 2nd WR = first non-starters
    v = vl.add_vor(vals, repl).set_index("player_id").vor
    assert (v["a"], v["d"], v["e"]) == (60.0, 0.0, 60.0)


def test_trade_finder_finds_mutual_swap():
    # Team 1 has two QBs and a weak RB; team 2 has two RBs and a weak QB. QB / RB slots.
    meta = {"starter_slots": ["QB", "RB"], "slot_eligibility": eligibility_for(["QB", "RB"])}
    rosters = pd.DataFrame({"team_id": [1, 1, 1, 2, 2, 2],
                            "player_id": ["qb1", "qb2", "rb2", "rb1", "fa_rb1", "fa_wr"], "slot": "BN"})
    players = pd.concat([PLAYERS, pd.DataFrame({"player_id": ["fa_wr"], "position": ["QB"],
                                                "eligible_positions": [["QB"]]})]).drop_duplicates("player_id",
                                                                                         keep="last")
    ppg = pd.DataFrame({"ppg": {"qb1": 20.0, "qb2": 18.0, "rb2": 3.0, "rb1": 15.0, "fa_rb1": 14.0, "fa_wr": 5.0},
                        "games": 10})
    vals = pd.DataFrame({"player_id": ["qb2", "rb1", "fa_rb1"], "value": [100.0, 110.0, 95.0]})
    f = vl.trade_finder(rosters, players, ppg, vals, meta, min_gain=0.5, fairness=0.2)
    best = f.iloc[0]
    assert {best.a_gives, best.b_gives} in ({"qb2", "rb1"}, {"qb2", "fa_rb1"})
    assert best.a_gain > 0 and best.b_gain > 0


def test_compare_sides():
    vals = pd.DataFrame({"player_id": ["a", "b", "c"], "value": [10.0, 20.0, 5.0], "vor": [0.0, 15.0, 0.0]})
    c = vl.compare_sides(vals, ["a", "b"], ["c", "zz"])
    assert (c["a_value"], c["b_value"], c["diff"], c["a_vor"], c["unvalued"]) == (30.0, 5.0, 25.0, 15.0, ["zz"])


def test_pick_only_trade_row():
    from ui.tier3 import _trade_table
    note = "no players moved (picks/FAAB only): not scored"
    sides = pd.DataFrame([
        {"transaction_id": "t1", "week": 1, "team_id": 1, "players": [], "value": 0.0, "won": False, "margin": 0.0,
         "note": note, "picks_received": ["2027 round 2"], "faab_received": 0},
        {"transaction_id": "t1", "week": 1, "team_id": 2, "players": [], "value": 0.0, "won": False, "margin": 0.0,
         "note": note, "picks_received": [], "faab_received": 15},
    ])
    row = _trade_table(sides, {1: "A", 2: "B"}, str).iloc[0]
    assert (row["A received"], row["B received"]) == ("2027 round 2", "$15 FAAB")
    assert row["Winner"] == "Picks or FAAB only: not scored"
    assert pd.isna(row["Margin"])


def test_espn_trade_through_trade_impact():
    from platforms.espn.adapter import build_transactions
    feed = {2: {"transactions": [{"id": "t1", "type": "TRADE_ACCEPT", "status": "EXECUTED", "teamId": 1,
                                  "scoringPeriodId": 2, "proposedDate": 0, "items": [
                                      {"type": "TRADE", "playerId": "rb1", "fromTeamId": 1, "toTeamId": 2},
                                      {"type": "TRADE", "playerId": "wr1", "fromTeamId": 1, "toTeamId": 2},
                                      {"type": "TRADE", "playerId": "qb1", "fromTeamId": 2, "toTeamId": 1}]}]},
            3: {"transactions": []}}
    tx, mv = build_transactions(feed, [])
    sides, _ = tr.trade_impact(tx, mv, PICKS.iloc[0:0], FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    s = sides.set_index("team_id")
    assert (s.loc[2, "value"], s.loc[1, "value"]) == (33.25, 53.25)     # same as the Sleeper-shaped locked spec
    assert bool(s.loc[1, "won"]) and s.loc[1, "margin"] == 20.0


def test_floor_replaces_a_zero():
    # Team 2 receives wr1 and rb1; wr1 scores 0 after the trade. WR baseline 10/week over weeks 2-3.
    base = pd.DataFrame({"week": [2, 3, 2, 3], "position": ["WR", "WR", "RB", "RB"], "baseline": [10.0, 10.0, 1.0, 1.0]})
    pts = PTS[~((PTS.player_id == "wr1") & (PTS.week > 1))]
    s = tr.trade_impact(TX, MOVES, PICKS, FAAB, pts, base, PLAYERS, [1, 2, 3])[0].set_index(["transaction_id", "team_id"])
    assert s.loc[("t1", 2), "floor_points"] == 15.0          # 0.75 x (10 + 10) for wr1
    assert s.loc[("t1", 2), "value"] == 25.0 + 15.0


def test_floor_missing_baseline_is_zero():
    # QB has no baseline rows in BASE: qb1 keeps his own points, no floor.
    s = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])[0].set_index(["transaction_id", "team_id"])
    assert s.loc[("t1", 1), "floor_points"] == 0.0 and s.loc[("t1", 1), "player_points"] == 45.0


def test_detail_sums_to_value():
    sides, detail = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    got = detail.groupby(["transaction_id", "team_id"]).points.sum()
    for r in sides[sides.note == ""].itertuples():
        assert got[(r.transaction_id, r.team_id)] == pytest.approx(r.value)
    assert "floor" not in set(detail.kind)                     # one row per player, no separate top-up


def test_floored_player_rows_are_the_weekly_waiver_points():
    _, detail = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    wr = detail[(detail.player_id == "wr1") & (detail.transaction_id == "t1")].sort_values("week")
    # wr1 scored 4 + 0, below 0.75 x (6 + 5) = 8.25: his row is the waiver pickup's weeks, 4.5 and 3.75
    assert wr.points.tolist() == [4.5, 3.75] and wr.floored.all()
    assert wr.raw_points.tolist() == [4.0, 0.0]
    rb = detail[(detail.player_id == "rb1") & (detail.transaction_id == "t1")].sort_values("week")
    assert rb.points.tolist() == [15.0, 10.0] and not rb.floored.any()


# ---------------------------------------------------------------- trade analyzer by team
ROS = pd.DataFrame({"team_id": [1, 1, 2], "player_id": ["qb1", "rb1", "wr1"], "slot": ["QB", "RB", "WR"]})
VALS = pd.DataFrame({"player_id": ["qb1", "rb1", "wr1", "fa_wr", "fa_rb1"], "value": [100.0, 300.0, 50.0, 20.0, 40.0],
                     "vor": [10.0, 200.0, 0.0, 0.0, 5.0]})


def test_team_players_filters_and_sorts():
    assert vl.team_players(ROS, VALS, 1) == ["rb1", "qb1"]
    assert vl.team_players(ROS, VALS, 2) == ["wr1"]


def test_free_agents_are_valued_unrostered():
    assert vl.team_players(ROS, VALS, None) == ["fa_rb1", "fa_wr"]


def test_side_totals_three_sides():
    out = vl.side_totals(VALS, [["qb1"], ["rb1", "wr1"], ["nobody"]])
    assert [o["value"] for o in out] == [100.0, 350.0, 0.0]
    assert [o["vor"] for o in out] == [10.0, 200.0, 0.0]
    assert out[2]["unvalued"] == ["nobody"]


def test_net_from_trades_by_team():
    sides, _ = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])
    n = tr.net_by_team(sides).set_index("team_id")
    assert (n.loc[1, "trades"], n.loc[1, "won"], n.loc[1, "lost"], n.loc[1, "net"]) == (1, 1, 0, 20.0)
    assert (n.loc[2, "won"], n.loc[2, "lost"], n.loc[2, "net"]) == (0, 1, -20.0)   # picks-only t2 not scored


# ---- Ties (owner, 2026-12-20) ----------------------------------------------------------------
def test_a_margin_that_rounds_to_zero_is_a_tie():
    """Week 6, davidt0ng: both sides 34.70, but float sums differed by ~1e-14 and one side 'won'."""
    sides = pd.DataFrame({"transaction_id": ["t", "t"], "team_id": [1, 2], "note": ["", ""],
                          "value": [34.7, 34.700000000000003], "all_floored": [False, False]})
    out = tr.decide_winners(sides)
    assert not out.won.any() and out.tie.all() and (out.margin == 0.0).all()


def test_a_real_margin_still_has_a_winner():
    sides = pd.DataFrame({"transaction_id": ["t", "t"], "team_id": [1, 2], "note": ["", ""],
                          "value": [40.0, 34.7], "all_floored": [False, False]})
    out = tr.decide_winners(sides).set_index("team_id")
    assert bool(out.loc[1, "won"]) and not out.tie.any() and out.loc[1, "margin"] == pytest.approx(5.3)


def test_everyone_at_the_waiver_floor_is_a_tie():
    """Owner: if every player in the trade did worse than the waiver wire, both managers would have replaced
    them, so the trade is a tie, even when the positions' waiver baselines differ."""
    base = pd.DataFrame({"week": [2, 3] * 3, "position": ["QB", "QB", "RB", "RB", "WR", "WR"],
                         "baseline": [120.0, 120.0, 100.0, 100.0, 100.0, 100.0]})
    s = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, base, PLAYERS, [1, 2, 3])[0].set_index(["transaction_id", "team_id"])
    # QB floor 180 + WR fill 150 = 330 against RB 150 + WR 150 = 300: a 30-point gap from positions alone.
    assert s.loc[("t1", 1), "value"] == pytest.approx(330.0) and s.loc[("t1", 2), "value"] == pytest.approx(300.0)
    assert not s.loc["t1"].won.any() and s.loc["t1"].tie.all() and (s.loc["t1"].margin == 0.0).all()


def test_one_player_above_the_floor_keeps_the_result():
    s = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, BASE, PLAYERS, [1, 2, 3])[0].set_index(["transaction_id", "team_id"])
    assert not s.loc["t1"].tie.any() and bool(s.loc[("t1", 1), "won"])


def test_net_from_trades_counts_ties():
    base = pd.DataFrame({"week": [2, 3] * 3, "position": ["QB", "QB", "RB", "RB", "WR", "WR"],
                         "baseline": [120.0, 120.0, 100.0, 100.0, 100.0, 100.0]})
    sides, _ = tr.trade_impact(TX, MOVES, PICKS, FAAB, PTS, base, PLAYERS, [1, 2, 3])
    n = tr.net_by_team(sides).set_index("team_id")
    assert (n.loc[1, "won"], n.loc[1, "lost"], n.loc[1, "tied"], n.loc[1, "net"]) == (0, 0, 1, 0.0)
