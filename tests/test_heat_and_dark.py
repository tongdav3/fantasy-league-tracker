"""Dark board lifted above the sheet; heat only where it informs (design review H3, M3; 2026-12-20)."""
import pandas as pd

from ui import tables as T
from ui.common import _PALETTES
from ui.theme import TOKENS, contrast


def _ctx(styler):
    return {k: dict(v) for k, v in styler._compute().ctx.items()}


def test_dark_board_stands_out_from_the_sheet_and_tiles_from_the_board():
    d = TOKENS["dark"]
    assert contrast(d["board"], d["bg"]) >= 1.15 and contrast(d["tile"], d["board"]) >= 1.15
    assert contrast(d["bink"], d["board"]) >= 7 and contrast(d["bink2"], d["board"]) >= 4.5


def test_near_zero_heat_cells_have_no_fill():
    df = pd.DataFrame({"Team": ["a", "b", "c"], "Luck": [2.0, 0.1, -2.0]})
    for mode in ("light", "dark"):
        ctx = _ctx(T.style(df, heat="Luck", mode=mode, page="scores"))
        assert "background-color" not in ctx.get((1, 1), {}), mode
        assert ctx[(0, 1)]["background-color"] == _PALETTES[mode]["diverging"][0]


def test_lowest_sequential_bucket_is_unfilled_in_dark():
    df = pd.DataFrame({"Team": ["a", "b", "c"], "Eff": [0.80, 0.90, 1.0]})
    ctx = _ctx(T.style(df, heat="Eff", heat_kind="sequential", mode="dark", page="lineups"))
    assert "background-color" not in ctx.get((0, 1), {})
    assert ctx[(2, 1)]["background-color"] == _PALETTES["dark"]["sequential"][-1]


def test_no_heat_on_a_two_value_column():
    df = pd.DataFrame({"Team": ["a", "b", "c"], "Playoffs": [1.0, 1.0, 0.0]})
    ctx = _ctx(T.style(df, heat="Playoffs", heat_kind="sequential", mode="light", page="odds"))
    assert not any("background-color" in v for v in ctx.values())
