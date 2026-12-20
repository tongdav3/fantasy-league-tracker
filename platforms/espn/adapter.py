"""ESPN -> canonical tables.

ESPN-specific notes:
- ESPN computes league-scored points for every player (``appliedTotal``), so
  player_points/player_projections come straight from ESPN; no scoring engine.
- A "matchup period" can span several NFL weeks (often in playoffs). The
  canonical tables are per week; matchup_period keeps the ESPN grouping.
- Trades: ESPN's transaction feed may omit the players in trades the viewer
  is not part of. Executed trades with no player legs raise a warning.
  TRADE_DECLINE and TRADE_VETO records are EXECUTED too (the answer went
  through); they are not trades.
- DT/DE/CB/S slots are mapped to DL/DB (slightly looser eligibility).
"""
from __future__ import annotations

import time
from collections import defaultdict

import pandas as pd

import config
from core import positions
from core.schema import WeekWindow, make_window
from platforms.base import AdapterOutput, PlatformAdapter
from platforms.espn.client import EspnClient, EspnLeagueIdError
from platforms.sleeper.adapter import FAAB_COLS, MOVE_COLS, PICK_COLS, TX_COLS

import logging

logger = logging.getLogger(__name__)

SLOT_MAP = {0: "QB", 2: "RB", 3: "WRRB_FLEX", 4: "WR", 5: "REC_FLEX", 6: "TE", 7: "SUPER_FLEX",
            8: "DL", 9: "DL", 10: "LB", 11: "DL", 12: "DB", 13: "DB", 14: "DB", 15: "IDP_FLEX",
            16: "DEF", 17: "K", 18: "P", 20: "BN", 21: "IR", 23: "FLEX"}
POSITION_MAP = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 7: "P", 9: "DL", 10: "DL", 11: "LB",
                12: "DB", 13: "DB", 16: "DEF"}
# Single-position slots, used to read a player's eligible positions from eligibleSlots.
POSITION_SLOTS = {0: "QB", 2: "RB", 4: "WR", 6: "TE", 16: "DEF", 17: "K", 18: "P",
                  8: "DL", 9: "DL", 11: "DL", 10: "LB", 12: "DB", 13: "DB", 14: "DB"}
PRO_TEAM = {0: None, 1: "ATL", 2: "BUF", 3: "CHI", 4: "CIN", 5: "CLE", 6: "DAL", 7: "DEN", 8: "DET",
            9: "GB", 10: "TEN", 11: "IND", 12: "KC", 13: "LV", 14: "LAR", 15: "MIA", 16: "MIN",
            17: "NE", 18: "NO", 19: "NYG", 20: "NYJ", 21: "PHI", 22: "ARI", 23: "PIT", 24: "LAC",
            25: "SF", 26: "SEA", 27: "TB", 28: "WSH", 29: "CAR", 30: "JAX", 33: "BAL", 34: "HOU"}
TX_TYPES = {"FREEAGENT": "free_agent", "WAIVER": "waiver", "WAIVER_ERROR": "waiver"}
# Answers to a trade offer that never complete it. ESPN marks the answer itself EXECUTED (the decline
# or veto went through), so status alone can't tell them from an accepted trade.
TRADE_REFUSALS = {"TRADE_DECLINE", "TRADE_VETO"}
STAT_RECEPTION = 53  # ESPN statId for receptions (PPR value)
ACTUAL, PROJECTED, WEEKLY = 0, 1, 1  # statSourceId / statSplitTypeId


def slot_name(slot_id: int) -> str:
    return SLOT_MAP.get(int(slot_id), f"ESPN_{slot_id}")


STAT_GAMES_PLAYED = "210"  # ESPN statId present (=1) in every line of a player who appeared in a game


def week_line(player: dict, week: int, source: int) -> dict | None:
    for s in player.get("stats") or []:
        if s.get("scoringPeriodId") == week and s.get("statSourceId") == source \
                and s.get("statSplitTypeId") == WEEKLY:
            return s
    return None


