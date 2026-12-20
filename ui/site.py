"""Site-wide stylesheet and the current page's line colour (DESIGN.md). CSS through st.html; no JavaScript."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ui.common import _PALETTES
from ui.theme import PAGE_COLOURS, css_vars, light_dark

CSS = Path(__file__).with_name("site.css").read_text()

# Every Streamlit 1.68 data-testid that site.css targets; tests fail if the two drift apart.
TESTIDS = frozenset({"stApp", "stTopNavLink", "stIconMaterial", "stMain", "stMainBlockContainer", "stCaptionContainer", "stTab", "stTabs",
                     "stMetricValue", "stMetricLabel", "stExpander", "stDataFrame", "stMarkdownContainer",
                     "stSelectbox", "stMultiSelect", "stTextInputRootElement", "stNumberInputContainer",
                     "stSidebarNavLink", "stAlertContainer", "stForm", "stHeaderActionElements", "stElementToolbar",
                     "stBaseButton-tertiary", "stTopNavSection", "stElementContainer"})


SCOPE = '[data-testid="stApp"]'   # Streamlit sets color-scheme here, so light-dark() follows the theme


def _root_vars() -> str:
    dots = "".join(f"--fl-c-{p}:{light_dark(c['light'], c['dark'])};" for p, c in PAGE_COLOURS.items())
    series = "".join(f"--fl-s{i}:{light_dark(lt, dk)};"
                     for i, (lt, dk) in enumerate(zip(_PALETTES["light"]["series"][:3], _PALETTES["dark"]["series"][:3])))
    return css_vars(SCOPE, prefix="fl-")[:-1] + dots + series + "}" + css_vars("#vg-tooltip-element", prefix="fl-")


def accent_css(page: str) -> str:
    c = PAGE_COLOURS.get(page, PAGE_COLOURS["home"])
    return SCOPE + "{--fl-page:" + light_dark(c["light"], c["dark"]) + "}"


def inject() -> None:
    """Theme variables, line colours and the site stylesheet, once per run."""
    st.html(f"<style>{_root_vars()}{accent_css('home')}{CSS}</style>")


def page_accent(page: str) -> None:
    """Set --fl-page to this page's line colour."""
    st.html(f"<style>{accent_css(page)}</style>")
