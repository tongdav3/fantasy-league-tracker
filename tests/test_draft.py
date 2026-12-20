"""Draft grading on a hand-built 2-team draft."""
import pandas as pd
import pytest

from metrics import draft as dr

PLAYERS = pd.DataFrame({
    "player_id": ["rbA", "rbB", "rbC", "rbD", "wrA", "wrB", "wrFA", "rbFA"],
    "full_name": ["RB A", "RB B", "RB C", "RB D", "WR A", "WR B", "WR FA", "RB FA"],
    "position": ["RB", "RB", "RB", "RB", "WR", "WR", "WR", "RB"],
})
# Picks 1-4 (2 teams, 2 rounds). Team 1 takes rbA (1) and wrB (4); team 2 takes rbB (2), wrA (3).
DRAFT = pd.DataFrame({"round": [1, 1, 2, 2], "pick_no": [1, 2, 3, 4], "draft_slot": [1, 2, 2, 1],
                      "team_id": [1, 2, 2, 1], "player_id": ["rbA", "rbB", "wrA", "wrB"],
                      "is_keeper": False, "amount": None})
POINTS = pd.Series({"rbA": 100.0, "rbB": 200.0, "rbC": 150.0, "rbD": 10.0, "wrA": 120.0, "wrB": 30.0,
                    "wrFA": 90.0, "rbFA": 300.0})
ADP = pd.DataFrame({"player_id": ["rbA", "rbB", "wrA", "wrB", "wrFA", "rbFA"],
                    "adp": [1.0, 2.0, 3.0, 4.0, 5.0, 50.0], "source": "test"})
STARTERS = {"RB": 2.0, "WR": 1.0}   # tiny league: 2 RB starters, 1 WR starter


@pytest.fixture
def g():
    return dr.grade_picks(DRAFT, POINTS, PLAYERS, ADP, STARTERS, num_teams=2).set_index("player_id")


def test_drafted_as_finished_as_and_par(g):
    # RB finish order: rbFA 300, rbB 200, rbC 150, rbA 100, rbD 10
    assert (g.loc["rbA", "drafted_as"], g.loc["rbA", "finished_as"]) == (1, 4)
    assert g.loc["rbA", "par"] == 300.0                                       # par = the RB1 finisher
    # Misses are measured from the finisher at 1.5x the drafted-as rank (owner, 2026-12-19): RB1 -> RB2 = 200.
    assert g.loc["rbA", "miss_par"] == 200.0
    # +/- par counts only points above the floor: the first finisher past twice the starter line
    # (owner, 2026-12-19). 2 RB starters -> 4 -> the 5th RB finisher (10 pts):
    # rbA max(100-10, 0) - max(200-10, 0) = -100.
    assert g.loc["rbA", "vop"] == -100.0
    assert (g.loc["rbB", "drafted_as"], g.loc["rbB", "finished_as"], g.loc["rbB", "par"]) == (2, 2, 200.0)
    # WR finish order: wrA 120, wrFA 90, wrB 30
    assert (g.loc["wrA", "drafted_as"], g.loc["wrA", "finished_as"]) == (1, 1)


def test_verdicts(g):
    assert g.loc["rbB", "verdict"] == "Hit"     # RB2 -> RB2
    assert g.loc["wrA", "verdict"] == "Hit"     # WR1 -> WR1
    # rbA: RB1 -> RB4: worse than 2x drafted-as (2) and outside starter range (2) -> Bust
    assert g.loc["rbA", "verdict"] == "Bust"
    # wrB: WR2 -> WR3: not worse than 2x (4) -> Fair
    assert g.loc["wrB", "verdict"] == "Fair"


def test_alternatives_respect_adp_window_and_use_par_points(g):
    # Replacement: RB = 3rd RB finisher (150), WR = 2nd WR finisher (90).
    assert g.loc["rbA", "par_points"] == 100.0 - 150.0
    # At pick 1 (window: ADP <= 1 + 2 = 3): rbB (ADP 2) and wrA (ADP 3) reachable; rbFA (ADP 50)
    # is not, even though he scored 300. Best by PAR: rbB (200-150=50) vs wrA (120-90=30) -> rbB.
    assert g.loc["rbA", "best_alt"] == "rbB"
    assert g.loc["rbA", "points_missed"] == pytest.approx(50 - (-50))
    # At pick 4 (window ADP <= 6): wrFA (ADP 5, undrafted) is reachable; WR PAR 0 vs wrB -60.
    assert g.loc["wrB", "best_alt_same_pos"] == "wrFA"


def test_summaries(g):
    gg = g.reset_index()
    t = dr.team_summary(gg)
    assert t.loc[1, "picks"] == 2 and t.loc[1, "busts"] == 1 and t.loc[2, "hits"] == 2
    r = dr.round_summary(gg)
    assert r.loc[1, "hit_rate"] == 0.5 and r.loc[2, "bust_rate"] == 0.0
    rates = dr.rates_by(gg, "position")
    assert rates.loc["RB", "Hit"] == 0.5 and rates.loc["RB", "picks"] == 2


