"""Home matchup HTML: escaped names, real table headers, copy-deck strings."""
from dataclasses import replace

from metrics.matchup import Matchup, PlayerLine, Verdict
from ui.home import bench_table_html, lineup_table_html, scoreboard_html, verdicts_html


def pl(name, pos, slot, pts, note=None, proj=None):
    return PlayerLine(name, pos, slot, pts, proj, note)


M = Matchup(
    kind="game", week=14, phase="regular", status="final", team="davidt0ng", team_record="11–3",
    opp="zoooowie", opp_record="7–7", score=152.7, opp_score=167.68, result="Lost by 15.0",
    luck=Verdict("Unlucky loss", "152.7 was the 3rd-best score of week 14: against every team you'd have gone 13–2.", False),
    lineup=Verdict("Perfect", "You started your best possible lineup.", True),
    starters=[(pl("Anthony Richardson Sr.", "QB", "QB", 26.5), pl("Bryce Young", "QB", "QB", 28.18)),
              (pl("Pat Bryant", "WR", "FLEX", 17.9), pl("Caleb Douglas", "WR", "FLEX", 12.4))],
    bench=[pl("Harrison Wallace III", "WR", "BN", 0.0, "Bye")],
)


def test_winning_score_marked():
    out = scoreboard_html(M)
    assert 'class="cell win"' in out and 'aria-label="167.7"' in out


def test_losing_score_not_marked():
    out = scoreboard_html(M)
    assert 'class="cell lose"' in out and 'aria-label="152.7"' in out


def test_scoreboard_is_a_board_of_two_halves():
    assert 'class="fl-board halves"' in scoreboard_html(M)


def test_verdict_flap_present():
    m = replace(M, luck=replace(M.luck, back="13–2 vs everyone"), lineup=replace(M.lineup, back="0.0 on the bench"))
    out = verdicts_html(m)
    assert "Unlucky loss" in out and "13–2 vs everyone" in out and "0.0 on the bench" in out
    assert out.count('tabindex="0"') == 2 and "flap quiet" in out


def test_verdict_without_back_has_no_flap():
    assert "flap" not in verdicts_html(replace(M, luck=Verdict("Regular season only", "x", True)))


def test_lineup_table_fixed_layout():
    from ui.home import CSS
    assert "table-layout: fixed" in CSS


def test_names_escaped():
    m = replace(M, team="<b>&co</b>", starters=[(pl("O'Neil <x>", "QB", "QB", 1.0), pl("A&B", "QB", "QB", 2.0))])
    out = scoreboard_html(m) + lineup_table_html(m, m.team, m.opp)
    assert "&lt;b&gt;&amp;co&lt;/b&gt;" in out and "O&#x27;Neil &lt;x&gt;" in out and "A&amp;B" in out
    assert "<b>&co" not in out and "<x>" not in out


def test_lineup_table_has_header_cells():
    out = lineup_table_html(M, M.team, M.opp)
    assert out.count("<th scope=\"col\"") == 5 and "<table" in out


def test_row_winner_bold():
    out = lineup_table_html(M, M.team, M.opp)
    assert '<td class="pt win">28.2</td>' in out and '<td class="pt win">17.9</td>' in out
    assert '<td class="pt">26.5</td>' in out


def test_yet_to_play_shown_instead_of_points():
    m = replace(M, status="in_progress", starters=[(pl("Joe Burrow", "QB", "QB", None, "Yet to play"),
                                                   pl("Bryce Young", "QB", "QB", 3.0))])
    out = lineup_table_html(m, m.team, m.opp)
    assert "Yet to play" in out and '<td class="pt">–</td>' in out


def test_bench_note_shown():
    assert "Bye" in bench_table_html(M) and "Harrison Wallace III" in bench_table_html(M)


