"""Departure board colour tokens (DESIGN.md): the one source of colour for both themes."""
from __future__ import annotations

TOKENS = {
    "light": {"bg": "#f3f3f0", "rail": "#ebebe6", "panel": "#ebebe6", "ink": "#121417", "ink2": "#5a6068",
              "line": "#d8d9d3", "field": "#ffffff", "board": "#0e1a2e", "bink": "#f1f0ea", "bink2": "#8f9bb0",
              "tile": "#16243c", "seam": "#0a1322", "hot": "#ffd45c", "hotink": "#1b1500",
              "accent": "#2a62d6", "link": "#2a62d6", "warn": "#8a5a00", "out": "#b42318"},
    "dark": {"bg": "#0d1118", "rail": "#0a0d13", "panel": "#141a24", "ink": "#e8ebef", "ink2": "#929cab",
             "line": "#232a36", "field": "#141a24", "board": "#05080d", "bink": "#f1f0ea", "bink2": "#7d899c",
             "tile": "#101824", "seam": "#020407", "hot": "#ffd45c", "hotink": "#1b1500",
             "accent": "#5b8cff", "link": "#5b8cff", "warn": "#e3b341", "out": "#ff7b72"},
}

# One line colour per page, like a transit map; order matches app.py's PAGES.
PAGE_COLOURS = {
    "home": {"light": "#2a62d6", "dark": "#5b8cff"},
    "scores": {"light": "#0f8b8d", "dark": "#2bb3b5"},
    "lineups": {"light": "#4b8f2f", "dark": "#6db34a"},
    "draft": {"light": "#7350d8", "dark": "#977cff"},
    "moves": {"light": "#e0662b", "dark": "#f08650"},
    "odds": {"light": "#c2407e", "dark": "#e0679f"},
}


def light_dark(light: str, dark: str) -> str:
    """A CSS colour that follows the color-scheme Streamlit sets on stApp, so a mid-session theme switch
    recolours the page without a rerun (st.context.theme can be stale)."""
    return f"light-dark({light},{dark})"


def css_vars(scope: str, prefix: str = "") -> str:
    """'<scope>{--<prefix>key:light-dark(light,dark);...}' for every token."""
    return scope + "{" + "".join(f"--{prefix}{k}:{light_dark(v, TOKENS['dark'][k])};"
                                 for k, v in TOKENS["light"].items()) + "}"


def _lum(hex_: str) -> float:
    rgb = [int(hex_.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio between two #rrggbb colours."""
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)
