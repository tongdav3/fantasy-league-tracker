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
