"""Pull one league-season (Sleeper or ESPN) into the local store.

  data/raw/<platform>/...                                raw responses (disk cache)
  data/leagues/<platform>/<league_id>/<season>/tables     canonical parquet tables

Re-running is idempotent and incremental: final weeks are never re-fetched;
live weeks and league metadata are re-fetched only after their TTL.

Usage:
  python ingest.py --platform sleeper --league <league_id | username> [--season 2026]
  python ingest.py --platform espn    --league <league_id> [--season 2026]
"""
from __future__ import annotations

import argparse
import logging
import time
from dataclasses import dataclass, field

import config
import fantasycalc
from core import nfl_schedule, store
from core.store import LeagueRef
from platforms import PLATFORMS, get_adapter


@dataclass
class IngestResult:
    ref: LeagueRef
    meta: dict
    tables: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    network_requests: int = 0
    cache_hits: int = 0
    megabytes: float = 0.0
    seconds: float = 0.0


def ingest(cfg: config.Config, refresh: bool = False, with_stats: bool = True,
           fetch_values: bool = True) -> IngestResult:
    t0 = time.time()
    adapter = get_adapter(cfg.platform, cfg, refresh)
    league_id = adapter.resolve_league(cfg.league, cfg.season)
    out = adapter.fetch(league_id, cfg.season, with_stats=with_stats)
    ref = LeagueRef(cfg.platform, str(league_id), str(out.meta["season"]))
    warnings = list(out.warnings)
    out.tables["nfl_schedule"], sched_warn = nfl_schedule.load(str(out.meta["season"]), cfg)
    warnings += sched_warn
    store.save(cfg, ref, out.tables, out.meta)  # validates against core.schema
    if fetch_values:
        try:  # FantasyCalc values: cached daily; each day's fetch is kept as a dated snapshot
            fantasycalc.fetch(out.meta, cfg, refresh=refresh)
        except Exception as e:  # noqa: BLE001 - values are optional; never block an ingest
            warnings.append(f"FantasyCalc values unavailable ({e}); value features will be skipped.")
    h = adapter.http.stats
    return IngestResult(ref, out.meta, {k: len(v) for k, v in out.tables.items()}, warnings,
                        h["network"], h["cache"], round(h["bytes"] / 1e6, 1), round(time.time() - t0, 1))


def previous_seasons(cfg: config.Config, meta: dict) -> list[tuple[str, str]]:
    """(league_id, season) of every earlier season of this league, newest first."""
    out = []
    if meta["platform"] == "sleeper":
        from platforms.sleeper.adapter import SleeperAdapter
        client = SleeperAdapter(cfg).client
        lid = meta.get("previous_league_id")
        seen = set()
        while lid and lid not in seen and lid != "0":
            seen.add(lid)
            lg = client.league(str(lid))
            out.append((str(lid), str(lg["season"])))
            lid = lg.get("previous_league_id")
    elif meta["platform"] == "espn":
        out = [(meta["league_id"], str(s)) for s in sorted(meta.get("previous_seasons") or [], reverse=True)
               if int(s) >= 2018]
    return out


def ingest_history(cfg: config.Config, meta: dict, refresh: bool = False) -> list[IngestResult]:
    """Ingest every earlier season (team scores only: no player stats or values)."""
    results = []
    for lid, season in previous_seasons(cfg, meta):
        c = config.Config(platform=meta["platform"], league=lid, season=season, data_dir=cfg.data_dir)
        results.append(ingest(c, refresh=refresh, with_stats=False, fetch_values=False))
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", default=config.DEFAULT_PLATFORM, choices=PLATFORMS)
    ap.add_argument("--league", default=config.DEFAULT_LEAGUE,
                    help="league id (Sleeper also accepts a username)")
    ap.add_argument("--season", default=config.DEFAULT_SEASON)
    ap.add_argument("--refresh", action="store_true", help="ignore TTLs for non-final data")
    ap.add_argument("--no-stats", action="store_true", help="skip player stats/projections pulls")
    ap.add_argument("--history", action="store_true",
                    help="also pull every earlier season of this league (previous_league_id / ESPN previousSeasons)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = config.Config(platform=args.platform, league=args.league, season=args.season)
    r = ingest(cfg, refresh=args.refresh, with_stats=not args.no_stats)
    m = r.meta
    print(f"[{m['platform']}] {m['name']} ({m['league_id']}), season {m['season']}, "
          f"{m['num_teams']} teams, status {m['status']}")
    print(f"Starters: {m['starter_slots']}  PPR={m['ppr']}  QB slots={m['num_qbs']}  FAAB={m['uses_faab']}")
    print(f"Regular season weeks {m['regular_season_weeks'][0]}-{m['regular_season_weeks'][1]}; "
          f"weeks with matchups {m['weeks_with_matchups']}; final through week {m['final_through_week']}; "
          f"current week {m['current_week']}")
    v = m.get("scoring_validation")
    if v:
        print(f"Scoring validation: {v}")
    print(f"HTTP: {r.network_requests} network requests ({r.megabytes} MB), {r.cache_hits} cache hits, {r.seconds}s")
    for k, v in r.tables.items():
        print(f"  {k:<26} {v:>9,} rows")
    for w in r.warnings:
        print("WARNING:", w)
    if args.history:
        hist = ingest_history(cfg, m, refresh=args.refresh)
        print(f"History: {len(hist)} earlier season(s) pulled: " +
              (", ".join(f"{h.meta['season']} ({h.meta['league_id']})" for h in hist) or "none found"))


if __name__ == "__main__":
    main()
