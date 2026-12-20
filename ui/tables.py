"""Table treatment B (DESIGN.md, owner 2026-12-20): your team's row tinted in the page's line colour, signed
numbers blue when good and red when bad, a heat scale on each table's key column, and bars for totals and
percentages. Streamlit draws tables on a canvas, so this works through a pandas Styler (cell colours) and
ProgressColumn (bars); values are never changed, so sorting and search behave as before."""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from ui.common import _PALETTES, theme_mode
from ui.theme import PAGE_COLOURS

TEAM_COLUMNS = ("Team", "team", "Team A", "Team B")


def set_context(my_team: str | None, page: str) -> None:
    """Called by app.py before a page renders: whose row to highlight, and which line colour to tint with."""
    st.session_state["fl_table_team"] = my_team
    st.session_state["fl_table_page"] = page


def my_team() -> str | None:
    """The visitor's chosen team in this league (its display label), or None."""
    return _context()[0]


def team_index(options: list, my_team: str | None, fallback: int = 0) -> int:
    """Where a picker should start: on the visitor's team when it's an option, else at `fallback`."""
    return options.index(my_team) if my_team is not None and my_team in options else fallback


def with_my_team(default: list, options: list, my_team: str | None, n: int = 3) -> list:
    """A highlight list of up to n names that always includes the visitor's team (first) when it's an option."""
    if my_team is None or my_team not in options:
        return default[:n]
    return [my_team] + [d for d in default if d != my_team][:n - 1]


def _context() -> tuple[str | None, str]:
    try:
        return st.session_state.get("fl_table_team"), st.session_state.get("fl_table_page", "home")
    except Exception:  # noqa: BLE001 - outside a Streamlit run
        return None, "home"


def signed_columns(formats: dict | None) -> list[str]:
    """Columns whose number format shows a sign ("%+...") are good-or-bad measures."""
    out = []
    for col, cfg in (formats or {}).items():
        fmt = ((cfg or {}).get("type_config") or {}).get("format") if isinstance(cfg, dict) else None
        if isinstance(fmt, str) and "%+" in fmt:
            out.append(col)
    return out


