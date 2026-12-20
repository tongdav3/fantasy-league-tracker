"""Default table columns fit a phone (PRODUCT.md): team first, the key column next, at most 5 (review 2026-12-20)."""
import pytest
from streamlit.testing.v1 import AppTest

from tests.test_app_smoke import LEAGUES, _render_page

SLEEPER = next((l["ref"].label for l in LEAGUES if l["ref"].platform == "sleeper"), None)
needs = pytest.mark.skipif(SLEEPER is None, reason="no ingested Sleeper league")

# page, a column that identifies the table, the expected first two columns
MAIN = [("scores", "Luck", ["Team", "Luck"]), ("lineups", "Efficiency", ["Team", "Efficiency"]),
        ("draft", "+/- par", ["Team", "+/- par"]), ("moves", "Net points", ["Team", "Net points"]),
        ("odds", "Playoffs", ["Team", "Playoffs"])]


def _cols(at):
    out = []
    for df in at.dataframe:
        v = getattr(df.value, "data", df.value)
        cfg = df.proto.columns if hasattr(df.proto, "columns") else ""
        out.append([str(c) for c in v.columns])
    return out


@needs
@pytest.mark.parametrize("page,key,first", MAIN)
def test_main_table_leads_with_team_and_key_column(page, key, first):
    at = AppTest.from_function(_render_page, args=(SLEEPER, page), default_timeout=180)
    at.session_state["fl_table_team"] = "davidt0ng"
    at.run()
    tables = [c for c in _cols(at) if key in c and c[0] == "Team"]
    assert tables, f"no table with {key} on {page}"
    assert tables[0][:2] == first and len(tables[0]) <= 5, tables[0]
