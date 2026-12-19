"""Shared core: week finality, final-data cache, schema validation."""
import json

import pandas as pd
import pytest

from core import positions, schema
from core.http import CachedHttp


def test_window_mid_season_has_one_week_grace():
    w = schema.make_window(start_week=1, regular_season_end=14, season_over=False,
                           current_week=15, last_league_week=17, final_after=2)
    assert (w.last_week, w.final_through, w.current_week) == (15, 13, 15)
    assert w.is_final(13) and not w.is_final(14)


def test_window_season_over_is_all_final():
    w = schema.make_window(start_week=1, regular_season_end=14, season_over=True,
                           current_week=None, last_league_week=17, final_after=2)
    assert w.weeks == list(range(1, 18)) and w.is_final(17)


def test_final_data_is_refetched_once_then_cached(tmp_path, monkeypatch):
    http = CachedHttp(tmp_path, per_minute=10_000)
    calls = []
    monkeypatch.setattr(http, "_fetch", lambda *a, **k: calls.append(1) or {"v": len(calls)})
    http.get_json("u", "k", ttl=10_000)
    assert http.get_json("u", "k", ttl=10_000) == {"v": 1}   # within TTL -> cache
    assert http.get_json("u", "k", final=True) == {"v": 2}   # became final -> one fresh fetch
    assert http.get_json("u", "k", final=True) == {"v": 2}   # then cached forever
    assert len(calls) == 2
    assert "k" in json.loads((tmp_path / "_final_manifest.json").read_text())


def test_transform_applied_before_caching_and_cookies_not_stored(tmp_path, monkeypatch):
    http = CachedHttp(tmp_path, per_minute=10_000)
    monkeypatch.setattr(http, "_fetch", lambda *a, **k: {"keep": 1, "big": "x" * 100})
    http.get_json("u", "k", ttl=10, cookies={"espn_s2": "SECRET"},
                  transform=lambda d: {k: v for k, v in d.items() if k != "big"})
    text = (tmp_path / "k.json").read_text()
    assert json.loads(text) == {"keep": 1} and "SECRET" not in text


def test_schema_rejects_missing_columns():
    tables = {n: pd.DataFrame(columns=c) for n, c in schema.TABLES.items()}
    meta = {k: None for k in schema.META_KEYS} | {"platform": "x"}
    with pytest.raises(schema.SchemaError, match="teams: empty"):
        schema.validate(tables, meta)
    tables["teams"] = pd.DataFrame({"team_id": [1]})
    with pytest.raises(schema.SchemaError, match="missing columns"):
        schema.validate(tables, meta)


def test_qb_slot_count():
    assert positions.qb_slot_count(["QB", "RB", "FLEX"]) == 1
    assert positions.qb_slot_count(["QB", "SUPER_FLEX"]) == 2
