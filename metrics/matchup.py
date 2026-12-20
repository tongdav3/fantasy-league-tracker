"""Home matchup: one team's week, built from the canonical tables.

Pure functions over the stored tables; copy strings come from
docs/design/copy-fantasy-league-tracker.md (Home sections).
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from core.nfl_schedule import ALIASES
from metrics import lineups as lu

GAME_WINDOW_MS = 4 * 3_600_000          # a game started this long ago counts as still being played
GAME_LENGTH_MS = int(3.5 * 3_600_000)   # live win chance: a game's share still to play runs down over this


def remaining_share(kickoff_ms: int | None, now_ms: int, ingested_ms: int) -> float:
    """Share of a player's game still to be played, as far as the stored points know: 1.0 before kickoff or
    when the data was pulled before his kickoff (his stored points are stale), 0.0 once the game is over,
    and in between, falling linearly over GAME_LENGTH_MS."""
    if kickoff_ms is None:
        return 0.0
    if kickoff_ms > ingested_ms or now_ms < kickoff_ms:
        return 1.0
    return max(0.0, 1.0 - (now_ms - kickoff_ms) / GAME_LENGTH_MS)


@dataclass(frozen=True)
class PlayerLine:
    name: str
    position: str
    slot: str
    points: float | None
    projected: float | None
    note: str | None
    injury: str | None = None        # injury_label() of today's status; only for a week not yet over
    game: str | None = None          # "vs KC" / "@ KC"
    kickoff_ms: int | None = None
    time_known: bool = True          # False when the schedule only has the game's date


# Platform injury statuses (Sleeper: "Questionable"; ESPN: "QUESTIONABLE", "INJURY_RESERVE") -> one label.
INJURY_LABELS = {
    "questionable": "Questionable", "q": "Questionable", "doubtful": "Doubtful", "d": "Doubtful",
    "out": "Out", "o": "Out", "ir": "Injured reserve", "injury_reserve": "Injured reserve",
    "pup": "PUP list", "sus": "Suspended", "suspension": "Suspended", "day_to_day": "Day-to-day",
    "dtd": "Day-to-day", "na": "Not active", "cov": "COVID list",
}


def injury_label(status) -> str | None:
    """A platform's injury status as one plain label; None for healthy, active or blank."""
    if status is None or (isinstance(status, float) and pd.isna(status)):
        return None
    return INJURY_LABELS.get(str(status).strip().lower())


@dataclass(frozen=True)
class Verdict:
    tag: str
    line: str
    quiet: bool
    back: str = ""     # the number behind the tag, shown when the verdict flips on Home


@dataclass(frozen=True)
class Matchup:
    kind: str                 # game | bye | playoff_bye | season_over | before_week_1
    week: int
    phase: str                # regular | playoff
    status: str               # not_started | in_progress | stats_pending | final
    team: str
    team_record: str
    opp: str | None
    opp_record: str | None
    score: float | None
    opp_score: float | None
    result: str
    luck: Verdict | None
    lineup: Verdict | None
    starters: list[tuple[PlayerLine, PlayerLine | None]]
    bench: list[PlayerLine]
    next_round_week: int | None = None    # playoff bye: the week this team plays next
    has_draft: bool = False               # the league's draft is stored (Home links to Draft before week 1)
    win_prob: float | None = None         # this team's chance to win (odds.pregame_win_prob / live_win_prob)
    win_prob_kind: str | None = None      # "pregame" or "live"
    pregame_prob: float | None = None     # the chance before kickoff, kept beside a live chance
    playoff_label: str | None = None      # "winners bracket" | "placement game" | "consolation" (playoff weeks)


LUCK_VERDICTS = {"Expected win", "Lucky win", "Unlucky loss", "Expected loss", "Tie"}
LINEUP_VERDICTS = {"Perfect", "Cost you the win", "Cost you a tie", "No cost"}


def default_week(meta: dict) -> int:
    weeks = list(meta.get("weeks_with_matchups") or [])
    cur = meta.get("current_week")
    if cur in weeks:
        return int(cur)
    return int(max(weeks)) if weeks else int(cur or 1)


def week_options(meta: dict) -> list[int]:
    """Weeks for Home's week picker; week 1 alone before the platform has any matchups."""
    return [int(w) for w in meta.get("weeks_with_matchups") or []] or [1]