def test_verdict_link_names_destination():
    out = verdicts_html(M, "?l=x")
    assert 'href="scores?l=x&amp;scores_tab=' in out and "More in Scores &amp; luck" in out
    assert 'href="lineups?l=x&amp;lineups_tab=' in out and "More in Lineups" in out
    assert 'class="tag quiet">Perfect<' in out and 'class="tag">Unlucky loss<' in out


def test_bye_and_season_over_messages():
    bye = replace(M, kind="bye", opp=None, luck=None, lineup=None)
    over = replace(M, kind="season_over", week=16, opp=None, luck=None, lineup=None)
    assert "davidt0ng has no game in week 14. Pick another week to see a matchup." in scoreboard_html(bye)
    assert "davidt0ng&#x27;s season is over: no game in week 16." in scoreboard_html(over)
    assert "Bye: through to week 15" in scoreboard_html(replace(M, kind="playoff_bye", opp=None))
    assert "Your matchup appears here once week 1 starts." in scoreboard_html(replace(M, kind="before_week_1"))


def test_not_started_column_head_is_proj():
    m = replace(M, status="not_started", score=None, opp_score=None, result="",
                starters=[(pl("Joe Burrow", "QB", "QB", None, proj=21.9), pl("Bryce Young", "QB", "QB", None, proj=18.5))])
    out = lineup_table_html(m, m.team, m.opp)
    assert "<th scope=\"col\" class=\"n\">Proj.</th>" in out and "21.9" in out


def test_status_texts():
    assert "Final<" in scoreboard_html(M)
    assert "Final, stats may still change" in scoreboard_html(replace(M, status="stats_pending"))
    assert "In progress" in scoreboard_html(replace(M, status="in_progress", result="Trailing by 4.0"))
    ns = replace(M, status="not_started", score=None, opp_score=None, result="")
    assert "Not started · first game Thursday" in scoreboard_html(ns, first_game="Thursday")


# ---------------------------------------------------------------- times and links
from datetime import UTC, datetime

import pandas as pd

from ui.home import data_time, first_game_day, page_query


def test_first_game_day_uses_eastern_time():
    sched = pd.DataFrame({"week": [15, 15], "team": ["SF", "LAR"],
                          "kickoff_ms": [int(datetime(2026, 12, 18, 1, 15, tzinfo=UTC).timestamp() * 1000),
                                         int(datetime(2026, 12, 20, 18, tzinfo=UTC).timestamp() * 1000)]})
    assert first_game_day(sched, 15) == "Thursday"
    assert first_game_day(sched, 16) is None


def test_data_time_reads_ingest_time_as_utc_and_shows_eastern():
    now = datetime(2026, 12, 19, 5, 0, tzinfo=UTC)                     # midnight Eastern
    assert data_time("2026-12-19T04:16:08", now) == "Dec 18 at 11:16 PM"


def test_data_time_today():
    assert data_time("2026-12-19T15:05:00", datetime(2026, 12, 19, 20, tzinfo=UTC)) == "today at 10:05 AM"


def test_page_query_puts_selected_league_last():
    q = page_query({"l": "espn:1:2026,sleeper:2:2026", "t": "2:3"}, "espn:1:2026")
    assert q == "?l=sleeper%3A2%3A2026%2Cespn%3A1%3A2026&t=2%3A3"


def test_playoff_bye_round_length_in_scoreboard():
    m = replace(M, kind="playoff_bye", week=15, opp=None, next_round_week=17)
    assert "Bye: through to week 17" in scoreboard_html(m)


def test_before_week_1_links_to_draft():
    m = replace(M, kind="before_week_1", has_draft=True)
    out = scoreboard_html(m, query="?l=x")
    assert "Your draft is in: see it on Draft." in out and 'href="draft?l=x"' in out


def test_verdict_link_capitalised():
    assert "More in Scores &amp; luck" in verdicts_html(M, "")


