from __future__ import annotations

PLATFORMS = ("sleeper", "espn")


def get_adapter(platform: str, cfg, refresh: bool = False):
    platform = platform.lower().strip()
    if platform == "sleeper":
        from platforms.sleeper.adapter import SleeperAdapter
        return SleeperAdapter(cfg, refresh)
    if platform == "espn":
        from platforms.espn.adapter import EspnAdapter
        return EspnAdapter(cfg, refresh)
    raise ValueError(f"Unknown platform '{platform}'. Choose one of {PLATFORMS}.")
