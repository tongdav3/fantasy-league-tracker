"""Sleeper -> canonical tables."""
from __future__ import annotations

import time

import pandas as pd

import config
from core import positions
from core.http import HttpError
from core.schema import WeekWindow, make_window
from platforms.base import AdapterOutput, PlatformAdapter
from platforms.sleeper import scoring as engine
from platforms.sleeper.client import SleeperClient, UndocumentedEndpointError, UndocumentedSleeper

import logging

logger = logging.getLogger(__name__)

# Sleeper slot names are the canonical vocabulary already; these are the
# only renames needed.
SLOT_RENAMES: dict[str, str] = {}


def sleeper_window(state: dict, league: dict) -> WeekWindow:
    season = int(league["season"])
    s = league["settings"]
    pws = int(s.get("playoff_week_start") or (config.MAX_NFL_WEEK + 1))
    st_season = int(state.get("season") or season)
    over = league.get("status") == "complete" or st_season > season
    current = None
    if st_season == season and state.get("season_type") != "pre":
        current = min(int(state.get("week") or 0), config.MAX_NFL_WEEK) or None
    return make_window(start_week=int(s.get("start_week") or 1),
                       regular_season_end=min(pws - 1, config.MAX_NFL_WEEK),
                       season_over=over, current_week=current, last_league_week=config.MAX_NFL_WEEK,
                       final_after=config.FINAL_AFTER_WEEKS)


# ----------------------------------------------------------------------------
# raw -> canonical
# ----------------------------------------------------------------------------
def build_teams(rosters: list[dict], users: list[dict]) -> pd.DataFrame:
    by_user = {u["user_id"]: u for u in users}
    rows = []
    for r in rosters:
        ids = [i for i in [r.get("owner_id"), *(r.get("co_owners") or [])] if i]
        owner = by_user.get(r.get("owner_id"), {})
        s = r.get("settings") or {}
        rows.append({
            "team_id": int(r["roster_id"]),
            "manager_ids": ids,
            "manager_names": [by_user.get(i, {}).get("display_name", i) for i in ids],
            "team_name": (owner.get("metadata") or {}).get("team_name") or owner.get("display_name")
                         or f"Team {r['roster_id']}",
            "wins": s.get("wins"), "losses": s.get("losses"), "ties": s.get("ties"),
            "points_for": (s.get("fpts") or 0) + (s.get("fpts_decimal") or 0) / 100,
            "points_against": (s.get("fpts_against") or 0) + (s.get("fpts_against_decimal") or 0) / 100,
            "faab_used": s.get("waiver_budget_used"),
            "current_players": [str(p) for p in (r.get("players") or [])],
        })
    return pd.DataFrame(rows).sort_values("team_id").reset_index(drop=True)


def build_matchup_tables(weekly: dict[int, list[dict]], roster_slots: list[str],
                         window: WeekWindow, pws: int):
    starter_slots = [s for s in roster_slots if positions.is_starting_slot(s)]
    m_rows, l_rows, p_rows = [], [], []
    for week, entries in sorted(weekly.items()):
        for e in entries:
            tid = int(e["roster_id"])
            starters = e.get("starters") or []
            sp = e.get("starters_points") or []
            pp = e.get("players_points") or {}
            m_rows.append({
                "week": week, "matchup_period": week, "team_id": tid, "matchup_id": e.get("matchup_id"),
                "points": float(e.get("points") or 0.0),
                "is_final": window.is_final(week), "phase": "regular" if week < pws else "playoff",
            })
            starter_slot_of = {}
            for i, slot in enumerate(starter_slots):
                pid = starters[i] if i < len(starters) else "0"
                empty = pid in (None, "0", "")
                if not empty:
                    starter_slot_of[pid] = slot
                l_rows.append({"week": week, "team_id": tid, "slot_index": i, "slot": slot,
                               "player_id": None if empty else str(pid),
                               "points": float(sp[i]) if i < len(sp) and sp[i] is not None else 0.0})
            reserve = set(e.get("reserve") or [])
            for pid in e.get("players") or []:
                p_rows.append({"week": week, "team_id": tid, "player_id": str(pid),
                               "points": float(pp.get(pid) or 0.0), "is_starter": pid in starter_slot_of,
                               "slot": starter_slot_of.get(pid, "IR" if pid in reserve else "BN")})
    return pd.DataFrame(m_rows), pd.DataFrame(l_rows), pd.DataFrame(p_rows)


