"""Site-wide stylesheet and the current page's line colour (DESIGN.md). CSS through st.html; no JavaScript."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ui.theme import PAGE_COLOURS, css_vars

CSS = Path(__file__).with_name("site.css").read_text()

# Every Streamlit 1.68 data-testid that site.css targets; tests fail if the two drift apart.
TESTIDS = frozenset({"stApp", "stTopNavLink", "stIconMaterial", "stMain", "stCaptionContainer", "stTab", "stTabs",
                     "stMetricValue", "stMetricLabel", "stExpander", "stDataFrame", "stMarkdownContainer"})


def _mode() -> str:
    from ui.common import theme_mode
    return theme_mode()


def _root_vars() -> str:
    mode = _mode()
    dots = "".join(f"--fl-c-{p}:{c[mode]};" for p, c in PAGE_COLOURS.items())
    return css_vars(":root", prefix="fl-")[:-1] + dots + "}"


def accent_css(page: str, mode: str) -> str:
    colour = PAGE_COLOURS.get(page, PAGE_COLOURS["home"])[mode]
    return ":root{--fl-page:" + colour + "}"


def inject() -> None:
    """Theme variables, line colours and the site stylesheet, once per run."""
    st.html(f"<style>{_root_vars()}{accent_css('home', _mode())}{CSS}</style>")


def page_accent(page: str) -> None:
    """Set --fl-page to this page's line colour."""
    st.html(f"<style>{accent_css(page, _mode())}</style>")
