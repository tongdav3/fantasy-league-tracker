"""No code names or unexplained abbreviations on any page (copy deck, Plain-language fixes)."""
import json

import pytest
from streamlit.testing.v1 import AppTest

from tests.test_app_smoke import LEAGUES, PAGES, _render_page

FORBIDDEN = ["spec greedy", "playoff_week_start", "league_id", "VOR", "Proj. wins", "Elo K", "Boom rate",
             "Bust rate", "Weekly SD", '"SD"', '"CV"', "data pulled", "(+/- par)"]


def page_text(at) -> str:
    parts = []
    for kind in ("markdown", "caption", "subheader", "title", "info", "warning"):
        parts += [e.value for e in getattr(at, kind)]
    for m in at.metric:
        parts += [m.label, str(m.value), str(m.proto.delta)]
    for df in at.dataframe:
        parts += [json.dumps([str(c) for c in df.value.columns])]
        parts += [str(df.proto)]          # column_config help and labels
    parts += [e.label for e in at.expander]
    for w in [*at.selectbox, *at.number_input, *at.multiselect, *at.slider, *at.select_slider]:
        parts += [w.label, w.help or ""]
    parts += [json.dumps(json.loads(c.proto.spec)) for c in at.get("vega_lite_chart")]   # decoded, so quotes match
    return "\n".join(parts)


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("label", [l["ref"].label for l in LEAGUES])
@pytest.mark.parametrize("page", PAGES)
def test_no_jargon_on_any_page(label, page):
    at = AppTest.from_function(_render_page, args=(label, page), default_timeout=120)
    at.run()
    assert not at.exception
    text = page_text(at)
    allowed = {"Bust rate"} if page == "draft" else set()     # draft's Hit/Bust verdicts keep their names
    found = [w for w in FORBIDDEN if w in text and w not in allowed]
    assert not found, found


def test_data_caption_reads_data_from():
    from ui.common import league_caption
    meta = {"name": "Yards of $Fun", "platform": "sleeper", "season": "2026", "num_teams": 16,
            "starter_slots": ["QB", "RB"], "ingested_at": "2026-12-19T04:16:08"}
    cap = league_caption(meta)
    # review 2026-12-20: the page name is the title, so the league is named here; the lineup moved to Lineups › Method
    assert cap.startswith("Yards of \\$Fun, Sleeper, season 2026, 16 teams, data from ")
    assert "·" not in cap and "lineup" not in cap


def test_league_pages_are_titled_with_the_page_name():
    import config
    src = (config.PROJECT_ROOT / "app.py").read_text()
    assert "st.title(PAGE_TITLES[page])" in src and 'st.title(md_escape(meta["name"]))\n        st.caption' not in src


def _chart_titled_sd():
    import altair as alt
    import pandas as pd
    import streamlit as st
    st.altair_chart(alt.Chart(pd.DataFrame({"x": [1]})).mark_point().encode(x=alt.X("x:Q", title="SD")))


def test_scan_sees_quoted_chart_titles():
    at = AppTest.from_function(_chart_titled_sd)
    at.run()
    assert '"SD"' in page_text(at)


# ---- review 2026-12-20 ----------------------------------------------------------------------
def _visible(at, skip=()):
    import json
    texts = []
    for kind in ("markdown", "caption", "subheader", "info", "checkbox", "selectbox"):
        for e in getattr(at, kind):
            texts.append(str(getattr(e, "value", "")) + " " + str(getattr(e, "label", "")))
    for df in at.dataframe:
        v = df.value
        texts.append(" ".join(map(str, getattr(getattr(v, "data", v), "columns", []))))
    for ch in at.get("vega_lite_chart"):               # only what a visitor reads: titles, not data field names
        spec = json.dumps(json.loads(ch.proto.spec))
        texts += [m for m in __import__("re").findall(r'"title": "([^"]*)"', spec)]
    return [t for t in texts if not any(s in t for s in skip)]


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
def test_lineups_never_says_optimal_outside_the_method():
    from ui.tier2 import METHOD
    at = AppTest.from_function(_render_page, args=(LEAGUES[0]["ref"].label, "lineups"), default_timeout=180)
    at.run()
    bad = [t[:120] for t in _visible(at) if "optimal" in t.lower() and METHOD.strip()[:40] not in t]
    assert not bad, bad


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
def test_standings_names_say_what_they_measure():
    at = AppTest.from_function(_render_page, args=(LEAGUES[0]["ref"].label, "scores"), default_timeout=180)
    at.run()
    at.toggle(key="standings_all").set_value(True).run()     # the renamed columns sit behind "All columns"
    cols = " ".join(_visible(at))
    assert "Sched. luck" not in cols and "True rec." not in cols
    assert "Easier schedule (pts)" in cols and "Record + median" in cols


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
def test_bench_points_read_as_a_cost_not_the_blue_good_scale():
    from ui.common import _PALETTES
    at = AppTest.from_function(_render_page, args=(LEAGUES[0]["ref"].label, "lineups"), default_timeout=180)
    at.run()
    spec = next(ch.proto.spec for ch in at.get("vega_lite_chart") if "bench_left" in ch.proto.spec and '"rect"' in ch.proto.spec)
    assert _PALETTES["light"]["cost"][-1] in spec and _PALETTES["light"]["sequential"][-1] not in spec


BANNED = [r"\bTier [0-9]", r"\bspec\b", r"[Aa]s specified", r"config\.py", r"python ", r"\bVOE\b",
          r"[Rr]etrospective", r"\bnan\b", r"free_agent", r"trade_fill_factor"]


def _cells(at):
    out = []
    for df in at.dataframe:
        v = getattr(df.value, "data", df.value)
        out += [" ".join(map(str, getattr(v, "columns", [])))]
        if hasattr(v, "select_dtypes"):
            for col in v.select_dtypes(include="object").columns:
                out += [str(x) for x in v[col].tolist()]
    return out


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("label", [l["ref"].label for l in LEAGUES])
@pytest.mark.parametrize("page", PAGES)
def test_no_internal_words_or_raw_values(label, page):
    import re
    at = AppTest.from_function(_render_page, args=(label, page), default_timeout=180)
    at.run()
    texts = _visible(at) + _cells(at)
    bad = sorted({f"{pat} :: {t[:90]}" for t in texts for pat in BANNED if re.search(pat, t)})
    assert not bad, bad[:8]
    cells = _cells(at)
    assert "None" not in cells and "position" not in " ".join(cells[:1] if False else [c for c in cells if c == "position"])
