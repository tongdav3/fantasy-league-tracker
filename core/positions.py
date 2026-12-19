"""Canonical positions and lineup slots, shared by every platform.

Metrics (optimal lineup, positional strength, waiver baseline) only ever see
these names. Each platform adapter maps its own codes onto them.
"""
from __future__ import annotations

# Player positions.
POSITIONS = ["QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB", "P"]

# Starting slot -> positions that may fill it. Sleeper slot names are used as
# the canonical vocabulary.
SLOT_ELIGIBILITY: dict[str, list[str]] = {
    "QB": ["QB"],
    "RB": ["RB"],
    "WR": ["WR"],
    "TE": ["TE"],
    "K": ["K"],
    "DEF": ["DEF"],
    "P": ["P"],
    "FLEX": ["RB", "WR", "TE"],
    "WRRB_FLEX": ["RB", "WR"],
    "REC_FLEX": ["WR", "TE"],
    "SUPER_FLEX": ["QB", "RB", "WR", "TE"],
    "DL": ["DL"],
    "LB": ["LB"],
    "DB": ["DB"],
    "IDP_FLEX": ["DL", "LB", "DB"],
}

# Non-starting slots.
BENCH_SLOTS = {"BN", "IR", "TAXI"}

# Display/fill order for starters (fixed slots before flex slots).
SLOT_ORDER = ["QB", "RB", "WR", "TE", "WRRB_FLEX", "REC_FLEX", "FLEX", "SUPER_FLEX",
              "K", "DEF", "DL", "LB", "DB", "IDP_FLEX", "P"]


def is_starting_slot(slot: str) -> bool:
    return slot not in BENCH_SLOTS


def eligibility_for(slots: list[str]) -> dict[str, list[str]]:
    """Eligibility map for a league's starting slots. Unknown slots map to []
    (they are kept in lineups but nobody is considered eligible for them)."""
    return {s: SLOT_ELIGIBILITY.get(s, []) for s in dict.fromkeys(slots)}


def qb_slot_count(starter_slots: list[str]) -> int:
    """Number of slots a QB can fill: 2 for superflex/2QB leagues (FantasyCalc numQbs)."""
    return 2 if sum(1 for s in starter_slots if "QB" in SLOT_ELIGIBILITY.get(s, [])) >= 2 else 1
