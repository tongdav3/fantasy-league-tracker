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
def _ingest_lock(platform: str) -> threading.Lock:
    """One pull at a time per platform: a slow ESPN pull never holds up a Sleeper one."""
    return threading.Lock()


def run_ingest(spec: LeagueSpec, refresh: bool = False):
    from ingest import ingest
    with _ingest_lock(spec.platform):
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


# ----------------------------------------------------------------------------
# Slow pulls: say so at 30 s, stop waiting at 120 s
# ----------------------------------------------------------------------------
SLOW_AFTER_S = 30
GIVE_UP_AFTER_S = 120


def pull_with_progress(fn, platform: str, show, *, clock=time.monotonic, sleep=time.sleep, poll: float = 0.5):
    """Run fn() in a thread. show() gets the copy deck's slow-pull messages. Returns fn's result, or None
    after two minutes (the thread keeps running; the ingest lock stops a parallel pull of the same league).
    fn's exception is re-raised if it fails first."""
    box: dict = {}

    def target():
        try:
            box["result"] = fn()
        except BaseException as e:  # noqa: BLE001 - handed back to the caller
            box["error"] = e

    worker = threading.Thread(target=target, daemon=True)
    try:   # let Streamlit calls inside fn (cache spinners) reach this session
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
        if get_script_run_ctx() is not None:
            add_script_run_ctx(worker, get_script_run_ctx())
    except Exception:  # noqa: BLE001 - outside Streamlit
        pass
    start, slow_shown = clock(), False
    worker.start()
    while worker.is_alive():
        elapsed = clock() - start
        if elapsed >= GIVE_UP_AFTER_S:
            show(f"{platform} hasn't answered after two minutes.")
            return None
        if elapsed >= SLOW_AFTER_S and not slow_shown:
            show("Taking longer than usual. ESPN can take up to two minutes the first time.")
            slow_shown = True
        sleep(poll)
    if "error" in box:
        raise box["error"]
    return box.get("result")


# ----------------------------------------------------------------------------
# Opening errors, in the copy deck's words
# ----------------------------------------------------------------------------
PLATFORM_NAMES = {"sleeper": "Sleeper", "espn": "ESPN"}


def friendly_error(exc: Exception, spec: "LeagueSpec", public_mode: bool) -> str:
    """What a visitor reads when a league can't be opened. Public mode never mentions ESPN cookies."""
    from platforms.espn.client import EspnAccessError, EspnLeagueIdError, EspnSeasonError
    from platforms.sleeper.adapter import LeagueNotFound, SeveralLeagues
    if isinstance(exc, LeagueNotFound):
        return (f'We couldn\'t find a Sleeper user or league called "{exc.league}" in {exc.season}. Check the '
                "spelling, or paste the league ID from your league's web address (sleeper.com/leagues/⟨ID⟩).")
    if isinstance(exc, SeveralLeagues):
        listing = ", ".join(f"{l['name']} · {l['league_id']}" for l in exc.leagues)
        return (f"{exc.user} is in {len(exc.leagues)} Sleeper leagues in {exc.season}. "
                f"Enter the ID of the one you want: {listing}")
    if isinstance(exc, EspnAccessError) and exc.status in (401, 403):
        if not public_mode:
            return str(exc)
        return (f"ESPN league {spec.league} is private. This site can open public ESPN leagues only. "
                "A league manager can make it public in ESPN's league settings.")
    if isinstance(exc, EspnAccessError) and exc.status == 404:
        return (f"We couldn't find ESPN league {spec.league} for {spec.season}. Check the number after leagueId= "
                "in your league's web address, and the season.")
    if isinstance(exc, EspnLeagueIdError):
        return "ESPN league IDs are numbers: copy the number after leagueId= in your league's web address."
    if isinstance(exc, EspnSeasonError):
        return "ESPN seasons before 2018 can't be opened here. Pick 2018 or later."
    return (f"{PLATFORM_NAMES.get(spec.platform, spec.platform)} didn't respond. "
            "Your leagues are still saved in this page's address; try again in a minute.")