TX_COLS = ["transaction_id", "week", "type", "status", "created", "team_ids", "waiver_bid"]
MOVE_COLS = ["transaction_id", "week", "type", "status", "created", "waiver_bid", "player_id", "team_id", "action"]
PICK_COLS = ["transaction_id", "week", "pick_season", "round", "original_team_id", "from_team_id", "to_team_id"]
FAAB_COLS = ["transaction_id", "week", "from_team_id", "to_team_id", "amount"]


def build_transaction_tables(weekly: dict[int, list[dict]]):
    t_rows, mv_rows, pk_rows, fb_rows = [], [], [], []
    for week, txns in sorted(weekly.items()):
        for t in txns:
            tid = str(t["transaction_id"])
            wk = int(t.get("leg") or week)
            bid = (t.get("settings") or {}).get("waiver_bid")
            base = {"transaction_id": tid, "week": wk, "type": t["type"], "status": t["status"],
                    "created": t.get("created"), "waiver_bid": bid}
            t_rows.append({**base, "team_ids": [int(r) for r in (t.get("roster_ids") or [])]})
            for pid, rid in (t.get("adds") or {}).items():
                mv_rows.append({**base, "player_id": str(pid), "team_id": int(rid), "action": "add"})
            for pid, rid in (t.get("drops") or {}).items():
                mv_rows.append({**base, "player_id": str(pid), "team_id": int(rid), "action": "drop"})
            for p in t.get("draft_picks") or []:
                pk_rows.append({"transaction_id": tid, "week": wk, "pick_season": p.get("season"),
                                "round": p.get("round"), "original_team_id": p.get("roster_id"),
                                "from_team_id": p.get("previous_owner_id"), "to_team_id": p.get("owner_id")})
            for b in t.get("waiver_budget") or []:
                fb_rows.append({"transaction_id": tid, "week": wk, "from_team_id": b.get("sender"),
                                "to_team_id": b.get("receiver"), "amount": b.get("amount")})
    return (pd.DataFrame(t_rows, columns=TX_COLS).drop_duplicates("transaction_id"),
            pd.DataFrame(mv_rows, columns=MOVE_COLS), pd.DataFrame(pk_rows, columns=PICK_COLS),
            pd.DataFrame(fb_rows, columns=FAAB_COLS))


def canonical_position(pos: str | None) -> str | None:
    return pos  # Sleeper positions are already canonical (QB..DEF, DL/LB/DB)


