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


# ---------------------------------------------------------------- Home matchup
SLEEPER = next((l["ref"] for l in LEAGUES if l["ref"].platform == "sleeper"), None)
NOW_MS = 1_797_681_600_000      # 2026-12-19 12:00 UTC: week 15 is in progress in the stored Sleeper league


def _home(params: dict | None = None, teams: dict | None = None):
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=180)
    at.session_state["now_ms"] = NOW_MS
    if params:
        for k, v in params.items():
            at.query_params[k] = v
    else:
        at.session_state["my_leagues"] = [SLEEPER.label]
        at.session_state["selected"] = SLEEPER.label
        at.session_state["url_loaded"] = True
    if teams is not None:
        at.session_state["teams"] = teams
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _html(at) -> str:
    return "".join(h.proto.body for h in at.get("html"))


needs_sleeper = pytest.mark.skipif(SLEEPER is None, reason="needs the stored Sleeper league")


@needs_sleeper
def test_home_asks_which_team_when_none_chosen():
    at = _home(teams={})
    assert any("Which team is yours?" in m.value for m in [*at.markdown, *at.subheader])


@needs_sleeper
def test_home_shows_matchup_for_chosen_team():
    at = _home(teams={SLEEPER.label: 3})
    assert [t.value for t in at.title] == ["Week 15 · winners bracket"]   # davidt0ng is in the bracket
    assert "davidt0ng" in _html(at) and "<table" in _html(at)


@needs_sleeper
def test_team_param_in_url_restores_team():
    at = _home(params={"l": SLEEPER.label, "t": f"{SLEEPER.league_id}:3"})
    assert at.session_state["teams"] == {SLEEPER.label: 3}
    assert "davidt0ng" in _html(at)


@needs_sleeper
@pytest.mark.parametrize("t", ["{lid}:99", "abc", "{lid}:x"])
def test_stale_team_param_shows_picker_with_line(t):
    at = _home(params={"l": SLEEPER.label, "t": t.format(lid=SLEEPER.league_id)})
    text = " ".join(m.value for m in [*at.markdown, *at.subheader, *at.caption])
    assert "Which team is yours?" in text
    if t.startswith("{lid}:99"):
        assert "The team in this link isn't in" in text


@needs_sleeper
def test_choosing_a_team_writes_it_to_the_url():
    at = _home(teams={SLEEPER.label: 3})
    assert at.query_params["t"] == [f"{SLEEPER.league_id}:3"] or at.query_params["t"] == f"{SLEEPER.league_id}:3"


@needs_sleeper
def test_week_picker_defaults_to_default_week():
    at = _home(teams={SLEEPER.label: 3})
    week = next(s for s in at.selectbox if s.label == "Week")
    assert week.value == 15


@needs_sleeper
def test_week_14_is_the_unlucky_loss():
    at = _home(teams={SLEEPER.label: 3})
    next(s for s in at.selectbox if s.label == "Week").select(14).run()
    body = _html(at)
    assert "Lost by 15.0" in body and "Unlucky loss" in body and "More in Scores &amp; luck" in body


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("label", [l["ref"].label for l in LEAGUES])
def test_home_renders_for_every_league(label):
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=180)
    at.session_state["my_leagues"] = [label]
    at.session_state["selected"] = label
    at.session_state["url_loaded"] = True
    at.session_state["teams"] = {label: 1}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "<table" in _html(at) or "Scoreboard" in _html(at)


@needs_sleeper
def test_shared_link_team_says_not_your_team():
    at = _home(params={"l": SLEEPER.label, "t": f"{SLEEPER.league_id}:3"})
    assert any("Showing davidt0ng's matchup. Not your team?" in c.value for c in at.caption)
    assert any(b.label == "Change team" for b in at.button)


@needs_sleeper
def test_team_chosen_in_this_browser_has_no_shared_line():
    at = _home(teams={SLEEPER.label: 3})
    assert not any("Not your team?" in c.value for c in at.caption)


@needs_sleeper
def test_change_team_returns_to_the_picker():
    at = _home(params={"l": SLEEPER.label, "t": f"{SLEEPER.league_id}:3"})
    next(b for b in at.button if b.label == "Change team").click().run()
    assert any("Which team is yours?" in m.value for m in [*at.markdown, *at.subheader])


# ---------------------------------------------------------------- failed reloads
ESPN = next((l["ref"] for l in LEAGUES if l["ref"].platform == "espn"), None)
needs_both = pytest.mark.skipif(SLEEPER is None or ESPN is None, reason="needs both stored leagues")


def _espn_fails(monkeypatch):
    from ui import deploy
    real = deploy.ensure_fresh

    def flaky(spec, site):
        if spec.platform == "espn":
            raise RuntimeError("timed out")
        return real(spec, site)
    monkeypatch.setattr(deploy, "ensure_fresh", flaky)
    return real


