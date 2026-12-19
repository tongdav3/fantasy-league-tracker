"""Scoring engine on hand-computed cases."""
import pandas as pd
import pytest

from platforms.sleeper import scoring as engine

SCORING = {"pass_yd": 0.04, "pass_td": 4.0, "pass_int": -1.0, "rec": 1.0, "rec_yd": 0.1,
           "fgm_50_59": 5.0, "fgm_60p": 6.0, "fgmiss": -1.0, "xpm": 1.0,
           "sack": 1.0, "pts_allow_7_13": 4.0, "pts_allow_21_27": 0.0}


def long(rows):
    return pd.DataFrame(rows, columns=["week", "player_id", "stat", "value"])


def pts(df):
    return df.set_index(["week", "player_id"]).points.to_dict()


def test_compute_points_hand_cases():
    stats = long([
        (1, "QB1", "pass_yd", 250), (1, "QB1", "pass_td", 2), (1, "QB1", "pass_int", 1),
        (1, "QB1", "pass_att", 35),                      # not scored -> ignored
        (1, "WR1", "rec", 7), (1, "WR1", "rec_yd", 83),
        (1, "NE", "sack", 2), (1, "NE", "pts_allow_7_13", 1),
        (1, "BYE", "gp", 0),                             # stat line, nothing scored -> 0.0 row
    ])
    # QB: 250*.04 + 2*4 - 1 = 17.0 ; WR: 7 + 8.3 = 15.3 ; DEF: 2 + 4 = 6.0
    assert pts(engine.compute_points(stats, SCORING)) == {
        (1, "QB1"): 17.0, (1, "WR1"): 15.3, (1, "NE"): 6.0, (1, "BYE"): 0.0}


def test_projection_derivations():
    proj = long([
        (1, "K1", "fgm_50p", 0.3), (1, "K1", "fgmiss_30_39", 0.1), (1, "K1", "fgmiss_50p", 0.2),
        (1, "K1", "xpm", 2.0),
        (1, "K2", "fgm_50p", 0.5), (1, "K2", "fgm_60p", 0.1),   # explicit 60+ -> no derivation
    ])
    out = pts(engine.compute_points(engine.derive_projection_stats(proj, SCORING), SCORING))
    assert out[(1, "K1")] == pytest.approx(0.3 * 5 - 0.3 + 2.0)   # 3.2
    assert out[(1, "K2")] == pytest.approx(0.1 * 6)


def test_derivation_skipped_when_league_does_not_score_target():
    proj = long([(1, "K1", "fgm_50p", 1.0)])
    assert len(engine.derive_projection_stats(proj, {"fgm_50p": 5.0})) == 1


def roster(rows):
    return pd.DataFrame(rows, columns=["week", "team_id", "player_id", "points"])


def test_validate_passes_and_treats_missing_stat_line_as_zero():
    computed = pd.DataFrame({"week": [1], "player_id": ["A"], "points": [10.0]})
    summary, bad, warns = engine.validate(computed, roster([(1, 1, "A", 10.004), (1, 1, "BYE", 0.0)]), {1})
    assert summary["mismatches"] == 0 and summary["checked"] == 2 and not warns


def test_validate_fails_loudly_on_final_week_and_warns_on_live_week():
    computed = pd.DataFrame({"week": [1, 2], "player_id": ["A", "A"], "points": [10.0, 10.0]})
    with pytest.raises(engine.ScoringValidationError):
        engine.validate(computed, roster([(1, 1, "A", 12.0)]), final_weeks={1})
    summary, bad, warns = engine.validate(computed, roster([(2, 1, "A", 12.0)]), final_weeks={1})
    assert summary["mismatches"] == 1 and "live" in warns[0]


def test_unused_scoring_keys():
    assert engine.unused_scoring_keys(long([(1, "A", "rec", 1)]), {"rec": 1, "rec_yd": 0.1, "fum": 0}) == ["rec_yd"]
