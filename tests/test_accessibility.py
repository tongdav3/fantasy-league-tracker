"""Accessibility audit fixes (docs/design/accessibility-fantasy-league-tracker.md)."""
import ast
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from tests.test_app_smoke import LEAGUES, _render_page

UI = sorted((config.PROJECT_ROOT / "ui").glob("*.py")) + [config.PROJECT_ROOT / "app.py"]


def _calls(attr: str):
    for path in UI:
        src = path.read_text()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == attr:
                yield path.name, node, ast.get_source_segment(src, node) or ""


def test_no_coloured_caption_spans():
    bad = [(f, n.lineno) for kind in ("caption", "markdown") for f, n, seg in _calls(kind) if "P.ink2" in seg]
    assert not bad, bad


def test_descriptive_metrics_have_no_arrow():
    bad = []
    for f, n, seg in _calls("metric"):
        kw = {k.arg: ast.unparse(k.value) for k in n.keywords}
        if kw.get("delta_color") == "'off'" and kw.get("delta_arrow") != "'off'":
            bad.append((f, n.lineno))
    assert not bad, bad


def _draft(label):
    at = AppTest.from_function(_render_page, args=(label, "draft"), default_timeout=120)
    at.run()
    assert not at.exception
    return at


needs_league = pytest.mark.skipif(not LEAGUES, reason="no ingested leagues in data/")
FIRST = LEAGUES[0]["ref"].label if LEAGUES else None


@needs_league
def test_draft_chart_encodes_verdict_by_shape():
    spec = json.loads(_draft(FIRST).get("vega_lite_chart")[0].proto.spec)
    layers = [spec] + spec.get("layer", [])
    enc = next(l["encoding"] for l in layers if "encoding" in l and "shape" in l["encoding"])
    assert enc["shape"]["field"] == "verdict"
    assert "#8a8a8a" in json.dumps(enc["color"])


@needs_league
def test_draft_charts_have_table_views():
    at = _draft(FIRST)
    assert sum(e.label.startswith("Table view") for e in at.expander) >= 3


def test_top_nav_focus_rule():
    at = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=60)
    at.run()
    css = "".join(h.proto.body for h in at.get("html"))
    assert '[data-testid="stTopNavLink"]:focus-visible' in css and "outline: 2px solid" in css
