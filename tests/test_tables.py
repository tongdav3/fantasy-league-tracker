"""Table treatment B (owner, 2026-12-20): your team's row highlighted, signed numbers coloured, a heat scale on
each table's key column, and bars for totals and percentages. Pure styling: values are never changed."""
import math

import pandas as pd
import streamlit as st

from ui import tables as T
from ui.common import _PALETTES

LIGHT = _PALETTES["light"]


def _df():
    return pd.DataFrame({"Team": ["Alpha", "Bravo", "Charlie"], "Luck": [2.0, -1.0, 0.0], "PF": [1500.0, 1400.0, 1300.0],
                         "Hit rate": [0.5, 0.25, 0.75]})


def _ctx(styler):
    return {k: dict(v) for k, v in styler._compute().ctx.items()}


def test_signed_columns_come_from_the_formats():
    f = {"Luck": st.column_config.NumberColumn(format="%+.2f"), "PF": st.column_config.NumberColumn(format="%.1f")}
    assert T.signed_columns(f) == ["Luck"]


def test_your_team_row_is_tinted_and_bold():
    ctx = _ctx(T.style(_df(), my_team="Bravo", mode="light", page="scores"))
    row = {c: ctx[(1, c)] for c in range(4)}
    assert all(v["font-weight"] == "600" and v["background-color"].startswith("rgba(") for v in row.values())
    assert "background-color" not in ctx.get((0, 0), {})


def test_no_team_no_highlight():
    ctx = _ctx(T.style(_df(), my_team=None, mode="light", page="scores"))
    assert not any("background-color" in v or "font-weight" in v for v in ctx.values())


def test_team_found_in_the_index_too():
    df = _df().set_index("Team")
    assert (1, 0) in _ctx(T.style(df, my_team="Bravo", mode="light", page="scores"))


def test_signed_numbers_blue_good_red_bad():
    ctx = _ctx(T.style(_df(), signed=["Luck"], mode="light", page="scores"))
    assert ctx[(0, 1)]["color"] == LIGHT["diverging"][0] and ctx[(1, 1)]["color"] == LIGHT["diverging"][4]
    assert "color" not in ctx.get((2, 1), {})


def test_diverging_heat_is_symmetric_about_zero():
    ctx = _ctx(T.style(_df(), heat="Luck", mode="light", page="scores"))
    assert ctx[(0, 1)]["background-color"] == LIGHT["diverging"][0]   # +2.0 is the largest swing
    assert ctx[(1, 1)]["background-color"] == LIGHT["diverging"][3]   # -1.0 is half of it
    assert "background-color" not in ctx.get((2, 1), {})          # zero is neutral: left unfilled


def test_sequential_heat_runs_low_to_high():
    ctx = _ctx(T.style(_df(), heat="Hit rate", heat_kind="sequential", mode="light", page="scores"))
    assert ctx[(2, 3)]["background-color"] == LIGHT["sequential"][-1]
    assert ctx[(1, 3)]["background-color"] == LIGHT["sequential"][0]


def test_strong_heat_cells_get_readable_text():
    ctx = _ctx(T.style(_df(), heat="Luck", mode="light", page="scores"))
    assert ctx[(0, 1)]["color"] == LIGHT["cell_text_strong"]


def test_heat_skips_missing_values():
    df = _df().assign(Luck=[1.0, math.nan, -1.0])
    assert "background-color" not in _ctx(T.style(df, heat="Luck", mode="light", page="scores")).get((1, 1), {})


def test_bars_span_the_data():
    cfg = T.bar_configs(_df(), ["PF", "Hit rate"], {"PF": st.column_config.NumberColumn(format="%.1f")}, mode="light")
    assert cfg["PF"]["type_config"]["min_value"] == 0 and cfg["PF"]["type_config"]["max_value"] == 1500.0
    assert cfg["PF"]["type_config"]["format"] == "%.1f"


def test_rates_show_as_whole_percents_on_a_full_scale():
    """A 0–1 rate is shown x100 as a whole percent, and its bar is full only at 100%."""
    df = T.percent_bars(_df(), ["Hit rate"])
    assert df["Hit rate"].tolist() == [50.0, 25.0, 75.0]
    cfg = T.bar_configs(df, ["Hit rate"], {}, mode="light", shares={"Hit rate"})
    assert cfg["Hit rate"]["type_config"]["format"] == "%.0f%%" and cfg["Hit rate"]["type_config"]["max_value"] == 100


def test_whole_number_bars_have_no_decimals():
    df = pd.DataFrame({"Close games": [4.0, 3.0, 0.0]})
    assert T.bar_configs(df, ["Close games"], {}, mode="light")["Close games"]["type_config"]["format"] == "%d"


def test_amount_bars_are_neutral_slate_not_the_good_blue():
    cfg = T.bar_configs(_df(), ["PF"], {}, mode="dark")
    assert cfg["PF"]["type_config"]["color"] == T.SLATE["dark"]


def test_values_are_never_changed():
    df = _df()
    assert T.style(df, my_team="Alpha", heat="Luck", signed=["Luck"], mode="light", page="scores").data.equals(df)


def test_every_league_page_table_goes_through_the_helper():
    """No raw st.dataframe on the league pages: every table gets your-team highlight and signed colours."""
    import ast
    import config
    bad = []
    for name in ("tier1.py", "tier2.py", "draft.py", "tier3.py", "tier4.py", "common.py"):
        src = (config.PROJECT_ROOT / "ui" / name).read_text()
        for node in ast.walk(ast.parse(src)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "dataframe"
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "st"):
                bad.append(f"{name}:{node.lineno}")
    assert not bad, bad


def test_app_sets_the_table_context_before_a_league_page():
    import config
    src = (config.PROJECT_ROOT / "app.py").read_text()
    assert "table_style.set_context(" in src


def test_unformatted_numbers_keep_streamlits_tidy_display():
    """A Styler drops Streamlit's automatic number formatting; whole numbers must not read 11.000000."""
    df = pd.DataFrame({"Team": ["A", "B"], "Wins": [11.0, 7.0], "Avg": [101.23456, 99.5], "Pct": [0.5, 0.25]})
    html = T.style(df, mode="light", page="odds", formatted={"Pct"}).to_html()
    assert "11.000000" not in html and ">11<" in html and ">101.2346<" in html and ">99.5<" in html
    assert "0.500000" in html   # a column with its own Streamlit format is left to Streamlit



# ---- Sparklines (design review bigger idea 3; 2026-12-20)
def test_sparkline_is_a_slate_line_chart():
    cfg = T.sparkline("Weekly scores", mode="dark")
    assert cfg["type_config"]["type"] == "line_chart" and cfg["type_config"]["color"] == T.SLATE["dark"]
    assert cfg["label"] == "Weekly scores"


def test_spark_values_runs_week_by_week_per_team():
    long = pd.DataFrame({"team_id": [1, 1, 2, 2], "week": [2, 1, 1, 2], "v": [20.0, 10.0, 5.0, 6.0]})
    assert T.spark_values(long, "v", [2, 1, 3]) == [[5.0, 6.0], [10.0, 20.0], []]
