"""Tier 4: playoff odds, brackets, win probabilities and history on synthetic leagues."""
import json

import numpy as np
import pandas as pd
import pytest

import config
from core import store
from metrics import history as hi
from metrics import odds as od
from platforms.espn.adapter import seeded_bracket

# 4 teams, every team scores the same every week (SD 0) -> deterministic simulations.
SCORE = {1: 150.0, 2: 120.0, 3: 100.0, 4: 80.0}
PAIRS = {1: [(1, 2), (3, 4)], 2: [(1, 3), (2, 4)], 3: [(1, 4), (2, 3)], 4: [(1, 4), (2, 3)]}
META = {"regular_season_weeks": [1, 4], "playoff_week_start": 5, "playoff_teams": 2, "median_game": False,
        "playoff_round_weeks": 1, "current_week": 4, "num_teams": 4}


def build(weeks_played):
    m, s = [], []
    for w, pairs in PAIRS.items():
        for mid, (a, b) in enumerate(pairs, 1):
            for t in (a, b):
                s.append((w, w, t, mid, "regular"))
                if w in weeks_played:
                    m.append((w, w, t, mid, SCORE[t], True, "regular"))
    return (pd.DataFrame(m, columns=["week", "matchup_period", "team_id", "matchup_id", "points", "is_final",
                                     "phase"]),
            pd.DataFrame(s, columns=["week", "matchup_period", "team_id", "matchup_id", "phase"]))


def test_simulation_is_exact_when_scores_are_fixed():
    m, s = build([1, 2, 3])
    sim = od.simulate_season(m, s, META, through_week=3, n_sims=200)
    t = sim["table"]
    assert t.wins_now.to_dict() == {1: 3.0, 2: 2.0, 3: 1.0, 4: 0.0}
    assert t.games_left.tolist() == [1, 1, 1, 1]
    assert t.p_playoffs.to_dict() == {1: 1.0, 2: 1.0, 3: 0.0, 4: 0.0}
    assert t.exp_wins.to_dict() == {1: 4.0, 2: 3.0, 3: 1.0, 4: 0.0}
    assert t.p_playoffs.sum() == pytest.approx(META["playoff_teams"])
    sc = od.next_week_scenarios(sim)
    assert sc.loc[2, "p_if_win"] == 1.0 and np.isnan(sc.loc[2, "p_if_lose"])


def test_clinch_bounds():
    table = pd.DataFrame({"wins_now": [3.0, 2.0, 1.0, 0.0], "games_left": [1, 1, 1, 1],
                          "pf_now": [0.0] * 4}, index=[1, 2, 3, 4])
    st = od.clinch_status(table, 2)
    # Team 1 (3 wins): only team 2 can reach 3 -> clinched. Team 4 (max 1): teams 1, 2 already above -> out.
    # Team 3 (max 2) can still tie team 2 at 2 -> alive (points tiebreak unknown).
    assert st.to_dict() == {1: "clinched", 2: "alive", 3: "alive", 4: "eliminated"}


def test_seeded_bracket_six_teams_matches_espn_layout():
    b = seeded_bracket({1: 101, 2: 102, 3: 103, 4: 104, 5: 105, 6: 106})
    r1 = b[b["round"] == 1][["t1", "t2"]].values.tolist()
    assert r1 == [[104, 105], [103, 106]]
    r2 = b[b["round"] == 2]
    assert sorted(r2.t1.tolist()) == [101, 102]          # byes enter round 2
    assert b[b.place == 1].shape[0] == 1 and b["round"].max() == 3


