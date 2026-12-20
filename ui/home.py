"""Home matchup rendered as escaped HTML (st.html; no JavaScript).

Layout and colours: DESIGN.md. Strings: the copy deck's Home sections.
"""
from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from config import APP_NAME
from metrics.matchup import Matchup, PlayerLine
from ui.board import Cell, board_html, board_style, flap_html, tiles_html
from ui.theme import css_vars

CSS = (Path(__file__).with_name("home.css")).read_text()
STATUS = {"final": "Final", "stats_pending": "Final, stats may still change", "in_progress": "In progress"}
PAGES = {"Luck": ("scores", "Scores & luck"), "Lineup": ("lineups", "Lineups")}
DISPLAY_TZ = ZoneInfo("America/New_York")   # the NFL's own clock; the server runs in UTC and there's no JS
# Injury label -> (short tag, colour class). Labels come from metrics.matchup.injury_label.
INJURY_TAGS = {"Questionable": ("Q", "warn"), "Day-to-day": ("DTD", "warn"), "Doubtful": ("D", "out"),
               "Out": ("O", "out"), "Injured reserve": ("IR", "out"), "PUP list": ("PUP", "out"),
               "Suspended": ("SUS", "out"), "Not active": ("NA", "out"), "COVID list": ("COV", "out")}
TIME_NOTE = '<p class="tz">Game times are US Eastern.</p>'


def _e(x) -> str:
    return escape(str(x), quote=True)


def _pts(x: float | None) -> str:
    return "–" if x is None else f"{x:.1f}"


def _proj_total(m: Matchup, side: int) -> float | None:
    vals = [pair[side].projected for pair in m.starters if pair[side] is not None and pair[side].projected is not None]
    return sum(vals) if vals else None


def scoreboard_html(m: Matchup, first_game: str | None = None, query: str = "", you: bool = True) -> str:
    you = f"{m.team_record} · you" if you else m.team_record
    if m.kind != "game":
        msg = {
            "bye": f"{m.team} has no game in week {m.week}. Pick another week to see a matchup.",
            "season_over": f"{m.team}'s season is over: no game in week {m.week}.",
            "playoff_bye": f"Bye: through to week {m.next_round_week or m.week + 1}",
            "before_week_1": "Your matchup appears here once week 1 starts.",
        }[m.kind]
        draft = (f'<p class="msg"><a href="{_e("draft" + query)}">Your draft is in: see it on Draft.</a></p>'
                 if m.kind == "before_week_1" and m.has_draft else "")
        return (f'<section class="fl-board solo" style="--n:1" aria-label="Scoreboard"><div class="cell">'
                f'<span class="lbl">{_e(m.team)}</span><span class="sub">{_e(you)}</span>'
                f'<p class="msg">{_e(msg)}</p>{draft}</div></section>')
    if m.status == "not_started":
        mine, theirs = _proj_total(m, 0), _proj_total(m, 1)
        status = "Not started" + (f" · first game {first_game}" if first_game else "")
        win_a = win_b = None
    else:
        mine, theirs = m.score, m.opp_score
        status = STATUS.get(m.status, "")
        decided = m.score is not None and m.opp_score is not None and round(m.score, 1) != round(m.opp_score, 1)
        win_a = (round(m.score, 1) > round(m.opp_score, 1)) if decided else None
        win_b = (not win_a) if decided else None
    pill = f'<span class="stat"><span class="pill">{_e(m.result)}</span></span>' if m.result else ""
    cells = [Cell(m.team, _pts(mine), sub=you, tiles=True, win=win_a, extra_html=pill),
             Cell(m.opp, _pts(theirs), sub=m.opp_record, tiles=True, win=win_b)]
    strip = f'<div class="wk"><span>{_e(status)}</span>{_win_chance(m)}</div>'
    return strip + board_html(cells, "Scoreboard")