def build_players(players: dict) -> pd.DataFrame:
    rows = []
    for pid, p in players.items():
        name = p.get("full_name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x)
        rows.append({
            "player_id": str(pid), "full_name": name or str(pid),
            "position": canonical_position(p.get("position")),
            "eligible_positions": [canonical_position(x) for x in (p.get("fantasy_positions") or [])],
            "nfl_team": p.get("team"), "status": p.get("status"),
            "injury_status": p.get("injury_status"),
            "sleeper_id": str(pid), "espn_id": str(p["espn_id"]) if p.get("espn_id") else None,
        })
    return pd.DataFrame(rows)


def build_stat_table(weekly: dict[int, dict], drop_prefixes=("pos_rank_",)) -> pd.DataFrame:
    """Raw Sleeper stats, long format: week, player_id, stat, value."""
    rows = [(week, str(pid), k, float(v))
            for week, data in sorted(weekly.items()) for pid, stats in data.items() if isinstance(stats, dict)
            for k, v in stats.items() if isinstance(v, (int, float)) and not k.startswith(drop_prefixes)]
    return pd.DataFrame(rows, columns=["week", "player_id", "stat", "value"])


def relevant_player_ids(players: pd.DataFrame, starter_slots: list[str]) -> set[str]:
    """Players whose positions can fill one of the league's starting slots."""
    usable = {p for s in starter_slots for p in positions.SLOT_ELIGIBILITY.get(s, [])}
    mask = players.eligible_positions.apply(lambda ps: bool(usable.intersection(ps))) | \
        players.position.isin(usable)
    return set(players.loc[mask, "player_id"])


def played_flags(stats: pd.DataFrame) -> pd.DataFrame:
    """week, player_id, played: Sleeper marks a game with gp / gms_active."""
    g = stats[stats.stat.isin(["gp", "gms_active"]) & (stats.value > 0)][["week", "player_id"]]
    return g.drop_duplicates().assign(played=True)


def score_players(stats: pd.DataFrame, proj: pd.DataFrame, scoring: dict, roster_players: pd.DataFrame,
                  window: WeekWindow, keep_ids: set[str], warnings: list[str]):
    """Run the scoring engine, validate it against Sleeper, and return the
    canonical player_points / player_projections plus a validation summary."""
    if stats.empty:
        warnings.append("No raw stats: player_points only covers rostered players (Sleeper's own points); "
                        "waiver baseline and free-agent features are unavailable.")
        pts = roster_players[["week", "player_id", "points"]].drop_duplicates(["week", "player_id"])
        points = pts.assign(played=pts.points != 0, source="sleeper_matchups")
        summary = {"skipped": "no raw stats"}
    else:
        computed = engine.compute_points(stats, scoring)
        final_weeks = {w for w in window.weeks if window.is_final(w)}
        summary, _, w = engine.validate(computed, roster_players, final_weeks)
        warnings += w
        unused = engine.unused_scoring_keys(stats, scoring)
        if unused:
            warnings.append(f"Scored stat keys never seen in raw stats this season: {unused}.")
        summary["unused_scoring_keys"] = unused
        rostered = set(zip(roster_players.week, roster_players.player_id))
        keep = computed.player_id.isin(keep_ids) | pd.Series(
            [k in rostered for k in zip(computed.week, computed.player_id)], index=computed.index)
        points = computed[keep].merge(played_flags(stats), on=["week", "player_id"], how="left")
        points["played"] = points.played.fillna(False).astype(bool) | (points.points != 0)
        points = points.assign(source="sleeper_computed")
    if proj.empty:
        projections = pd.DataFrame(columns=["week", "player_id", "projected_points", "source"])
    else:
        p = engine.compute_points(engine.derive_projection_stats(proj, scoring), scoring)
        # Rows projecting exactly 0 are players with ranking data but no projected
        # stats (~85% of the feed); absent means projected 0.
        projections = p[p.player_id.isin(keep_ids) & (p.points != 0)] \
            .rename(columns={"points": "projected_points"}) \
            .assign(source="sleeper_projection")
    return points.reset_index(drop=True), projections.reset_index(drop=True), summary


def build_adp(proj_weekly: dict[int, dict]) -> pd.DataFrame:
    """Pre-season ADP: Sleeper's adp_dd_ppr on the first week's projections (999 = none)."""
    cols = ["player_id", "adp", "source"]
    if not proj_weekly:
        return pd.DataFrame(columns=cols)
    first = proj_weekly[min(proj_weekly)]
    rows = [(str(pid), float(st["adp_dd_ppr"]), "sleeper_adp_ppr") for pid, st in first.items()
            if isinstance(st, dict) and 0 < float(st.get("adp_dd_ppr") or 999) < 999]
    return pd.DataFrame(rows, columns=cols)


def build_schedule(weekly: dict[int, list[dict]], pws: int) -> pd.DataFrame:
    rows = [{"week": w, "matchup_period": w, "team_id": int(e["roster_id"]), "matchup_id": e.get("matchup_id"),
             "phase": "regular" if w < pws else "playoff"}
            for w, entries in sorted(weekly.items()) for e in entries if e.get("matchup_id") is not None]
    return pd.DataFrame(rows, columns=["week", "matchup_period", "team_id", "matchup_id", "phase"])


BRACKET_COLS = ["round", "game", "t1", "t2", "t1_from", "t1_from_game", "t2_from", "t2_from_game",
                "winner", "loser", "place"]


def build_bracket(games: list[dict]) -> pd.DataFrame:
    rows = []
    for g in games:
        f1, f2 = g.get("t1_from") or {}, g.get("t2_from") or {}
        rows.append({"round": g["r"], "game": g["m"], "t1": g.get("t1"), "t2": g.get("t2"),
                     "t1_from": next(iter(f1), None), "t1_from_game": next(iter(f1.values()), None),
                     "t2_from": next(iter(f2), None), "t2_from_game": next(iter(f2.values()), None),
                     "winner": g.get("w"), "loser": g.get("l"), "place": g.get("p")})
    return pd.DataFrame(rows, columns=BRACKET_COLS)


# ----------------------------------------------------------------------------
class LeagueNotFound(ValueError):
    """Not a Sleeper league id, and not a user with NFL leagues that season."""
    def __init__(self, league: str, season: str):
        super().__init__(f"'{league}' is not a Sleeper league_id, or a user with NFL leagues in {season}.")
        self.league, self.season = league, season


class SeveralLeagues(ValueError):
    """A username with more than one league that season; .leagues lists {league_id, name, teams}."""
    def __init__(self, user: str, season: str, leagues: list[dict]):
        listing = "\n".join(f"  {l['league_id']}  {l['name']} ({l['teams']} teams)" for l in leagues)
        super().__init__(f"User '{user}' has {len(leagues)} leagues in {season}; pass one league_id:\n{listing}")
        self.user, self.season, self.leagues = user, season, leagues


class SleeperAdapter(PlatformAdapter):
    name = "sleeper"

    def __init__(self, cfg, refresh=False):
        super().__init__(cfg, refresh)
        self.client = SleeperClient(self.http)
        self.undoc = UndocumentedSleeper(self.http)

    def resolve_league(self, league: str, season: str) -> str:
        """league_id, or a username/user_id with exactly one league that season."""
        league = str(league).strip()
        if not league:
            raise ValueError("No league given: pass a Sleeper league_id or username.")
        if league.isdigit():
            try:
                lg = self.client.league(league)
                if isinstance(lg, dict) and lg.get("league_id"):
                    return league
            except HttpError:
                pass  # may be a numeric user_id
        leagues = self.list_leagues(league, season)
        if len(leagues) == 1:
            return leagues[0]["league_id"]
        if not leagues:
            raise LeagueNotFound(league, season)
        raise SeveralLeagues(league, season, leagues)

    def list_leagues(self, user: str, season: str) -> list[dict]:
        try:
            u = self.client.user(user)
        except HttpError:
            return []
        if not u or not u.get("user_id"):
            return []
        return [{"league_id": l["league_id"], "name": l["name"], "teams": l["total_rosters"]}
                for l in (self.client.user_leagues(u["user_id"], season) or [])]

    def fetch(self, league_id: str, season: str, with_stats: bool = True) -> AdapterOutput:
        c, warnings = self.client, []
        state = c.state()
        league = c.league(league_id)
        if str(league.get("season")) != str(season):
            warnings.append(f"League {league_id} is season {league.get('season')}, not {season}.")
        s = league["settings"]
        roster_slots = [SLOT_RENAMES.get(x, x) for x in league["roster_positions"]]
        starter_slots = [x for x in roster_slots if positions.is_starting_slot(x)]
        unknown = [x for x in starter_slots if x not in positions.SLOT_ELIGIBILITY]
        if unknown:
            warnings.append(f"Unknown lineup slots {unknown}: no player is treated as eligible for them.")
        pws = int(s.get("playoff_week_start") or (config.MAX_NFL_WEEK + 1))
        window = sleeper_window(state, league)

        users, rosters = c.users(league_id), c.rosters(league_id)
        drafts = c.drafts(league_id) or []
        brackets = [pd.DataFrame(c.bracket(league_id, b) or []).assign(bracket=b) for b in ("winners", "losers")]
        players = c.players()

        matchups = {w: d for w in window.weeks if (d := c.matchups(league_id, w, window.is_final(w)))}
        # Future regular-season weeks: pairings are set in advance (points are 0).
        future = {w: d for w in range(window.last_week + 1, window.regular_season_end + 1)
                  if (d := c.matchups(league_id, w, final=False))}
        txns = {w: (c.transactions(league_id, w, window.is_final(w)) or []) for w in window.weeks}

        draft_rows = []
        for d in drafts:
            for p in c.draft_picks(d["draft_id"], final=d.get("status") == "complete") or []:
                md = p.get("metadata") or {}
                draft_rows.append({
                    "draft_id": d["draft_id"], "draft_type": d.get("type"), "round": p.get("round"),
                    "pick_no": p.get("pick_no"), "draft_slot": p.get("draft_slot"),
                    "team_id": p.get("roster_id"), "player_id": str(p["player_id"]) if p.get("player_id") else None,
                    "is_keeper": bool(p.get("is_keeper")),
                    "amount": int(md["amount"]) if md.get("amount") else None,
                })

        stats_w, proj_w = {}, {}
        if with_stats:
            for w in window.weeks:
                fin = window.is_final(w)
                try:
                    stats_w[w] = self.undoc.stats(league["season"], w, final=fin)
                except UndocumentedEndpointError as e:
                    logger.warning("Sleeper raw stats unavailable", exc_info=True)
                    warnings.append("Player stats are unavailable from Sleeper right now; some scoring checks are skipped.")
                try:
                    proj_w[w] = self.undoc.projections(league["season"], w, final=fin)
                except UndocumentedEndpointError as e:
                    logger.warning("Sleeper projections unavailable", exc_info=True)
                    warnings.append("Projections are unavailable from Sleeper right now; projection features are skipped.")

        m, lineups, roster_players = build_matchup_tables(matchups, roster_slots, window, pws)
        t, mv, pk, fb = build_transaction_tables(txns)
        scoring = league.get("scoring_settings") or {}
        players_df = build_players(players)
        stats_df, proj_df = build_stat_table(stats_w), build_stat_table(proj_w)
        points, projections, validation = score_players(
            stats_df, proj_df, scoring, roster_players, window,
            relevant_player_ids(players_df, starter_slots), warnings)
        tables = {
            "teams": build_teams(rosters, users),
            "matchups": m, "lineups": lineups, "roster_players": roster_players,
            "transactions": t, "transaction_moves": mv, "transaction_picks": pk, "transaction_faab": fb,
            "draft_picks": pd.DataFrame(draft_rows),
            "players": players_df,
            "player_points": points, "player_projections": projections,
            "sleeper_player_stats": stats_df,
            "sleeper_projection_stats": proj_df,
            "sleeper_traded_picks": pd.DataFrame(c.traded_picks(league_id) or []),
            "sleeper_brackets": pd.concat(brackets, ignore_index=True),
            "schedule": build_schedule({**matchups, **future}, pws),
            "player_adp": build_adp(proj_w),
            "playoff_bracket": build_bracket(c.bracket(league_id, "winners") or []),
        }
        meta = {
            "platform": self.name, "league_id": league_id, "season": str(league.get("season")),
            "name": league.get("name"), "status": league.get("status"),
            "num_teams": int(league.get("total_rosters") or s.get("num_teams")),
            "roster_slots": roster_slots, "starter_slots": starter_slots,
            "slot_eligibility": positions.eligibility_for(starter_slots),
            "playoff_week_start": pws,
            "regular_season_weeks": [window.start_week, window.regular_season_end],
            "weeks_with_matchups": sorted(matchups), "final_through_week": window.final_through,
            "current_week": window.current_week,
            "uses_faab": s.get("waiver_type") == 2, "faab_budget": s.get("waiver_budget"),
            "trade_deadline": s.get("trade_deadline"), "is_redraft": s.get("type") == 0,
            "playoff_teams": int(s.get("playoff_teams") or 0),
            "playoff_round_weeks": 1 if not s.get("playoff_round_type") else 2,
            "median_game": bool(s.get("league_average_match")),
            "num_divisions": int(s.get("divisions") or 1),
            "ppr": float(scoring.get("rec", 0.0)), "num_qbs": positions.qb_slot_count(starter_slots),
            "scoring_settings": scoring, "previous_league_id": league.get("previous_league_id"),
            "scoring_validation": validation, "nfl_state": state, "warnings": sorted(set(warnings)),
            "ingested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        return AdapterOutput(league_id, tables, meta, sorted(set(warnings)))
