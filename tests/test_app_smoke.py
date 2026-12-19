"""Render every page of the Streamlit app for every league in the local store and fail on
any exception. Skipped when no league has been ingested yet."""
import pytest
from streamlit.testing.v1 import AppTest

import config
from core import store

LEAGUES = store.list_ingested(config.Config())
PAGES = ["scores", "lineups", "draft", "moves", "odds"]


def _render_page(label: str, page: str) -> None:
    """Runs inside AppTest: load one league and render one page module."""
    import importlib
    import sys
    sys.path.insert(0, str(__import__("config").PROJECT_ROOT))
    from ui.common import load_league
    platform, lid, season = label.split(":")
    module = importlib.import_module({"scores": "ui.tier1", "lineups": "ui.tier2", "draft": "ui.draft",
                                      "moves": "ui.tier3", "odds": "ui.tier4"}[page])
    meta, tables = load_league(platform, lid, season, "test")
    module.render(meta, tables, {"close_margin": 10.0, "elo_k": 20.0, "elo_start": 1500.0,
                                 "include_playoffs": False})


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("label", [l["ref"].label for l in LEAGUES])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(label, page):
    at = AppTest.from_function(_render_page, args=(label, page), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) >= 4


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
def test_app_shell_renders_with_a_league_open():
    label = LEAGUES[0]["ref"].label
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=120)
    at.session_state["my_leagues"] = [label]
    at.session_state["selected"] = label
    at.session_state["url_loaded"] = True
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_home_shows_no_leagues_to_a_new_visitor():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception
    assert not at.session_state["my_leagues"]          # nothing pre-loaded for a stranger
    assert any("No leagues open" in c.value for c in at.sidebar.caption)


@pytest.mark.skipif(not any(l["ref"].platform == "espn" for l in LEAGUES), reason="needs the stored ESPN test league")
def test_owner_sign_in_loads_owner_leagues_only_for_the_owner():
    espn = next(l["ref"] for l in LEAGUES if l["ref"].platform == "espn")
    def app():
        return AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=180)
    owner = {"owner_password": "s3cret", "public_mode": True,
             "leagues": [{"platform": "espn", "league": espn.league_id, "season": espn.season}]}
    at = app()
    for k, v in owner.items():
        at.secrets[k] = v
    at.run()
    assert not at.session_state["my_leagues"]                   # a stranger sees nothing
    def sign_in(password):
        next(t for t in at.text_input if t.label == "Password").input(password)
        next(b for b in at.button if b.label == "Sign in").click()
        at.run()
    sign_in("wrong")
    assert not at.session_state["my_leagues"]                   # wrong password: still nothing
    assert any("Wrong password" in e.value for e in at.error)
    sign_in("s3cret")
    assert at.session_state["my_leagues"] == [espn.label]       # owner: saved league appears
