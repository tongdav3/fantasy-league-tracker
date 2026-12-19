"""Pulling helpers: progress messages and plain-language errors."""
import threading
import time

import pytest

from ui.deploy import pull_with_progress

SLOW = "Taking longer than usual. ESPN can take up to two minutes the first time."


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, dt):
        self.t += dt
        time.sleep(0.001)


def run(fn, platform="Sleeper"):
    clock, shown = FakeClock(), []
    out = pull_with_progress(lambda: fn(clock), platform, shown.append, clock=clock, sleep=clock.sleep, poll=1.0)
    return out, shown


def test_fast_pull_returns_result_without_messages():
    assert run(lambda c: "label") == ("label", [])


def test_slow_pull_shows_30s_message():
    def fn(c):
        while c.t < 45:
            time.sleep(0.0005)
        return "label"
    assert run(fn) == ("label", [SLOW])


def test_stuck_pull_gives_up_at_120s():
    never = threading.Event()
    out, shown = run(lambda c: never.wait(5))
    never.set()
    assert out is None and shown[-1] == "Sleeper hasn't answered after two minutes."


def test_pull_error_is_raised():
    def fn(c):
        raise RuntimeError("boom")
    with pytest.raises(RuntimeError, match="boom"):
        run(fn)


# ---------------------------------------------------------------- opening errors
from platforms.espn.client import EspnAccessError, EspnLeagueIdError, EspnSeasonError
from platforms.sleeper.adapter import LeagueNotFound, SeveralLeagues
from ui.deploy import LeagueSpec, friendly_error

SL = LeagueSpec("sleeper", "davidtong", "2026")
ES = LeagueSpec("espn", "123", "2026")


def test_friendly_sleeper_not_found():
    assert friendly_error(LeagueNotFound("davidtong", "2026"), SL, True) == (
        'We couldn\'t find a Sleeper user or league called "davidtong" in 2026. Check the spelling, or paste the '
        "league ID from your league's web address (sleeper.com/leagues/⟨ID⟩).")


def test_friendly_several_leagues_text():
    e = SeveralLeagues("davidt0ng", "2026", [{"league_id": "11", "name": "Yards of Fun", "teams": 16},
                                              {"league_id": "22", "name": "Work League", "teams": 12}])
    assert friendly_error(e, SL, True) == ("davidt0ng is in 2 Sleeper leagues in 2026. Enter the ID of the one you "
                                           "want: Yards of Fun · 11, Work League · 22")


def test_friendly_espn_private_public_mode():
    msg = friendly_error(EspnAccessError("refused", status=403), ES, True)
    assert msg == ("ESPN league 123 is private. This site can open public ESPN leagues only. A league manager can "
                   "make it public in ESPN's league settings.")
    assert "ESPN_S2" not in msg


def test_friendly_espn_private_owner_mode_keeps_detail():
    assert "ESPN_S2" in friendly_error(EspnAccessError("set ESPN_S2 and ESPN_SWID", status=403), ES, False)


def test_friendly_espn_not_found():
    assert friendly_error(EspnAccessError("missing", status=404), ES, True) == (
        "We couldn't find ESPN league 123 for 2026. Check the number after leagueId= in your league's web address, "
        "and the season.")


def test_friendly_espn_text_id():
    assert friendly_error(EspnLeagueIdError("x"), LeagueSpec("espn", "abc", "2026"), True) == (
        "ESPN league IDs are numbers: copy the number after leagueId= in your league's web address.")


def test_friendly_espn_before_2018():
    assert friendly_error(EspnSeasonError("x"), LeagueSpec("espn", "123", "2016"), True) == (
        "ESPN seasons before 2018 can't be opened here. Pick 2018 or later.")


def test_friendly_unknown_error():
    assert friendly_error(RuntimeError("socket"), SL, True) == (
        "Sleeper didn't respond. Your leagues are still saved in this page's address; try again in a minute.")


def test_ingest_lock_is_per_platform():
    from ui.deploy import _ingest_lock
    assert _ingest_lock("sleeper") is _ingest_lock("sleeper")
    assert _ingest_lock("sleeper") is not _ingest_lock("espn")
