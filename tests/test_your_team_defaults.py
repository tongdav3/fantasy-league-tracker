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


@needs
def test_home_link_opens_the_lineup_inspector_on_that_team_and_week():
    at = AppTest.from_function(_render_page, args=(SLEEPER, "lineups"), default_timeout=180)
    at.query_params["lineups_tab"] = "Lineup inspector"
    at.query_params["insp_team"] = "ayuayu"
    at.query_params["insp_week"] = "12"
    at.run()
    assert not at.exception
    assert _select(at, "insp_team").value == "ayuayu" and _select(at, "insp_week").value == 12
    assert next(t for t in at.tabs if t.label == "Lineup inspector")


@needs
def test_a_stale_link_falls_back_quietly():
    at = AppTest.from_function(_render_page, args=(SLEEPER, "lineups"), default_timeout=180)
    at.query_params["insp_team"] = "no such team"
    at.query_params["insp_week"] = "99"
    at.run()
    assert not at.exception


# ---- Sparklines on the main tables (design review bigger idea 3; 2026-12-20)
def _columns(at):
    return [list(d.value.columns) for d in at.dataframe]


@needs
def test_standings_all_columns_has_weekly_scores():
    at = _run("scores")
    next(t for t in at.toggle if t.key == "standings_all").set_value(True).run()
    assert any("Weekly scores" in c for c in _columns(at))
    assert any("Elo by week" in c for c in _columns(at))      # power rankings: always shown


@needs
def test_playoff_odds_shows_the_odds_trend():
    assert any("Odds by week" in c for c in _columns(_run("odds")))


@needs
def test_championship_odds_shows_your_path():
    at = _run("odds")
    assert any(h.value == "Your path to the title" for h in at.subheader)
    md = " ".join(m.value for m in at.markdown)
    assert "**Semifinal**" in md or "**Quarterfinal**" in md or "**Title game**" in md or "out of the title race" in md


@needs
def test_your_margin_only_where_every_row_is_yours():
    """Streamlit prints "None" in an empty number cell, so Your margin appears only under Only my trades."""
    at = _run("moves")
    cols = _columns(at)
    assert any("Margin" in c for c in cols) and not any("Your margin" in c for c in cols)
    next(c for c in at.checkbox if c.key == "trades_mine").check().run()
    t = next(d.value for d in at.dataframe if "Your margin" in d.value.columns)
    assert len(t) and t["Your margin"].notna().sum() == t["Winner"].ne("Picks or FAAB only: not scored").sum()
