"""Home matchup model: one team's week, built from the canonical tables."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from metrics.matchup import Verdict, build_matchup, default_week, week_options, week_status

DAY = 86_400_000
HOUR = 3_600_000
KICK = 1_800_000_000_000          # week 3's first kickoff
LATE = KICK + 30 * DAY            # every game in the fixture is over


def week_kick(w: int) -> int:
    return KICK + (w - 3) * 7 * DAY


@pytest.fixture
def league():
    names = {1: "Alpha", 2: "Bravo", 3: "Charlie", 4: "Delta"}
    players = []
    for t, n in names.items():
        players += [
            {"player_id": f"{t}1", "full_name": f"{n} One", "position": "QB", "nfl_team": "AAA"},
            {"player_id": f"{t}2", "full_name": f"{n} Two", "position": "RB", "nfl_team": "CCC" if t == 3 else "BBB"},
            {"player_id": f"{t}3", "full_name": f"{n} Three", "position": "WR", "nfl_team": "BBB"},
        ]
    players = pd.DataFrame(players)
    # week -> {team: (matchup_id, [qb, flex, bench] points)}
    weeks = {
        1: {1: (1, [50, 30, 5]), 2: (1, [40, 30, 5]), 3: (np.nan, [0, 0, 0]), 4: (np.nan, [0, 0, 0])},
        2: {1: (1, [60, 40, 30]), 2: (1, [100, 15, 9]), 3: (2, [50, 40, 1]), 4: (2, [50, 30, 41])},
        3: {1: (1, [0, 12, 0]), 2: (1, [0, 8, 0]), 3: (2, [0, 0, 0]), 4: (2, [0, 9, 0])},
        4: {1: (1, [70, 20, 0]), 2: (1, [65, None, 0]), 4: (2, [0, 0, 0])},
        5: {1: (1, [80, 20, 0]), 4: (1, [60, 20, 0])},
    }
    m, lu, ro = [], [], []
    for w, teams in weeks.items():
        phase = "playoff" if w >= 4 else "regular"
        for t, (mid, pts) in teams.items():
            starters = [p for p in pts[:2] if p is not None]
            m.append({"week": w, "team_id": t, "matchup_id": mid, "points": float(sum(starters)),
                      "is_final": w <= 2, "phase": phase})
            for i, (slot, p) in enumerate(zip(["QB", "FLEX"], pts[:2])):
                if p is not None:
                    lu.append({"week": w, "team_id": t, "slot_index": i, "slot": slot, "player_id": f"{t}{i + 1}",
                               "points": float(p)})
            for i, p in enumerate(pts):
                ro.append({"week": w, "team_id": t, "player_id": f"{t}{i + 1}", "points": float(p or 0),
                           "is_starter": i < 2 and p is not None, "slot": ["QB", "FLEX", "BN"][i]})
    sched = []
    for w in range(1, 6):
        sched.append({"week": w, "team": "BBB", "kickoff_ms": week_kick(w)})
        sched.append({"week": w, "team": "AAA", "kickoff_ms": week_kick(w) + 10 * HOUR})
        if w != 3:
            sched.append({"week": w, "team": "CCC", "kickoff_ms": week_kick(w)})
    teams = pd.DataFrame({"team_id": [1, 2, 3, 4], "team_name": list(names.values()),
                          "wins": [1, 2, 1, 0], "losses": [1, 0, 0, 1], "ties": [0, 0, 0, 0]})
    proj = pd.DataFrame([{"week": 3, "player_id": "11", "projected_points": 14.2},
                         {"week": 3, "player_id": "12", "projected_points": 9.0}])
    meta = {"current_week": 3, "weeks_with_matchups": [1, 2, 3, 4, 5], "final_through_week": 2,
            "regular_season_weeks": [1, 3], "playoff_week_start": 4, "starter_slots": ["QB", "FLEX"],
            "slot_eligibility": {"QB": ["QB"], "FLEX": ["RB", "WR"]}}
    tables = {"matchups": pd.DataFrame(m), "lineups": pd.DataFrame(lu), "roster_players": pd.DataFrame(ro),
              "players": players, "teams": teams, "nfl_schedule": pd.DataFrame(sched), "player_projections": proj}
    return SimpleNamespace(tables=tables, meta=meta, sched=tables["nfl_schedule"])


def test_default_week_prefers_current_week():
    assert default_week({"current_week": 15, "weeks_with_matchups": [1, 15]}) == 15


def test_default_week_falls_back_to_last_week():
    assert default_week({"current_week": 16, "weeks_with_matchups": [1, 15]}) == 15


def test_status_not_started_before_first_kickoff(league):
    assert week_status(3, league.meta, league.sched, now_ms=KICK - 1) == "not_started"


def test_status_in_progress_between_kickoffs(league):
    assert week_status(3, league.meta, league.sched, now_ms=KICK + 1) == "in_progress"


def test_status_stats_pending_after_week_until_final(league):
    assert week_status(3, league.meta, league.sched, now_ms=LATE) == "stats_pending"


def test_status_final(league):
    assert week_status(2, league.meta, league.sched, now_ms=LATE) == "final"


def test_unlucky_loss(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert (m.kind, m.result, m.luck.tag) == ("game", "Lost by 15.0", "Unlucky loss")
    assert m.luck.line == "You scored 100.0 in week 2: against every team you'd have gone 2–1."
    assert (m.team, m.opp, m.team_record, m.score, m.opp_score) == ("Alpha", "Bravo", "1–1", 100.0, 115.0)
    assert m.luck.back == "2nd of 4 scores"   # the flip shows what the sentence doesn't


def test_lucky_win(league):
    m = build_matchup(league.tables, league.meta, team_id=3, week=2, now_ms=LATE)
    assert (m.result, m.luck.tag, m.luck.quiet) == ("Won by 10.0", "Lucky win", False)


def test_expected_win_and_loss(league):
    assert build_matchup(league.tables, league.meta, 2, 2, LATE).luck.tag == "Expected win"
    assert build_matchup(league.tables, league.meta, 4, 2, LATE).luck.tag == "Expected loss"


def test_perfect_lineup(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert m.lineup == Verdict("Perfect", "You started your best possible lineup.", quiet=False,
                               back="0.0 on the bench")   # a good verdict gets the solid front


def test_lineup_cost_the_win(league):
    v = build_matchup(league.tables, league.meta, team_id=4, week=2, now_ms=LATE).lineup
    assert v == Verdict("Cost you the win",
                        "Your best possible lineup would have scored 91.0, enough to beat Charlie's 90.0.", False,
                        "11.0 on the bench")


def test_bench_mark_names_the_starter(league):
    m = build_matchup(league.tables, league.meta, team_id=4, week=2, now_ms=LATE)
    assert [b.note for b in m.bench] == ["Scored 11.0 more than Delta Two"]


def test_lineups_pair_by_slot(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert [(a.name, a.slot, a.points, b.name, b.points) for a, b in m.starters] == [
        ("Alpha One", "QB", 60.0, "Bravo One", 100.0), ("Alpha Two", "FLEX", 40.0, "Bravo Two", 15.0)]


def test_in_progress_verdicts_and_yet_to_play(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=3, now_ms=KICK + 1)
    assert (m.status, m.luck.tag, m.lineup.tag, m.result) == ("in_progress", "Not final", "Not final", "Leading by 4.0")
    qb = m.starters[0][0]
    assert (qb.note, qb.points) == ("Yet to play", None)


def test_not_started_uses_projections(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=3, now_ms=KICK - 1)
    assert (m.status, m.luck.tag, m.score) == ("not_started", "Not started", None)
    assert m.luck.line == "Last week: Unlucky loss."
    assert m.starters[0][0].projected == 14.2


def test_playoff_week_luck_is_regular_season_only(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=4, now_ms=LATE)
    assert (m.phase, m.kind) == ("playoff", "game")
    assert m.luck == Verdict("Regular season only", "Luck is judged on regular-season weeks, as on Scores & luck.",
                             quiet=True)


def test_playoff_bye(league):
    assert build_matchup(league.tables, league.meta, team_id=4, week=4, now_ms=LATE).kind == "playoff_bye"


def test_playoff_week_without_a_game_is_neutral(league):
    # Sleeper gives both eliminated teams and first-round byes a null matchup, so Home can't tell them apart.
    m = build_matchup(league.tables, league.meta, team_id=3, week=5, now_ms=LATE)
    assert (m.kind, m.luck, m.lineup) == ("bye", None, None)


def test_regular_season_bye(league):
    assert build_matchup(league.tables, league.meta, team_id=4, week=1, now_ms=LATE).kind == "bye"


def test_before_week_1(league):
    assert build_matchup(league.tables, league.meta, team_id=1, week=1, now_ms=0).kind == "before_week_1"


def test_uneven_starters_pad_with_empty_slot(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=4, now_ms=LATE)
    mine, theirs = m.starters[1]
    assert (mine.name, theirs.note, theirs.slot) == ("Alpha Two", "Empty slot", "FLEX")


def test_nfl_bye_player_note(league):
    m = build_matchup(league.tables, league.meta, team_id=3, week=3, now_ms=LATE)
    assert m.starters[1][0].note == "Bye"


def test_top_score_reads_best(league):
    assert build_matchup(league.tables, league.meta, 2, 2, LATE).luck.back == "Best of 4 scores"


def test_flip_backs_never_repeat_their_sentence(league):
    for team in (1, 2, 3, 4):
        m = build_matchup(league.tables, league.meta, team, 2, LATE)
        for v in (m.luck, m.lineup):
            assert v.back and v.back.split(" ")[0] not in v.line, (team, v)


def test_espn_team_alias_is_not_a_bye(league):
    league.tables["players"].loc[league.tables["players"].player_id == "12", "nfl_team"] = "WSH"
    league.tables["nfl_schedule"].loc[league.tables["nfl_schedule"].team == "BBB", "team"] = "WAS"
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert m.starters[1][0].note is None


def test_empty_starter_slot_is_not_named_in_bench_marks(league):
    lu = league.tables["lineups"]
    lu.loc[(lu.week == 2) & (lu.team_id == 1) & (lu.slot == "FLEX"), ["player_id", "points"]] = [None, 0.0]
    m = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert [b.note for b in m.bench] == [None]


def test_playoff_week_in_progress_luck_is_regular_season_only(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=4, now_ms=week_kick(4) + 1)
    assert (m.status, m.luck.tag) == ("in_progress", "Regular season only")


def test_no_matchup_weeks_yet(league):
    meta = {**league.meta, "weeks_with_matchups": [], "current_week": 1}
    tables = {**league.tables, "matchups": league.tables["matchups"].iloc[0:0], "lineups": league.tables["lineups"].iloc[0:0]}
    assert week_options(meta) == [1]
    assert build_matchup(tables, meta, team_id=1, week=1, now_ms=LATE).kind == "before_week_1"


def test_playoff_week_not_started_luck_is_regular_season_only(league):
    m = build_matchup(league.tables, league.meta, team_id=1, week=4, now_ms=week_kick(4) - 1)
    assert (m.status, m.luck.tag) == ("not_started", "Regular season only")


def test_tie_with_points_left_cost_the_win(league):
    lu, m = league.tables["lineups"], league.tables["matchups"]
    lu.loc[(lu.week == 2) & (lu.team_id == 4) & (lu.slot == "QB"), "points"] = 60.0
    m.loc[(m.week == 2) & (m.team_id == 4), "points"] = 90.0
    ro = league.tables["roster_players"]
    ro.loc[(ro.week == 2) & (ro.team_id == 4) & (ro.player_id == "41"), "points"] = 60.0
    v = build_matchup(league.tables, league.meta, team_id=4, week=2, now_ms=LATE)
    assert (v.result, v.lineup.tag) == ("Tied", "Cost you the win")


def test_empty_slot_shows_zero(league):
    lu = league.tables["lineups"]
    lu.loc[(lu.week == 2) & (lu.team_id == 1) & (lu.slot == "FLEX"), ["player_id", "points"]] = [None, 0.0]
    p = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE).starters[1][0]
    assert (p.note, p.points) == ("Empty slot", 0.0)


def test_not_started_player_note_yet_to_play(league):
    assert build_matchup(league.tables, league.meta, 1, 3, KICK - 1).starters[0][0].note == "Yet to play"


def test_last_week_line_only_for_real_verdict(league):
    s = league.tables["nfl_schedule"]
    s.loc[s.week == 4, "kickoff_ms"] = KICK + 5 * HOUR           # week 4 starts while week 3 is still on
    m = build_matchup(league.tables, league.meta, team_id=1, week=4, now_ms=KICK + 1)
    assert (m.status, m.lineup.tag, m.lineup.line) == ("not_started", "Not started", "")


def test_playoff_bye_uses_round_length(league):
    m = build_matchup(league.tables, {**league.meta, "playoff_round_weeks": 2}, team_id=4, week=4, now_ms=LATE)
    assert (m.kind, m.next_round_week) == ("playoff_bye", 6)


def test_has_draft_flag(league):
    t = {**league.tables, "draft_picks": pd.DataFrame({"pick_no": [1], "team_id": [1], "player_id": ["11"]})}
    assert build_matchup(t, league.meta, 1, 1, now_ms=0).has_draft is True
    assert build_matchup(league.tables, league.meta, 1, 1, now_ms=0).has_draft is False


def test_matchup_carries_win_prob(league):
    final = build_matchup(league.tables, league.meta, team_id=1, week=2, now_ms=LATE)
    assert final.win_prob_kind == "pregame" and 0.0 <= final.win_prob <= 1.0
    live = build_matchup(league.tables, league.meta, team_id=1, week=3, now_ms=KICK + 1)
    assert live.win_prob_kind == "live" and 0.0 <= live.win_prob <= 1.0
    assert build_matchup(league.tables, league.meta, team_id=1, week=1, now_ms=LATE).win_prob is None


# ---------------------------------------------------------------- live model (review fix)
def test_remaining_share():
    from metrics.matchup import remaining_share, GAME_LENGTH_MS
    assert remaining_share(KICK, now_ms=KICK - 1, ingested_ms=KICK - 1) == 1.0          # not started
    assert remaining_share(KICK, now_ms=KICK + GAME_LENGTH_MS // 2, ingested_ms=KICK + 1) == 0.5   # half played
    assert remaining_share(KICK, now_ms=KICK + GAME_LENGTH_MS + 1, ingested_ms=LATE) == 0.0       # over
    assert remaining_share(KICK, now_ms=KICK + 1, ingested_ms=KICK - 1) == 1.0          # data pulled before kickoff


def test_live_win_chance_not_certain_while_last_game_is_on(league):
    # Week 3: every player has kicked off, the last game (AAA, KICK + 10h) started an hour ago.
    now = KICK + 11 * HOUR
    league.meta["ingested_at"] = "2027-01-15T08:00:00"      # pulled after kickoff (UTC), so points are live
    import datetime as dtm
    league.meta["ingested_at"] = dtm.datetime.fromtimestamp((KICK + 10 * HOUR + 1000) / 1000, dtm.UTC).isoformat()
    m = build_matchup(league.tables, league.meta, team_id=1, week=3, now_ms=now)
    assert m.status == "in_progress" and 0.0 < m.win_prob < 1.0


def test_zero_projection_counts_as_played(league):
    league.tables["player_projections"].loc[:, "projected_points"] = 0.0
    m = build_matchup(league.tables, league.meta, team_id=1, week=3, now_ms=KICK + 1)
    assert m.win_prob_kind == "live"


# ---------------------------------------------------------------- injury tags and game times (owner, 2026-12-19)
def test_injury_status_shown_for_the_coming_week(league):
    league.tables["players"]["injury_status"] = None
    league.tables["players"].loc[league.tables["players"].player_id == "11", "injury_status"] = "Questionable"
    league.tables["players"].loc[league.tables["players"].player_id == "12", "injury_status"] = "INJURY_RESERVE"
    m = build_matchup(league.tables, league.meta, 1, 3, KICK - 1)
    assert (m.starters[0][0].injury, m.starters[1][0].injury) == ("Questionable", "Injured reserve")


def test_injury_status_not_shown_on_finished_weeks(league):
    # The status is today's, so it says nothing about a week already played.
    league.tables["players"]["injury_status"] = "Out"
    assert build_matchup(league.tables, league.meta, 1, 2, LATE).starters[0][0].injury is None


def test_active_and_blank_statuses_are_no_tag():
    from metrics.matchup import injury_label
    assert [injury_label(x) for x in ("ACTIVE", "NORMAL", None, float("nan"), "")] == [None] * 5
    assert [injury_label(x) for x in ("OUT", "Doubtful", "Sus", "DAY_TO_DAY", "IR")] == \
        ["Out", "Doubtful", "Suspended", "Day-to-day", "Injured reserve"]


def test_player_line_has_opponent_and_kickoff(league):
    s = league.tables["nfl_schedule"]
    s["opponent"], s["home"], s["time_known"] = "ZZZ", True, True
    s.loc[s.team == "BBB", "home"] = False
    m = build_matchup(league.tables, league.meta, 1, 3, KICK - 1)
    qb, flex = m.starters[0][0], m.starters[1][0]          # AAA (home) and BBB (away)
    assert (qb.game, qb.kickoff_ms, qb.time_known) == ("vs ZZZ", week_kick(3) + 10 * HOUR, True)
    assert flex.game == "@ ZZZ"


def test_player_line_without_opponent_columns_still_has_kickoff(league):
    m = build_matchup(league.tables, league.meta, 1, 3, KICK - 1)   # older stored schedule: no opponent
    assert (m.starters[0][0].game, m.starters[0][0].kickoff_ms) == (None, week_kick(3) + 10 * HOUR)


# ---- Season strip on Home (feature idea 3; 2026-12-20)
def test_season_strip_has_one_mark_per_finished_week(league):
    from metrics.matchup import StripWeek, season_strip
    s = season_strip(league.tables, league.meta, 1)
    assert s == [StripWeek(1, "W", 80.0, "Bravo", 70.0, None, False),
                 StripWeek(2, "L", 100.0, "Bravo", 115.0, "Unlucky loss", False)]   # week 3 is still being played


def test_season_strip_skips_weeks_without_a_game(league):
    from metrics.matchup import season_strip
    assert [w.week for w in season_strip(league.tables, league.meta, 3)] == [2]      # no game in week 1