def test_scoreboard_shows_win_chance():
    assert "Win chance before kickoff: 38%" in scoreboard_html(replace(M, win_prob=0.38, win_prob_kind="pregame"))
    live = replace(M, status="in_progress", win_prob=0.641, win_prob_kind="live", result="Leading by 4.0")
    assert "Live win chance: 64%" in scoreboard_html(live)
    ns = replace(M, status="not_started", score=None, opp_score=None, result="", win_prob=0.5, win_prob_kind="pregame")
    assert "Win chance: 50%" in scoreboard_html(ns)


def test_live_chance_capped_until_decided():
    live = replace(M, status="in_progress", win_prob=0.996, win_prob_kind="live", result="Leading by 30.0")
    assert "Live win chance: 99%" in scoreboard_html(live)
    assert "Live win chance: 1%" in scoreboard_html(replace(live, win_prob=0.004))
    assert "Live win chance: 100%" in scoreboard_html(replace(live, win_prob=1.0))


# ---------------------------------------------------------------- injury tags and game times (owner, 2026-12-19)
SUN_1PM = 1_797_789_600_000          # Sun Dec 20 2026, 1:00 PM US Eastern


def test_injury_tag_shows_short_code_and_full_word():
    m = replace(M, starters=[(replace(pl("Joe Burrow", "QB", "QB", 20.0), injury="Questionable"), None)])
    out = lineup_table_html(m, "a", None)
    assert '<span class="inj warn" title="Questionable" aria-hidden="true">Q</span>' in out
    assert '<span class="sr">Questionable</span>' in out
    m = replace(M, starters=[(replace(pl("Joe Burrow", "QB", "QB", 20.0), injury="Injured reserve"), None)])
    assert '>IR</span>' in lineup_table_html(m, "a", None) and "inj out" in lineup_table_html(m, "a", None)


def test_game_and_time_shown_before_kickoff():
    p = replace(pl("Joe Burrow", "QB", "QB", None), game="@ BUF", kickoff_ms=SUN_1PM)
    m = replace(M, status="not_started", starters=[(p, None)])
    out = lineup_table_html(m, "a", None, now_ms=SUN_1PM - 3_600_000)
    assert "QB · @ BUF · Sun\u00a01:00\u00a0PM" in out and "Game times are US Eastern." in out


def test_time_replaces_yet_to_play_and_drops_after_kickoff():
    p = replace(pl("Joe Burrow", "QB", "QB", None, "Yet to play"), game="vs KC", kickoff_ms=SUN_1PM)
    m = replace(M, status="in_progress", starters=[(p, None)])
    before = lineup_table_html(m, "a", None, now_ms=SUN_1PM - 1)
    assert "QB · vs KC · Sun\u00a01:00\u00a0PM" in before and "Yet to play" not in before
    p2 = replace(p, note=None, points=12.0)
    after = lineup_table_html(replace(m, starters=[(p2, None)]), "a", None, now_ms=SUN_1PM + 1)
    assert "QB · vs KC<" in after and "1:00 PM" not in after and "US Eastern" not in after


def test_date_only_schedule_shows_the_day():
    p = replace(pl("Joe Burrow", "QB", "QB", None), game="@ BUF", kickoff_ms=SUN_1PM, time_known=False)
    out = lineup_table_html(replace(M, status="not_started", starters=[(p, None)]), "a", None,
                            now_ms=SUN_1PM - 3_600_000)
    assert "QB · @ BUF · Sun<" in out and "1:00 PM" not in out


def test_record_line_follows_the_copy_deck():
    assert "11–3 · you" in scoreboard_html(M)


def test_hint_only_when_a_verdict_flips():
    assert "Hover or tap" not in verdicts_html(M)
    m = replace(M, luck=replace(M.luck, back="13–2 vs everyone"))
    assert "Hover or tap" in verdicts_html(m)


def test_not_started_status_matches_the_deck():
    out = scoreboard_html(replace(M, status="not_started"), first_game="Sunday")
    assert "Not started · first game Sunday" in out and "projected" not in out


