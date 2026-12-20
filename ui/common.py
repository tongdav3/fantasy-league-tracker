"""Shared UI helpers: data loading, team labels, chart styling."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import config
from core import store
from core.store import LeagueRef

# Reference palette (dataviz skill), light and dark steps selected separately and
# validated for each surface. Charts use roles (P.pos, P.series[0], ...), never raw hex,
# and read the visitor's current theme on every run.
_PALETTES = {
    "light": {
        "surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2",
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
        "pos": "#257de0", "neg": "#ec4647", "muted": "#c2c2c2",
        # diverging: strong positive -> weak positive -> neutral -> weak negative -> strong negative
        "diverging": ["#0f4a96", "#519ced", "#efefef", "#f08a8a", "#b42d2e"],
        "sequential": ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"],   # low -> high
        # a cost (points wasted): the diverging palette's "bad" reds, from nothing to a lot
        "cost": ["#f6ecec", "#f5c6c6", "#f08a8a", "#d25c5c", "#b42d2e"],
        "cell_text": "#191919", "cell_text_strong": "#ffffff",   # text on weak / strong cells
    },
    "dark": {
        "surface": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030", "axis": "#474747",
        "series": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
        "pos": "#338ced", "neg": "#eb6263", "muted": "#5e5e5e",
        "diverging": ["#6aabf1", "#1b64be", "#383838", "#a93a3b", "#eb6263"],
        "sequential": ["#0e3d7e", "#1757ac", "#257de0", "#519ced", "#9dc8f7"],   # low (near surface) -> high
        "cost": ["#241b1e", "#4d2526", "#a93a3b", "#d4504f", "#eb6263"],         # low (near surface) -> high
        "cell_text": "#efefef", "cell_text_strong": "#191919",
    },
}


def theme_mode() -> str:
    try:
        return "dark" if (st.context.theme.type or "light") == "dark" else "light"
    except Exception:  # noqa: BLE001 - outside a Streamlit run
        return "light"


class _Palette:
    """P.pos, P.series, ... resolved against the visitor's theme at the moment of use."""

    def __getattr__(self, name):
        try:
            return _PALETTES[theme_mode()][name]
        except KeyError as e:
            raise AttributeError(name) from e


P = _Palette()


def chart(c: alt.Chart) -> alt.Chart:
    """Recessive axes/grid in the current theme, transparent background, system sans."""
    return (c.configure_axis(gridColor=P.grid, domainColor=P.axis, tickColor=P.axis,
                             labelColor=P.ink2, titleColor=P.ink2, labelFontSize=12, titleFontSize=12,
                             titleFontWeight="normal")
            .configure_view(strokeWidth=0)
            .configure_legend(labelColor=P.ink2, titleColor=P.ink2)
            .configure_title(color=P.ink)
            .configure(font="Barlow, system-ui, -apple-system, 'Segoe UI', sans-serif", background="transparent"))


@st.cache_data(show_spinner=False)
def load_league(platform: str, league_id: str, season: str, ingested_at: str) -> tuple[dict, dict]:
    """All canonical tables + meta. ingested_at busts the cache after a re-ingest."""
    cfg, ref = config.Config(), LeagueRef(platform, league_id, season)
    tables = store.load_all(cfg, ref)
    return store.load_meta(cfg, ref), tables


def team_labels(teams: pd.DataFrame) -> dict[int, str]:
    """team_id -> unique display label (team name; id appended if duplicated)."""
    names = teams.set_index("team_id").team_name.astype(str).str.strip()
    dup = names.duplicated(keep=False)
    return {tid: (f"{n} (#{tid})" if dup[tid] else n) for tid, n in names.items()}


def table_height(n_rows: int) -> int:
    """Pixel height that shows every row of an st.dataframe (header + rows)."""
    return 35 * (n_rows + 1) + 3


def fmt_signed(x: float, digits: int = 2) -> str:
    return f"{x:+.{digits}f}"


def table(df: pd.DataFrame, key: str, core: list[str], extra: list[str] | None = None, pin: str | None = None,
          formats: dict | None = None, height: int | None = None, max_height: int | None = None,
          heat: str | None = None, heat_kind: str = "diverging", bars=()) -> None:
    """A dataframe that fits the page: the core columns by default, the rest behind an
    "All columns" toggle, and the identifying column pinned so it stays visible when scrolling.

    formats: {column: Streamlit column_config} for any shown column.
    heat / heat_kind / bars: table treatment B (ui/tables.py) for the table's key column and its totals.
    """
    extra = [c for c in (extra or []) if c in df.columns]
    show_all = bool(extra) and st.toggle("All columns", key=f"{key}_all", value=False)
    cols = [c for c in core if c in df.columns] + (extra if show_all else [])
    cfg = dict(formats or {})
    if pin and pin in cols:   # column configs are plain dicts
        cfg[pin] = {**(cfg.get(pin) or st.column_config.TextColumn()), "pinned": True}
    h = height if height is not None else table_height(len(df))
    if max_height:
        h = min(h, max_height)
    from ui.tables import dataframe   # ui.tables imports this module
    dataframe(df[cols], hide_index=True, use_container_width=True, height=h, column_config=cfg,
              heat=heat if heat in cols else None, heat_kind=heat_kind, bars=[b for b in bars if b in cols])


# ----------------------------------------------------------------------------
# Sidebar settings
# ----------------------------------------------------------------------------
DEFAULT_SETTINGS = {"close_margin": 10.0, "elo_k": 20.0, "include_playoffs": False}


def settings_note(params: dict) -> str | None:
    """'Your settings: …' listing only the settings that differ from the defaults; None when none do."""
    parts = []
    if params.get("close_margin", 10.0) != DEFAULT_SETTINGS["close_margin"]:
        parts.append(f"close games ≤ {params['close_margin']:g} pts")
    if params.get("elo_k", 20.0) != DEFAULT_SETTINGS["elo_k"]:
        parts.append(f"Elo sensitivity {params['elo_k']:g}")
    if params.get("include_playoffs", False) != DEFAULT_SETTINGS["include_playoffs"]:
        parts.append("playoffs included")
    return "Your settings: " + ", ".join(parts) if parts else None


def league_caption(meta: dict) -> str:
    """Data caption under every league page's title."""
    from ui.home import data_time     # ui.home imports this module
    platform = {"sleeper": "Sleeper", "espn": "ESPN"}.get(meta["platform"], meta["platform"])
    return (f"{platform}, season {meta['season']}, {meta['num_teams']} teams, "
            f"lineup {' / '.join(meta['starter_slots'])}, data from {data_time(meta['ingested_at'])}")


MD_SPECIAL = "\\`*_{}[]()#+-.!|$<>~"


def md_escape(text: str) -> str:
    """Show a league or team name literally in st.title / st.caption / st.markdown (no math, links or emphasis)."""
    return "".join("\\" + ch if ch in MD_SPECIAL else ch for ch in str(text))


def team_for_user(teams: pd.DataFrame, username: str) -> int | None:
    """The team a platform username manages (case-insensitive), or None."""
    name = (username or "").strip().lower()
    if not name or "manager_names" not in teams:
        return None
    for tid, managers in zip(teams.team_id, teams.manager_names):
        if managers is not None and name in {str(x).lower() for x in managers}:
            return int(tid)
    return None


def team_options(teams: pd.DataFrame) -> dict[int, str]:
    """team_id -> picker label, sorted by name; duplicate names get "(#id)" (team_labels)."""
    labels = team_labels(teams)
    return {int(t): labels[t] for t in sorted(labels, key=lambda t: (labels[t].lower(), t))}
