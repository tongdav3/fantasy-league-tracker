"""The Streamlit theme matches docs/design/visual-direction.md."""
import tomllib

import config

CFG = config.PROJECT_ROOT / ".streamlit" / "config.toml"
PALETTE = {
    "light": {"backgroundColor": "#f3f3f0", "secondaryBackgroundColor": "#ebebe6", "textColor": "#121417",
              "borderColor": "#d8d9d3", "primaryColor": "#2a62d6", "linkColor": "#2a62d6"},
    "dark": {"backgroundColor": "#0d1118", "secondaryBackgroundColor": "#141a24", "textColor": "#e8ebef",
             "borderColor": "#232a36", "primaryColor": "#5b8cff", "linkColor": "#5b8cff"},
}
SIDEBAR = {"light": "#ebebe6", "dark": "#0a0d13"}
FONTS = [("Barlow", "Barlow-Regular.ttf", "400"), ("Barlow", "Barlow-Medium.ttf", "500"),
         ("Barlow", "Barlow-SemiBold.ttf", "600"), ("Barlow", "Barlow-Bold.ttf", "700"),
         ("Barlow Semi Condensed", "BarlowSemiCondensed-SemiBold.ttf", "600")]


def test_theme_matches_visual_direction():
    c = tomllib.loads(CFG.read_text())
    assert c["server"]["enableStaticServing"] is True
    assert c["browser"]["gatherUsageStats"] is False
    t = c["theme"]
    assert t["font"] == "Barlow, sans-serif"
    assert t["fontFaces"] == [{"family": f, "url": f"app/static/fonts/{n}", "weight": w} for f, n, w in FONTS]
    for mode, colours in PALETTE.items():
        for key, value in colours.items():
            assert t[mode][key] == value, (mode, key)
        assert t[mode]["sidebar"]["backgroundColor"] == SIDEBAR[mode]


def test_font_file_is_in_the_repo():
    for _, n, _ in FONTS:
        assert (config.PROJECT_ROOT / "static" / "fonts" / n).stat().st_size > 50_000, n
    assert (config.PROJECT_ROOT / "static" / "fonts" / "OFL-Barlow.txt").exists()
