"""ESPN fantasy football API client.

The whole ESPN fantasy API is undocumented. Everything goes through this
module so a shape change surfaces in one place.

Public leagues need no credentials. Private leagues need the browser cookies
``espn_s2`` and ``SWID``, read from the ESPN_S2 / ESPN_SWID environment
variables or .secrets/espn.json ({"espn_s2": "...", "SWID": "{...}"}). Cookies
are sent with requests only; they are never cached, logged or stored in meta.
"""
from __future__ import annotations

import json
import os
from typing import Any

import config
from core.http import CachedHttp, HttpError

P = "espn"  # cache key prefix

# Bulky fields we never use (ESPN player objects are ~10 KB, mostly these).
DROP_KEYS = {"rankings", "outlooks", "seasonOutlook", "draftRanksByRankType", "positionAgainstOpponent",
             "notificationSettings", "cumulativeScore", "ratings", "rosterForCurrentScoringPeriod",
             "rosterForMatchupPeriod", "rosterForMatchupPeriodDelayed", "valuesByStat", "logo",
             "currentSimulationResults", "waiverProcessStatus", "keeperValue", "keeperValueFuture"}


class EspnAccessError(RuntimeError):
    """ESPN refused (status 401/403: private league) or didn't find (404) the league."""
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class EspnLeagueIdError(ValueError):
    """The league given isn't a numeric ESPN league id."""


class EspnSeasonError(ValueError):
    """Seasons before 2018 use an endpoint this app doesn't support."""