def week_status(week: int, meta: dict, nfl_schedule: pd.DataFrame, now_ms: int) -> str:
    kicks = nfl_schedule.loc[nfl_schedule.week == week, "kickoff_ms"].dropna() if len(nfl_schedule) else []
    if len(kicks):
        first, last = int(min(kicks)), int(max(kicks))
        if first > now_ms:
            return "not_started"
        if last > now_ms or now_ms - last < GAME_WINDOW_MS:
            return "in_progress"
    return "final" if week <= int(meta.get("final_through_week") or 0) else "stats_pending"


# ----------------------------------------------------------------------------
def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _record(w, l, t=0) -> str:
    return f"{int(w)}–{int(l)}" + (f"–{int(t)}" if t else "")


def record_through(m: pd.DataFrame, meta: dict, team_id, week: int) -> str:
    """The team's regular-season record as it stood after `week`: games of that week and earlier that are over.
    A playoff week shows the whole regular-season record."""
    from metrics import team_scores as ts
    reg = m[m.phase == "regular"] if "phase" in m else m
    cur = meta.get("current_week")
    weeks = sorted(int(w) for w in reg.week.unique() if int(w) <= week and (cur is None or int(w) < int(cur)))
    if not weeks:
        return _record(0, 0)
    g = ts.games(reg, weeks)
    mine = g[(g.team_id == team_id) & g.opp_id.notna()]
    return _record((mine.result == "W").sum(), (mine.result == "L").sum(), (mine.result == "T").sum())


@dataclass(frozen=True)
class StripWeek:
    """One finished week on Home's season strip."""
    week: int
    result: str            # W | L | T
    score: float
    opp: str
    opp_score: float
    luck: str | None       # "Lucky win" | "Unlucky loss"; None when the result was the expected one (or a playoff week)
    playoff: bool


def season_strip(tables: dict, meta: dict, team_id) -> list[StripWeek]:
    """The team's finished games this season, week by week (the week still being played is left out), each flagged
    lucky or unlucky by the same weekly luck verdict Home shows."""
    from metrics import team_scores as ts
    m = tables["matchups"]
    cur = meta.get("current_week")
    weeks = sorted(int(w) for w in m.week.unique() if cur is None or int(w) < int(cur))
    if not weeks:
        return []
    g = ts.games(m, weeks)
    phase = m.drop_duplicates(["week", "team_id"]).set_index(["week", "team_id"]).phase if "phase" in m else None
    reg = m[m.phase == "regular"] if "phase" in m else m
    out = []
    for r in g[(g.team_id == team_id) & g.opp_id.notna()].itertuples():
        playoff = phase is not None and phase.get((r.week, team_id)) == "playoff"
        tag = None if playoff else _luck(ts.games(reg, [r.week]), team_id, r.week).tag
        out.append(StripWeek(int(r.week), str(r.result), float(r.points), _team_info(tables["teams"], r.opp_id)[0],
                             float(r.opp_points), tag if tag in ("Lucky win", "Unlucky loss") else None, playoff))
    return out


def playoff_label(bracket: pd.DataFrame | None, meta: dict, team_id, week: int) -> str | None:
    """Which part of the playoffs the team's week-`week` game is in, from the platform's stored bracket:
    "winners bracket" while it hasn't lost a bracket game, "placement game" after it has, "consolation"
    for teams not in the bracket. None when no bracket is stored."""
    if bracket is None or bracket.empty or not meta.get("playoff_week_start"):
        return None
    rnd = (int(week) - int(meta["playoff_week_start"])) // int(meta.get("playoff_round_weeks") or 1) + 1
    first = bracket[bracket["round"] == 1]
    teams = set(pd.concat([first.t1, first.t2]).dropna().astype(int))
    if int(team_id) not in teams:
        return "consolation"
    earlier = bracket[bracket["round"] < rnd]
    lost = earlier.loser.dropna().astype(int).eq(int(team_id)).any() if "loser" in earlier else False
    return "placement game" if lost else "winners bracket"


def _team_info(teams: pd.DataFrame, team_id) -> tuple[str, str]:
    row = teams.loc[teams.team_id == team_id]
    if row.empty:
        return str(team_id), ""
    r = row.iloc[0]
    return str(r.team_name), _record(r.wins, r.losses, r.get("ties", 0) or 0)


def _positions(players: pd.DataFrame) -> pd.Series:
    p = players.set_index("player_id")
    if "eligible_positions" in p:
        elig = p.eligible_positions.apply(lambda x: list(x) if x is not None and len(x) else [])
        return elig.where(elig.str.len() > 0, p.position.apply(lambda x: [x] if x else []))
    return p.position.apply(lambda x: [x] if x else [])


