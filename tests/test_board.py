"""Departure board component (DESIGN.md): escaped, focusable flips, tiles read as one number, CSS only."""
import pytest

from ui.board import BOARD_CSS, Cell, board_html, flap_html, tiles_html


def test_values_and_labels_escaped():
    out = board_html([Cell("<b>", "A&B", detail="x<y", back="'q'")], "Board")
    assert "&lt;b&gt;" in out and "A&amp;B" in out and "x&lt;y" in out and "&#x27;q&#x27;" in out
    assert "<b>" not in out


def test_aria_label_escaped():
    assert 'aria-label="A &amp; &lt;B&gt;"' in board_html([Cell("a", "1")], "A & <B>")


def test_flap_is_focusable_and_keeps_both_faces():
    out = flap_html("Unlucky loss", "12–3 vs everyone")
    assert 'tabindex="0"' in out and "Unlucky loss" in out and "12–3 vs everyone" in out


def test_quiet_flap_is_marked():
    assert "flap quiet" in flap_html("Perfect", "0.0 on the bench", quiet=True)


def test_cell_with_back_text_gets_a_flap():
    assert 'class="flap' in board_html([Cell("Luck", "+1.4", back="9 wins, 7.6 expected")], "Board")


def test_no_flap_without_back_text():
    assert "flap" not in board_html([Cell("Luck", "+1.4")], "Board")


def test_tiles_are_read_as_one_number():
    out = tiles_html("112.4")
    assert 'aria-label="112.4"' in out and out.count('aria-hidden="true"') == 5
    assert out.count('class="d pt"') == 1


def test_tiled_cell_uses_tiles():
    assert 'class="tiles"' in board_html([Cell("Score", "98.1", tiles=True)], "Board")


def test_win_marks_the_cell():
    out = board_html([Cell("a", "1", win=True), Cell("b", "2", win=False)], "B", halves=True)
    assert 'class="cell win"' in out and 'class="cell lose"' in out


def test_halves_needs_two_cells():
    with pytest.raises(ValueError):
        board_html([Cell("a", "1")], "Board", halves=True)


def test_empty_board_is_empty():
    assert board_html([], "Board") == ""


def test_long_values_wrap():
    assert "overflow-wrap: anywhere" in BOARD_CSS


def test_flip_works_without_hover():
    assert ".flap:focus-visible" in BOARD_CSS and ".flap:focus-within" in BOARD_CSS


def test_reduced_motion():
    assert "@media (prefers-reduced-motion: reduce)" in BOARD_CSS


def test_no_javascript():
    out = (board_html([Cell("a", "1", back="b", tiles=True)], "B") + BOARD_CSS).lower()
    assert "<script" not in out and "javascript:" not in out and " onclick" not in out and " onmouse" not in out


def test_tiles_never_shrink_and_boards_respond_to_their_width():
    assert "container-type: inline-size" in BOARD_CSS and "@container" in BOARD_CSS
    assert "flex: none" in BOARD_CSS and "min-width: min(170px, 100%)" in BOARD_CSS


def test_reduced_motion_keeps_both_faces_readable():
    rm = BOARD_CSS[BOARD_CSS.index("@media (prefers-reduced-motion: reduce)"):]
    assert "visibility: hidden" not in rm and "opacity" in rm


def test_flap_has_no_side_stripe():
    assert ".flap .face::before" not in BOARD_CSS


def test_board_edge_in_the_page_colour():
    assert "var(--fl-page" in BOARD_CSS


def test_tile_selectors_are_scoped():
    import re
    assert not re.search(r"(^|\n)\.(d|tiles)\b", BOARD_CSS)


def test_rows_board_for_headlines():
    out = board_html([Cell("Luckiest team", "ayuayu", detail="+2.67 wins vs. all-play")], "Luck")
    assert 'class="fl-board rows"' in out and 'class="row"' in out


def test_long_names_stay_escaped_everywhere():
    name = "The <Extremely> Long & Winding Team Name 🏈 That Keeps Going"
    out = (board_html([Cell(name, name, detail=name, back=name, sub=name)], "B")
           + board_html([Cell(name, "1.0", tiles=True), Cell(name, "2.0", tiles=True)], "B", halves=True))
    assert "<Extremely>" not in out and "&lt;Extremely&gt; Long &amp; Winding" in out


def test_hinge_notches_only_on_the_front_face():
    assert ".fl-bw .flap .face.back { transform: rotateX(180deg); background-color: var(--hot); color: var(--hotink);\n  background-image: none; }" in BOARD_CSS


def test_halves_stay_side_by_side_on_a_laptop_beside_the_sidebar():
    """At 1024 px with the sidebar open the board is ~560 px wide: halves and rows must not restack there."""
    import re
    restack = ".fl-bw .fl-board.halves { grid-template-columns: minmax(0, 1fr); }"
    blocks = re.findall(r"@container \(([^)]*)\)[^{]*\{((?:[^{}]|\{[^}]*\})*)\}", BOARD_CSS)
    assert [q for q, body in blocks if restack in body] == ["max-width: 480px"]


def test_unit_sits_beside_its_tiles():
    out = board_html([Cell("Playoff field set", "8", unit="teams in", tiles=True)], "B")
    assert '<span class="fig">' in out and 'class="unit">teams in</span></span>' in out
    assert '<span class="tail"></span>' in out