def _open_both():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=180)
    at.session_state["now_ms"] = NOW_MS
    at.query_params["l"] = f"{SLEEPER.label},{ESPN.label}"
    at.query_params["t"] = f"{SLEEPER.league_id}:3"
    return at


@needs_both
def test_failed_reload_keeps_league_in_url(monkeypatch):
    _espn_fails(monkeypatch)
    at = _open_both()
    at.session_state["selected"] = SLEEPER.label
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    l = at.query_params["l"]
    l = l[0] if isinstance(l, list) else l
    assert ESPN.label in l and SLEEPER.label in l


@needs_both
def test_failed_league_page_offers_try_again(monkeypatch):
    _espn_fails(monkeypatch)
    at = _open_both()
    at.run()
    at.session_state["selected"] = ESPN.label
    at.run()
    assert any("Couldn't reload" in w.value and "ESPN didn't respond. It's still saved in this page's address." in w.value
               for w in at.warning)
    assert any(b.label == "Try again" for b in at.button)
    showing = next(s for s in at.sidebar.selectbox if s.label == "Showing")
    assert any(str(o).endswith(" (couldn't reload)") for o in showing.options)


@needs_both
def test_try_again_clears_failure(monkeypatch):
    real = _espn_fails(monkeypatch)
    at = _open_both()
    at.run()
    at.session_state["selected"] = ESPN.label
    at.run()
    from ui import deploy
    monkeypatch.setattr(deploy, "ensure_fresh", real)
    next(b for b in at.button if b.label == "Try again").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["failed"] == {}
    assert not any("Couldn't reload" in w.value for w in at.warning)


def test_several_leagues_shows_picker(monkeypatch):
    from platforms.sleeper.adapter import SeveralLeagues
    from ui import deploy
    calls = []

    def fake(spec, refresh=False):
        calls.append(spec.league)
        raise SeveralLeagues("davidt0ng", "2026", [{"league_id": "11", "name": "Yards of Fun", "teams": 16},
                                                   {"league_id": "22", "name": "Work League", "teams": 12}])
    monkeypatch.setattr(deploy, "run_ingest", fake)
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    next(t for t in at.text_input if t.key == "open_main_l").input("davidt0ng")
    next(b for b in at.button if b.label == "Open league").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("davidt0ng is in 2 Sleeper leagues in 2026. Which one?" in m.value for m in at.markdown)
    pick = next(s for s in at.selectbox if s.label == "League")
    assert list(pick.options) == ["Yards of Fun · 11", "Work League · 22"]
    pick.select("22").run()
    next(b for b in at.button if b.key == "choose_league_open").click().run()
    assert calls[-1] == "22"


def test_open_error_is_plain_language(monkeypatch):
    from platforms.sleeper.adapter import LeagueNotFound
    from ui import deploy

    def fake(spec, refresh=False):
        raise LeagueNotFound(spec.league, spec.season)
    monkeypatch.setattr(deploy, "run_ingest", fake)
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    next(t for t in at.text_input if t.key == "open_main_l").input("davidtong")
    next(b for b in at.button if b.label == "Open league").click().run()
    assert any('We couldn\'t find a Sleeper user or league called "davidtong"' in e.value for e in at.error)


@needs_sleeper
def test_changed_setting_shows_note_and_reset():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=180)
    at.session_state["now_ms"] = NOW_MS
    at.session_state["my_leagues"] = [SLEEPER.label]
    at.session_state["selected"] = SLEEPER.label
    at.session_state["url_loaded"] = True
    at.session_state["teams"] = {SLEEPER.label: 3}
    at.session_state["set_close_margin"] = 5.0
    at.run()
    assert any("Your settings: close games ≤ 5 pts" in c.value for c in at.caption)
    next(b for b in at.button if b.label == "Reset settings").click().run()
    assert not any("Your settings:" in c.value for c in at.caption)


@needs_sleeper
def test_forget_offers_undo():
    at = _home(teams={SLEEPER.label: 3})
    next(b for b in at.sidebar.button if b.label == "Forget this league on this device").click().run()
    assert at.session_state["my_leagues"] == []
    assert any("Removed Yards of Fun from this page." in m.value for m in at.sidebar.markdown)
    next(b for b in at.sidebar.button if b.label == "Undo").click().run()
    assert at.session_state["my_leagues"] == [SLEEPER.label]
    l = at.query_params["l"]
    assert SLEEPER.label in (l[0] if isinstance(l, list) else l)


@needs_sleeper
def test_league_name_shows_literally(monkeypatch):
    import ui.common as common
    real = common.load_league

    def renamed(*a, **k):
        meta, tables = real(*a, **k)
        return {**meta, "name": "$x$ *y*"}, tables
    monkeypatch.setattr(common, "load_league", renamed)
    at = _home(teams={})
    assert [t.value for t in at.title] == ["\\$x\\$ \\*y\\*"]


@needs_sleeper
def test_never_stored_league_that_fails_shows_try_again(monkeypatch):
    from ui import deploy

    def down(spec, site):
        raise RuntimeError("not found")
    monkeypatch.setattr(deploy, "ensure_fresh", down)
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60)
    at.query_params["l"] = f"{SLEEPER.label},espn:999999999:2026"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Couldn't reload" in w.value for w in at.warning)


