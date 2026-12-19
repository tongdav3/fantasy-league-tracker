"""Home matchup rendered as escaped HTML (st.html; no JavaScript).

Layout and colours: docs/design/visual-direction.md. Strings: the copy deck's Home sections.
"""
from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from metrics.matchup import Matchup, PlayerLine
from ui.common import theme_mode

CSS = (Path(__file__).with_name("home.css")).read_text()
THEME = {
    "light": {"bg": "#f6f7f8", "panel": "#eceef1", "ink": "#15181c", "ink2": "#5b636d", "line": "#dfe2e6",
              "accent": "#2d5bd7", "link": "#2d5bd7", "warn": "#8a5a00", "out": "#b42318"},
    "dark": {"bg": "#12151a", "panel": "#1a1e25", "ink": "#e7eaee", "ink2": "#98a1ac", "line": "#272c34",
             "accent": "#3f6be0", "link": "#7da2ff", "warn": "#e3b341", "out": "#ff7b72"},
}
STATUS = {"final": "Final", "stats_pending": "Final, stats may still change", "in_progress": "In progress"}
PAGES = {"Luck": ("scores", "Scores & luck"), "Lineup": ("lineups", "Lineups")}
DISPLAY_TZ = ZoneInfo("America/New_York")   # the NFL's own clock; the server runs in UTC and there's no JS
CHEVRON = '<span class="chev" aria-hidden="true">›</span>'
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


def scoreboard_html(m: Matchup, first_game: str | None = None, query: str = "") -> str:
    a = f'<span class="tm">{_e(m.team)}</span><span class="rec">{_e(m.team_record)}, you</span>'
    if m.kind != "game":
        msg = {
            "bye": f"{m.team} has no game in week {m.week}. Pick another week to see a matchup.",
            "season_over": f"{m.team}'s season is over: no game in week {m.week}.",
            "playoff_bye": f"Bye: through to week {m.next_round_week or m.week + 1}",
            "before_week_1": "Your matchup appears here once week 1 starts.",
        }[m.kind]
        draft = (f'<p class="msg"><a href="{_e("draft" + query)}">Your draft is in: see it on Draft.</a></p>'
                 if m.kind == "before_week_1" and m.has_draft else "")
        return (f'<section class="board solo" aria-label="Scoreboard"><div>{a}<p class="msg">{_e(msg)}</p>'
                f'{draft}</div></section>')
    if m.status == "not_started":
        mine, theirs = _proj_total(m, 0), _proj_total(m, 1)
        status = "Not started" + (f" · first game {first_game}" if first_game else "")
        cls_a = cls_b = "score"
    else:
        mine, theirs = m.score, m.opp_score
        status = STATUS.get(m.status, "")
        win_a = m.score is not None and m.opp_score is not None and round(m.score, 1) > round(m.opp_score, 1)
        win_b = m.score is not None and m.opp_score is not None and round(m.opp_score, 1) > round(m.score, 1)
        cls_a, cls_b = ("score win" if win_a else "score"), ("score win" if win_b else "score")
    b = f'<span class="tm">{_e(m.opp)}</span><span class="rec">{_e(m.opp_record)}</span>'
    return (f'<section class="board" aria-label="Scoreboard">'
            f'<div class="side-a">{a}<span class="{cls_a}">{_pts(mine)}</span></div>'
            f'<div class="mid"><div class="st">{_e(status)}</div><div class="res">{_e(m.result)}</div>'
            f'{_win_chance(m)}</div>'
            f'<div class="side-b">{b}<span class="{cls_b}">{_pts(theirs)}</span></div></section>')


def _win_chance(m: Matchup) -> str:
    if m.win_prob is None:
        return ""
    p = round(m.win_prob * 100)
    if 0.0 < m.win_prob < 1.0:
        p = min(max(p, 1), 99)          # not decided yet: never show 0% or 100%
    pct = f"{p:.0f}%"
    label = ("Live win chance" if m.win_prob_kind == "live" else
             "Win chance" if m.status == "not_started" else "Win chance before kickoff")
    return f'<div class="wp">{_e(label)}: {pct}</div>'


def verdicts_html(m: Matchup, query: str = "") -> str:
    rows = []
    for q, v in (("Luck", m.luck), ("Lineup", m.lineup)):
        if v is None:
            continue
        page, label = PAGES[q]
        tag = "tag quiet" if v.quiet else "tag"
        rows.append(f'<a class="vrow" href="{_e(page + query)}"><span class="q">{q}</span>'
                    f'<span class="{tag}">{_e(v.tag)}</span>'
                    f'<span class="line">{_e(v.line)} <small>More in {_e(label)}</small></span>{CHEVRON}</a>')
    return f'<nav class="verdicts" aria-label="This week\'s verdicts">{"".join(rows)}</nav>' if rows else ""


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
    return when.strftime("%a") if not p.time_known else f"{when:%a} {when.strftime('%I:%M %p').lstrip('0')}"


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


def _vars() -> str:
    t = THEME[theme_mode()]
    return ".home{" + "".join(f"--h-{k}:{v};" for k, v in t.items()) + "}"


def render_matchup(m: Matchup, query: str = "", first_game: str | None = None) -> None:
    body = scoreboard_html(m, first_game, query) + verdicts_html(m, query)
    if m.starters:
        body += lineup_table_html(m, m.team, m.opp if m.kind == "game" else None)
    body += bench_table_html(m)
    st.html(f"<style>{_vars()}{CSS}</style><div class=\"home\">{body}</div>")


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
