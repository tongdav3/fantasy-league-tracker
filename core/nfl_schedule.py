"""NFL kickoff times, used to count only games played after a trade.

Primary source: ESPN's public pro-team schedule (no league or login needed),
which has exact kickoff times for every game. It is NFL data, not ESPN league
data, so it is used for Sleeper leagues too. Fallback: Sleeper's schedule,
which only has game dates; kickoffs are then set to 13:00 US Eastern on that
date and flagged approximate.

Team abbreviations are normalized to one vocabulary (Sleeper's, e.g. WAS).
"""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd

import config
from core.http import CachedHttp

import logging

logger = logging.getLogger(__name__)

COLUMNS = ["week", "team", "kickoff_ms", "source", "opponent", "home", "time_known"]
ALIASES = {"WSH": "WAS", "LA": "LAR", "JAC": "JAX", "OAK": "LV", "SD": "LAC"}
ESPN_TEAMS = {1: "ATL", 2: "BUF", 3: "CHI", 4: "CIN", 5: "CLE", 6: "DAL", 7: "DEN", 8: "DET", 9: "GB",
              10: "TEN", 11: "IND", 12: "KC", 13: "LV", 14: "LAR", 15: "MIA", 16: "MIN", 17: "NE", 18: "NO",
              19: "NYG", 20: "NYJ", 21: "PHI", 22: "ARI", 23: "PIT", 24: "LAC", 25: "SF", 26: "SEA", 27: "TB",
              28: "WSH", 29: "CAR", 30: "JAX", 33: "BAL", 34: "HOU"}


def canon_team(abbr: str | None) -> str | None:
    if not abbr:
        return None
    a = str(abbr).upper()
    return ALIASES.get(a, a)


def _from_espn(data: dict) -> pd.DataFrame:
    rows = []
    for t in (data.get("settings") or {}).get("proTeams") or []:
        team = canon_team(ESPN_TEAMS.get(t.get("id"), t.get("abbrev")))
        for wk, games in (t.get("proGamesByScoringPeriod") or {}).items():
            for g in games or []:
                home = g.get("homeProTeamId") == t.get("id")
                opp_id = g.get("awayProTeamId") if home else g.get("homeProTeamId")
                rows.append({"week": int(wk), "team": team, "kickoff_ms": int(g["date"]), "source": "espn",
                             "opponent": canon_team(ESPN_TEAMS.get(opp_id)), "home": home,
                             "time_known": not g.get("startTimeTBD", False)})
    return pd.DataFrame(rows, columns=COLUMNS)


def _from_sleeper(games: list[dict]) -> pd.DataFrame:
    et = ZoneInfo("America/New_York")
    rows = []
    for g in games or []:
        d = dt.date.fromisoformat(g["date"])
        ko = int(dt.datetime(d.year, d.month, d.day, 13, 0, tzinfo=et).timestamp() * 1000)
        for side, other in (("home", "away"), ("away", "home")):
            rows.append({"week": int(g["week"]), "team": canon_team(g[side]), "kickoff_ms": ko,
                         "source": "sleeper_date_only", "opponent": canon_team(g[other]), "home": side == "home",
                         "time_known": False})
    return pd.DataFrame(rows, columns=COLUMNS)


def load(season: str, cfg: config.Config | None = None) -> tuple[pd.DataFrame, list[str]]:
    """(week, team, kickoff_ms, source) for the regular season, plus warnings."""
    cfg = cfg or config.Config()
    warnings: list[str] = []
    try:
        http = CachedHttp(cfg.cache_dir, config.RATE_LIMITS_PER_MINUTE["espn"])
        data = http.get_json(f"{config.ESPN_BASE}/seasons/{season}", f"espn/global/pro_schedule_{season}",
                             ttl=config.TTL_PLAYERS, params={"view": "proTeamSchedules_wl"})
        df = _from_espn(data)
        if len(df):
            return df.drop_duplicates(["week", "team"]).reset_index(drop=True), warnings
        warnings.append("ESPN NFL schedule was empty.")
    except Exception as e:  # noqa: BLE001 - fall back below
        logger.warning("ESPN NFL schedule unavailable", exc_info=True)
        warnings.append("ESPN's NFL schedule is unavailable right now.")
    try:
        http = CachedHttp(cfg.cache_dir, config.RATE_LIMITS_PER_MINUTE["sleeper"])
        games = http.get_json(f"https://api.sleeper.app/schedule/nfl/regular/{season}",
                              f"sleeper/global/schedule_{season}", ttl=config.TTL_PLAYERS)
        warnings.append("Using Sleeper's NFL schedule (dates only): kickoffs assumed 1pm ET, so trades made on "
                        "a game day may be placed on the wrong side of a game.")
        return _from_sleeper(games).drop_duplicates(["week", "team"]).reset_index(drop=True), warnings
    except Exception as e:  # noqa: BLE001
        logger.warning("No NFL schedule available", exc_info=True)
        warnings.append("No NFL schedule is available right now; trade windows count every game of the trade week.")
        return pd.DataFrame(columns=COLUMNS), warnings