def _player_line(pid, points, slot, week, status, tables, now_ms, note=None) -> PlayerLine:
    players = tables["players"].set_index("player_id")
    if pid is None or (isinstance(pid, float) and pd.isna(pid)) or pid not in players.index:
        return PlayerLine("", "", slot, None if status == "not_started" else 0.0, None, "Empty slot")
    pl = players.loc[pid]
    proj = tables.get("player_projections", pd.DataFrame(columns=["week", "player_id", "projected_points"]))
    pr = proj.loc[(proj.week == week) & (proj.player_id == pid), "projected_points"]
    projected = float(pr.iloc[0]) if len(pr) else None
    sched = tables.get("nfl_schedule", pd.DataFrame(columns=["week", "team", "kickoff_ms"]))
    nfl_team = ALIASES.get(pl.get("nfl_team"), pl.get("nfl_team"))
    kick = sched.loc[(sched.week == week) & (sched.team == nfl_team), "kickoff_ms"]
    pts = None if points is None or pd.isna(points) else float(points)
    if status == "not_started":
        pts, note = None, note or "Yet to play"
    elif status == "in_progress" and len(kick) and int(kick.iloc[0]) > now_ms:
        pts, note = None, note or "Yet to play"
    if note is None and pd.notna(pl.get("nfl_team")) and len(sched) and not len(kick):
        note = "Bye"
    injury = injury_label(pl.get("injury_status")) if status in ("not_started", "in_progress") else None
    game = kickoff = None
    time_known = True
    if len(kick):
        row = sched.loc[kick.index[0]]
        kickoff = int(row.kickoff_ms)
        opp = row.get("opponent")
        if isinstance(opp, str) and opp:
            game = f"{'vs' if bool(row.get('home')) else '@'} {opp}"
        tk = row.get("time_known")
        time_known = True if tk is None or (isinstance(tk, float) and pd.isna(tk)) else bool(tk)
    return PlayerLine(str(pl.full_name), str(pl.position or ""), slot, pts, projected, note,
                      injury, game, kickoff, time_known)


def _luck(g: pd.DataFrame, team_id, week: int) -> Verdict:
    wk = g[(g.week == week) & g.opp_id.notna()]
    me = wk[wk.team_id == team_id].iloc[0]
    others = wk[wk.team_id != team_id].points
    w, l, t = int((others < me.points).sum()), int((others > me.points).sum()), int((others == me.points).sum())
    share = (w + 0.5 * t) / max(len(others), 1)
    rank = 1 + int((wk.points > me.points).sum())
    if me.result == "W":
        tag, quiet = ("Expected win", True) if share >= 0.5 else ("Lucky win", False)
    elif me.result == "L":
        tag, quiet = ("Unlucky loss", False) if share >= 0.5 else ("Expected loss", True)
    else:
        tag, quiet = "Tie", True
    # The sentence gives the record against everyone; the flip gives what it doesn't: where the score ranked.
    line = f"You scored {me.points:.1f} in week {week}: against every team you'd have gone {_record(w, l, t)}."
    place = "Best" if rank == 1 else _ordinal(rank)
    return Verdict(tag, line, quiet, f"{place} of {len(wk)} scores")


def _lineup(tables, meta, team_id, week, me, opp_name) -> Verdict:
    rp = tables["roster_players"]
    rp = rp[(rp.team_id == team_id) & (rp.week == week)]
    players = tables["players"]
    if "eligible_positions" not in players:
        players = players.assign(eligible_positions=[[] for _ in range(len(players))])
    opt, _ = lu.optimal_lineups(rp, players, meta, [week])
    best = max(float(opt.points.sum()), float(me.points))
    left = best - float(me.points)
    if left < 0.05:
        return Verdict("Perfect", "You started your best possible lineup.", False, "0.0 on the bench")
    if me.result in ("L", "T") and best > me.opp_points:
        return Verdict("Cost you the win", f"Your best possible lineup would have scored {best:.1f}, "
                                           f"enough to beat {opp_name}'s {me.opp_points:.1f}.", False,
                       f"{left:.1f} on the bench")
    if me.result == "L" and abs(best - me.opp_points) < 0.005:
        return Verdict("Cost you a tie", f"Your best possible lineup would have scored {best:.1f}, "
                                         f"enough to tie {opp_name}'s {me.opp_points:.1f}.", False,
                       f"{left:.1f} on the bench")
    return Verdict("No cost", f"Your best possible lineup would have scored {best:.1f}, not enough to change the "
                              "result.", True,
                   f"{left:.1f} on the bench")