def test_no_adp_falls_back_to_league_draft_order():
    g = dr.grade_picks(DRAFT, POINTS, PLAYERS, pd.DataFrame(columns=["player_id", "adp", "source"]),
                       STARTERS, num_teams=2).set_index("player_id")
    # Without ADP, only players actually taken within the next round (picks 2-3) count at pick 1.
    assert g.loc["rbA", "best_alt"] in {"rbB", "wrA"}


# ---------------------------------------------------------------- owner's 2026-12-19 rules
def _sixteen(love_taken_at, love_adp=130.0):
    players = pd.DataFrame({"player_id": ["me", "love", "x"], "full_name": ["Me", "Love", "X"],
                            "position": ["RB", "QB", "WR"]})
    draft = pd.DataFrame({"round": [8, 13], "pick_no": [127, love_taken_at], "draft_slot": [15, 9],
                          "team_id": [1, 2], "player_id": ["me", "love"], "is_keeper": False, "amount": None})
    points = pd.Series({"me": 50.0, "love": 260.0, "x": 10.0})
    adp = pd.DataFrame({"player_id": ["me", "love", "x"], "adp": [127.0, love_adp, 300.0], "source": "test"})
    return dr.grade_picks(draft, points, players, adp, {"QB": 1.0, "RB": 1.0, "WR": 1.0}, num_teams=16) \
        .set_index("player_id")


def test_alternative_needs_league_agreement():
    assert _sixteen(love_taken_at=201).loc["me", "best_alt"] != "love"   # league waited until 201
    assert _sixteen(love_taken_at=140).loc["me", "best_alt"] == "love"   # within a round of 127


def test_alternative_adp_half_round():
    assert _sixteen(love_taken_at=140, love_adp=136.0).loc["me", "best_alt"] != "love"   # 127 + 8 = 135


def test_no_adp_branch_unchanged():
    g2 = dr.grade_picks(DRAFT, POINTS, PLAYERS, ADP.iloc[0:0], STARTERS, num_teams=2).set_index("player_id")
    assert g2.loc["rbA", "best_alt"] == "rbB"        # taken at 2, within the next round of pick 1


def test_round_weights(g):
    # Owner, 2026-12-19: half as aggressive -> weight = 0.5 + 0.5 x the round weight.
    # 2 rounds. rbA: round 1, vop -100 -> bust weight 1 -> -100.
    assert (g.loc["rbA", "bust_score"], g.loc["rbA", "steal_score"]) == (-100.0, 0.0)
    # wrB: WR2 -> WR3, 30 pts; miss bar = WR3 (30), floor = WR3 (1 starter x 2 -> 3rd finisher, 30) -> vop 0.
    assert g.loc["wrB", "bust_score"] == 0.0
    rows = pd.DataFrame({"round": [1, 2], "vop": [100.0, 100.0]})
    # Owner, 2026-12-20: steals are not weighted by round; a high-end starter beats a late flex steal.
    assert dr.capital_scores(rows, rounds=2).steal_score.tolist() == [100.0, 100.0]


def test_an_early_plus_50_outranks_a_late_plus_30():
    rows = pd.DataFrame({"round": [2, 14], "vop": [50.0, 30.0]})
    s = dr.capital_scores(rows, rounds=15).steal_score.tolist()
    assert s[0] > s[1] and s == [50.0, 30.0]


def test_undrafted_counts_as_taken_after_the_last_pick():
    players = pd.DataFrame({"player_id": ["me", "young", "last"], "full_name": ["Me", "Young", "Last"],
                            "position": ["RB", "QB", "WR"]})
    draft = pd.DataFrame({"round": [8, 15], "pick_no": [120, 240], "draft_slot": [8, 16], "team_id": [1, 2],
                          "player_id": ["me", "last"], "is_keeper": False, "amount": None})
    points = pd.Series({"me": 50.0, "young": 260.0, "last": 1.0})
    adp = pd.DataFrame({"player_id": ["me", "young", "last"], "adp": [120.0, 126.0, 240.0], "source": "t"})
    g = dr.grade_picks(draft, points, players, adp, {"QB": 1.0, "RB": 1.0, "WR": 1.0}, num_teams=16)
    assert g.set_index("player_id").loc["me", "best_alt"] != "young"     # league never drafted him


