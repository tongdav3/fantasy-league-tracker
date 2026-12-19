"""The interface every platform adapter implements."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd

import config
from core.http import CachedHttp


@dataclass
class AdapterOutput:
    league_id: str
    tables: dict[str, pd.DataFrame]
    meta: dict
    warnings: list[str] = field(default_factory=list)


class PlatformAdapter(ABC):
    name: str = ""

    def __init__(self, cfg: config.Config, refresh: bool = False):
        self.cfg = cfg
        self.http = CachedHttp(cfg.cache_dir, config.RATE_LIMITS_PER_MINUTE[self.name], force_refresh=refresh)

    @abstractmethod
    def resolve_league(self, league: str, season: str) -> str:
        """Turn user input (league id, or for Sleeper a username) into a league id."""

    def list_leagues(self, user: str, season: str) -> list[dict]:
        """Leagues a user is in, if the platform allows looking that up."""
        return []

    @abstractmethod
    def fetch(self, league_id: str, season: str, with_stats: bool = True) -> AdapterOutput:
        """Fetch through the cache and build the canonical tables + meta."""