# ---------------------------------------------------------------- review fixes
def _patch_names(monkeypatch, league_name=None, team_dollars=False):
    import ui.common as common
    real = common.load_league

    def renamed(*a, **k):
        meta, tables = real(*a, **k)
        if league_name:
            meta = {**meta, "name": league_name}
        if team_dollars:
            tables = {**tables, "teams": tables["teams"].assign(team_name=lambda t: "$$ " + t.team_name + " $$")}
        return meta, tables
    monkeypatch.setattr(common, "load_league", renamed)


@needs_both
def test_reopening_failed_league_clears_failure(monkeypatch):
    real = _espn_fails(monkeypatch)
    at = _open_both()
    at.run()
    from types import SimpleNamespace
    from ui import deploy
    monkeypatch.setattr(deploy, "ensure_fresh", real)
    monkeypatch.setattr(deploy, "run_ingest", lambda spec, refresh=False: SimpleNamespace(ref=ESPN, warnings=[]))
    at.session_state["selected"] = SLEEPER.label
    at.run()
    with_form = [t for t in at.text_input if t.key == "open_side_l"]
    with_form[0].input(ESPN.league_id)
    next(s for s in at.selectbox if s.key == "open_side_p").select("espn")
    next(b for b in at.button if b.label == "Open league").click().run()
    assert ESPN.label not in at.session_state["failed"]
    assert not any("Couldn't reload" in w.value for w in at.warning)


@needs_both
def test_failed_warning_escapes_league_name(monkeypatch):
    _espn_fails(monkeypatch)
    _patch_names(monkeypatch, league_name="$5 Buy-In $")
    at = _open_both()
    at.run()
    at.session_state["selected"] = ESPN.label
    at.run()
    assert any("Couldn't reload \\$5 Buy\\-In \\$" in w.value for w in at.warning)


@pytest.mark.skipif(SLEEPER is None, reason="needs the stored Sleeper league")
@pytest.mark.parametrize("page", ["scores", "draft", "moves"])
def test_team_names_with_dollars_show_literally(monkeypatch, page):
    import re
    _patch_names(monkeypatch, team_dollars=True)
    at = AppTest.from_function(_render_page, args=(SLEEPER.label, page), default_timeout=120)
    at.run()
    assert not at.exception
    texts = [e.value for kind in ("markdown", "caption", "subheader") for e in getattr(at, kind)]
    bad = [t for t in texts if re.search(r"(?<!\\)\$\$", t)]
    assert not bad, bad[:3]


@needs_sleeper
def test_slow_reload_note_is_cleared_after_success(monkeypatch):
    from ui import deploy

    def slow(fn, platform, show, **kw):
        show("Taking longer than usual. ESPN can take up to two minutes the first time.")
        return fn()
    monkeypatch.setattr(deploy, "pull_with_progress", slow)
    at = _home(params={"l": SLEEPER.label, "t": f"{SLEEPER.league_id}:3"})
    assert not any("Taking longer than usual" in i.value for i in at.info)


@needs_sleeper
def test_power_rankings_label():
    at = AppTest.from_function(_render_page, args=(SLEEPER.label, "scores"), default_timeout=120)
    at.run()
    labels = [t.label for t in at.tabs]
    assert "Power rankings" in labels and "Power ratings" not in labels


@needs_sleeper
def test_analyzer_restricts_to_team():
    at = AppTest.from_function(_render_page, args=(SLEEPER.label, "moves"), default_timeout=120)
    at.run()
    team = next(s for s in at.selectbox if s.key == "an_team_0")
    choice = [o for o in team.options if o != "Free agents"][0]
    team.select(choice).run()
    gives = next(m for m in at.multiselect if m.key == "an_give_0")
    assert gives.options
    import ui.common as common
    from metrics import values as vl2
    meta, tables = common.load_league(*SLEEPER.label.split(":"), "test")
    ros = vl2.current_rosters(tables["roster_players"])
    names = tables["teams"].set_index("team_id").team_name
    tid = int(names[names == choice].index[0])
    assert len(gives.options) == int((ros.team_id == tid).sum())


@needs_sleeper
def test_inspector_shows_net_from_trades():
    at = AppTest.from_function(_render_page, args=(SLEEPER.label, "moves"), default_timeout=120)
    at.run()
    assert "Net from trades" in [s.value for s in at.subheader]
    assert any("Net points" in list(df.value.columns) for df in at.dataframe)


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("page", PAGES)
def test_league_pages_have_no_headline_board(page):
    """Owner, 2026-12-19: the dark headline board stays on Home only."""
    at = AppTest.from_function(_render_page, args=(LEAGUES[0]["ref"].label, page), default_timeout=120)
    at.run()
    assert not at.exception
    assert not any("fl-board" in h.proto.body for h in at.get("html"))