WIN_HELP = {
    "pregame": "Before kickoff: each team's scores this season (their average and spread) decide how often one "
               "outscores the other. It's the same score model as Odds & history; its Elo chance uses only wins "
               "and losses, so it can differ.",
    "live": "Live: points scored so far, plus the projected points of every player still to play, with the usual "
            "spread. It moves as games finish, so it can sit below the chance before kickoff even while you lead.",
}


def _pct(p: float) -> str:
    v = round(p * 100)
    if 0.0 < p < 1.0:
        v = min(max(v, 1), 99)          # not decided yet: never show 0% or 100%
    return f"{v:.0f}%"


def _win_chance(m: Matchup) -> str:
    if m.win_prob is None:
        return ""
    if m.win_prob_kind == "live":
        text = f"Live win chance: {_pct(m.win_prob)}"
        if m.pregame_prob is not None:
            text += f" · {_pct(m.pregame_prob)} before kickoff"
        why = WIN_HELP["live"] + " " + WIN_HELP["pregame"]
    else:
        label = "Win chance" if m.status == "not_started" else "Win chance before kickoff"
        text, why = f"{label}: {_pct(m.win_prob)}", WIN_HELP["pregame"]
    return (f'<span class="wp tip" tabindex="0">{_e(text)} <span class="q" aria-hidden="true">?</span>'
            f'<span class="tiptext" role="tooltip">{_e(why)}</span></span>')


def verdicts_html(m: Matchup, query: str = "") -> str:
    rows = []
    for q, v in (("Luck", m.luck), ("Lineup", m.lineup)):
        if v is None:
            continue
        page, label = PAGES[q]
        tag = (flap_html(v.tag, v.back, quiet=v.quiet) if v.back else
               f'<span class="{"tag quiet" if v.quiet else "tag"}">{_e(v.tag)}</span>')
        extra = ({"lineups_tab": "Lineup inspector", "insp_team": m.team, "insp_week": m.week} if page == "lineups"
                 else {"scores_tab": "Weekly awards"})
        href = page + (query + "&" if query else "?") + urlencode(extra)
        rows.append(f'<div class="vrow"><span class="q">{q}</span><span class="vt">{tag}</span>'
                    f'<span class="line">{_e(v.line)}</span>'
                    f'<a class="go" href="{_e(href)}" style="--c:var(--fl-c-{page})">'
                    f'<i aria-hidden="true"></i><span class="lbl">More in {_e(label)}</span>'
                    f'<span class="arr" aria-hidden="true">→</span></a></div>')
    if not rows:
        return ""
    flips = any(v is not None and v.back for v in (m.luck, m.lineup))
    hint = '<span class="hint">Hover or tap a verdict for the number behind it</span>' if flips else ""
    return (f'<section class="verdicts" aria-label="This week\'s verdicts"><h3 class="sec vhead">'
            f'<span>This week\'s verdicts</span>{hint}</h3>{"".join(rows)}</section>')


def _shown(p: PlayerLine | None, status: str) -> float | None:
    if p is None:
        return None
    return p.projected if status == "not_started" else p.points


def _now_ms() -> int:
    return int(datetime.now(UTC).timestamp() * 1000)


def _kickoff(p: PlayerLine, now_ms: int) -> str | None:
    """'Sun 1:00 PM' (US Eastern) while the player's game is still to start; the day alone if the time isn't set."""
    if p.kickoff_ms is None or p.kickoff_ms <= now_ms:
        return None
    when = datetime.fromtimestamp(p.kickoff_ms / 1000, UTC).astimezone(DISPLAY_TZ)
    # Non-breaking spaces: "Sun 1:00 PM" never splits across lines on a phone.
    return when.strftime("%a") if not p.time_known else f"{when:%a}\u00a0{when.strftime('%I:%M\u00a0%p').lstrip('0')}"


def _injury(p: PlayerLine) -> str:
    if not p.injury:
        return ""
    short, kind = INJURY_TAGS.get(p.injury, (p.injury, "out"))
    return (f' <span class="inj {kind}" title="{_e(p.injury)}" aria-hidden="true">{_e(short)}</span>'
            f'<span class="sr">{_e(p.injury)}</span>')


