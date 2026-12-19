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
    meta = {"platform": "sleeper", "season": "2026", "num_teams": 16, "starter_slots": ["QB", "RB"],
            "ingested_at": "2026-12-19T04:16:08"}
    cap = league_caption(meta)
    assert cap.startswith("Sleeper, season 2026, 16 teams, lineup QB / RB, data from ")
    assert "·" not in cap


def _chart_titled_sd():
    import altair as alt
    import pandas as pd
    import streamlit as st
    st.altair_chart(alt.Chart(pd.DataFrame({"x": [1]})).mark_point().encode(x=alt.X("x:Q", title="SD")))


def test_scan_sees_quoted_chart_titles():
    at = AppTest.from_function(_chart_titled_sd)
    at.run()
    assert '"SD"' in page_text(at)