def _rgba(hex_: str, alpha: float) -> str:
    r, g, b = (int(hex_.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def style(df: pd.DataFrame, *, my_team: str | None = None, signed=(), heat: str | None = None,
          heat_kind: str = "diverging", mode: str = "light", page: str = "home", formatted=frozenset()):
    pal = _PALETTES[mode]
    styler = df.style
    tidy = [c for c in df.columns if c not in formatted and pd.api.types.is_float_dtype(df[c])]
    if tidy:
        styler = styler.format(_tidy, subset=tidy, na_rep="")
    if my_team is not None:
        tint = _rgba(PAGE_COLOURS.get(page, PAGE_COLOURS["home"])[mode], 0.18 if mode == "dark" else 0.12)
        cols = [c for c in TEAM_COLUMNS if c in df.columns]
        in_index = df.index.astype(str) == str(my_team)

        def you(row):
            hit = bool(in_index[df.index.get_loc(row.name)]) if not cols else any(row[c] == my_team for c in cols)
            return [f"background-color:{tint};font-weight:600" if hit else "" for _ in row]
        styler = styler.apply(you, axis=1)
    for col in [c for c in signed if c in df.columns]:
        styler = styler.map(lambda v: (f"color:{pal['diverging'][0]}" if _finite(v) and v > 0.005 else
                                       f"color:{pal['diverging'][4]}" if _finite(v) and v < -0.005 else ""),
                            subset=[col])
    if heat is not None and heat in df.columns:
        vals = pd.to_numeric(df[heat], errors="coerce")
        if vals.dropna().nunique() <= 2:   # a yes/no column: colour adds nothing the number doesn't say
            vals = vals.iloc[0:0]
        if vals.notna().any():
            styler = styler.map(_heat_fn(vals, heat_kind, pal, dark=mode == "dark"), subset=[heat])
    return styler


def _tidy(v) -> str:
    """Streamlit's own look for a float with no format: whole numbers bare, others to at most 4 decimals."""
    if not _finite(v):
        return ""
    return f"{v:.0f}" if float(v).is_integer() else f"{v:.4f}".rstrip("0").rstrip(".")


def _heat_fn(vals: pd.Series, kind: str, pal: dict, dark: bool = False):
    if kind == "sequential":
        lo, hi = float(vals.min()), float(vals.max())
        steps = pal["sequential"]

        def idx(v):
            return 0 if hi == lo else round((v - lo) / (hi - lo) * (len(steps) - 1))

        def strong(i):
            return i >= len(steps) - 2
    else:
        lim = float(vals.abs().max()) or 1.0
        steps = pal["diverging"]

        def idx(v):
            return round((1 - max(-1.0, min(1.0, v / lim))) * 2)

        def strong(i):
            return i in (0, len(steps) - 1)

    # Unfilled where the colour would say nothing: the neutral middle of a diverging scale, and in dark
    # mode the lowest sequential step (it sits next to the surface and reads as a smudge).
    blank = {2} if kind != "sequential" else ({0} if dark else set())

    def fn(v):
        if not _finite(v):
            return ""
        i = idx(float(v))
        if i in blank:
            return ""
        text = pal["cell_text_strong"] if strong(i) else pal["cell_text"]
        return f"background-color:{steps[i]};color:{text}"
    return fn


SLATE = {"light": "#7b8494", "dark": "#8b95a5"}   # amount-only bars: neutral, so blue and red keep meaning good and bad


def sparkline(label: str | None = None, help: str | None = None, mode: str | None = None,
              y_min: float | None = None, y_max: float | None = None) -> dict:
    """A small week-by-week line in a table cell, in the neutral slate (it shows a shape, not good or bad)."""
    return st.column_config.LineChartColumn(label, help=help, y_min=y_min, y_max=y_max,
                                            color=SLATE[mode or theme_mode()])


def spark_values(long: pd.DataFrame, value: str, index, key: str = "team_id", week: str = "week") -> list[list[float]]:
    """One list per id in `index`, the value week by week in week order (empty when the id has none)."""
    wide = long.pivot_table(index=key, columns=week, values=value, aggfunc="first").sort_index(axis=1)
    return [[float(v) for v in wide.loc[i].dropna()] if i in wide.index else [] for i in index]


def _is_rate(vals: pd.Series) -> bool:
    return bool(len(vals)) and bool(((vals >= 0) & (vals <= 1)).all())


def percent_bars(df: pd.DataFrame, cols) -> pd.DataFrame:
    """Rate columns (every value between 0 and 1) shown x100, so they read as whole percents."""
    df = df.copy()
    for c in [c for c in cols if c in df.columns]:
        vals = pd.to_numeric(df[c], errors="coerce")
        if _is_rate(vals.dropna()):
            df[c] = vals * 100
    return df


def bar_configs(df: pd.DataFrame, bars, formats: dict | None, mode: str = "light", shares=frozenset()) -> dict:
    """A thin slate bar behind each listed number column, from zero (or the lowest value, if negative) to the
    highest. A rate (listed in `shares`, already x100) is a whole percent on a 0–100 bar; a whole-number column
    shows no decimals."""
    out = {}
    for col in [c for c in bars if c in df.columns]:
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        if vals.empty:
            continue
        old = (formats or {}).get(col) or {}
        fmt = (old.get("type_config") or {}).get("format")
        if col in shares:
            fmt, lo, hi = "%.0f%%", 0, 100
        else:
            fmt = fmt or ("%d" if (vals % 1 == 0).all() else "%.1f")
            lo, hi = min(0, float(vals.min())), float(vals.max())
        out[col] = {**st.column_config.ProgressColumn(format=fmt, min_value=lo, max_value=hi, color=SLATE[mode]),
                    **{k: old[k] for k in ("label", "help", "pinned", "width") if old.get(k) is not None}}
    return out


def dataframe(df: pd.DataFrame, *, heat: str | None = None, heat_kind: str = "diverging", bars=(),
              column_config: dict | None = None, **kwargs):
    """st.dataframe with treatment B; same arguments, plus heat/heat_kind/bars."""
    my_team, page = _context()
    mode = theme_mode()
    cfg = dict(column_config or {})
    shares = {c for c in bars if c in df.columns and _is_rate(pd.to_numeric(df[c], errors="coerce").dropna())}
    df = percent_bars(df, shares)
    styler = style(df, my_team=my_team, signed=signed_columns(cfg), heat=heat, heat_kind=heat_kind,
                   mode=mode, page=page, formatted=set(cfg) | set(bars))
    cfg.update(bar_configs(df, bars, cfg, mode=mode, shares=shares))
    return st.dataframe(styler, column_config=cfg, **kwargs)
