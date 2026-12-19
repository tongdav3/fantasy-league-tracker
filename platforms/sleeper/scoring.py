"""Sleeper scoring engine: fantasy points from raw stats x league scoring_settings.

Why: Sleeper's matchup endpoint only gives league-scored points for rostered
players. The waiver baseline, free-agent actual-vs-projected and projected
points all need league-scored points for *every* player.

Method: Sleeper's raw stat keys and scoring_settings keys share one vocabulary
(pass_yd, rec, bonus_rec_te, fgm_40_49, pts_allow_7_13, ...), so
    points(player, week) = sum over stats of value * scoring_settings[stat].

Correctness: ``validate`` recomputes points for every rostered player-week and
compares them with Sleeper's own ``players_points``. Any difference beyond
0.01 in a final week raises ScoringValidationError: it means the scoring
mapping is wrong and nothing downstream can be trusted.

Projections: Sleeper projects some kicker stats only in coarser buckets than a
league may score. When a scored key is missing from a projection line, it is
derived (see PROJECTION_DERIVATIONS). Actual stats are never derived; they
must match Sleeper exactly.
"""
from __future__ import annotations

import pandas as pd

TOLERANCE = 0.01


class ScoringValidationError(AssertionError):
    pass


# target scored key -> (source keys summed, only if none of `unless` present)
PROJECTION_DERIVATIONS: dict[str, tuple[list[str], list[str]]] = {
    # Projections give one 50+ bucket; leagues often score 50-59 and 60+ apart.
    # 60+ FGs are rare, so 50+ is scored at the 50-59 rate.
    "fgm_50_59": (["fgm_50p"], ["fgm_50_59", "fgm_60p"]),
    # Projections split misses by distance; leagues often score total misses.
    "fgmiss": (["fgmiss_0_19", "fgmiss_20_29", "fgmiss_30_39", "fgmiss_40_49", "fgmiss_50p"], ["fgmiss"]),
}


def derive_projection_stats(stats: pd.DataFrame, scoring: dict) -> pd.DataFrame:
    """Add derived rows (week, player_id, stat, value) for scored keys that
    projections don't provide directly."""
    extra = []
    for target, (sources, unless) in PROJECTION_DERIVATIONS.items():
        if not scoring.get(target):
            continue
        has_blocker = stats[stats.stat.isin(unless)][["week", "player_id"]].drop_duplicates()
        src = stats[stats.stat.isin(sources)].groupby(["week", "player_id"], as_index=False).value.sum()
        src = src.merge(has_blocker, how="left", indicator=True)
        src = src[src._merge == "left_only"].drop(columns="_merge")
        extra.append(src.assign(stat=target))
    return pd.concat([stats, *extra], ignore_index=True) if extra else stats


def compute_points(stats: pd.DataFrame, scoring: dict) -> pd.DataFrame:
    """Long stats (week, player_id, stat, value) -> (week, player_id, points).

    Every player-week with any stat line gets a row (0.0 if nothing scored).
    """
    if stats.empty:
        return pd.DataFrame(columns=["week", "player_id", "points"])
    weights = pd.Series(scoring, dtype=float)
    s = stats[stats.stat.isin(weights.index)]
    pts = (s.value * s.stat.map(weights)).groupby([s.week, s.player_id]).sum()
    keys = stats[["week", "player_id"]].drop_duplicates().set_index(["week", "player_id"]).index
    out = pts.reindex(keys, fill_value=0.0).round(4).rename("points").reset_index()
    return out


def unused_scoring_keys(stats: pd.DataFrame, scoring: dict) -> list[str]:
    """Scored keys (nonzero weight) that never appear in the stats: either the
    league scores something nobody did this season, or the vocabulary changed."""
    seen = set(stats.stat.unique())
    return sorted(k for k, v in scoring.items() if v and k not in seen)


def validate(computed: pd.DataFrame, roster_players: pd.DataFrame, final_weeks: set[int],
             tol: float = TOLERANCE) -> tuple[dict, pd.DataFrame, list[str]]:
    """Compare computed points with Sleeper's players_points for rostered players.

    Returns (summary, mismatch rows, warnings). Raises ScoringValidationError
    if any final week disagrees. Live weeks only warn (stats and matchups are
    fetched at slightly different moments while games are being played).
    """
    j = roster_players[["week", "team_id", "player_id", "points"]].merge(
        computed.rename(columns={"points": "computed"}), on=["week", "player_id"], how="left")
    j["computed"] = j.computed.fillna(0.0)   # no stat line = bye/inactive = 0
    j["diff"] = (j.computed - j.points).round(4)
    bad = j[j["diff"].abs() > tol]
    summary = {
        "checked": int(len(j)), "nonzero_checked": int((j.points != 0).sum()),
        "mismatches": int(len(bad)), "max_abs_diff": float(j["diff"].abs().max() if len(j) else 0.0),
        "weeks_checked": sorted(int(w) for w in j.week.unique()),
    }
    warnings = []
    final_bad = bad[bad.week.isin(final_weeks)]
    if len(final_bad):
        sample = final_bad.reindex(final_bad["diff"].abs().sort_values(ascending=False).index).head(10)
        raise ScoringValidationError(
            f"Scoring engine disagrees with Sleeper on {len(final_bad)} final player-weeks "
            f"(of {summary['checked']} checked). The scoring_settings mapping is wrong. Worst:\n"
            + sample.to_string(index=False))
    if len(bad):
        warnings.append(f"Scoring engine differs from Sleeper on {len(bad)} player-weeks in live "
                        f"week(s) {sorted(bad.week.unique().tolist())}; expected while games are in progress.")
    return summary, bad, warnings
