"""Shared UI helpers: data loading, team labels, chart styling."""
from __future__ import annotations

from contextlib import contextmanager
import json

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
        "surface": "#f3f3f0", "ink": "#121417", "ink2": "#5a6068", "grid": "#e2e3de", "axis": "#c2c4bd",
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
        "surface": "#0d1118", "ink": "#e8ebef", "ink2": "#929cab", "grid": "#1c2330", "axis": "#3a4352",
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


DIM = 0.7    # every team but yours, in a chart that marks yours (0.45 washed the colour out to grey)


def me_name() -> str | None:
    """The team the charts highlight: one picked by clicking a table row (inside `spotlight`), else the visitor's
    team in this league (its label, as set by app.py); None outside a league page."""
    try:
        return st.session_state.get("fl_spot") or st.session_state.get("fl_table_team")
    except Exception:  # noqa: BLE001 - outside a Streamlit run
        return None


def _my_label() -> str | None:
    try:
        return st.session_state.get("fl_table_team")
    except Exception:  # noqa: BLE001
        return None


def _spot() -> str | None:
    try:
        return st.session_state.get("fl_spot")
    except Exception:  # noqa: BLE001
        return None


def picked_team(selection, teams: list) -> str | None:
    """The team in the row a visitor selected ({"selection": {"rows": [i]}}), or None."""
    try:
        rows = list(selection["selection"]["rows"])
    except (TypeError, KeyError):
        return None
    return teams[rows[0]] if rows and 0 <= rows[0] < len(teams) else None


@contextmanager
def spotlight(key: str):
    """Within the block, charts highlight the team picked in table `key` (falling back to yours). The table can sit
    below its chart: the pick is read from the previous run's selection and team order, kept in session state."""
    ss = st.session_state
    team = picked_team(ss.get(f"{key}_sel"), ss.get(f"{key}_teams") or [])
    ss["fl_spot"] = team
    try:
        yield team
    finally:
        ss["fl_spot"] = None


_UNSET = object()


def heat_color(field: str, title: str | None = None, fmt: str = ".0%"):
    """Colour a chart's marks on the tables' sequential heat scale (light to deep blue), so a chart and the table
    beside it read the same way. The palest step is skipped: it vanishes against the page in both themes. Don't dim
    other teams on top of it (you_opacity): that muddies the blues; mark yours with you_stroke and you_label."""
    legend = alt.Legend(title=title, format=fmt, gradientLength=160) if title else None
    return alt.Color(f"{field}:Q", scale=alt.Scale(range=P.sequential[1:]), legend=legend)


def you_opacity(field: str = "team", me=_UNSET):
    """Full strength for your team's marks, DIM for everyone else; no dimming when no team is chosen."""
    me = me_name() if me is _UNSET else me
    if me is None:
        return alt.value(1)
    return alt.condition(f"datum[{json.dumps(field)}] === {json.dumps(me)}", alt.value(1), alt.value(DIM))


def you_stroke(field: str = "team", me=_UNSET):
    """An ink outline on your team's marks only."""
    me = me_name() if me is _UNSET else me
    if me is None:
        return alt.value(None)
    return alt.condition(f"datum[{json.dumps(field)}] === {json.dumps(me)}", alt.value(P.ink), alt.value(None))


def you_axis(me=_UNSET, **kw) -> alt.Axis:
    """A category axis whose label for your team is ink and bold."""
    me = me_name() if me is _UNSET else me
    if me is None:
        return alt.Axis(**kw)
    test = f"datum.value === {json.dumps(me)}"
    return alt.Axis(labelFontWeight={"condition": {"test": test, "value": 700}, "value": 400},
                    labelColor={"condition": {"test": test, "value": P.ink}, "value": P.ink2}, **kw)


def you_label(df: pd.DataFrame, field: str, x: str, y: str, text, me=_UNSET, dx: int = 8, align: str = "left"):
    """A direct label on your team's mark ("You · +1.27 wins"); an empty layer when no team is chosen."""
    me = me_name() if me is _UNSET else me
    rows = df[df[field] == me].copy() if me is not None else df.iloc[0:0].copy()
    who = str(me) if me == _spot() and me != _my_label() else "You"   # a spotlit team is named, not called "You"
    rows["_you"] = [text(r).replace("You ·", f"{who} ·", 1) for r in rows.itertuples()]
    return alt.Chart(rows).mark_text(align=align, dx=dx, fontSize=12, fontWeight=600, color=P.ink).encode(
        x=x, y=y, text="_you:N")


def chart(c: alt.Chart) -> alt.Chart:
    """The site's chart style: hairline grid from the site tokens, no gridlines or ticks on category axes,
    about six ticks on number axes, top legends that don't clip, transparent background, Barlow."""
    # .configure() replaces the whole config, so it goes first and the specific settings after it
    return (c.configure(font="Barlow, system-ui, -apple-system, 'Segoe UI', sans-serif", background="transparent")
            .configure_axis(gridColor=P.grid, domain=False, ticks=False, labelColor=P.ink2, titleColor=P.ink2,
                            labelFontSize=12, titleFontSize=12, titleFontWeight="normal", labelPadding=6)
            .configure_axisBand(grid=False, labelFontSize=13)
            .configure_axisQuantitative(tickCount=6)
            .configure_axisTemporal(tickCount=6)
            .configure_view(strokeWidth=0)
            .configure_legend(labelColor=P.ink2, titleColor=P.ink2, orient="top", direction="horizontal",
                              labelLimit=0, symbolType="circle")
            .configure_title(color=P.ink))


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
          heat: str | None = None, heat_kind: str = "diverging", bars=(), select: str | None = None) -> None:
    """A dataframe that fits the page: the core columns by default, the rest behind an
    "All columns" toggle, and the identifying column pinned so it stays visible when scrolling.

    formats: {column: Streamlit column_config} for any shown column.
    heat / heat_kind / bars: table treatment B (ui/tables.py) for the table's key column and its totals.
    select: the team column; a visitor can then select a row to spotlight that team in the tab's chart
    (wrap the chart in `spotlight(key)`).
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
    pick = {}
    if select and select in df.columns:
        st.session_state[f"{key}_teams"] = df[select].tolist()
        pick = {"on_select": "rerun", "selection_mode": "single-row", "key": f"{key}_sel"}
        st.caption("Select a row (the box at its left) to spotlight that team in the chart.")
    dataframe(df[cols], hide_index=True, use_container_width=True, height=h, column_config=cfg,
              heat=heat if heat in cols else None, heat_kind=heat_kind, bars=[b for b in bars if b in cols], **pick)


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
    """Data caption under every league page's title (the page name): which league, and how fresh."""
    from ui.home import data_time     # ui.home imports this module
    platform = {"sleeper": "Sleeper", "espn": "ESPN"}.get(meta["platform"], meta["platform"])
    return (f"{md_escape(meta.get('name', ''))}, {platform}, season {meta['season']}, {meta['num_teams']} teams, "
            f"data from {data_time(meta['ingested_at'])}")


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
