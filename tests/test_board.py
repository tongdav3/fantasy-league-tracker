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