def test_championship_odds_and_final_places():
    bracket = seeded_bracket({1: 1, 2: 2, 3: 3, 4: 4})
    m, _ = build([1, 2, 3, 4])
    dist = od.team_distributions(m, [1, 2, 3, 4])
    ch = od.championship_odds(bracket, m, {**META, "current_week": 5}, dist, n_sims=500)
    assert ch.p_title.to_dict() == {1: 1.0, 2: 0.0, 3: 0.0, 4: 0.0}
    assert ch.p_final.to_dict() == {1: 1.0, 2: 1.0, 3: 0.0, 4: 0.0}
    # A recorded upset in round 1 (4 beat 1) is respected.
    upset = bracket.copy()
    upset.loc[(upset["round"] == 1) & (upset.t1 == 1), "winner"] = 4
    ch2 = od.championship_odds(upset, m, {**META, "current_week": 5}, dist, n_sims=500)
    assert ch2.p_title[1] == 0.0 and ch2.p_title[2] == 1.0
    # Final places once the playoff weeks are played (weeks 5-6, 1 beats 4, 2 beats 3, 1 beats 2).
    po = pd.DataFrame([(5, 5, 1, 1, 150.0, True, "playoff"), (5, 5, 4, 1, 80.0, True, "playoff"),
                       (5, 5, 2, 2, 120.0, True, "playoff"), (5, 5, 3, 2, 100.0, True, "playoff"),
                       (6, 6, 1, 1, 150.0, True, "playoff"), (6, 6, 2, 1, 120.0, True, "playoff")],
                      columns=m.columns)
    places = hi.final_places(bracket, pd.concat([m, po]), {**META, "current_week": None})
    assert places == {1: 1, 2: 2}


def test_win_probabilities():
    m, s = build([1, 2, 3])
    dist = od.team_distributions(m, [1, 2, 3])
    wp = od.win_probabilities(s, 4, pd.Series({1: 1600.0, 4: 1400.0, 2: 1500.0, 3: 1500.0}), dist)
    r = wp.set_index("team_a").loc[1]
    assert r.p_a_elo == pytest.approx(1 / (1 + 10 ** (-200 / 400)))
    assert r.p_a_score == 1.0                       # 150 vs 80 with SD 0
    assert wp.set_index("team_a").loc[2].p_a_elo == pytest.approx(0.5)


# --- history -------------------------------------------------------------------
def season(year, scores, managers):
    weeks = [1, 2, 3]
    m = []
    for w in weeks:
        for mid, (a, b) in enumerate(PAIRS[w], 1):
            for t in (a, b):
                m.append((w, w, t, mid, scores[t], True, "regular"))
    matchups = pd.DataFrame(m, columns=["week", "matchup_period", "team_id", "matchup_id", "points", "is_final",
                                        "phase"])
    teams = pd.DataFrame({"team_id": [1, 2, 3, 4], "manager_ids": [[managers[t]] for t in (1, 2, 3, 4)],
                          "manager_names": [[f"name_{managers[t]}"] for t in (1, 2, 3, 4)],
                          "team_name": [f"T{t}" for t in (1, 2, 3, 4)]})
    meta = {**META, "regular_season_weeks": [1, 3], "playoff_week_start": 4, "current_week": None,
            "season": str(year), "platform": "sleeper", "league_id": f"L{year}", "name": "Test"}
    return meta, {"matchups": matchups, "teams": teams}


def test_history_across_two_seasons():
    # Manager "u1" owns team 1 in 2025 and team 4 in 2026 (ids differ per season, manager is the key).
    s25 = season(2025, SCORE, {1: "u1", 2: "u2", 3: "u3", 4: "u4"})
    s26 = season(2026, SCORE, {1: "u2", 2: "u3", 3: "u4", 4: "u1"})
    rows = pd.concat([hi.season_rows(*s25), hi.season_rows(*s26)])
    at = hi.all_time(rows).loc["u1"]
    assert (at.seasons, at.W, at.L, at.playoffs) == (2, 3, 3, 1)  # 3-0 then 0-3
    h2h = hi.head_to_head([s25, s26]).set_index(["manager_a", "manager_b"])
    # 2025: u1 (team 1) beat u2 (team 2) in week 1. 2026: u2 (team 1) beat u1 (team 4) in week 3.
    assert (h2h.loc[("u1", "u2"), "W"], h2h.loc[("u1", "u2"), "L"]) == (1, 1)