def _bench(tables, meta, team_id, week, status, now_ms, starters_rows) -> list[PlayerLine]:
    rp = tables["roster_players"]
    bench = rp[(rp.team_id == team_id) & (rp.week == week) & ~rp.is_starter].sort_values("points", ascending=False)
    pos = _positions(tables["players"])
    names = tables["players"].set_index("player_id").full_name
    elig = meta.get("slot_eligibility", {})
    out = []
    for r in bench.itertuples():
        note = None
        if status in ("final", "stats_pending"):
            mine = set(pos.get(r.player_id, []))
            gaps = [(r.points - s.points, names[s.player_id])
                    for s in starters_rows.itertuples()
                    if s.player_id in names.index and mine.intersection(elig.get(s.slot, []))]
            gaps = [x for x in gaps if x[0] > 0.05]
            if gaps:
                diff, who = max(gaps)
                note = f"Scored {diff:.1f} more than {who}"
        out.append(_player_line(r.player_id, r.points, "BN", week, status, tables, now_ms, note))
    return out


def build_matchup(tables: dict, meta: dict, team_id: int, week: int, now_ms: int) -> Matchup:
    m = tables["matchups"]
    status = week_status(week, meta, tables.get("nfl_schedule", pd.DataFrame(columns=["week", "kickoff_ms"])), now_ms)
    team, _ = _team_info(tables["teams"], team_id)
    team_rec = record_through(m, meta, team_id, week)
    mine = m[(m.week == week) & (m.team_id == team_id)]
    weeks = sorted(meta.get("weeks_with_matchups") or m.week.unique())
    phase = (str(mine.iloc[0].phase) if len(mine) and "phase" in mine
             else ("playoff" if week >= int(meta.get("playoff_week_start") or 10 ** 6) else "regular"))
    lineups = tables["lineups"]
    my_rows = lineups[(lineups.week == week) & (lineups.team_id == team_id)].sort_values("slot_index")

    def lines(rows):
        return [_player_line(r.player_id, r.points, r.slot, week, status, tables, now_ms) for r in rows.itertuples()]

    has_draft = "draft_picks" in tables and len(tables["draft_picks"]) > 0

    def solo(kind):
        nxt = week + int(meta.get("playoff_round_weeks") or 1) if kind == "playoff_bye" else None
        return Matchup(kind, week, phase, status, team, team_rec, None, None, None, None, "", None, None,
                       [(p, None) for p in lines(my_rows)], _bench(tables, meta, team_id, week, status, now_ms, my_rows),
                       next_round_week=nxt, has_draft=has_draft)

    if not weeks or (status == "not_started" and week == min(weeks)):
        return solo("before_week_1")
    # No game: Sleeper gives eliminated teams and first-round byes alike a null matchup, so the
    # message stays neutral ("has no game in week n") rather than calling the season over.
    if mine.empty or pd.isna(mine.iloc[0].matchup_id):
        return solo("bye")
    mid = mine.iloc[0].matchup_id
    opp_row = m[(m.week == week) & (m.matchup_id == mid) & (m.team_id != team_id)]
    if opp_row.empty:
        return solo("playoff_bye" if phase == "playoff" else "bye")

    opp_id = opp_row.iloc[0].team_id
    opp, _ = _team_info(tables["teams"], opp_id)
    opp_rec = record_through(m, meta, opp_id, week)
    label = playoff_label(tables.get("playoff_bracket"), meta, team_id, week) if phase == "playoff" else None
    from metrics.team_scores import games
    g = games(m, [week])
    me = g[g.team_id == team_id].iloc[0]

    opp_rows = lineups[(lineups.week == week) & (lineups.team_id == opp_id)].sort_values("slot_index")
    a, b = lines(my_rows), lines(opp_rows)
    n = max(len(a), len(b))
    empty = None if status == "not_started" else 0.0
    pad = lambda xs, other: xs + [PlayerLine("", "", o.slot, empty, None, "Empty slot") for o in other[len(xs):n]]
    starters = list(zip(pad(a, b), pad(b, a)))
    bench = _bench(tables, meta, team_id, week, status, now_ms, my_rows)

    from metrics import odds
    pre = odds.pregame_win_prob(m, int(team_id), int(opp_id), week)
    win_prob, win_kind = (pre, "pregame") if pre is not None else (None, None)
    if status == "in_progress":
        dist_m = odds.history_before(m, week)
        dist = odds.team_distributions(dist_m, sorted(dist_m.week.unique())) if len(dist_m) else None
        league_sd = 20.0

        ingested = meta.get("ingested_at")
        ingested_ms = (int(pd.Timestamp(ingested, tz="UTC").timestamp() * 1000) if ingested and
                       pd.Timestamp(ingested).tzinfo is None else
                       int(pd.Timestamp(ingested).timestamp() * 1000) if ingested else now_ms)
        proj = tables.get("player_projections", pd.DataFrame(columns=["week", "player_id", "projected_points"]))
        proj = proj[proj.week == week].set_index("player_id").projected_points
        sched = tables.get("nfl_schedule", pd.DataFrame(columns=["week", "team", "kickoff_ms"]))
        kick = {t: int(k) for t, k in zip(sched[sched.week == week].team, sched[sched.week == week].kickoff_ms)}
        nfl = tables["players"].set_index("player_id").nfl_team

        def side(rows, pts_now):
            left = share_sum = 0.0
            for pid in rows.player_id:
                if pid is None or (isinstance(pid, float) and pd.isna(pid)):
                    continue                                    # empty slot: nothing to come
                pr = float(proj.get(pid, 0.0) or 0.0)
                if pr <= 0:
                    continue                                    # projected 0 (out): counts as played
                share = remaining_share(kick.get(ALIASES.get(nfl.get(pid), nfl.get(pid))), now_ms, ingested_ms)
                left += pr * share
                share_sum += share
            return float(pts_now), left, share_sum / max(len(rows), 1)
        na, la, fa = side(my_rows, me.points)
        nb, lb, fb = side(opp_rows, me.opp_points)
        sda = float(dist.loc[team_id, "sd"]) if dist is not None and team_id in dist.index else league_sd
        sdb = float(dist.loc[opp_id, "sd"]) if dist is not None and opp_id in dist.index else league_sd
        win_prob, win_kind = odds.live_win_prob(na, la, nb, lb, sda, sdb, fa, fb), "live"
    margin = abs(float(me.margin))
    if status == "not_started":
        score = opp_score = None
        result = ""
        prev = [w for w in weeks if w < week]
        last = build_matchup(tables, meta, team_id, prev[-1], now_ms) if prev else None
        last_tag = ((last.luck.tag if last and last.luck and last.luck.tag in LUCK_VERDICTS else None),
                    (last.lineup.tag if last and last.lineup and last.lineup.tag in LINEUP_VERDICTS else None))
        luck = (Verdict("Regular season only", "Luck is judged on regular-season weeks, as on Scores & luck.", True)
                if phase == "playoff" else Verdict("Not started", f"Last week: {last_tag[0]}." if last_tag[0] else "", True))
        lineup = Verdict("Not started", f"Last week: {last_tag[1]}." if last_tag[1] else "", True)
        return Matchup("game", week, phase, status, team, team_rec, opp, opp_rec, score, opp_score, result,
                       luck, lineup, starters, bench, has_draft=has_draft,
                       win_prob=win_prob, win_prob_kind=win_kind, pregame_prob=pre, playoff_label=label)

    score, opp_score = float(me.points), float(me.opp_points)
    playoff_luck = Verdict("Regular season only", "Luck is judged on regular-season weeks, as on Scores & luck.", True)
    if status == "in_progress":
        result = "Tied" if margin < 0.005 else (f"Leading by {margin:.1f}" if me.margin > 0 else f"Trailing by {margin:.1f}")
        note = "Luck is judged once every game this week is final."
        luck = playoff_luck if phase == "playoff" else Verdict("Not final", note, True)
        lineup = Verdict("Not final", "The lineup check runs once every game this week is final.", True)
    else:
        result = {"W": f"Won by {margin:.1f}", "L": f"Lost by {margin:.1f}"}.get(me.result, "Tied")
        luck = (playoff_luck if phase == "playoff" else _luck(games(m[m.phase == "regular"] if "phase" in m else m, [week]), team_id, week))
        lineup = _lineup(tables, meta, team_id, week, me, opp)
    return Matchup("game", week, phase, status, team, team_rec, opp, opp_rec, score, opp_score, result,
                   luck, lineup, starters, bench, has_draft=has_draft,
                   win_prob=win_prob, win_prob_kind=win_kind, pregame_prob=pre, playoff_label=label)