def week_stat(player: dict, week: int, source: int) -> float | None:
    line = week_line(player, week, source)
    return None if line is None else float(line.get("appliedTotal") or 0.0)


def week_played(player: dict, week: int) -> bool:
    """ESPN keeps an empty actual-stat line for players who did not play
    (bye, inactive); only lines with games-played (statId 210) count."""
    line = week_line(player, week, ACTUAL)
    return bool(line and (line.get("stats") or {}).get(STAT_GAMES_PLAYED))


def espn_window(league: dict, game: dict) -> WeekWindow:
    st, sched = league["status"], league["settings"]["scheduleSettings"]
    season = int(league["seasonId"])
    periods = {int(k): v for k, v in sched["matchupPeriods"].items()}
    reg_end = max(periods[int(sched["matchupPeriodCount"])])
    final_week = int(st.get("finalScoringPeriod") or config.MAX_NFL_WEEK)
    current_season = int(game.get("currentSeasonId") or season)
    current = int(st.get("latestScoringPeriod") or 0) or None
    over = season < current_season or not st.get("isActive", True) or (current or 0) > final_week
    return make_window(start_week=int(st.get("firstScoringPeriod") or 1), regular_season_end=reg_end,
                       season_over=over, current_week=current, last_league_week=final_week,
                       final_after=config.FINAL_AFTER_WEEKS)


def starter_slot_list(lineup_slot_counts: dict) -> tuple[list[str], list[str]]:
    """(starter_slots in canonical order, full roster_slots incl. BN/IR)."""
    counts = defaultdict(int)
    for sid, n in lineup_slot_counts.items():
        counts[slot_name(int(sid))] += int(n)
    starters = [s for s in positions.SLOT_ORDER for _ in range(counts.get(s, 0))]
    starters += [s for s in sorted(counts) if s not in positions.SLOT_ORDER
                 and s not in positions.BENCH_SLOTS for _ in range(counts[s])]
    return starters, starters + ["BN"] * counts.get("BN", 0) + ["IR"] * counts.get("IR", 0)


def build_teams(league: dict) -> pd.DataFrame:
    members = {m["id"]: m for m in league.get("members") or []}

    def mname(mid):
        m = members.get(mid, {})
        full = " ".join(x for x in (m.get("firstName"), m.get("lastName")) if x)
        return m.get("displayName") or full or None

    rows = []
    for t in league["teams"]:
        name = t.get("name") or " ".join(x for x in (t.get("location"), t.get("nickname")) if x)
        rec = (t.get("record") or {}).get("overall") or {}
        owners = list(t.get("owners") or [])
        rows.append({
            "team_id": int(t["id"]), "manager_ids": owners,
            # Public leagues fetched without cookies hide member names; fall back to team name.
            "manager_names": [mname(o) or name.strip() for o in owners],
            "team_name": name.strip() or f"Team {t['id']}",
            "abbrev": t.get("abbrev"),
            "wins": rec.get("wins"), "losses": rec.get("losses"), "ties": rec.get("ties"),
            "points_for": rec.get("pointsFor"), "points_against": rec.get("pointsAgainst"),
            "faab_used": (t.get("transactionCounter") or {}).get("acquisitionBudgetSpent"),
            "playoff_seed": t.get("playoffSeed") or None,
            "final_rank": t.get("rankCalculatedFinal") or t.get("rankFinal") or None,
        })
    return pd.DataFrame(rows).sort_values("team_id").reset_index(drop=True)


def build_adp(ranked: list[dict], rank_type: str) -> pd.DataFrame:
    """ESPN pre-season draft rank (the default draft board) as the ADP stand-in."""
    rows = []
    for wrap in ranked or []:
        r = (((wrap.get("player") or {}).get("draftRanksByRankType") or {}).get(rank_type) or {}).get("rank")
        if r and r > 0:
            rows.append((str(wrap["id"]), float(r), f"espn_draft_rank_{rank_type.lower()}"))
    return pd.DataFrame(rows, columns=["player_id", "adp", "source"]).drop_duplicates("player_id")