def test_lineage_follows_previous_league_id(tmp_path):
    cfg = config.Config(data_dir=tmp_path)
    for lid, season_, prev in [("A", "2024", None), ("B", "2025", "A"), ("C", "2026", "B"), ("X", "2026", None)]:
        d = store.league_dir(cfg, store.LeagueRef("sleeper", lid, season_))
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"league_id": lid, "season": season_, "previous_league_id": prev,
                                                 "platform": "sleeper"}))
    chain = store.lineage(cfg, store.LeagueRef("sleeper", "B", "2025"))
    assert [(r.league_id, r.season) for r in chain] == [("A", "2024"), ("B", "2025"), ("C", "2026")]
    assert [r.league_id for r in store.lineage(cfg, store.LeagueRef("sleeper", "X", "2026"))] == ["X"]


# ---------------------------------------------------------------- ESPN seasons
def test_espn_lineage_same_id_across_seasons(tmp_path):
    cfg = config.Config(data_dir=tmp_path)
    for lid, s in [("77", "2024"), ("77", "2025"), ("77", "2026"), ("88", "2026")]:
        d = store.league_dir(cfg, store.LeagueRef("espn", lid, s))
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"league_id": lid, "season": s, "platform": "espn"}))
    chain = store.lineage(cfg, store.LeagueRef("espn", "77", "2025"))
    assert [(r.league_id, r.season) for r in chain] == [("77", "2024"), ("77", "2025"), ("77", "2026")]
    assert [(r.league_id, r.season) for r in store.lineage(cfg, store.LeagueRef("espn", "88", "2026"))] == [("88", "2026")]


def test_espn_previous_seasons_list():
    import ingest
    meta = {"platform": "espn", "league_id": "77", "previous_seasons": [2016, 2024, 2025]}
    assert ingest.previous_seasons(config.Config(), meta) == [("77", "2025"), ("77", "2024")]


def test_history_with_espn_member_ids():
    # ESPN identifies managers by member GUIDs; team ids are reshuffled between seasons.
    g = {"u1": "{A1}", "u2": "{B2}", "u3": "{C3}", "u4": "{D4}"}
    s25 = season(2025, SCORE, {t: g[m] for t, m in {1: "u1", 2: "u2", 3: "u3", 4: "u4"}.items()})
    s26 = season(2026, SCORE, {t: g[m] for t, m in {1: "u2", 2: "u3", 3: "u4", 4: "u1"}.items()})
    for meta, _ in (s25, s26):
        meta.update(platform="espn", league_id="77")
    rows = pd.concat([hi.season_rows(*s25), hi.season_rows(*s26)])
    at = hi.all_time(rows).loc["{A1}"]
    assert (at.seasons, at.W, at.L) == (2, 3, 3)


# ---------------------------------------------------------------- win probability on Home
def _wp_matchups():
    rows = []
    for w, (a, b) in enumerate([(110, 90), (130, 95), (120, 100)], 1):
        rows += [(w, w, 1, 1, float(a), True, "regular"), (w, w, 2, 1, float(b), True, "regular")]
    rows += [(4, 4, 1, 1, 0.0, False, "regular"), (4, 4, 2, 1, 0.0, False, "regular")]
    return pd.DataFrame(rows, columns=["week", "matchup_period", "team_id", "matchup_id", "points", "is_final", "phase"])


def test_pregame_win_prob_matches_score_model():
    m = _wp_matchups()
    dist = od.team_distributions(m, [1, 2, 3])
    import math
    spread = math.sqrt(dist.loc[1, "sd"] ** 2 + dist.loc[2, "sd"] ** 2)
    expected = 0.5 * (1 + math.erf((dist.loc[1, "mean"] - dist.loc[2, "mean"]) / spread / math.sqrt(2)))
    assert od.pregame_win_prob(m, 1, 2, 4) == pytest.approx(expected)
    assert od.pregame_win_prob(m, 2, 1, 4) == pytest.approx(1 - expected)


def test_pregame_win_prob_none_in_week_1():
    assert od.pregame_win_prob(_wp_matchups(), 1, 2, 1) is None


def test_live_win_prob_all_played_is_certain():
    assert od.live_win_prob(100, 0, 90, 0, 20, 20, 0.0, 0.0) == 1.0
    assert od.live_win_prob(90, 0, 100, 0, 20, 20, 0.0, 0.0) == 0.0


def test_live_win_prob_even():
    assert od.live_win_prob(50, 50, 60, 40, 20, 20, 0.5, 0.5) == pytest.approx(0.5)
