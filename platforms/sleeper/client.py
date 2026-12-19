"""Sleeper API client. Every Sleeper endpoint goes through here.

Documented endpoints live in ``SleeperClient``. The undocumented weekly stats
and projections endpoints are isolated in ``UndocumentedSleeper`` and raise
``UndocumentedEndpointError`` on any failure or shape change, so callers can
degrade gracefully.
"""
from __future__ import annotations

import config
from core.http import CachedHttp

P = "sleeper"  # cache key prefix


class SleeperClient:
    def __init__(self, http: CachedHttp):
        self.http = http
        self.base = config.SLEEPER_BASE

    def _get(self, path: str, key: str, ttl: float | None, final: bool = False):
        return self.http.get_json(f"{self.base}{path}", f"{P}/{key}", ttl=ttl, final=final)

    # --- global ---
    def state(self):
        return self._get("/state/nfl", "global/state_nfl", config.TTL_STATE)

    def players(self):
        return self._get("/players/nfl", "global/players_nfl", config.TTL_PLAYERS)

    def user(self, username_or_id: str):
        return self._get(f"/user/{username_or_id}", f"users/{username_or_id}", config.TTL_LEAGUE_META)

    def user_leagues(self, user_id: str, season: str):
        return self._get(f"/user/{user_id}/leagues/nfl/{season}", f"users/{user_id}_leagues_{season}",
                         config.TTL_LEAGUE_META)

    # --- league ---
    def league(self, lid: str):
        return self._get(f"/league/{lid}", f"league/{lid}/league", config.TTL_LEAGUE_META)

    def users(self, lid: str):
        return self._get(f"/league/{lid}/users", f"league/{lid}/users", config.TTL_LEAGUE_META)

    def rosters(self, lid: str):
        return self._get(f"/league/{lid}/rosters", f"league/{lid}/rosters", config.TTL_LEAGUE_META)

    def matchups(self, lid: str, week: int, final: bool):
        return self._get(f"/league/{lid}/matchups/{week}", f"league/{lid}/matchups/w{week:02d}",
                         config.TTL_LIVE_WEEK, final)

    def transactions(self, lid: str, week: int, final: bool):
        return self._get(f"/league/{lid}/transactions/{week}", f"league/{lid}/transactions/w{week:02d}",
                         config.TTL_LIVE_WEEK, final)

    def traded_picks(self, lid: str):
        return self._get(f"/league/{lid}/traded_picks", f"league/{lid}/traded_picks", config.TTL_LEAGUE_META)

    def drafts(self, lid: str):
        return self._get(f"/league/{lid}/drafts", f"league/{lid}/drafts", config.TTL_LEAGUE_META)

    def draft_picks(self, draft_id: str, final: bool):
        return self._get(f"/draft/{draft_id}/picks", f"drafts/{draft_id}_picks", config.TTL_LEAGUE_META, final)

    def bracket(self, lid: str, which: str):
        assert which in ("winners", "losers")
        return self._get(f"/league/{lid}/{which}_bracket", f"league/{lid}/{which}_bracket",
                         config.TTL_LEAGUE_META)


class UndocumentedEndpointError(RuntimeError):
    pass


class UndocumentedSleeper:
    """Weekly raw stats and projections. Undocumented: may break without notice.

    Uses the v1 per-week form, which returns {player_id: {stat: value}} for
    every player including kickers and team DEFs (keyed by team abbreviation).
    """

    def __init__(self, http: CachedHttp):
        self.http = http
        self.base = config.SLEEPER_BASE

    def _get(self, kind: str, season: str, week: int, season_type: str, final: bool):
        url = f"{self.base}/{kind}/nfl/{season_type}/{season}/{week}"
        key = f"{P}/global/{kind}/{season}/{season_type}/w{week:02d}"
        try:
            data = self.http.get_json(url, key, ttl=config.TTL_LIVE_WEEK, final=final)
        except Exception as e:  # noqa: BLE001 - deliberately broad: degrade gracefully
            raise UndocumentedEndpointError(f"{kind} week {week}: {e}") from e
        if not isinstance(data, dict) or (data and not isinstance(next(iter(data.values())), dict)):
            raise UndocumentedEndpointError(
                f"{kind} week {week}: unexpected shape {type(data).__name__}; the endpoint may have changed")
        return data

    def stats(self, season: str, week: int, final: bool, season_type: str = "regular"):
        return self._get("stats", season, week, season_type, final)

    def projections(self, season: str, week: int, final: bool, season_type: str = "regular"):
        return self._get("projections", season, week, season_type, final)
