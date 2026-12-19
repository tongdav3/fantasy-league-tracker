"""Shared UI helpers."""
from ui.common import DEFAULT_SETTINGS, settings_note


def test_settings_note_none_at_defaults():
    assert settings_note(dict(DEFAULT_SETTINGS)) is None


def test_settings_note_lists_only_changes():
    p = {**DEFAULT_SETTINGS, "close_margin": 5.0, "include_playoffs": True}
    assert settings_note(p) == "Your settings: close games ≤ 5 pts, playoffs included"
    assert settings_note({**DEFAULT_SETTINGS, "elo_k": 30.0}) == "Your settings: Elo sensitivity 30"


def test_md_escape():
    from ui.common import md_escape
    assert md_escape("$5 *bet* [x](y) _z_") == "\\$5 \\*bet\\* \\[x\\]\\(y\\) \\_z\\_"


def test_team_options_keep_duplicate_names_distinct():
    import pandas as pd
    from ui.common import team_options
    teams = pd.DataFrame({"team_id": [2, 1, 3], "team_name": ["Team", "Team", "alpha"]})
    assert team_options(teams) == {3: "alpha", 1: "Team (#1)", 2: "Team (#2)"}
