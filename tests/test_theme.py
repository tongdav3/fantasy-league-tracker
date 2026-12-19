"""The Streamlit theme matches docs/design/visual-direction.md."""
import tomllib

import config

CFG = config.PROJECT_ROOT / ".streamlit" / "config.toml"
PALETTE = {
    "light": {"backgroundColor": "#f6f7f8", "secondaryBackgroundColor": "#eceef1", "textColor": "#15181c",
              "borderColor": "#dfe2e6", "primaryColor": "#2d5bd7", "linkColor": "#2d5bd7"},
    "dark": {"backgroundColor": "#12151a", "secondaryBackgroundColor": "#1a1e25", "textColor": "#e7eaee",
             "borderColor": "#272c34", "primaryColor": "#3f6be0", "linkColor": "#7da2ff"},
}
SIDEBAR = {"light": "#eff1f3", "dark": "#0e1115"}


def test_theme_matches_visual_direction():
    c = tomllib.loads(CFG.read_text())
    assert c["server"]["enableStaticServing"] is True
    assert c["browser"]["gatherUsageStats"] is False
    t = c["theme"]
    assert t["font"] == "Geist, sans-serif"
    assert t["fontFaces"] == [{"family": "Geist", "url": "app/static/fonts/Geist-Variable.ttf", "weight": "100 900"}]
    for mode, colours in PALETTE.items():
        for key, value in colours.items():
            assert t[mode][key] == value, (mode, key)
        assert t[mode]["sidebar"]["backgroundColor"] == SIDEBAR[mode]


def test_font_file_is_in_the_repo():
    assert (config.PROJECT_ROOT / "static" / "fonts" / "Geist-Variable.ttf").stat().st_size > 100_000