def _trim(obj: Any, week: int | None = None) -> Any:
    """Drop bulky keys; for weekly views keep only that week's stat lines."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in DROP_KEYS:
                continue
            if k == "stats" and isinstance(v, list) and week is not None:
                v = [s for s in v if isinstance(s, dict) and s.get("scoringPeriodId") == week]
            out[k] = _trim(v, week)
        return out
    if isinstance(obj, list):
        return [_trim(x, week) for x in obj]
    return obj


def load_cookies() -> dict | None:
    if os.environ.get("FT_PUBLIC_MODE") == "1":
        return None  # public website: never use anyone's ESPN login
    s2, swid = os.environ.get("ESPN_S2"), os.environ.get("ESPN_SWID")
    f = config.SECRETS_DIR / "espn.json"
    if not (s2 and swid) and f.exists():
        d = json.loads(f.read_text())
        s2, swid = d.get("espn_s2"), d.get("SWID")
    return {"espn_s2": s2, "SWID": swid} if s2 and swid else None


class EspnClient:
    def __init__(self, http: CachedHttp):
        self.http = http
        self.cookies = load_cookies()

    def _league_url(self, lid: str, season: str) -> str:
        if int(season) < 2018:
            raise EspnSeasonError("ESPN seasons before 2018 use a different (leagueHistory) endpoint; not supported.")
        return f"{config.ESPN_BASE}/seasons/{season}/segments/0/leagues/{lid}"

    def _get(self, url, key, *, ttl=None, final=False, params=None, headers=None, transform=None):
        try:
            return self.http.get_json(url, f"{P}/{key}", ttl=ttl, final=final, params=params,
                                      headers=headers, cookies=self.cookies, transform=transform)
        except HttpError as e:
            if e.status in (401, 403):
                raise EspnAccessError(
                    "ESPN refused access: the league is private. Set ESPN_S2 and ESPN_SWID "
                    "(cookies from a logged-in browser) or create .secrets/espn.json.", status=e.status) from e
            if e.status == 404:
                raise EspnAccessError(f"ESPN league not found ({url}). Check the league id and season.",
                                      status=404) from e
            raise

    # --- global ---
    def game_state(self):
        """{'currentSeasonId': 2026, 'currentSeason': {'currentScoringPeriod': {'id': 15}}, ...}"""
        return self._get(config.ESPN_BASE, "global/game_state", ttl=config.TTL_STATE)

    def player_universe(self, season: str):
        url = f"{config.ESPN_BASE}/seasons/{season}/players"
        hdr = {"X-Fantasy-Filter": json.dumps({"filterActive": {"value": True}})}
        return self._get(url, f"global/players_{season}", ttl=config.TTL_PLAYERS,
                         params={"scoringPeriodId": 0, "view": "players_wl"}, headers=hdr,
                         transform=_trim)

    # --- league ---
    def league(self, lid: str, season: str):
        views = ["mSettings", "mTeam", "mMatchup", "mStatus", "mStandings"]
        return self._get(self._league_url(lid, season), f"league/{lid}/{season}/league",
                         ttl=config.TTL_LEAGUE_META, params=[("view", v) for v in views], transform=_trim)

    def roster_week(self, lid: str, season: str, week: int, final: bool):
        return self._get(self._league_url(lid, season), f"league/{lid}/{season}/roster/w{week:02d}",
                         ttl=config.TTL_LIVE_WEEK, final=final,
                         params={"view": "mRoster", "scoringPeriodId": week},
                         transform=lambda d: _trim(d, week))

    def transactions(self, lid: str, season: str, week: int, final: bool):
        return self._get(self._league_url(lid, season), f"league/{lid}/{season}/transactions/w{week:02d}",
                         ttl=config.TTL_LIVE_WEEK, final=final,
                         params={"view": "mTransactions2", "scoringPeriodId": week}, transform=_trim)

    def draft(self, lid: str, season: str, final: bool):
        return self._get(self._league_url(lid, season), f"league/{lid}/{season}/draft",
                         ttl=config.TTL_LEAGUE_META, final=final, params={"view": "mDraftDetail"},
                         transform=_trim)

    def player_pool_week(self, lid: str, season: str, week: int, final: bool) -> list[dict]:
        """Actual + projected league-scored points for the league's player pool
        in one week: the top ESPN_PLAYER_POOL_SIZE players by % owned (covers
        every rostered player and the best free agents)."""
        out: list[dict] = []
        for offset in range(0, config.ESPN_PLAYER_POOL_SIZE, config.ESPN_PAGE_SIZE):
            flt = {"players": {
                "limit": config.ESPN_PAGE_SIZE, "offset": offset,
                "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
                "filterStatsForCurrentSeasonScoringPeriodId": {"value": [week]},
                "filterRanksForScoringPeriodIds": {"value": [week]},
                "filterRanksForRankTypes": {"value": ["PPR"]},
            }}
            data = self._get(self._league_url(lid, season),
                             f"league/{lid}/{season}/pool/w{week:02d}_o{offset}",
                             ttl=config.TTL_LIVE_WEEK, final=final,
                             params={"view": "kona_player_info", "scoringPeriodId": week},
                             headers={"X-Fantasy-Filter": json.dumps(flt)},
                             transform=lambda d: _trim(d, week))
            batch = (data or {}).get("players") or []
            out.extend(batch)
            if len(batch) < config.ESPN_PAGE_SIZE:
                break
        return out

    def draft_ranks(self, lid: str, season: str, rank_type: str = "PPR") -> list[dict]:
        """ESPN's pre-season draft rankings (the default draft board) for the top players.

        Used as the ADP stand-in: ESPN's ownership.averageDraftPosition is not
        populated in this data. Fetched once (final).
        """
        out: list[dict] = []
        for offset in range(0, config.ESPN_PLAYER_POOL_SIZE, config.ESPN_PAGE_SIZE):
            flt = {"players": {"limit": config.ESPN_PAGE_SIZE, "offset": offset,
                               "sortDraftRanks": {"sortPriority": 1, "sortAsc": True, "value": rank_type}}}
            keep = lambda d: {"players": [{"id": w.get("id"), "player": {  # noqa: E731
                "fullName": (w.get("player") or {}).get("fullName"),
                "draftRanksByRankType": (w.get("player") or {}).get("draftRanksByRankType")}}
                for w in (d or {}).get("players") or []]}
            data = self._get(self._league_url(lid, season),
                             f"league/{lid}/{season}/draft_ranks_{rank_type}_o{offset}", final=True,
                             params={"view": "kona_player_info", "scoringPeriodId": 0},
                             headers={"X-Fantasy-Filter": json.dumps(flt)}, transform=keep)
            batch = (data or {}).get("players") or []
            out.extend(batch)
            if len(batch) < config.ESPN_PAGE_SIZE:
                break
        return out
