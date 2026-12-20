"""Site-wide stylesheet (DESIGN.md): CSS only, pinned to the Streamlit test ids it targets."""
import re

from streamlit.testing.v1 import AppTest

import config
from ui import site
from ui.theme import PAGE_COLOURS

CSS = site.CSS


def test_no_javascript():
    low = CSS.lower()
    assert "<script" not in low and "javascript:" not in low and "expression(" not in low


def test_testids_pinned():
    used = set(re.findall(r'data-testid="([^"]+)"', CSS))
    assert used == set(site.TESTIDS)


def test_testids_exist_in_the_installed_streamlit():
    """A Streamlit bump that renames a test id or the tab indicator class fails here, not silently."""
    import pathlib

    import streamlit
    assert streamlit.__version__ == "1.68.0"
    js = "".join(p.read_text(errors="ignore")
                 for p in (pathlib.Path(streamlit.__file__).parent / "static" / "static" / "js").glob("*.js"))
    for tid in site.TESTIDS | {"react-aria-SelectionIndicator"}:
        if tid.startswith("stBaseButton-"):   # built as "stBaseButton-" + kind; the kind is a plain string
            assert "stBaseButton-" in js and f'`{tid.split("-", 1)[1]}`' in js, tid
        else:
            assert tid in js, tid


def test_every_page_has_a_nav_dot():
    for page in PAGE_COLOURS:
        assert f"--fl-c-{page}" in CSS, page


def test_reduced_motion_disables_transitions():
    assert "@media (prefers-reduced-motion: reduce)" in CSS


def test_page_accent_sets_the_page_colour_for_both_themes():
    assert site.accent_css("draft") == '[data-testid="stApp"]{--fl-page:light-dark(#7350d8,#977cff)}'
    assert site.accent_css("nope") == '[data-testid="stApp"]{--fl-page:light-dark(#2a62d6,#5b8cff)}'


def test_captions_are_full_secondary_ink():
    """Streamlit fades captions with opacity 0.6 (2.5:1); the stylesheet restores full secondary ink."""
    assert '[data-testid="stCaptionContainer"] *' in CSS
    assert '[data-testid="stCaptionContainer"] { opacity: 1; }' in CSS


def test_nav_idle_links_are_secondary_and_hover_is_ink():
    assert re.search(r'\[data-testid="stTopNavLink"\] \{[^}]*color: var\(--fl-ink2\)', CSS)
    assert re.search(r'stTopNavLink"\]:hover[^{]*\{[^}]*color: var\(--fl-ink\)', CSS)


def test_app_injects_the_stylesheet():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    styles = " ".join(h.proto.body for h in at.get("html"))
    assert "--fl-ink" in styles and "--fl-page" in styles


def test_nav_label_inherits_the_link_colour():
    """Streamlit 1.68 sets an explicit colour on the label span; the link's colour must reach it."""
    assert '[data-testid="stTopNavLink"] * { color: inherit; }' in CSS


# ---- Focus, press, tabs and chrome (design review H5, M5, L2-L5, L9; 2026-12-20)
def _rule(selector_part: str) -> str:
    """Declarations of every rule whose selector mentions selector_part."""
    return " ".join(d for sel, d in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS) if selector_part in sel)


def test_one_focus_ring_in_the_page_colour_on_every_control():
    for part in ('stSelectbox', 'stMultiSelect', 'stTextInputRootElement', 'stNumberInputContainer', ':focus-visible'):
        assert "var(--fl-page)" in _rule(part), part


def test_inactive_tabs_are_secondary_and_the_selected_tab_is_heavier():
    assert "color: var(--fl-ink2)" in _rule('[data-testid="stTab"] ')
    assert "font-weight: 600" in _rule('stTab"][aria-selected="true"]')


def test_controls_press_down():
    assert "translateY(1px)" in _rule(":active")


def test_chrome_restyled():
    assert "display: none" in _rule("stHeaderActionElements")
    assert "border: none" in _rule('stForm"]')
    assert "background: transparent" in _rule("stAlertContainer")
    assert "transparent" in _rule('[data-tag]')
    assert "box-shadow: none" in _rule("stElementToolbar")
    assert "text-decoration: underline" in _rule("stBaseButton-tertiary")