def build_schedule(league: dict) -> pd.DataFrame:
    """Every scheduled pairing (past and future) from the league schedule."""
    sched = league["settings"]["scheduleSettings"]
    periods = {int(k): v for k, v in sched["matchupPeriods"].items()}
    reg = int(sched["matchupPeriodCount"])
    rows = []
    for g in league.get("schedule") or []:
        mp = int(g["matchupPeriodId"])
        for side in ("home", "away"):
            t = g.get(side)
            if t:
                rows += [{"week": int(w), "matchup_period": mp, "team_id": int(t["teamId"]), "matchup_id": int(g["id"]),
                          "phase": "regular" if mp <= reg else "playoff"} for w in periods.get(mp, [])]
    return pd.DataFrame(rows, columns=["week", "matchup_period", "team_id", "matchup_id", "phase"])


def seeded_bracket(seeds: dict[int, int]) -> pd.DataFrame:
    """Standard fixed (no reseed) single-elimination bracket from seeds {seed: team_id}.

    Bracket size = next power of two; the top seeds get byes. Pairing order for 8:
    1v8, 4v5, 2v7, 3v6 (so with 6 teams: 1 and 2 have byes, 1 meets the 4/5 winner).
    Byes are resolved directly into round 2.
    """
    from platforms.sleeper.adapter import BRACKET_COLS
    n = len(seeds)
    if n < 2:
        return pd.DataFrame(columns=BRACKET_COLS)
    size = 1 << (n - 1).bit_length()
    order = [1]
    while len(order) < size:
        m = len(order) * 2 + 1
        order = [x for s in order for x in (s, m - s)]
    slots = [seeds.get(sd) for sd in order]  # None = bye
    rows, game, prev = [], 0, []
    rnd = 1
    for i in range(0, size, 2):
        a, b = slots[i], slots[i + 1]
        if a is not None and b is not None:
            game += 1
            rows.append({"round": rnd, "game": game, "t1": a, "t2": b, "t1_from": None, "t1_from_game": None,
                         "t2_from": None, "t2_from_game": None, "winner": None, "loser": None, "place": None})
            prev.append(("w", game))
        else:
            prev.append(("team", a if a is not None else b))
    while len(prev) > 1:
        rnd += 1
        nxt = []
        for i in range(0, len(prev), 2):
            game += 1
            (k1, v1), (k2, v2) = prev[i], prev[i + 1]
            rows.append({"round": rnd, "game": game,
                         "t1": v1 if k1 == "team" else None, "t2": v2 if k2 == "team" else None,
                         "t1_from": None if k1 == "team" else "w", "t1_from_game": None if k1 == "team" else v1,
                         "t2_from": None if k2 == "team" else "w", "t2_from_game": None if k2 == "team" else v2,
                         "winner": None, "loser": None, "place": 1 if len(prev) == 2 else None})
            nxt.append(("w", game))
        prev = nxt
    # renumber rounds so round 1 is the first round actually played
    df = pd.DataFrame(rows, columns=BRACKET_COLS)
    df["round"] = df["round"] - df["round"].min() + 1
    return df


def build_matchups(league: dict, window: WeekWindow) -> pd.DataFrame:
    sched = league["settings"]["scheduleSettings"]
    reg_periods = int(sched["matchupPeriodCount"])
    rows = []
    for g in league.get("schedule") or []:
        mp = int(g["matchupPeriodId"])
        for side in ("home", "away"):
            t = g.get(side)
            if not t:
                continue
            for wk, pts in (t.get("pointsByScoringPeriod") or {}).items():
                wk = int(wk)
                if wk > window.last_week:
                    continue
                rows.append({"week": wk, "matchup_period": mp, "team_id": int(t["teamId"]),
                             "matchup_id": int(g["id"]), "points": float(pts or 0.0),
                             "is_final": window.is_final(wk),
                             "phase": "regular" if mp <= reg_periods else "playoff",
                             "bracket": g.get("playoffTierType")})
    return pd.DataFrame(rows).sort_values(["week", "matchup_id", "team_id"]).reset_index(drop=True)


