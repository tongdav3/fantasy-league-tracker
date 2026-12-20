"""Visitors never see a traceback. Uncaught errors are redacted by the config; a failing page or tab
shows one friendly line instead, and the full exception goes to the server log (Manage app → logs)."""
import logging
import tomllib

import pytest
from streamlit.testing.v1 import AppTest

import config
from core import store

FRIENDLY = ("Something went wrong showing this part of the page. The rest of the site still works. "
            "If it keeps happening, try reloading the page.")
SECRET = "secret detail 1234"
APP = str(config.PROJECT_ROOT / "app.py")
LEAGUES = store.list_ingested(config.Config())
ESPN = next((l["ref"] for l in LEAGUES if l["ref"].platform == "espn"), None)


def _shown(at) -> str:
    """Every piece of text the visitor could read on the page."""
    parts = [e.value for kind in ("markdown", "caption", "info", "warning", "error", "success", "title", "subheader")
             for e in getattr(at, kind)]
    return "\n".join(str(p) for p in parts)


def _assert_friendly(at) -> None:
    assert not at.exception, [e.value for e in at.exception]
    assert any(w.value == FRIENDLY for w in at.warning), [w.value for w in at.warning]
    assert SECRET not in _shown(at) and "Traceback" not in _shown(at)


def _logged(caplog) -> bool:
    return any(r.exc_info and SECRET in str(r.exc_info[1]) for r in caplog.records)


def _open_page(at: AppTest, url_path: str) -> AppTest:
    """Open an st.navigation page registered from a callable (AppTest.switch_page only opens files).
    Uses AppTest's page registry, which Streamlit 1.68 (pinned) fills after the first run."""
    at._page_hash = next(h for h, i in at._registered_pages.items() if i.get("url_pathname") == url_path)
    return at


def test_config_hides_error_details_from_the_browser():
    c = tomllib.loads((config.PROJECT_ROOT / ".streamlit" / "config.toml").read_text())
    assert c["client"]["showErrorDetails"] == "none"


def _page_module_raises() -> None:
    """Runs inside AppTest: a page module whose render raises, wrapped as app.py wraps every page."""
    import sys
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    import streamlit as st
    from ui.errors import guarded_page

    class Module:
        @staticmethod
        def render():
            st.title("League")
            raise RuntimeError("secret detail 1234")

    guarded_page(Module.render, "Test page")()


def test_page_that_raises_shows_friendly_message_and_logs(caplog):
    caplog.set_level(logging.ERROR)
    at = AppTest.from_function(_page_module_raises, default_timeout=60)
    at.run()
    _assert_friendly(at)
    assert _logged(caplog)


def _tab_raises() -> None:
    """Runs inside AppTest: the first of two tabs raises; the second still shows."""
    import sys
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    import streamlit as st
    from ui.errors import guarded

    tabs = st.tabs(["Broken", "Fine"])
    with tabs[0], guarded("Broken tab"):
        raise ValueError("secret detail 1234")
    with tabs[1], guarded("Fine tab"):
        st.markdown("The other tab still works.")


def test_one_failing_tab_leaves_the_others(caplog):
    caplog.set_level(logging.ERROR)
    at = AppTest.from_function(_tab_raises, default_timeout=60)
    at.run()
    _assert_friendly(at)
    assert [w.value for w in at.tabs[0].warning] == [FRIENDLY]
    assert any(m.value == "The other tab still works." for m in at.tabs[1].markdown)
    assert _logged(caplog)


def _accent_raises_on(monkeypatch, page: str) -> None:
    from ui import site
    real = site.page_accent

    def boom(p):
        if p == page:
            raise RuntimeError(SECRET)
        return real(p)
    monkeypatch.setattr(site, "page_accent", boom)


def test_home_that_raises_shows_friendly_message(monkeypatch, caplog):
    caplog.set_level(logging.ERROR)
    _accent_raises_on(monkeypatch, "home")
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    _assert_friendly(at)
    assert _logged(caplog)
    assert any("No leagues open" in c.value for c in at.sidebar.caption)     # the sidebar still works


def test_league_page_that_raises_shows_friendly_message(monkeypatch, caplog):
    caplog.set_level(logging.ERROR)
    _accent_raises_on(monkeypatch, "scores")
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    _open_page(at, "scores").run()
    _assert_friendly(at)
    assert _logged(caplog)


@pytest.mark.skipif(ESPN is None, reason="needs a stored ESPN league")
def test_failing_tab_on_a_real_league_page_leaves_the_other_tabs(monkeypatch, caplog):
    from ui import tier3

    def boom(*a, **k):
        raise RuntimeError(SECRET)
    monkeypatch.setattr(tier3, "trades_tab", boom)
    caplog.set_level(logging.ERROR)
    at = AppTest.from_file(APP, default_timeout=180)
    at.session_state["my_leagues"] = [ESPN.label]
    at.session_state["selected"] = ESPN.label
    at.session_state["url_loaded"] = True
    at.run()
    _open_page(at, "moves").run()
    _assert_friendly(at)
    assert [w.value for w in at.tabs[0].warning] == [FRIENDLY]
    assert any("Window." in m.value for m in at.tabs[6].markdown)       # Method tab still renders
    assert _logged(caplog)


def _moves_page(label: str) -> None:
    """Runs inside AppTest: render Trades & moves for one stored league."""
    import sys
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    from ui import tier3
    from ui.common import load_league
    platform, lid, season = label.split(":")
    meta, tables = load_league(platform, lid, season, "test")
    tier3.render(meta, tables, {"close_margin": 10.0, "elo_k": 20.0, "elo_start": 1500.0, "include_playoffs": False})


@pytest.mark.skipif(ESPN is None, reason="needs a stored ESPN league")
def test_values_outage_says_so_without_the_error_text(monkeypatch, caplog):
    import streamlit as st
    import fantasycalc

    def down(*a, **k):
        raise ConnectionError(SECRET)
    monkeypatch.setattr(fantasycalc, "load_values", down)
    st.cache_data.clear()
    caplog.set_level(logging.WARNING)
    at = AppTest.from_function(_moves_page, args=(ESPN.label,), default_timeout=180)
    at.run()
    st.cache_data.clear()
    assert not at.exception, [e.value for e in at.exception]
    assert any(w.value.startswith("FantasyCalc values are unavailable right now") for w in at.warning)
    assert SECRET not in _shown(at)
    assert _logged(caplog)


def test_data_pull_warnings_never_carry_raw_error_text():
    """Warnings shown at the top of league pages say what's missing in plain words; the exception goes to the
    app logs (owner, 2026-12-20)."""
    import ast
    import config
    bad = []
    for rel in ("platforms/espn/adapter.py", "platforms/sleeper/adapter.py", "core/nfl_schedule.py"):
        src = (config.PROJECT_ROOT / rel).read_text()
        for node in ast.walk(ast.parse(src)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append"
                    and ast.unparse(node.func.value).endswith("warnings")):
                text = ast.unparse(node)
                if "{e}" in text or "{exc}" in text or "{err}" in text:
                    bad.append(f"{rel}:{node.lineno}")
        if "{e}" in src and "logger" not in src:
            bad.append(f"{rel}: no logger")
    assert not bad, bad


def test_slash_home_forwards_to_home_instead_of_page_not_found():
    """/home was 'Page not found' (Home is served at /). A hidden page at /home forwards to Home, keeping the
    league and team in the address."""
    import config
    src = (config.PROJECT_ROOT / "app.py").read_text()
    assert 'url_path="home", visibility="hidden"' in src and "st.switch_page(" in src
