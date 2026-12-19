"""Shared UI helpers."""
from ui.common import DEFAULT_SETTINGS, settings_note


def test_settings_note_none_at_defaults():
    assert settings_note(dict(DEFAULT_SETTINGS)) is None


def test_settings_note_lists_only_changes():
    p = {**DEFAULT_SETTINGS, "close_margin": 5.0, "include_playoffs": True}
    assert settings_note(p) == "Your settings: close games ≤ 5 pts, playoffs included"
    assert settings_note({**DEFAULT_SETTINGS, "elo_k": 30.0}) == "Your settings: Elo sensitivity 30"