def build_lineups(rosters: dict[int, dict], starter_slots: list[str]):
    """From weekly mRoster responses -> (lineups, roster_players, player rows seen)."""
    l_rows, p_rows, seen = [], [], {}
    for week, data in sorted(rosters.items()):
        for t in data.get("teams") or []:
            tid = int(t["id"])
            by_slot: dict[str, list[tuple[str, float]]] = defaultdict(list)
            for e in (t.get("roster") or {}).get("entries") or []:
                player = (e.get("playerPoolEntry") or {}).get("player") or {}
                pid = str(e["playerId"])
                seen[pid] = player
                pts = week_stat(player, week, ACTUAL) or 0.0
                slot = slot_name(e.get("lineupSlotId", 20))
                starter = positions.is_starting_slot(slot)
                p_rows.append({"week": week, "team_id": tid, "player_id": pid, "points": pts,
                               "is_starter": starter, "slot": slot})
                if starter:
                    by_slot[slot].append((pid, pts))
            for i, slot in enumerate(starter_slots):
                pid, pts = by_slot[slot].pop(0) if by_slot.get(slot) else (None, 0.0)
                l_rows.append({"week": week, "team_id": tid, "slot_index": i, "slot": slot,
                               "player_id": pid, "points": pts})
    return pd.DataFrame(l_rows), pd.DataFrame(p_rows), seen


def build_transactions(weekly: dict[int, dict], warnings: list[str]):
    t_rows, mv_rows = [], []
    for week, data in sorted(weekly.items()):
        for t in (data or {}).get("transactions") or []:
            raw_type, raw_status = t.get("type", ""), t.get("status", "")
            if raw_type.startswith("TRADE"):
                if raw_status != "EXECUTED" or raw_type in TRADE_REFUSALS:
                    continue  # open or withdrawn proposals, declines, vetoes: not completed trades
                ttype = "trade"
            elif raw_type in TX_TYPES:
                ttype = TX_TYPES[raw_type]
            else:
                continue  # ROSTER / FUTURE_ROSTER (lineup moves), DRAFT
            status = {"EXECUTED": "complete", "CANCELED": "canceled"}.get(
                raw_status, "failed" if raw_status.startswith("FAILED") else raw_status.lower())
            items = t.get("items") or []
            teams = sorted({int(x) for i in items for x in (i.get("fromTeamId"), i.get("toTeamId")) if x}
                           | ({int(t["teamId"])} if t.get("teamId") else set()))
            base = {"transaction_id": str(t["id"]), "week": int(t.get("scoringPeriodId") or week),
                    "type": ttype, "status": status, "created": t.get("proposedDate"),
                    "waiver_bid": t.get("bidAmount") if ttype == "waiver" else None}
            t_rows.append({**base, "team_ids": teams})
            if ttype == "trade" and not any(i.get("type") == "TRADE" for i in items):
                warnings.append(f"ESPN trade {t['id']} (week {base['week']}) has no player legs in the feed; "
                                "trade impact for it will be incomplete.")
            for i in items:
                pid, it = str(i["playerId"]), i.get("type")
                if it in ("ADD", "TRADE") and i.get("toTeamId"):
                    mv_rows.append({**base, "player_id": pid, "team_id": int(i["toTeamId"]), "action": "add"})
                if it in ("DROP", "TRADE") and i.get("fromTeamId"):
                    mv_rows.append({**base, "player_id": pid, "team_id": int(i["fromTeamId"]), "action": "drop"})
    # The same transaction can appear in more than one week's feed, possibly with a different status
    # (a waiver pending in one, executed in the next). Keep the most final copy, earliest feed first.
    rank = {"complete": 0, "failed": 1, "canceled": 1}
    def final_first(df, key):
        df = df.assign(_r=df.status.map(lambda x: rank.get(x, 2)), _i=range(len(df)))
        return df.sort_values(["_r", "_i"]).drop_duplicates(key).sort_values("_i").drop(columns=["_r", "_i"])
    t = final_first(pd.DataFrame(t_rows, columns=TX_COLS), "transaction_id").reset_index(drop=True)
    mv = final_first(pd.DataFrame(mv_rows, columns=MOVE_COLS),
                     ["transaction_id", "player_id", "team_id", "action"]).reset_index(drop=True)
    mv = mv[mv.transaction_id.isin(t.transaction_id)] if len(mv) else mv
    # moves follow the kept transaction's status, so a pickup is counted once and only when it completed
    mv = mv.merge(t[["transaction_id", "status"]], on="transaction_id", suffixes=("_old", "")).drop(columns="status_old") \
        if len(mv) else mv
    return t, mv[MOVE_COLS].reset_index(drop=True) if len(mv) else mv


