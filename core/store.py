"""Local store: canonical tables per league-season.

Layout: data/leagues/<platform>/<league_id>/<season>/{meta.json, tables/*.parquet}
ESPN league ids are reused across seasons and Sleeper's are not, so season is
always part of the key.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

import config
from core import schema


@dataclass(frozen=True)
class LeagueRef:
    platform: str
    league_id: str
    season: str

    @property
    def label(self) -> str:
        return f"{self.platform}:{self.league_id}:{self.season}"


def league_dir(cfg: config.Config, ref: LeagueRef) -> Path:
    return cfg.data_dir / "leagues" / ref.platform / str(ref.league_id) / str(ref.season)


def save(cfg: config.Config, ref: LeagueRef, tables: dict[str, pd.DataFrame], meta: dict) -> None:
    schema.validate(tables, meta)
    d = league_dir(cfg, ref)
    tdir = d / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    for old in tdir.glob("*.parquet"):
        if old.stem not in tables:
            old.unlink()
    for name, df in tables.items():
        df.to_parquet(tdir / f"{name}.parquet", index=False)
    (d / "meta.json").write_text(json.dumps(meta, indent=2, default=str))


def load_meta(cfg: config.Config, ref: LeagueRef) -> dict:
    return json.loads((league_dir(cfg, ref) / "meta.json").read_text())


def load_table(cfg: config.Config, ref: LeagueRef, name: str) -> pd.DataFrame:
    return pd.read_parquet(league_dir(cfg, ref) / "tables" / f"{name}.parquet")


def load_all(cfg: config.Config, ref: LeagueRef) -> dict[str, pd.DataFrame]:
    tdir = league_dir(cfg, ref) / "tables"
    return {p.stem: pd.read_parquet(p) for p in sorted(tdir.glob("*.parquet"))}


def list_ingested(cfg: config.Config) -> list[dict]:
    """Every league-season in the store, for the UI's league picker."""
    out = []
    for meta_path in sorted((cfg.data_dir / "leagues").glob("*/*/*/meta.json")):
        m = json.loads(meta_path.read_text())
        out.append({"ref": LeagueRef(m["platform"], str(m["league_id"]), str(m["season"])),
                    "name": m.get("name"), "num_teams": m.get("num_teams"),
                    "ingested_at": m.get("ingested_at")})
    return out
