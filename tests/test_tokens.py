"""Departure board tokens (DESIGN.md): readable text and visible line colours in both themes."""
from ui.theme import PAGE_COLOURS, TOKENS, contrast, css_vars


def test_text_contrast_both_themes():
    for mode, t in TOKENS.items():
        assert contrast(t["ink"], t["bg"]) >= 7, mode
        assert contrast(t["ink2"], t["bg"]) >= 4.5, mode
        assert contrast(t["bink"], t["board"]) >= 7, mode
        assert contrast(t["bink2"], t["board"]) >= 4.5, mode
        assert contrast(t["hotink"], t["hot"]) >= 7, mode


def test_page_colours_are_visible_marks():
    for page, modes in PAGE_COLOURS.items():
        for mode, c in modes.items():
            assert contrast(c, TOKENS[mode]["bg"]) >= 3, (page, mode)


def test_six_pages_have_colours():
    assert set(PAGE_COLOURS) == {"home", "scores", "lineups", "draft", "moves", "odds"}


def test_contrast_known_values():
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
    assert contrast("#777777", "#777777") == 1.0


def test_css_vars_scope_and_prefix():
    out = css_vars(".x", prefix="fl-")
    assert out.startswith(".x{") and "--fl-ink:" in out and out.endswith("}")


def test_css_vars_carry_both_themes():
    """Colours follow a mid-session theme switch: every token is light-dark(light, dark), no server lookup."""
    out = css_vars(".x", prefix="fl-")
    for key, light in TOKENS["light"].items():
        assert f"--fl-{key}:light-dark({light},{TOKENS['dark'][key]})" in out, key


def test_light_link_colour_is_readable_text():
    for mode in ("light", "dark"):
        assert contrast(PAGE_COLOURS["home"][mode], TOKENS[mode]["bg"]) >= 4.5, mode
