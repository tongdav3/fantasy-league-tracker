"""Tier 2 lineup metrics on hand-built cases."""
import pandas as pd
import pytest

from core.positions import eligibility_for
from metrics import lineups as lu
from metrics import team_scores as ts


def pool(rows):
    return pd.DataFrame(rows, columns=["player_id", "points", "positions"])


def picks(df):
    return {i: (None if p is None or p != p else p) for i, p in zip(df.slot_index, df.player_id)}


def test_optimal_fixed_then_flex():
    slots = ["QB", "RB", "RB", "WR", "TE", "FLEX"]
    p = pool([("qb", 20, ["QB"]), ("rb1", 15, ["RB"]), ("rb2", 10, ["RB"]), ("rb3", 12, ["RB"]),
              ("wr", 9, ["WR"]), ("te", 5, ["TE"]), ("qb2", 30, ["QB"])])
    opt = lu.optimal_lineup(p, slots, eligibility_for(slots))
    assert picks(opt) == {0: "qb2", 1: "rb1", 2: "rb3", 3: "wr", 4: "te", 5: "rb2"}
    assert opt.points.sum() == 30 + 15 + 12 + 9 + 5 + 10
    assert lu.exact_optimal_points(p, slots, eligibility_for(slots)) == pytest.approx(opt.points.sum())


def test_restrictive_flex_filled_first():
    # FLEX first would take the WR (10) and leave REC_FLEX the TE (1): 11.
    # Restrictive first: REC_FLEX gets WR 10, FLEX gets RB 9: 19.
    slots = ["FLEX", "REC_FLEX"]
    p = pool([("wr", 10, ["WR"]), ("rb", 9, ["RB"]), ("te", 1, ["TE"])])
    opt = lu.optimal_lineup(p, slots, eligibility_for(slots))
    assert picks(opt) == {0: "rb", 1: "wr"} and opt.points.sum() == 19
    assert lu.exact_optimal_points(p, slots, eligibility_for(slots)) == 19


def test_negative_def_is_started_and_missing_position_left_empty():
    slots = ["K", "DEF"]
    p = pool([("d", -1.0, ["DEF"])])
    opt = lu.optimal_lineup(p, slots, eligibility_for(slots))
    assert picks(opt) == {0: None, 1: "d"} and opt.points.sum() == -1.0
    assert lu.exact_optimal_points(p, slots, eligibility_for(slots)) == -1.0


def test_multi_position_player_greedy_shortfall_is_repaired():
    slots = ["RB", "WR"]
    p = pool([("hybrid", 20, ["RB", "WR"]), ("rb", 5, ["RB"])])
    # Spec greedy spends the RB/WR hybrid on RB and leaves WR empty: 20.
    assert lu.optimal_lineup(p, slots, eligibility_for(slots)).points.sum() == 20
    # The exact assignment plays him at WR: 25, and optimal_lineups uses it.
    assert picks(lu.exact_optimal_lineup(p, slots, eligibility_for(slots))) == {0: "rb", 1: "hybrid"}
    roster = p.assign(week=1, team_id=1, slot="BN").drop(columns="positions")
    players = pd.DataFrame({"player_id": ["hybrid", "rb"], "position": ["RB", "RB"],
                            "eligible_positions": [["RB", "WR"], ["RB"]]})
    opt, chk = lu.optimal_lineups(roster, players, {"starter_slots": slots,
                                                    "slot_eligibility": eligibility_for(slots)}, [1])
    assert opt.points.sum() == 25 and chk.used_exact.item()


