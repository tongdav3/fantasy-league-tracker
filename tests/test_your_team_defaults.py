"""Every in-page picker and chart highlight starts on the visitor's team (review 2026-12-20, major #1)."""
import pytest
from streamlit.testing.v1 import AppTest

from tests.test_app_smoke import LEAGUES, _render_page
from ui.tables import team_index

SLEEPER = next((l["ref"].label for l in LEAGUES if l["ref"].platform == "sleeper"), None)
needs = pytest.mark.skipif(SLEEPER is None, reason="no ingested Sleeper league")
ME = "davidt0ng"


def test_team_index_finds_my_team_or_falls_back():
    assert team_index(["All teams", "a", "b"], "b") == 2
    assert team_index(["a", "b"], "z", fallback=1) == 1
    assert team_index(["a", "b"], None) == 0


def _run(page, me=ME):
    at = AppTest.from_function(_render_page, args=(SLEEPER, page), default_timeout=180)
    at.session_state["fl_table_team"] = me
    at.run()
    assert not at.exception
    return at


def _select(at, key):
    return next(s for s in at.selectbox if s.key == key)


@needs
def test_draft_team_profile_opens_on_my_team():
    assert _select(_run("draft"), "draft_team").value == ME


@needs
def test_lineup_pickers_open_on_my_team():
    at = _run("lineups")
    assert _select(at, "insp_team").value == ME
    assert _select(at, "players_team").value == ME
    assert _select(at, "regret_team").value == ME


@needs
def test_trade_pickers_open_on_my_team():
    at = _run("moves")
    pick = _select(at, "trade_pick")
    assert ME in pick.format_func(pick.value)
    assert _select(at, "finder_team").value == ME


@needs
def test_chart_highlights_include_my_team():
    for page in ("scores", "odds"):
        at = _run(page)
        assert any(ME in (m.value or []) for m in at.multiselect), page


@needs
def test_without_a_team_the_defaults_are_unchanged():
    s = _select(_run("draft", me=None), "draft_team")
    assert s.value == s.options[0]                          # today's default: the first team in the list