def build_draft(draft: dict, auction: bool) -> pd.DataFrame:
    picks = ((draft or {}).get("draftDetail") or {}).get("picks") or []
    slot_of = {p["teamId"]: p["roundPickNumber"] for p in picks if p.get("roundId") == 1}
    return pd.DataFrame([{
        "round": p.get("roundId"), "pick_no": p.get("overallPickNumber"),
        "draft_slot": slot_of.get(p.get("teamId")), "team_id": int(p["teamId"]),
        "player_id": str(p["playerId"]) if p.get("playerId") is not None else None,
        "is_keeper": bool(p.get("keeper")), "amount": p.get("bidAmount") if auction else None,
    } for p in picks], columns=["round", "pick_no", "draft_slot", "team_id", "player_id", "is_keeper", "amount"])


def build_players(universe: list[dict], extra: dict[str, dict]) -> pd.DataFrame:
    by_id = {str(p["id"]): p for p in universe or []}
    for pid, p in extra.items():
        by_id.setdefault(pid, p)
    rows = []
    for pid, p in by_id.items():
        pos = POSITION_MAP.get(p.get("defaultPositionId"))
        elig = sorted({POSITION_SLOTS[s] for s in p.get("eligibleSlots") or [] if s in POSITION_SLOTS})
        rows.append({"player_id": pid, "full_name": p.get("fullName") or pid, "position": pos,
                     "eligible_positions": elig or ([pos] if pos else []),
                     "nfl_team": PRO_TEAM.get(p.get("proTeamId")), "status": None,
                     "injury_status": p.get("injuryStatus"), "sleeper_id": None, "espn_id": pid})
    return pd.DataFrame(rows)


def build_points(pool: dict[int, list[dict]], seen_on_rosters: dict[int, list[tuple[str, dict]]]):
    pts, proj = {}, {}
    for week in sorted(set(pool) | set(seen_on_rosters)):
        players = [(str(w["id"]), w.get("player") or {}) for w in pool.get(week, [])]
        players += seen_on_rosters.get(week, [])
        for pid, p in players:
            a, pr = week_stat(p, week, ACTUAL), week_stat(p, week, PROJECTED)
            if a is not None:
                pts[(week, pid)] = (a, week_played(p, week) or a != 0)
            if pr is not None:
                proj[(week, pid)] = pr
    p_df = pd.DataFrame([(w, pid, v, played, "espn") for (w, pid), (v, played) in pts.items()],
                        columns=["week", "player_id", "points", "played", "source"])
    pr_df = pd.DataFrame([(w, pid, v, "espn") for (w, pid), v in proj.items()],
                         columns=["week", "player_id", "projected_points", "source"])
    return p_df, pr_df


