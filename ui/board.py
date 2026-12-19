"""Departure board component (DESIGN.md): a dark board of headline cells, split-flap number tiles, and
verdict cells that flip on hover, focus or tap to show the number behind them. Escaped HTML; no JavaScript."""
from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

from ui.theme import css_vars

BOARD_CSS = Path(__file__).with_name("board.css").read_text()


@dataclass(frozen=True)
class Cell:
    label: str
    value: str
    detail: str = ""
    back: str = ""          # flip side: the number behind the detail; no flip when empty
    tiles: bool = False     # draw the value as split-flap tiles
    win: bool | None = None # halves only: heavier for the winner
    sub: str = ""           # small line under the label (a record, "· you")
    extra_html: str = ""    # trusted, already-escaped markup appended to the cell
    unit: str = ""          # set right beside the value (rows), e.g. "8" + "teams in"


def tiles_html(value: str) -> str:
    """One tile per character, read by screen readers as the whole number."""
    digits = "".join(f'<span class="d pt" aria-hidden="true">{escape(c)}</span>' if c in ".," else
                      f'<span class="d" aria-hidden="true">{escape(c)}</span>' for c in value)
    return f'<span class="tiles" role="img" aria-label="{escape(value)}">{digits}</span>'


def flap_html(front: str, back: str, quiet: bool = False) -> str:
    """A focusable flip cell; both faces stay in the DOM so screen readers read both."""
    longer = front if len(front) >= len(back) else back
    return (f'<span class="flap{" quiet" if quiet else ""}" tabindex="0"><span class="card">'
            f'<span class="face front">{escape(front)}</span><span class="face back">{escape(back)}</span>'
            f'</span><span class="sizer" aria-hidden="true">{escape(longer)}</span></span>')


def _cell(c: Cell) -> str:
    cls = "cell" + ("" if c.win is None else " win" if c.win else " lose")
    value = tiles_html(c.value) if c.tiles else f'<span class="val">{escape(c.value)}</span>'
    sub = f'<span class="sub">{escape(c.sub)}</span>' if c.sub else ""
    if c.back:
        tail = flap_html(c.detail or c.label, c.back)
    else:
        tail = f'<span class="det">{escape(c.detail)}</span>' if c.detail else ""
    return f'<div class="{cls}"><span class="lbl">{escape(c.label)}</span>{sub}{value}{tail}{c.extra_html}</div>'


def _row(c: Cell) -> str:
    value = tiles_html(c.value) if c.tiles else f'<span class="val">{escape(c.value)}</span>'
    if c.unit:
        value = f'<span class="fig">{value}<span class="unit">{escape(c.unit)}</span></span>'
    if c.back:
        tail = flap_html(c.detail or c.label, c.back)
    else:
        tail = escape(c.detail)
    return f'<div class="row"><span class="lbl">{escape(c.label)}</span>{value}<span class="tail">{tail}</span></div>'


def board_html(cells: list[Cell], aria_label: str, halves: bool = False) -> str:
    if not cells:
        return ""
    if halves:
        if len(cells) != 2:
            raise ValueError("a halves board needs exactly two cells")
        body = _cell(cells[0]) + '<div class="seamline"></div>' + _cell(cells[1])
        return f'<section class="fl-board halves" aria-label="{escape(aria_label)}">{body}</section>'
    body = "".join(_row(c) for c in cells)
    return f'<section class="fl-board rows" aria-label="{escape(aria_label)}">{body}</section>'


def board_style() -> str:
    return f"<style>{css_vars('.fl-bw')}{BOARD_CSS}</style>"


def render_board(cells: list[Cell], aria_label: str, halves: bool = False) -> None:
    html = board_html(cells, aria_label, halves)
    if html:
        st.html(f'{board_style()}<div class="fl-bw">{html}</div>')
