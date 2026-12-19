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


def test_every_page_has_a_nav_dot():
    for page in PAGE_COLOURS:
        assert f"--fl-c-{page}" in CSS, page


def test_reduced_motion_disables_transitions():
    assert "@media (prefers-reduced-motion: reduce)" in CSS


def test_page_accent_sets_the_page_colour():
    assert site.accent_css("draft", "light") == ":root{--fl-page:#7350d8}"
    assert site.accent_css("nope", "dark") == ":root{--fl-page:#5b8cff}"


def test_app_injects_the_stylesheet():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    styles = " ".join(h.proto.body for h in at.get("html"))
    assert "--fl-ink" in styles and "--fl-page" in styles
