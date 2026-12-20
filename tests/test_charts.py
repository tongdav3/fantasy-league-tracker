"""Charts: your team is the one full-strength mark with a direct label; on-brand base styling (2026-12-20)."""
import json

import altair as alt
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from tests.test_app_smoke import LEAGUES, _render_page
from ui import common as C

SLEEPER = next((l["ref"].label for l in LEAGUES if l["ref"].platform == "sleeper"), None)
needs = pytest.mark.skipif(SLEEPER is None, reason="no ingested Sleeper league")
ME = "davidt0ng"


def _spec(ch):
    return json.dumps(ch.to_dict(), ensure_ascii=False)


def _d(v):
    return v if isinstance(v, dict) else v.to_dict()


def test_you_opacity_dims_everyone_else():
    enc = _d(C.you_opacity("team", me="Alpha"))
    assert enc["condition"]["value"] == 1 and enc["value"] == C.DIM and "Alpha" in json.dumps(enc)


def test_no_team_no_dimming():
    assert _d(C.you_opacity("team", me=None)) == {"value": 1}


def test_your_axis_label_is_bold_ink():
    ax = json.dumps(C.you_axis(me="Alpha").to_dict())
    assert "Alpha" in ax and "labelFontWeight" in ax and "labelColor" in ax


def test_you_label_layer_names_you():
    df = pd.DataFrame({"team": ["Alpha", "Bravo"], "luck": [1.27, -2.0]})
    layer = C.you_label(df, "team", x="luck:Q", y="team:N", text=lambda r: f"You · {r.luck:+.2f} wins", me="Alpha")
    s = _spec(alt.Chart(df).mark_bar().encode(x="luck:Q", y="team:N") + layer)
    assert "You · +1.27 wins" in s and "Bravo" not in s.split("You ·")[1][:200]


def test_base_style_is_on_brand():
    s = _spec(C.chart(alt.Chart(pd.DataFrame({"a": [1], "b": ["x"]})).mark_bar().encode(x="a:Q", y="b:N")))
    cfg = json.loads(s)["config"]
    assert cfg["axisBand"]["grid"] is False and cfg["axisQuantitative"]["tickCount"] == 6
    assert cfg["axis"]["domain"] is False


@needs
@pytest.mark.parametrize("page", ["scores", "lineups", "draft", "odds"])
def test_every_league_page_chart_marks_your_team(page):
    at = AppTest.from_function(_render_page, args=(SLEEPER, page), default_timeout=180)
    at.session_state["fl_table_team"] = ME
    at.run()
    specs = [json.dumps(json.loads(ch.proto.spec), ensure_ascii=False) for ch in at.get("vega_lite_chart")]
    assert any(ME in s and "\"_you\"" in s for s in specs), page   # the label layer; its text travels as data


@needs
@pytest.mark.parametrize("page", ["scores", "lineups", "odds"])
def test_layered_team_charts_keep_their_value_order(page):
    """A layered chart drops sort="-x" (Vega-Lite can't merge it across layers) and falls back to A-Z."""
    at = AppTest.from_function(_render_page, args=(SLEEPER, page), default_timeout=180)
    at.session_state["fl_table_team"] = ME
    at.run()
    for ch in at.get("vega_lite_chart"):
        spec = json.loads(ch.proto.spec)
        for layer in spec.get("layer", []):
            y = layer.get("encoding", {}).get("y", {})
            assert not (y.get("field") == "team" and y.get("sort") == "-x"), page


@needs
@pytest.mark.parametrize("page,field", [("lineups", "efficiency"), ("scores", "boom_rate"), ("odds", "p_title")])
def test_team_charts_carry_the_tables_colour(page, field):
    """The owner found efficiency, consistency and title charts grey next to the coloured tables (2026-12-20)."""
    from ui.tables import SLATE
    at = AppTest.from_function(_render_page, args=(SLEEPER, page), default_timeout=180)
    at.session_state["fl_table_team"] = ME
    at.run()
    specs = [json.loads(ch.proto.spec) for ch in at.get("vega_lite_chart")]
    assert not any(c in json.dumps(sp) for sp in specs for c in SLATE.values()), page
    colours = [layer.get("encoding", {}).get("color", {}).get("field") for sp in specs
               for layer in sp.get("layer", [sp])]
    assert field in colours, page