def test_team_summary_uses_weighted_best_and_worst():
    # One team, 15 rounds: an early pick 60 under par vs a last-round flier 110 under par.
    rows = pd.DataFrame({"team_id": [1, 1, 1], "player_id": ["early", "flier", "late_boom"], "round": [2, 15, 14],
                         "points": [100.0, 0.0, 200.0], "vop": [-60.0, -100.0, 90.0], "verdict": ["Bust"] * 3,
                         "points_missed": [0.0, 0.0, 0.0]})
    t = dr.team_summary(dr.capital_scores(rows, rounds=15))
    assert t.loc[1, "worst_pick"] == "early"      # -60 x 0.967 = -58 beats -100 x 0.533 = -53.3
    assert t.loc[1, "best_pick"] == "late_boom"


def test_par_below_the_floor_counts_as_zero():
    # Floor 45 pts (about WR101 in a 50-WR-starter league). A slide that stays under it is 0.
    assert dr.par_diff(points=4.2, par=40.0, miss_par=35.0, floor=45.0) == 0.0
    # A WR41 -> WR129 slide (24 pts, miss bar 81) loses the gap down to the floor: 0 - 36 = -36.
    assert dr.par_diff(points=24.0, par=90.0, miss_par=81.0, floor=45.0) == pytest.approx(-36.0)
    # Gains count from par itself; only the part above the floor counts.
    assert dr.par_diff(points=120.0, par=40.0, miss_par=30.0, floor=45.0) == pytest.approx(75.0)


def test_floor_is_the_first_finisher_past_twice_the_starter_line():
    fin = pd.DataFrame({"position": ["WR"] * 6, "points": [100.0, 90.0, 80.0, 70.0, 60.0, 50.0]})
    # 1.5 WR starters -> x2 = 3 -> the 4th finisher (70); past the end -> the last finisher.
    assert dr.floor_points(fin, {"WR": 1.5}, num_teams=2) == {"WR": 70.0}
    assert dr.floor_points(fin, {"WR": 5.0}, num_teams=2) == {"WR": 50.0}


def test_misses_get_a_grace_zone_that_scales_with_rank():
    assert dr.miss_rank(1) == 2 and dr.miss_rank(2) == 3 and dr.miss_rank(4) == 6 and dr.miss_rank(20) == 30
    # Amon-Ra: WR1 (par 337) -> WR3, 257 pts; misses count from the WR2 finisher (294): -37.
    assert dr.par_diff(points=257.0, par=337.0, miss_par=294.0, floor=72.3) == pytest.approx(-37.0)
    # Between the miss bar and par: on par, 0.
    assert dr.par_diff(points=300.0, par=337.0, miss_par=294.0, floor=72.3) == 0.0
    # Better than par: the full gain.
    assert dr.par_diff(points=350.0, par=337.0, miss_par=294.0, floor=72.3) == pytest.approx(13.0)



def _picks(verdicts, vops, rounds=(2, 3, 4)):
    return dr.capital_scores(pd.DataFrame({
        "team_id": [1] * len(vops), "player_id": [f"p{i}" for i in range(len(vops))], "round": list(rounds),
        "pick_no": list(range(1, len(vops) + 1)), "position": ["RB"] * len(vops),
        "points": [100.0] * len(vops), "vop": vops, "verdict": verdicts, "points_missed": [0.0] * len(vops)}),
        rounds=15)


def test_worst_pick_is_a_bust_when_the_team_has_one():
    # p0 is Fair but further under par than the Bust p1: the worst pick must still be the Bust.
    t = dr.team_summary(_picks(["Fair", "Bust", "Hit"], [-80.0, -20.0, 40.0]))
    assert t.loc[1, "worst_pick"] == "p1"


def test_worst_pick_falls_back_when_there_is_no_bust():
    t = dr.team_summary(_picks(["Fair", "Fair", "Hit"], [-80.0, -20.0, 40.0]))
    assert t.loc[1, "worst_pick"] == "p0"


def test_best_pick_is_a_hit_when_the_team_has_one():
    t = dr.team_summary(_picks(["Fair", "Hit", "Bust"], [90.0, 10.0, -5.0]))
    assert t.loc[1, "best_pick"] == "p1"


def test_round_best_and_worst_follow_the_verdicts():
    g = _picks(["Fair", "Bust", "Hit", "Fair"], [-80.0, -20.0, 40.0, 90.0], rounds=(3, 3, 3, 3))
    r = dr.round_summary(g)
    assert r.loc[3, "worst_pick"] == "p1" and r.loc[3, "best_pick"] == "p2"


def test_biggest_lists_hold_only_their_verdict():
    g = _picks(["Fair", "Bust", "Hit", "Fair"], [-80.0, -20.0, 40.0, 90.0], rounds=(3, 3, 3, 3))
    assert dr.biggest_busts(g, 10).verdict.eq("Bust").all() and dr.biggest_busts(g, 10).player_id.tolist() == ["p1"]
    assert dr.biggest_steals(g, 10).verdict.eq("Hit").all() and dr.biggest_steals(g, 10).player_id.tolist() == ["p2"]
