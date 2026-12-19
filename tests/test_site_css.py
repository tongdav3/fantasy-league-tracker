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
