"""Tier 1 metrics on a hand-computed 4-team, 2-week league.

Week 1: A 100 vs B 90  |  C 80 vs D 120     (median 95)
Week 2: A 70 vs C 75   |  B 110 vs D 60     (median 72.5)
"""
import pandas as pd
import pytest

from metrics import team_scores as ts

A, B, C, D = 1, 2, 3, 4
MATCHUPS = pd.DataFrame([
    (1, A, 1, 100.0), (1, B, 1, 90.0), (1, C, 2, 80.0), (1, D, 2, 120.0),
    (2, A, 1, 70.0), (2, C, 1, 75.0), (2, B, 2, 110.0), (2, D, 2, 60.0),
], columns=["week", "team_id", "matchup_id", "points"]).assign(phase="regular")


@pytest.fixture
def g():
    return ts.games(MATCHUPS)


def test_games_pairs_opponents(g):
    r = g.set_index(["week", "team_id"])
    assert r.loc[(1, A)].opp_id == B and r.loc[(1, A)].result == "W" and r.loc[(1, A)].margin == 10
    assert r.loc[(2, A)].opp_id == C and r.loc[(2, A)].result == "L"


def test_all_play(g):
    ap = ts.all_play(g)
    # wk1 order D,A,B,C ; wk2 order B,C,A,D
    assert ap.loc[[A, B, C, D], "ap_W"].tolist() == [3, 4, 2, 3]
    assert ap.loc[[A, B, C, D], "ap_L"].tolist() == [3, 2, 4, 3]
    assert ap.loc[B, "ap_win_pct"] == pytest.approx(4 / 6)


def test_median_record(g):
    m = ts.median_record(g)
    # wk1: A,D above 95 ; wk2: B,C above 72.5
    assert m.loc[[A, B, C, D], "med_W"].tolist() == [1, 1, 1, 1]
    assert m.loc[[A, B, C, D], "med_L"].tolist() == [1, 1, 1, 1]


def test_luck(g):
    lk = ts.luck(g)
    # everyone 1-1; expected = ap% * 2
    assert lk.loc[[A, B, C, D], "expected_wins"].tolist() == pytest.approx([1.0, 4 / 3, 2 / 3, 1.0])
    assert lk.loc[[A, B, C, D], "luck"].tolist() == pytest.approx([0.0, -1 / 3, 1 / 3, 0.0])


def test_schedule_swap(g):
    s = ts.schedule_swap(g).set_index(["team_id", "schedule_of"])
    # A with B's schedule: wk1 B faced A -> A faces B (100>90 W); wk2 B faced D (70>60 W)
    assert (s.loc[(A, B)].W, s.loc[(A, B)].L) == (2, 0)
    # A with C's schedule: wk1 D (100<120 L); wk2 C faced A -> A faces C (70<75 L)
    assert (s.loc[(A, C)].W, s.loc[(A, C)].L) == (0, 2)
    assert (s.loc[(A, D)].W, s.loc[(A, D)].L) == (1, 1)
    # diagonal is the real record
    for t in (A, B, C, D):
        assert (s.loc[(t, t)].W, s.loc[(t, t)].L) == (1, 1)
    lk = ts.luck(g)
    assert lk.loc[A, "best_schedule_record"] == "2-0" and lk.loc[A, "worst_schedule_record"] == "0-2"


def test_schedule_luck_in_points(g):
    lk = ts.luck(g)
    # A faced B (90) and C (75): 82.5/game. Other teams averaged (90+80+120)/3 and (75+110+60)/3.
    assert lk.loc[A, "opp_ppg"] == pytest.approx(82.5)
    assert lk.loc[A, "schedule_luck_pts"] == pytest.approx((290 / 3 + 245 / 3) / 2 - 82.5)


def test_win_based_schedule_average_is_redundant(g):
    """Why win-based schedule luck isn't reported: mean wins over all N swap
    schedules == (actual + all-play wins) / N exactly."""
    n = g.team_id.nunique()
    mean_wins = ts.schedule_swap(g).groupby("team_id").wins.mean()
    a, ap = ts.actual_record(g), ts.all_play(g)
    assert mean_wins.tolist() == pytest.approx(((a.W + 0.5 * a["T"]) + ap.ap_W + 0.5 * ap.ap_T).div(n).tolist())


