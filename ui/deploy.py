"""Settings for running the app as a website (e.g. Streamlit Community Cloud).

Read from Streamlit "secrets" (the Secrets box in the app's settings on
share.streamlit.io, or .streamlit/secrets.toml locally, which is gitignored).
With no secrets the app behaves as a local tool: any league can be pulled.

Example secrets (TOML):

    public_mode = true      # never use ESPN login cookies; hide cache-bypass option
    refresh_hours = 6       # re-pull auto leagues when the data is older than this

    [[leagues]]             # one block per league the site offers
    platform = "sleeper"
    league = "davidt0ng"    # league id, or a Sleeper username
    season = "2026"
    auto_pull = true        # pull it automatically when someone opens the site

    [[leagues]]
    platform = "espn"
    league = "1109483735"
    season = "2026"
    auto_pull = false       # offered in the "Pull data" list, pulled on request

If ``leagues`` is set, "Pull data" offers only those leagues (no free text),
unless ``allow_any_league = true``.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field

import streamlit as st


@dataclass(frozen=True)
class LeagueSpec:
    platform: str
    league: str
    season: str
    auto_pull: bool = False

    @property
    def key(self) -> str:
        return f"{self.platform}:{self.league}:{self.season}"


@dataclass
class DeploySettings:
    leagues: list[LeagueSpec] = field(default_factory=list)
    allow_any_league: bool = True
    public_mode: bool = False
    refresh_hours: float = 6.0

    @property
    def auto_leagues(self) -> list[LeagueSpec]:
        return [l for l in self.leagues if l.auto_pull]


def _secrets() -> dict:
    try:
        return dict(st.secrets)
    except Exception:  # noqa: BLE001 - no secrets file: local mode
        return {}


def load() -> DeploySettings:
    s = _secrets()
    leagues = [LeagueSpec(str(l["platform"]).lower(), str(l["league"]), str(l.get("season", "2026")),
                          bool(l.get("auto_pull", False))) for l in s.get("leagues", [])]
    out = DeploySettings(leagues=leagues,
                         allow_any_league=bool(s.get("allow_any_league", not leagues)),
                         public_mode=bool(s.get("public_mode", False)),
                         refresh_hours=float(s.get("refresh_hours", 6)))
    if out.public_mode:
        os.environ["FT_PUBLIC_MODE"] = "1"   # read by the ESPN client: no cookies
    return out


@st.cache_resource
def _ingest_lock() -> threading.Lock:
    """One ingest at a time per server, so simultaneous visitors don't write the same files."""
    return threading.Lock()


def run_ingest(spec: LeagueSpec, refresh: bool = False):
    import config
    from ingest import ingest
    with _ingest_lock():
        return ingest(config.Config(platform=spec.platform, league=spec.league, season=spec.season),
                      refresh=refresh)


def auto_pull(settings: DeploySettings) -> list[str]:
    """Pull every auto_pull league at most once per ``refresh_hours`` per server.

    Returns error messages (an outage at one API must not take the site down).
    """
    errors = []
    for spec in settings.auto_leagues:
        try:
            _cached_pull(spec, int(settings.refresh_hours * 3600))
        except Exception as e:  # noqa: BLE001
            errors.append(f"Couldn't refresh {spec.key}: {e}")
    return errors


@st.cache_data(show_spinner="Pulling league data (first visit after the site wakes up: about 20–60 seconds)…",
               ttl=None)
def _pull_once(spec: LeagueSpec, bucket: int) -> str:
    return run_ingest(spec).ref.label


def _cached_pull(spec: LeagueSpec, ttl_s: int) -> str:
    import time
    bucket = int(time.time() // max(ttl_s, 60))   # new bucket every refresh period -> one re-pull
    return _pull_once(spec, bucket)
