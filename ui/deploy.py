"""Website settings and per-visitor league access.

Privacy model
- Nobody sees a league they didn't open. The server keeps a shared data cache,
  but a visitor's league list holds only the leagues opened in that browser.
- "Remember on this device": the page URL carries the visitor's leagues
  (``?l=...``). Bookmarking it (or reloading) brings them back on that
  device; nothing is stored about the visitor on the server. Anyone given
  that link can open the same leagues, like a share link.
- Owner sign-in (optional): if ``owner_password`` is set in the secrets, the
  owner can sign in to get their saved leagues (the ``[[leagues]]`` blocks)
  pulled and listed automatically. Other visitors never see them.
- League data itself is public on Sleeper and in public ESPN leagues: anyone
  who knows a username or league id can open it here or on the platform.

Secrets (Streamlit "Secrets" box, or .streamlit/secrets.toml locally, gitignored):

    public_mode = true          # never use ESPN login cookies; hide the cache-bypass option
    refresh_hours = 6           # re-pull an open league when its data is older than this
    owner_password = "..."      # optional: enables "Owner sign-in"

    [[leagues]]                 # the owner's saved leagues (only after sign-in)
    platform = "sleeper"
    league = "davidt0ng"        # league id, or a Sleeper username
    season = "2026"

With no secrets the app is a local tool: no sign-in, any league can be opened.
"""
from __future__ import annotations

import hmac
import os
import threading
import time
from dataclasses import dataclass, field

import streamlit as st

import config
from core import store
from core.store import LeagueRef


@dataclass(frozen=True)
class LeagueSpec:
    platform: str
    league: str
    season: str

    @property
    def key(self) -> str:
        return f"{self.platform}:{self.league}:{self.season}"


@dataclass
class DeploySettings:
    owner_leagues: list[LeagueSpec] = field(default_factory=list)
    owner_password: str | None = None
    public_mode: bool = False
    refresh_hours: float = 6.0


def _secrets() -> dict:
    try:
        return dict(st.secrets)
    except Exception:  # noqa: BLE001 - no secrets file: local mode
        return {}


def load() -> DeploySettings:
    s = _secrets()
    out = DeploySettings(
        owner_leagues=[LeagueSpec(str(l["platform"]).lower(), str(l["league"]), str(l.get("season", "2026")))
                       for l in s.get("leagues", [])],
        owner_password=str(s["owner_password"]) if s.get("owner_password") else None,
        public_mode=bool(s.get("public_mode", False)),
        refresh_hours=float(s.get("refresh_hours", 6)))
    if out.public_mode:
        os.environ["FT_PUBLIC_MODE"] = "1"   # read by the ESPN client: no cookies
    return out


def check_password(settings: DeploySettings, attempt: str) -> bool:
    return bool(settings.owner_password) and hmac.compare_digest(attempt.encode(), settings.owner_password.encode())


# ----------------------------------------------------------------------------
# Pulling data (shared server cache, one pull at a time)
# ----------------------------------------------------------------------------
@st.cache_resource
def _ingest_lock() -> threading.Lock:
    return threading.Lock()


def run_ingest(spec: LeagueSpec, refresh: bool = False):
    from ingest import ingest
    with _ingest_lock():
        return ingest(config.Config(platform=spec.platform, league=spec.league, season=spec.season),
                      refresh=refresh)


@st.cache_data(show_spinner="Pulling league data (about 20–60 seconds the first time)…", ttl=None)
def _pull_once(spec: LeagueSpec, bucket: int) -> str:
    return run_ingest(spec).ref.label


def ensure_fresh(spec: LeagueSpec, settings: DeploySettings) -> str:
    """Pull a league if it isn't on the server or is older than refresh_hours; return its ref label.

    Re-pulls happen at most once per refresh period per server (cached by time bucket).
    """
    bucket = int(time.time() // max(int(settings.refresh_hours * 3600), 60))
    return _pull_once(spec, bucket)


def ref_from_label(label: str) -> LeagueRef | None:
    try:
        platform, lid, season = label.split(":")
        return LeagueRef(platform, lid, season)
    except ValueError:
        return None


def is_stored(ref: LeagueRef) -> bool:
    return (store.league_dir(config.Config(), ref) / "meta.json").exists()
