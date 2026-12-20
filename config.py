"""Project configuration.

Nothing league-specific is hardcoded: league format (team count, lineup slots,
scoring, playoff start) is always read from the platform's league settings.
The league is chosen at run time (CLI flags, the Streamlit sidebar, or the
FT_PLATFORM / FT_LEAGUE / FT_SEASON environment variables).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("FT_DATA_DIR", PROJECT_ROOT / "data"))
SECRETS_DIR = PROJECT_ROOT / ".secrets"  # gitignored; only for private ESPN leagues

# --- Run-time defaults (overridable) -----------------------------------------
DEFAULT_PLATFORM = os.environ.get("FT_PLATFORM", "sleeper")
DEFAULT_LEAGUE = os.environ.get("FT_LEAGUE", "")  # Sleeper: league_id or username; ESPN: league id
DEFAULT_SEASON = os.environ.get("FT_SEASON", "2026")

# The site's name: browser tab, welcome board, README. Change it here (and in the docs that name it).
APP_NAME = "FantasyEngine"

# --- HTTP -------------------------------------------------------------------
SLEEPER_BASE = "https://api.sleeper.app/v1"
ESPN_BASE = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
FANTASYCALC_BASE = "https://api.fantasycalc.com"
USER_AGENT = "personal-league-tracker/0.2"
# Sleeper asks for < 1000 req/min. ESPN publishes no limit; be gentle.
RATE_LIMITS_PER_MINUTE = {"sleeper": 240, "espn": 60, "fantasycalc": 30}
HTTP_TIMEOUT_S = 60
HTTP_RETRIES = 4

# --- Cache lifetimes (seconds) for data that is not final yet -----------------
TTL_STATE = 60 * 60            # NFL state / ESPN game state
TTL_LEAGUE_META = 6 * 60 * 60  # league settings, teams, rosters, drafts, brackets
TTL_PLAYERS = 24 * 60 * 60     # player universe maps: at most once a day
TTL_LIVE_WEEK = 15 * 60        # a week that is not final yet
TTL_FANTASYCALC = 24 * 60 * 60

# A week becomes final (never re-fetched) once the NFL is this many weeks past
# it: 1 week of grace for stat corrections.
FINAL_AFTER_WEEKS = 2
MAX_NFL_WEEK = 18

# ESPN has no "all players" dump in league scoring; we page the league's player
# pool sorted by % owned. This many players per week covers every rostered
# player plus the top free agents at each position (waiver baseline).
ESPN_PLAYER_POOL_SIZE = 500
ESPN_PAGE_SIZE = 250


@dataclass
class MetricParams:
    elo_k: float = 20.0
    elo_start: float = 1500.0
    close_game_margin: float = 10.0
    waiver_baseline_top_n: int = 5
    # Trade impact: share of the waiver-baseline projection credited to an empty-slot
    # fill. Projections ignore the injuries and byes a real fill-in would suffer.
    trade_fill_factor: float = 0.75


@dataclass
class FantasyCalcParams:
    is_dynasty: bool = False
    # Derived from league settings unless overridden here.
    num_qbs: int | None = None
    num_teams: int | None = None
    ppr: float | None = None


@dataclass
class Config:
    platform: str = DEFAULT_PLATFORM
    league: str = DEFAULT_LEAGUE
    season: str = DEFAULT_SEASON
    data_dir: Path = DATA_DIR
    metrics: MetricParams = field(default_factory=MetricParams)
    fantasycalc: FantasyCalcParams = field(default_factory=FantasyCalcParams)

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "raw"
