"""Shared UI helpers: data loading, team labels, chart styling."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import config
from core import store
from core.store import LeagueRef

# Reference palette (dataviz skill, light mode). Roles, not raw colors, in charts.
SERIES = ["#257de0", "#f47230", "#00b894"]          # categorical slots 1-3 (all-pairs safe)
POS, NEG, MID = "#257de0", "#ec4647", "#efefef"     # diverging blue <-> red, gray midpoint
DIVERGING = ["#0f4a96", "#519ced", "#efefef", "#f08a8a", "#b42d2e"]
MUTED = "#c2c2c2"
INK, INK_2, GRID = "#191919", "#666666", "#e7e7e7"


def chart(c: alt.Chart) -> alt.Chart:
    """Recessive axes/grid, system sans."""
    return (c.configure_axis(gridColor=GRID, domainColor="#c2c2c2", tickColor="#c2c2c2",
                             labelColor=INK_2, titleColor=INK_2, labelFontSize=12, titleFontSize=12,
                             titleFontWeight="normal")
            .configure_view(strokeWidth=0)
            .configure_legend(labelColor=INK_2, titleColor=INK_2)
            .configure(font="system-ui, -apple-system, 'Segoe UI', sans-serif"))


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
