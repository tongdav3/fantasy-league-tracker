"""Render the Streamlit app for every league in the local store and fail on
any exception. Skipped when no league has been ingested yet."""
import pytest
from streamlit.testing.v1 import AppTest

import config
from core import store

LEAGUES = store.list_ingested(config.Config())


@pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
@pytest.mark.parametrize("label", [l["ref"].label for l in LEAGUES])
@pytest.mark.parametrize("page,n_tabs", [("Team scores (Tier 1)", 7), ("Lineups & players (Tier 2)", 8),
                                         ("Acquisitions, trades & values (Tier 3)", 8),
                                         ("Odds & history (Tier 4)", 5)])
def test_app_renders_league(label, page, n_tabs):
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=120)
    at.session_state["selected"] = label
    at.session_state["page"] = page
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) == n_tabs