# --- one team-week, end to end --------------------------------------------
SLOTS = ["QB", "RB", "FLEX"]
META = {"starter_slots": SLOTS, "slot_eligibility": eligibility_for(SLOTS)}
PLAYERS = pd.DataFrame({
    "player_id": ["qb", "rb1", "rb2", "wr1", "ir", "byeguy", "x"],
    "full_name": ["QB", "RB1", "RB2", "WR1", "IR guy", "Bye guy", "X"],
    "position": ["QB", "RB", "RB", "WR", "RB", "WR", "QB"],
    "eligible_positions": [["QB"], ["RB"], ["RB"], ["WR"], ["RB"], ["WR"], ["QB"]],
    "nfl_team": ["AAA", "AAA", "BBB", "BBB", "AAA", "CCC", "BBB"],
})
# Team 1 started qb(20), rb2(4), byeguy(0, no game) and benched rb1(15), wr1(12); IR guy scored 30.
ROSTER = pd.DataFrame([
    (1, 1, "qb", 20.0, True, "QB"), (1, 1, "rb2", 4.0, True, "RB"), (1, 1, "byeguy", 0.0, True, "FLEX"),
    (1, 1, "rb1", 15.0, False, "BN"), (1, 1, "wr1", 12.0, False, "BN"), (1, 1, "ir", 30.0, False, "IR"),
    (1, 2, "x", 40.0, True, "QB"),
], columns=["week", "team_id", "player_id", "points", "is_starter", "slot"])
LINEUPS = pd.DataFrame([
    (1, 1, 0, "QB", "qb", 20.0), (1, 1, 1, "RB", "rb2", 4.0), (1, 1, 2, "FLEX", "byeguy", 0.0),
    (1, 2, 0, "QB", "x", 40.0), (1, 2, 1, "RB", None, 0.0), (1, 2, 2, "FLEX", None, 0.0),
], columns=["week", "team_id", "slot_index", "slot", "player_id", "points"])
MATCHUPS = pd.DataFrame({"week": [1, 1], "team_id": [1, 2], "matchup_id": [1, 1], "points": [24.0, 40.0]})
PPTS = pd.DataFrame({"week": [1] * 5, "player_id": ["qb", "rb1", "rb2", "wr1", "x"],
                     "points": [20.0, 15.0, 4.0, 12.0, 40.0], "played": [True] * 5})


@pytest.fixture
def team1():
    opt, chk = lu.optimal_lineups(ROSTER[ROSTER.team_id == 1], PLAYERS, META, [1])
    eff = lu.efficiency(ts.games(MATCHUPS)[lambda d: d.team_id == 1], opt)
    return opt, chk, eff


def test_ir_excluded_and_efficiency(team1):
    opt, chk, eff = team1
    assert set(opt.player_id) == {"qb", "rb1", "wr1"}       # IR guy (30) not used
    r = eff.iloc[0]
    assert (r.actual, r.optimal, r.bench_left) == (24.0, 47.0, 23.0)
    assert r.efficiency == pytest.approx(24 / 47)
    assert r.optimal_would_win                                # 47 > opponent's 40
    assert chk.gap.abs().max() == 0 and not chk.used_exact.any()


def test_regret_log_sums_to_bench_gap(team1):
    opt, _, eff = team1
    reg = lu.regret_log(LINEUPS[LINEUPS.team_id == 1], opt, eff, PLAYERS, META["slot_eligibility"])
    swaps = {(r.started_id, r.benched_id): r.points_lost for r in reg.itertuples()}
    # rb1 (15) can only take the RB slot -> replaces rb2 (4); wr1 (12) takes FLEX from byeguy (0)
    assert swaps == {("rb2", "rb1"): 11.0, ("byeguy", "wr1"): 12.0}
    assert reg.direct_swap.all()
    assert reg.points_lost.sum() == eff.bench_left.sum()


def test_dead_slots():
    d = lu.dead_slots(LINEUPS, PPTS, PLAYERS, [1]).set_index(["team_id", "slot"]).reason.to_dict()
    assert d == {(1, "FLEX"): "Bye (team had no game)", (2, "RB"): "Empty slot", (2, "FLEX"): "Empty slot"}
    # same player, but his NFL team played that week -> inactive
    ppts = pd.concat([PPTS, pd.DataFrame({"week": [1], "player_id": ["teammate"], "points": [3.0],
                                          "played": [True]})])
    players = pd.concat([PLAYERS, pd.DataFrame({"player_id": ["teammate"], "nfl_team": ["CCC"]})])
    d2 = lu.dead_slots(LINEUPS, ppts, players, [1]).set_index(["team_id", "slot"]).reason
    assert d2[(1, "FLEX")] == "Inactive (team played)"


def test_positional_strength_counts_flex_by_player_position():
    ps = lu.positional_strength(LINEUPS, PLAYERS, [1])
    t1 = ps[ps.team_id == 1].set_index("position").points
    assert t1["WR"] == 0.0 and t1["RB"] == 4.0 and t1["QB"] == 20.0
    assert ps[(ps.team_id == 2) & (ps.position == "QB")]["rank"].item() == 1


def test_actual_vs_projected():
    proj = pd.DataFrame({"week": [1, 1], "player_id": ["qb", "rb2"], "projected_points": [18.0, 10.0]})
    avp = lu.actual_vs_projected(LINEUPS, proj, [1]).set_index("team_id")
    assert (avp.loc[1, "actual"], avp.loc[1, "projected"], avp.loc[1, "diff"]) == (24.0, 28.0, -4.0)
