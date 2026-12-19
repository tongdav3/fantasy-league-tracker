"""The canonical, platform-neutral data model.

Every platform adapter must produce these tables (column names below; extra
columns are allowed). Metrics read only these, never raw platform JSON, so a
metric written once works for Sleeper and ESPN alike.

Keys
  team_id    int     Sleeper roster_id / ESPN teamId. Stable within a season.
  manager_ids list   Sleeper user_ids / ESPN member GUIDs. Stable across seasons.
  player_id  str     Platform-native player id (Sleeper "4046", ESPN "3139477";
                     ESPN team defenses are negative, e.g. "-16001").
  week       int     NFL week (ESPN "scoring period").

Platform-specific extra tables are allowed, prefixed with the platform name
(e.g. sleeper_player_stats); only that platform's code may read them.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TABLES: dict[str, list[str]] = {
    # One row per team. wins/losses/ties/points are the platform's own standings.
    "teams": ["team_id", "manager_ids", "manager_names", "team_name",
              "wins", "losses", "ties", "points_for", "points_against"],
    # One row per team per week. matchup_id pairs opponents within a week
    # (null = no game). A playoff bye has a matchup_id with one team.
    # matchup_period differs from week only for multi-week ESPN matchups.
    "matchups": ["week", "matchup_period", "team_id", "matchup_id", "points", "is_final", "phase"],
    # One row per starting slot per team per week, in the league's slot order.
    # player_id null = empty slot.
    "lineups": ["week", "team_id", "slot_index", "slot", "player_id", "points"],
    # Every player on a team's roster that week (starters, bench, IR).
    "roster_players": ["week", "team_id", "player_id", "points", "is_starter", "slot"],
    # type: trade | waiver | free_agent | commissioner. status: complete | failed | canceled.
    "transactions": ["transaction_id", "week", "type", "status", "created", "team_ids", "waiver_bid"],
    # action: add | drop. For trades, add = received, drop = sent.
    "transaction_moves": ["transaction_id", "week", "type", "status", "created", "waiver_bid",
                          "player_id", "team_id", "action"],
    "transaction_picks": ["transaction_id", "week", "pick_season", "round",
                          "original_team_id", "from_team_id", "to_team_id"],
    "transaction_faab": ["transaction_id", "week", "from_team_id", "to_team_id", "amount"],
    "draft_picks": ["round", "pick_no", "draft_slot", "team_id", "player_id", "is_keeper", "amount"],
    # position is canonical (core.positions); eligible_positions is a list.
    "players": ["player_id", "full_name", "position", "eligible_positions", "nfl_team", "status",
                "sleeper_id", "espn_id"],
    # Actual and projected fantasy points in *league* scoring for every player
    # available (rostered or not). Sleeper: computed by the scoring engine from
    # raw stats; ESPN: ESPN's own league-scored totals. One row per player-week
    # with a stat line; no row = no game that week (bye, inactive, not in the
    # data). played=False marks a stat line for a player who did not play.
    "player_points": ["week", "player_id", "points", "played", "source"],
    "player_projections": ["week", "player_id", "projected_points", "source"],
    # NFL kickoff times (platform-neutral, see core/nfl_schedule.py). team uses
    # normalized abbreviations (WAS, LAR, JAX, LV, LAC).
    "nfl_schedule": ["week", "team", "kickoff_ms", "source"],
    # Full fantasy schedule incl. future weeks (pairings only, no points). Playoff
    # weeks appear once the platform has set their pairings.
    "schedule": ["week", "matchup_period", "team_id", "matchup_id", "phase"],
    # Pre-season average draft position (lower = earlier), from the platform.
    "player_adp": ["player_id", "adp", "source"],
    # Winners bracket. A slot is a known team, or the winner ("w") / loser ("l")
    # of an earlier game. place = the place the winner takes (1 = title game).
    "playoff_bracket": ["round", "game", "t1", "t2", "t1_from", "t1_from_game", "t2_from", "t2_from_game",
                        "winner", "loser", "place"],
}

# Tables a platform may legitimately leave empty this run (e.g. no stats yet).
OPTIONAL_TABLES = {"player_points", "player_projections", "transaction_picks", "transaction_faab", "nfl_schedule",
                   "playoff_bracket", "player_adp",
                   "draft_picks"}

META_KEYS = [
    "platform", "league_id", "season", "name", "status", "num_teams",
    "roster_slots",        # canonical slot names incl. BN/IR, league order
    "starter_slots",       # canonical starting slots, league order
    "slot_eligibility",    # {slot: [positions]}
    "playoff_week_start", "regular_season_weeks", "weeks_with_matchups",
    "final_through_week", "current_week",
    "uses_faab", "faab_budget", "trade_deadline", "is_redraft",
    "ppr",                 # points per reception (for FantasyCalc)
    "num_qbs",             # 1 or 2 (superflex/2QB), for FantasyCalc
    "scoring_settings",    # raw platform scoring, informational
    "previous_league_id",
    "playoff_teams",       # number of playoff teams
    "playoff_round_weeks", # NFL weeks per playoff round (1 or 2)
    "median_game",         # True if every week also adds a game vs the league median
    "num_divisions",
    "warnings", "ingested_at",
]


class SchemaError(ValueError):
    pass


def validate(tables: dict[str, pd.DataFrame], meta: dict) -> None:
    """Fail loudly if an adapter's output does not match the canonical model."""
    problems = []
    for name, cols in TABLES.items():
        df = tables.get(name)
        if df is None:
            problems.append(f"missing table {name}")
            continue
        missing = [c for c in cols if c not in df.columns]
        if missing:
            problems.append(f"{name}: missing columns {missing}")
        if df.empty and name not in OPTIONAL_TABLES:
            problems.append(f"{name}: empty")
    for name in tables:
        if name not in TABLES and not name.startswith(meta.get("platform", "?") + "_"):
            problems.append(f"unexpected table {name} (platform tables need a '{meta.get('platform')}_' prefix)")
    missing_meta = [k for k in META_KEYS if k not in meta]
    if missing_meta:
        problems.append(f"meta missing {missing_meta}")
    if problems:
        raise SchemaError("; ".join(problems))


@dataclass
class WeekWindow:
    start_week: int
    last_week: int           # last week that has (or may have) data
    final_through: int       # weeks <= this are final (stat corrections done)
    current_week: int | None
    regular_season_end: int  # last regular-season week

    def is_final(self, w: int) -> bool:
        return w <= self.final_through

    @property
    def weeks(self) -> list[int]:
        return list(range(self.start_week, self.last_week + 1))


def make_window(*, start_week: int, regular_season_end: int, season_over: bool,
                current_week: int | None, last_league_week: int, final_after: int) -> WeekWindow:
    """Shared finality rule: a week is final once the NFL is ``final_after``
    weeks past it, or the league season is over."""
    if season_over:
        return WeekWindow(start_week, last_league_week, last_league_week, None, regular_season_end)
    if not current_week:
        return WeekWindow(start_week, 0, 0, None, regular_season_end)
    last = min(current_week, last_league_week)
    return WeekWindow(start_week, last, current_week - final_after, current_week, regular_season_end)