def test_close_games(g):
    c = ts.close_games(g, margin=10)
    # A-B wk1 margin 10 (counts, <=), A-C wk2 margin 5; the others are 40 and 50
    assert (c.loc[A, "close_W"], c.loc[A, "close_L"]) == (1, 1)
    assert (c.loc[B, "close_W"], c.loc[B, "close_L"]) == (0, 1)
    assert (c.loc[C, "close_W"], c.loc[C, "close_L"]) == (1, 0)
    assert c.loc[D, "close_games"] == 0


def test_consistency(g):
    c = ts.consistency(g)
    assert c.loc[A, "sd"] == pytest.approx(pd.Series([100, 70]).std())
    # D: wk1 share 1.0 (boom), wk2 share 0 (bust)
    assert (c.loc[D, "boom_rate"], c.loc[D, "bust_rate"]) == (0.5, 0.5)
    assert (c.loc[A, "boom_rate"], c.loc[A, "bust_rate"]) == (0.0, 0.0)  # shares 2/3, 1/3


def test_elo_hand_computed(g):
    e = ts.elo(g, k=20, start=1500).set_index(["week", "team_id"]).elo
    assert e[(1, A)] == pytest.approx(1510) and e[(1, B)] == pytest.approx(1490)
    exp_c = 1 / (1 + 10 ** ((1510 - 1490) / 400))          # C (1490) upsets A (1510)
    assert e[(2, C)] == pytest.approx(1490 + 20 * (1 - exp_c))   # 1500.575...
    assert e[(2, A)] == pytest.approx(1510 - 20 * (1 - exp_c))
    # zero-sum within each game
    assert e.xs(2, level="week").sum() == pytest.approx(4 * 1500)


def test_points_rating_average_team_is_100():
    m = MATCHUPS.copy()
    m["points"] = 100.0  # every score equal -> all ties -> everyone exactly average
    pr = ts.points_rating(ts.games(m))
    assert pr.points_rating.tolist() == pytest.approx([100.0] * 4)


def test_weekly_awards():
    m = pd.DataFrame([
        (1, A, 1, 60.0), (1, B, 1, 50.0),     # A wins with 60 < median 85 -> luckiest win
        (1, C, 2, 140.0), (1, D, 2, 150.0),   # C loses with 140 (beat 2/3 < .75) -> no toughest loss
    ], columns=["week", "team_id", "matchup_id", "points"])
    aw = ts.weekly_awards(ts.games(m)).set_index("award")
    assert aw.loc["Top score", "team_id"] == D
    assert aw.loc["Biggest blowout", "team_id"] == A and aw.loc["Biggest blowout", "value"] == 10
    assert aw.loc["Closest game", "team_id"] == A   # tie in margin (10 vs 10): first found
    assert aw.loc["Luckiest win", "team_id"] == A
    assert "Toughest loss" not in aw.index
    m.loc[m.team_id == B, "points"] = 145.0  # B loses 145-60? no: B now beats A
    aw2 = ts.weekly_awards(ts.games(m)).set_index("award")
    assert "Luckiest win" not in aw2.index


def test_toughest_loss_requires_top_quartile():
    m = pd.DataFrame([(1, t, (t + 1) // 2, p) for t, p in
                      zip(range(1, 9), [150, 160, 50, 40, 90, 80, 70, 60])],
                     columns=["week", "team_id", "matchup_id", "points"])
    aw = ts.weekly_awards(ts.games(m)).set_index("award")
    # team 1 lost 150-160 but beat 6 of 7 teams (share .857) -> toughest loss
    assert aw.loc["Toughest loss", "team_id"] == 1


def test_completed_weeks_excludes_current_and_playoffs():
    m = MATCHUPS.copy()
    extra = pd.DataFrame([(3, A, 1, 1.0, "regular"), (4, A, 1, 1.0, "playoff")],
                         columns=["week", "team_id", "matchup_id", "points", "phase"])
    m = pd.concat([m, extra])
    assert ts.completed_weeks(m, {"current_week": 3}) == [1, 2]
    assert ts.completed_weeks(m, {"current_week": None}) == [1, 2, 3]
    assert ts.completed_weeks(m, {"current_week": None}, include_playoffs=True) == [1, 2, 3, 4]