def test_visitors_get_the_viewer_toolbar():
    import tomllib
    cfg = tomllib.loads(open(".streamlit/config.toml").read())
    assert cfg["client"]["toolbarMode"] == "viewer"


def test_dark_mode_hint_matches_the_menu():
    src = open("app.py").read()
    assert "Settings → Theme" not in src and "⋮ (top right) → Dark" in src


def test_destination_links_underline_the_label_only():
    home_css = open("ui/home.css").read()
    assert ".home .go:hover .lbl" in home_css and not re.search(r"\.home \.go:hover \{", home_css)


def test_stylesheets_have_nothing_that_looks_like_a_tag():
    """st.html's sanitiser drops a whole <style> whose text contains '<' + a letter or '/' (even in a comment)."""
    for name in ("site.css", "home.css", "board.css"):
        assert not re.search(r"<[/\w]", open(f"ui/{name}").read()), name


def test_highlight_tags_carry_their_line_colour():
    from ui.common import _PALETTES
    root = site._root_vars()
    assert f"--fl-s0:light-dark({_PALETTES['light']['series'][0]},{_PALETTES['dark']['series'][0]})" in root
    for key in ("elo_pick", "odds_pick"):
        assert f".st-key-{key}" in CSS
    for i in range(3):
        assert f'[data-tag-index="{i}"]::before {{ background: var(--fl-s{i}); }}' in CSS


# ---- Phone and small laptop (design review M2, M6; 2026-12-20)
def test_sidebar_nav_matches_the_top_nav():
    for page in PAGE_COLOURS:
        assert re.search(r'stSidebarNavLink"\]\)\[href\$="/' + (page if page != "home" else "") + r'"\] \{ --fl-dot: var\(--fl-c-' + page, CSS), page
    assert "var(--fl-dot)" in _rule('stSidebarNavLink"][aria-current="page"]')
    assert "display: none" in _rule('stSidebarNavLink"] > span:has(')


def test_pages_have_no_icons_and_the_overflow_reads_as_nav():
    assert ":material/" not in open("app.py").read()
    assert "var(--fl-ink2)" in _rule('[data-testid="stTopNavSection"] ')


def test_page_title_scales_down_on_small_screens():
    assert "clamp(" in _rule("h1")


def test_sidebar_starts_collapsed_once_a_league_is_open():
    import ast
    src = open("app.py").read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "sidebar_state")
    ns: dict = {}
    exec(compile(ast.Module([fn], []), "app.py", "exec"), ns)
    assert ns["sidebar_state"]({"l": "sleeper:1:2026"}) == "collapsed" and ns["sidebar_state"]({}) == "auto"


def test_tab_title_and_favicon():
    src = open("app.py").read()
    assert "page_title=config.APP_NAME" in src and '"favicon.png"' in src
    import config
    assert config.APP_NAME == "FantasyEngine"
    import pathlib
    assert pathlib.Path("static/favicon.png").read_bytes()[:4] == b"\x89PNG"


def test_design_rules_hold_in_the_stylesheets():
    """DESIGN.md: no hard-coded hex in CSS, no gradients, no drop shadows (box-shadow only for hairlines and rings)."""
    for name in ("site.css", "home.css", "board.css"):
        css = open(f"ui/{name}").read()
        assert not re.search(r"#[0-9a-fA-F]{3,6}\b(?![-\w])", re.sub(r"#vg-tooltip-element", "", css)), name
        solid = re.findall(r"linear-gradient\((var\(--[\w-]+\)), \1\)", css)   # one colour: a drawn shape, not a fade
        assert css.count("gradient(") == len(solid), name
        assert not re.search(r"box-shadow:\s*0 \d+px \d+px", css), name


def test_updating_keeps_the_page_at_full_strength_with_a_bar_instead():
    """Streamlit fades stale elements to 33% during a rerun; the owner saw it as the page greying out (2026-12-20)."""
    assert "opacity: 1 !important" in _rule('[data-stale="true"]')
    assert "var(--fl-page)" in _rule(':has([data-stale="true"])::after')
