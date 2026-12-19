"""FantasyCalc trade values: fetch, cache, snapshot, and join to league player ids.

Values are FantasyCalc's (https://www.fantasycalc.com), shown with attribution,
fetched at most once a day per parameter set and cached on disk.

- Parameters come from league settings: isDynasty (redraft -> false), numQbs
  (2 for superflex/2QB), numTeams, ppr. Override in config.FantasyCalcParams.
- Join key: Sleeper leagues use FantasyCalc's sleeperId, ESPN leagues espnId.
- Snapshots: every fetch is also saved under data/fantasycalc/snapshots/
  <params>/<YYYY-MM-DD>.json, one per day. FantasyCalc only serves *current*
  values, so these snapshots are what makes "value at trade date" possible for
  future trades. ``load_values(as_of=...)`` uses the newest snapshot on or
  before that date.
- Known behavior (tested 2026-12-19): numTeams=12 and 16 return identical
  values (10 differs), and ppr=1 vs 0.5 are identical for redraft. So for deep
  leagues we add our own replacement-level adjustment (metrics/values.py).
  Only ~190 players are valued and kickers/DEF are not; unlisted players = 0.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

import config
from core.http import CachedHttp

ATTRIBUTION = "Trade values © FantasyCalc (fantasycalc.com), used with attribution."
VALUE_COLS = ["player_id", "fc_name", "fc_position", "value", "redraft_value", "overall_rank",
              "position_rank", "trend_30d"]


def params_for(meta: dict, cfg: config.Config | None = None) -> dict:
    o = (cfg or config.Config()).fantasycalc
    ppr = o.ppr if o.ppr is not None else meta.get("ppr", 1.0)
    ppr = min((0, 0.5, 1), key=lambda x: abs(x - float(ppr)))  # FantasyCalc accepts 0 / 0.5 / 1
    return {"isDynasty": str(bool(o.is_dynasty or not meta.get("is_redraft", True))).lower(),
            "numQbs": int(o.num_qbs or meta.get("num_qbs") or 1),
            "numTeams": int(o.num_teams or meta.get("num_teams") or 12),
            "ppr": ppr}


def _params_key(p: dict) -> str:
    return f"dyn{p['isDynasty']}_qb{p['numQbs']}_t{p['numTeams']}_ppr{p['ppr']}"


def _snapshot_dir(cfg: config.Config, p: dict) -> Path:
    return cfg.data_dir / "fantasycalc" / "snapshots" / _params_key(p)


def fetch(meta: dict, cfg: config.Config | None = None, refresh: bool = False) -> list[dict]:
    """Current values (cached up to a day) and today's snapshot."""
    cfg = cfg or config.Config()
    p = params_for(meta, cfg)
    http = CachedHttp(cfg.cache_dir, config.RATE_LIMITS_PER_MINUTE["fantasycalc"], force_refresh=refresh)
    data = http.get_json(f"{config.FANTASYCALC_BASE}/values/current", f"fantasycalc/current_{_params_key(p)}",
                         ttl=config.TTL_FANTASYCALC, params=p)
    if not isinstance(data, list) or (data and "player" not in data[0]):
        raise RuntimeError("FantasyCalc response has an unexpected shape; the API may have changed.")
    snap = _snapshot_dir(cfg, p) / f"{dt.date.today().isoformat()}.json"
    if not snap.exists():
        snap.parent.mkdir(parents=True, exist_ok=True)
        snap.write_text(json.dumps(data))
    return data


def snapshots(meta: dict, cfg: config.Config | None = None) -> list[dt.date]:
    cfg = cfg or config.Config()
    d = _snapshot_dir(cfg, params_for(meta, cfg))
    return sorted(dt.date.fromisoformat(f.stem) for f in d.glob("*.json")) if d.exists() else []


def to_frame(data: list[dict], platform: str) -> pd.DataFrame:
    id_key = {"sleeper": "sleeperId", "espn": "espnId"}[platform]
    rows = []
    for e in data:
        pl = e.get("player") or {}
        if not pl.get(id_key):
            continue
        rows.append({"player_id": str(pl[id_key]), "fc_name": pl.get("name"), "fc_position": pl.get("position"),
                     "value": float(e.get("value") or 0), "redraft_value": float(e.get("redraftValue") or 0),
                     "overall_rank": e.get("overallRank"), "position_rank": e.get("positionRank"),
                     "trend_30d": e.get("trend30Day")})
    return pd.DataFrame(rows, columns=VALUE_COLS).drop_duplicates("player_id")


def load_values(meta: dict, cfg: config.Config | None = None, as_of: dt.date | None = None,
                fetch_if_missing: bool = True) -> tuple[pd.DataFrame, str]:
    """(values joined on this platform's player ids, label of the value date).

    as_of=None: current values. as_of=date: newest snapshot on/before that date
    if one exists, else current values labelled approximate.
    """
    cfg = cfg or config.Config()
    p = params_for(meta, cfg)
    if as_of is not None:
        older = [d for d in snapshots(meta, cfg) if d <= as_of]
        if older:
            f = _snapshot_dir(cfg, p) / f"{older[-1].isoformat()}.json"
            return to_frame(json.loads(f.read_text()), meta["platform"]), f"snapshot {older[-1].isoformat()}"
    cached = cfg.cache_dir / "fantasycalc" / f"current_{_params_key(p)}.json"
    if cached.exists() and not fetch_if_missing:
        data = json.loads(cached.read_text())
    else:
        data = fetch(meta, cfg)
    label = "current values" if as_of is None else "current values (approximate: no snapshot from before this date)"
    return to_frame(data, meta["platform"]), label