def check_lineups_vs_scores(lineups: pd.DataFrame, matchups: pd.DataFrame) -> list[str]:
    """ESPN consistency check: starters' points must add up to the team score."""
    if lineups.empty or matchups.empty:
        return []
    s = lineups.groupby(["week", "team_id"]).points.sum()
    m = matchups.groupby(["week", "team_id"]).points.sum()
    j = pd.concat([s.rename("lineup"), m.rename("score")], axis=1, join="inner")
    bad = j[(j.lineup - j.score).abs() > 0.011]
    return [f"Week {w} team {t}: starters sum to {r.lineup:.2f} but ESPN score is {r.score:.2f}"
            for (w, t), r in bad.iterrows()]


class EspnAdapter(PlatformAdapter):
    name = "espn"

    def __init__(self, cfg, refresh=False):
        super().__init__(cfg, refresh)
        self.client = EspnClient(self.http)

    def resolve_league(self, league: str, season: str) -> str:
        league = str(league).strip()
        if not league.isdigit():
            raise EspnLeagueIdError("ESPN needs the numeric league id (leagueId=... in the league URL); "
                             "ESPN has no public username lookup.")
        self.client.league(league, season)  # raises a clear error if private/missing
        return league

    def fetch(self, league_id: str, season: str, with_stats: bool = True) -> AdapterOutput:
        c, warnings = self.client, []
        game = c.game_state()
        league = c.league(league_id, season)
        s = league["settings"]
        window = espn_window(league, game)
        starter_slots, roster_slots = starter_slot_list(s["rosterSettings"]["lineupSlotCounts"])
        unknown = [x for x in starter_slots if x not in positions.SLOT_ELIGIBILITY]
        if unknown:
            warnings.append(f"Unsupported ESPN lineup slots {unknown}: no player is treated as eligible.")

        rosters = {w: c.roster_week(league_id, season, w, window.is_final(w)) for w in window.weeks}
        txns = {w: c.transactions(league_id, season, w, window.is_final(w)) for w in window.weeks}
        draft_info = c.draft(league_id, season, final=False)
        drafted = bool(((draft_info or {}).get("draftDetail") or {}).get("drafted"))
        if drafted:  # once drafted, the draft never changes
            draft_info = c.draft(league_id, season, final=True)
        auction = (s.get("draftSettings") or {}).get("type") == "AUCTION"

        pool = {}
        if with_stats:
            for w in window.weeks:
                try:
                    pool[w] = c.player_pool_week(league_id, season, w, window.is_final(w))
                except Exception as e:  # noqa: BLE001 - degrade gracefully
                    logger.warning("ESPN player pool week %s unavailable", w, exc_info=True)
                    warnings.append(f"ESPN player pool week {w} unavailable; "
                                    "free-agent points/projections will be missing.")
        try:
            universe = c.player_universe(season)
        except Exception as e:  # noqa: BLE001
            universe = []
            logger.warning("ESPN player list unavailable", exc_info=True)
            warnings.append("ESPN player list unavailable; names come from rosters only.")

        n_qb_slots = sum(1 for x in starter_slots if x in ("QB", "SUPER_FLEX"))
        rank_type = "SUPERFLEX" if n_qb_slots >= 2 else ("PPR" if any(
            i.get("statId") == STAT_RECEPTION and (i.get("points") or 0) >= 0.5
            for i in s.get("scoringSettings", {}).get("scoringItems") or []) else "STANDARD")
        try:
            ranks = c.draft_ranks(league_id, season, rank_type)
        except Exception as e:  # noqa: BLE001 - draft analysis falls back to the league's own draft order
            ranks = []
            logger.warning("ESPN draft rankings unavailable", exc_info=True)
            warnings.append("ESPN draft rankings unavailable; draft alternatives use this league's draft order.")
        matchups = build_matchups(league, window)
        lineups, roster_players, seen = build_lineups(rosters, starter_slots)
        warnings += check_lineups_vs_scores(lineups, matchups)
        t, mv = build_transactions(txns, warnings)
        seen_by_week = defaultdict(list)
        for w, data in rosters.items():
            for team in data.get("teams") or []:
                for e in (team.get("roster") or {}).get("entries") or []:
                    seen_by_week[w].append((str(e["playerId"]),
                                            (e.get("playerPoolEntry") or {}).get("player") or {}))
        for w, plist in pool.items():
            for wrap in plist:
                seen.setdefault(str(wrap["id"]), wrap.get("player") or {})
        p_pts, p_proj = build_points(pool, seen_by_week)

        tables = {
            "teams": (teams_df := build_teams(league)), "matchups": matchups, "lineups": lineups,
            "schedule": build_schedule(league),
            "player_adp": build_adp(ranks, rank_type),
            "playoff_bracket": seeded_bracket(
                {int(sd): int(tid) for sd, tid in zip(teams_df.playoff_seed, teams_df.team_id)
                 if pd.notna(sd) and 0 < sd <= int(s["scheduleSettings"].get("playoffTeamCount") or 0)}
                if window.current_week is None or window.current_week > window.regular_season_end else {}),
            "roster_players": roster_players, "transactions": t, "transaction_moves": mv,
            "transaction_picks": pd.DataFrame(columns=PICK_COLS),   # redraft ESPN: no pick trading
            "transaction_faab": pd.DataFrame(columns=FAAB_COLS),
            "draft_picks": build_draft(draft_info, auction),
            "players": build_players(universe, seen),
            "player_points": p_pts, "player_projections": p_proj,
        }
        items = s.get("scoringSettings", {}).get("scoringItems") or []
        ppr = next((float(i.get("points") or 0) for i in items if i.get("statId") == STAT_RECEPTION), 0.0)
        acq = s.get("acquisitionSettings") or {}
        st = league["status"]
        meta = {
            "platform": self.name, "league_id": league_id, "season": str(league["seasonId"]),
            "name": s.get("name"), "status": "in_season" if window.current_week else "complete",
            "num_teams": int(s.get("size") or len(league["teams"])),
            "roster_slots": roster_slots, "starter_slots": starter_slots,
            "slot_eligibility": positions.eligibility_for(starter_slots),
            "playoff_week_start": window.regular_season_end + 1,
            "regular_season_weeks": [window.start_week, window.regular_season_end],
            "weeks_with_matchups": sorted(matchups.week.unique().tolist()),
            "final_through_week": window.final_through, "current_week": window.current_week,
            "uses_faab": bool(acq.get("isUsingAcquisitionBudget")), "faab_budget": acq.get("acquisitionBudget"),
            "trade_deadline": (s.get("tradeSettings") or {}).get("deadlineDate"),
            "playoff_teams": int(s["scheduleSettings"].get("playoffTeamCount") or 0),
            "playoff_round_weeks": int(s["scheduleSettings"].get("playoffMatchupPeriodLength") or 1),
            "median_game": False,  # ESPN has no league-median game option in this API data
            "num_divisions": len(s["scheduleSettings"].get("divisions") or [1]),
            "is_redraft": not (s.get("draftSettings") or {}).get("keeperCount"),
            "ppr": ppr, "num_qbs": positions.qb_slot_count(starter_slots),
            "scoring_settings": {"scoringItems": items},
            "previous_league_id": league_id if st.get("previousSeasons") else None,
            "previous_seasons": st.get("previousSeasons") or [],
            "matchup_periods": s["scheduleSettings"]["matchupPeriods"],
            "authenticated": c.cookies is not None,
            "warnings": sorted(set(warnings)), "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        return AdapterOutput(league_id, tables, meta, sorted(set(warnings)))
