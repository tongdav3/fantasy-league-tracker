"""Select a table row to spotlight that team in the tab's chart (design review bigger idea 2; 2026-12-20)."""
import pandas as pd
import pytest

from ui import common
from tests.test_your_team_defaults import SLEEPER, needs, _run


def test_picked_team_reads_the_row_selection():
    teams = ["a", "b", "c"]
    assert common.picked_team({"selection": {"rows": [1], "columns": []}}, teams) == "b"
    assert common.picked_team({"selection": {"rows": []}}, teams) is None
    assert common.picked_team(None, teams) is None
    assert common.picked_team({"selection": {"rows": [9]}}, teams) is None   # stale pick after the data changed


def test_spotlight_highlights_the_pick_then_falls_back(monkeypatch):
    ss = {"fl_table_team": "me", "standings_teams": ["x", "me"], "standings_sel": {"selection": {"rows": [0]}}}
    monkeypatch.setattr(common.st, "session_state", ss)
    with common.spotlight("standings") as team:
        assert team == "x" and common.me_name() == "x"
        label = common.you_label(pd.DataFrame({"team": ["x", "me"], "v": [1, 2]}), "team", x="v:Q", y="team:N",
                                 text=lambda r: f"You · {r.v}")
        assert label.data["_you"].tolist() == ["x · 1"]       # a spotlit team is named, not called "You"
    assert common.me_name() == "me"                            # outside the block: your team again
    with common.spotlight("efficiency") as team:               # nothing picked there
        assert team is None and common.me_name() == "me"


@needs
@pytest.mark.parametrize("page,key", [("scores", "standings_sel"), ("lineups", "efficiency_sel"),
                                      ("draft", "draft_rank_sel")])
def test_main_tables_offer_row_selection(page, key):
    at = _run(page)
    keyed = [d for d in at.dataframe if d.proto.id.endswith("-" + key)]
    assert len(keyed) == 1 and list(keyed[0].proto.selection_mode), key
    assert any("spotlight that team" in c.value for c in at.caption)