def _who(p: PlayerLine | None, cls: str = "", now_ms: int | None = None) -> str:
    if p is None:
        return f'<td class="{cls}"></td>'
    if p.note == "Empty slot" and not p.name:
        return f'<td class="{cls}"><span class="nm">Empty slot</span></td>'
    when = _kickoff(p, _now_ms() if now_ms is None else now_ms)
    note = None if when and p.note == "Yet to play" else p.note      # the time says it
    sub = " · ".join(x for x in (p.position, p.game, when, note) if x)
    return (f'<td class="{cls}"><span class="nm">{_e(p.name)}{_injury(p)}</span>'
            f'<span class="ps">{_e(sub)}</span></td>')


def _any_time(players, now_ms: int) -> bool:
    return any(p is not None and p.time_known and _kickoff(p, now_ms) for p in players)


def lineup_table_html(m: Matchup, team: str, opp: str | None, now_ms: int | None = None) -> str:
    now_ms = _now_ms() if now_ms is None else now_ms
    head = "Proj." if m.status == "not_started" else "Pts"
    rows = []
    for a, b in m.starters:
        x, y = _shown(a, m.status), _shown(b, m.status)
        wa = x is not None and y is not None and round(x, 1) > round(y, 1)
        wb = x is not None and y is not None and round(y, 1) > round(x, 1)
        rows.append(f'<tr>{_who(a, now_ms=now_ms)}<td class="pt{" win" if wa else ""}">{_pts(x)}</td>'
                    f'<td class="sl">{_e(a.slot if a else b.slot)}</td>'
                    f'<td class="pt{" win" if wb else ""}">{_pts(y)}</td>{_who(b, "r", now_ms)}</tr>')
    total = (_proj_total(m, 0), _proj_total(m, 1)) if m.status == "not_started" else (m.score, m.opp_score)
    if opp is not None:
        rows.append(f'<tr class="tot"><td>Starters</td><td class="pt">{_pts(total[0])}</td><td class="sl"></td>'
                    f'<td class="pt">{_pts(total[1])}</td><td class="r">Starters</td></tr>')
    return (f'<h3 class="sec">Starting lineups</h3><table><thead><tr><th scope="col">{_e(team)}</th>'
            f'<th scope="col" class="n">{head}</th><th scope="col" class="c">Slot</th>'
            f'<th scope="col" class="n">{head if opp else ""}</th><th scope="col" class="r">{_e(opp or "")}</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            + (TIME_NOTE if _any_time([p for pair in m.starters for p in pair], now_ms) else ""))


def bench_table_html(m: Matchup, now_ms: int | None = None) -> str:
    if not m.bench:
        return ""
    now_ms = _now_ms() if now_ms is None else now_ms
    rows = "".join(f'<tr>{_who(p, now_ms=now_ms)}<td class="pt">{_pts(_shown(p, m.status))}</td><td class="sl">BN</td>'
                   f'<td class="pt"></td><td class="r"></td></tr>' for p in m.bench)
    return f'<h3 class="sec">Your bench</h3><table aria-label="Your bench"><tbody>{rows}</tbody></table>'


def strip_html(strip, shown_week: int) -> str:
    """Home's season strip: one mark per finished week, W or L, flagged lucky or unlucky; hover, focus or tap shows
    the week's score, opponent and verdict; the week on show is underlined. CSS only."""
    if not strip:
        return ""
    words = {"W": "Won", "L": "Lost", "T": "Tied"}
    marks = []
    for w in strip:
        cls = ["mk", w.result.lower()] + (["lucky"] if w.luck == "Lucky win" else ["unlucky"] if w.luck else []) \
            + (["now"] if w.week == shown_week else [])
        note = w.luck or ("Playoffs" if w.playoff else "")
        text = f"Week {w.week} · {words.get(w.result, w.result)} {w.score:.1f}–{w.opp_score:.1f} vs {w.opp}" \
            + (f" · {note}" if note else "")
        cur = ' aria-current="true"' if w.week == shown_week else ""
        flag = '<i class="flag" aria-hidden="true"></i>' if w.luck else ""
        marks.append(f'<span class="{" ".join(cls)}" tabindex="0" role="listitem" aria-label="{_e(text)}"{cur}>'
                     f'<b aria-hidden="true">{_e(w.result)}</b>{flag}'
                     f'<span class="tiptext" aria-hidden="true">{_e(text)}</span>'
                     f'</span>')
    kinds = [(c, t) for c, t, v in (("lucky", "lucky win", "Lucky win"), ("unlucky", "unlucky loss", "Unlucky loss"))
             if any(w.luck == v for w in strip)]      # the key lists only the flags this season has
    legend = ('<span class="key">' + " ".join(f'<i class="dot {c}"></i>{t}' for c, t in kinds) + "</span>"
              if kinds else "")
    return (f'<section class="strip" aria-label="Season so far"><h3 class="sec"><span>Season so far</span>{legend}</h3>'
            f'<div class="marks" role="list">{"".join(marks)}</div></section>')


def _vars() -> str:
    return css_vars(".home", prefix="h-")


def render_matchup(m: Matchup, query: str = "", first_game: str | None = None, you: bool = True,
                   strip=()) -> None:
    body = scoreboard_html(m, first_game, query, you) + strip_html(strip, m.week) + verdicts_html(m, query)
    if m.starters:
        body += lineup_table_html(m, m.team, m.opp if m.kind == "game" else None)
    body += bench_table_html(m)
    st.html(f"{board_style()}<style>{_vars()}{CSS}</style><div class=\"home fl-bw\">{body}</div>")


WELCOME_LINE = ("See how your fantasy team is really doing: luck, lineup choices, trades, draft and playoff odds, "
                "for any Sleeper league or public ESPN league.")


def welcome_html(season: str) -> str:
    """The welcome screen as a solo board: the site's name, the season in split-flap tiles, and what it's for."""
    return (f'<section class="fl-board solo welcome" aria-label="Welcome"><div class="cell">'
            f'<h1 class="lbl">{_e(APP_NAME)}</h1><span class="sub">Season</span>{tiles_html(str(season))}'
            f'<p class="msg">{_e(WELCOME_LINE)}</p></div></section>')


def render_welcome(season: str) -> None:
    st.html(f"{board_style()}<style>{_vars()}{CSS}</style><div class=\"home fl-bw\">{welcome_html(season)}</div>")


def first_game_day(nfl_schedule: pd.DataFrame | None, week: int) -> str | None:
    """Weekday of the week's first kickoff, in US Eastern time."""
    if nfl_schedule is None or not len(nfl_schedule[nfl_schedule.week == week]):
        return None
    first = int(nfl_schedule.loc[nfl_schedule.week == week, "kickoff_ms"].min())
    return datetime.fromtimestamp(first / 1000, UTC).astimezone(DISPLAY_TZ).strftime("%A")


def data_time(ingested_at: str, now: datetime | None = None) -> str:
    """'today at 3:13 AM' / 'Dec 18 at 11:16 PM' in US Eastern time. ingested_at is the server's UTC clock."""
    when = datetime.fromisoformat(ingested_at)
    when = (when if when.tzinfo else when.replace(tzinfo=UTC)).astimezone(DISPLAY_TZ)
    today = (now or datetime.now(UTC)).astimezone(DISPLAY_TZ).date()
    day = "today" if when.date() == today else f"{when:%b} {when.day}"
    return f"{day} at {when.strftime('%I:%M %p').lstrip('0')}"


def page_query(params: dict, selected: str) -> str:
    """Query string for links to other pages. The selected league goes last in l= because a new
    session selects the last league it restores."""
    q = dict(params)
    leagues = [x for x in q.get("l", "").split(",") if x]
    if selected in leagues:
        q["l"] = ",".join([x for x in leagues if x != selected] + [selected])
    return "?" + urlencode(q)
