"""What a visitor sees when part of a page fails: one friendly line, never a traceback.

The full exception goes to the server log (on Community Cloud: ⋮ → Manage app → logs). Anything
that escapes these guards is still redacted by ``client.showErrorDetails = "none"`` in
.streamlit/config.toml. st.rerun() and st.stop() raise BaseException, so the guards let them through.
"""
from __future__ import annotations

import functools
import logging
from contextlib import contextmanager
from typing import Callable, Iterator

import streamlit as st

FRIENDLY = ("Something went wrong showing this part of the page. The rest of the site still works. "
            "If it keeps happening, try reloading the page.")

logger = logging.getLogger("league_tracker")
if not logger.handlers:                      # Streamlit doesn't set up the root logger; print to the app log
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


@contextmanager
def guarded(where: str) -> Iterator[None]:
    """Run a page or tab body; if it raises, log the exception and show FRIENDLY in its place."""
    try:
        yield
    except Exception:  # noqa: BLE001 - every failure gets the same friendly line; details go to the log
        logger.exception("Failed showing %s", where)
        st.warning(FRIENDLY)


def guarded_page(fn: Callable[[], None], where: str) -> Callable[[], None]:
    """A page function that shows FRIENDLY instead of failing (for st.Page)."""
    @functools.wraps(fn)
    def run() -> None:
        with guarded(where):
            fn()
    return run