def test_lineup_points_centred_in_their_columns():
    from ui.home import CSS
    assert "td.pt { text-align: center" in CSS


def test_verdict_rows_restack_by_container_width():
    """Beside the sidebar at 1024 px the content is ~560 px wide: verdict rows must restack there too."""
    from ui.home import CSS
    i = CSS.index("@container (max-width: 760px)")
    assert ".home .vrow { grid-template-columns: 1fr auto;" in CSS[i:]


# ---- review 2026-12-20 ----------------------------------------------------------------------
def test_you_only_when_the_visitor_chose_the_team():
    assert "· you" in scoreboard_html(M, you=True)
    assert "· you" not in scoreboard_html(M, you=False)


def test_live_chance_names_its_basis_shows_the_pregame_and_explains_both():
    m = replace(M, status="in_progress", win_prob=0.60, win_prob_kind="live", pregame_prob=0.56)
    out = scoreboard_html(m)
    assert "Live win chance: 60%" in out and "56% before kickoff" in out
    assert 'class="wp tip"' in out and 'tabindex="0"' in out and "projected points" in out


def test_pregame_chance_explains_the_score_model():
    m = replace(M, status="not_started", win_prob=0.58, win_prob_kind="pregame", pregame_prob=0.58)
    assert "average and spread" in scoreboard_html(m)


def test_verdict_links_open_the_matching_tab_team_and_week():
    out = verdicts_html(M, "?l=x")
    assert "lineups?l=x&amp;lineups_tab=Lineup+inspector&amp;insp_team=davidt0ng&amp;insp_week=14" in out
    assert "scores?l=x&amp;scores_tab=Weekly+awards" in out


# ---- Welcome screen on the board (design review bigger idea 4; 2026-12-20)
def test_welcome_board_has_the_title_season_tiles_and_line():
    from ui.home import welcome_html
    out = welcome_html("2026")
    assert '<h1 class="lbl">Fantasy League Tracker</h1>' in out and 'class="fl-board solo welcome"' in out
    assert 'aria-label="2026"' in out and "luck, lineup choices, trades, draft and playoff odds" in out


def test_welcome_screen_uses_the_board():
    src = open("app.py").read()
    body = src[src.index("def welcome() -> None:"):src.index("def privacy() -> None:")]
    assert "render_welcome(" in body and "st.title(" not in body


# ---- Season strip (feature idea 3; 2026-12-20)
def test_season_strip_marks_each_week_with_its_detail():
    from metrics.matchup import StripWeek
    from ui.home import strip_html
    s = [StripWeek(1, "W", 80.0, "Bravo", 70.0, None, False),
         StripWeek(2, "L", 100.0, "Bravo & Co", 115.0, "Unlucky loss", False),
         StripWeek(15, "W", 120.0, "Delta", 90.0, None, True)]
    out = strip_html(s, shown_week=2)
    assert out.count('class="mk ') == 3 and 'class="mk l unlucky now"' in out and out.count('class="flag"') == 1 and 'aria-current="true"' in out
    assert "Week 2 · Lost 100.0–115.0 vs Bravo &amp; Co · Unlucky loss" in out
    assert "Week 15 · Won 120.0–90.0 vs Delta · Playoffs" in out
    assert 'tabindex="0"' in out and "<script" not in out
    assert strip_html([], 2) == ""


def test_home_renders_the_strip_under_the_board():
    from metrics.matchup import StripWeek
    import inspect
    from ui import home
    assert "strip" in inspect.signature(home.render_matchup).parameters
    src = open("app.py").read()
    assert "season_strip(" in src


def test_strip_key_lists_only_the_flags_present():
    from metrics.matchup import StripWeek
    from ui.home import strip_html
    out = strip_html([StripWeek(1, "L", 90.0, "B", 95.0, "Unlucky loss", False)], 1)
    assert "unlucky loss" in out and "lucky win" not in out
