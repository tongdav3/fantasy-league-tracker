"""Streamlit UI.  Run:  streamlit run app.py

Navigation runs along the top. The sidebar holds the visitor's own leagues, "Open a league",
optional owner sign-in, and settings. A visitor only ever sees leagues opened in their own
browser (see ui/deploy.py for the privacy model).
"""
from __future__ import annotations

import time

from pathlib import Path

import streamlit as st

import config
from core import store
from platforms import PLATFORMS
from metrics.matchup import build_matchup, default_week, week_options
from ui import deploy, draft, tier1, tier2, tier3, tier4
from ui.errors import guarded_page, logger
from ui import site as site_css
from ui import tables as table_style
from ui.home import data_time, first_game_day, page_query, render_matchup
from ui.common import (DEFAULT_SETTINGS, league_caption, load_league, md_escape, settings_note, team_for_user,
                       team_labels, team_options)

def sidebar_state(query_params) -> str:
    """Once a league is open the page needs the room: the sidebar starts collapsed (one tap brings it back)."""
    return "collapsed" if query_params.get("l") else "auto"


st.set_page_config(page_title="Fantasy League Tracker", page_icon=str(Path(__file__).with_name("static") / "favicon.png"),
                   layout="wide",
                   initial_sidebar_state=sidebar_state(st.query_params))
cfg = config.Config()
site = deploy.load()
PLATFORM_NAMES = {"sleeper": "Sleeper", "espn": "ESPN"}
ss = st.session_state


# ---------------------------------------------------------------- the visitor's leagues
def my_leagues() -> list[str]:
    return ss.setdefault("my_leagues", [])


def failed() -> dict[str, str]:
    """League label -> platform name that didn't respond. A failed league stays in the URL."""
    return ss.setdefault("failed", {})


def my_teams() -> dict[str, int]:
    """League label -> the visitor's chosen team id. Travels in the URL as t=<league_id>:<team_id>,..."""
    return ss.setdefault("teams", {})


def sync_url() -> None:
    """Keep the visitor's leagues and teams in the URL, so a bookmark or reload restores them on this device."""
    if my_leagues():
        st.query_params["l"] = ",".join(my_leagues())
    elif "l" in st.query_params:
        del st.query_params["l"]
    pairs = []
    for label in my_leagues():
        ref = deploy.ref_from_label(label)
        if ref and label in my_teams():
            pairs.append(f"{ref.league_id}:{my_teams()[label]}")
    if pairs:
        st.query_params["t"] = ",".join(pairs)
    elif "t" in st.query_params:
        del st.query_params["t"]


def read_team_params(raw: str) -> None:
    """t=<league_id>:<team_id> pairs from the URL. Malformed pairs are dropped; unknown teams are checked on Home."""
    for pair in [x for x in raw.split(",") if x]:
        lid, _, tid = pair.partition(":")
        if not tid.isdigit():
            continue
        for label in my_leagues():
            ref = deploy.ref_from_label(label)
            if ref and str(ref.league_id) == lid:
                my_teams()[label] = int(tid)
                ss.setdefault("linked_teams", set()).add(label)   # chosen by whoever shared the link


def now_ms() -> int:
    return int(ss.get("now_ms") or time.time() * 1000)


def add_league(label: str) -> None:
    if label not in my_leagues():
        my_leagues().append(label)
    ss["selected"] = label
    sync_url()


def forget_league(label: str) -> None:
    if label in my_leagues():
        my_leagues().remove(label)
    if ss.get("selected") == label:
        ss["selected"] = my_leagues()[0] if my_leagues() else None
    sync_url()


def pull(fn, platform: str):
    """Run a pull with the slow-pull messages; None if the platform hasn't answered after two minutes."""
    note = st.empty()
    out = deploy.pull_with_progress(fn, PLATFORM_NAMES.get(platform, platform), note.info)
    if out is not None:
        note.empty()                              # a slow pull that finished leaves no stale notice
    return out


def refresh_league(ref) -> None:
    """Pull a stored league again; a failure or a two-minute wait marks it as failed (it stays in the URL)."""
    spec = deploy.LeagueSpec(ref.platform, ref.league_id, ref.season)
    try:
        if pull(lambda: deploy.ensure_fresh(spec, site), ref.platform) is None:
            failed()[ref.label] = PLATFORM_NAMES[ref.platform]
        else:
            failed().pop(ref.label, None)
    except Exception:  # noqa: BLE001 - keep it; the page offers Try again
        logger.warning("Couldn't reload %s", ref.label, exc_info=True)
        failed()[ref.label] = PLATFORM_NAMES[ref.platform]


SETTING_KEYS = {f"set_{k}": v for k, v in DEFAULT_SETTINGS.items()}


def reset_settings() -> None:
    for key, default in SETTING_KEYS.items():
        ss[key] = default


def show_settings_note(params: dict) -> None:
    note = settings_note(params)
    if note:
        text, button = st.columns([4, 1], vertical_alignment="center")
        text.caption(note)
        button.button("Reset settings", type="tertiary", on_click=reset_settings)


def display_name(label: str) -> str:
    try:
        return current_data(label)[0]["name"]
    except Exception:  # noqa: BLE001 - not stored
        return label


def open_spec(spec: deploy.LeagueSpec, refresh: bool = False, username: str | None = None) -> None:
    ss.pop("forgotten", None)
    with st.spinner("Pulling league data… about 20 seconds for Sleeper, a minute or more for ESPN the first time."):
        try:
            r = pull(lambda: deploy.run_ingest(spec, refresh=refresh), spec.platform)
            if r is None:
                return
            failed().pop(r.ref.label, None)      # opened fine now, even if a reload failed earlier
            add_league(r.ref.label)
            who = username or (spec.league if not spec.league.isdigit() else None)
            if who and my_teams().get(r.ref.label) is None:   # opened by username: that user's team is theirs
                try:
                    mine = team_for_user(current_data(r.ref.label)[1]["teams"], who)
                except Exception:  # noqa: BLE001 - preselecting is a convenience
                    mine = None
                if mine is not None:
                    my_teams()[r.ref.label] = mine
                    sync_url()
            for w in r.warnings:
                st.warning(w)
            st.rerun()
        except Exception as e:  # noqa: BLE001 - show any pull failure to the visitor
            from platforms.sleeper.adapter import SeveralLeagues
            if isinstance(e, SeveralLeagues):
                ss["choose_league"] = {"platform": spec.platform, "season": spec.season, "user": e.user,
                                       "leagues": e.leagues}
            else:
                logger.warning("Couldn't open %s", spec, exc_info=True)
                st.error(deploy.friendly_error(e, spec, site.public_mode))


def choose_league() -> None:
    """After a Sleeper username turned out to have several leagues: pick one."""
    c = ss.get("choose_league")
    if not c:
        return
    names = {str(l["league_id"]): f"{l['name']} · {l['league_id']}" for l in c["leagues"]}
    st.markdown(f"{c['user']} is in {len(names)} Sleeper leagues in {c['season']}. Which one?")
    lid = st.selectbox("League", list(names), format_func=names.get, key="choose_league_pick")
    if st.button("Open league", key="choose_league_open", type="primary"):
        ss.pop("choose_league", None)
        open_spec(deploy.LeagueSpec(c["platform"], lid, c["season"]), username=c["user"])


def restore_session() -> None:
    """First run of a session: leagues from the URL, plus the owner's leagues once signed in."""
    if not ss.get("url_loaded"):
        ss["url_loaded"] = True
        team_param = st.query_params.get("t", "")    # read before add_league() rewrites the URL
        for label in [x for x in st.query_params.get("l", "").split(",") if x]:
            ref = deploy.ref_from_label(label)
            if ref:
                refresh_league(ref)
                add_league(ref.label)
        read_team_params(team_param)
    if ss.get("is_owner") and not ss.get("owner_loaded"):
        ss["owner_loaded"] = True
        for spec in site.owner_leagues:
            try:
                label = deploy.ensure_fresh(spec, site)
                ss.setdefault("owner_labels", []).append(label)
                add_league(label)
            except Exception:  # noqa: BLE001
                logger.exception("Couldn't refresh owner league %s", spec.key)
                st.warning(f"Couldn't refresh {spec.key}. The details are in the app logs.")
    # keep open leagues fresh (at most one re-pull per refresh period per server)
    for label in list(my_leagues()):
        ref = deploy.ref_from_label(label)
        if ref and label not in failed() and not deploy.is_stored(ref):   # server restarted: pull again
            refresh_league(ref)
    sync_url()  # page switches drop query params; put the leagues back so any page can be bookmarked


def league_label(label: str) -> str:
    ref = deploy.ref_from_label(label)
    if label in failed():
        return f"{label} (couldn't reload)"
    try:
        meta, _ = current_data(label)
        return f"{meta['name']} · {PLATFORM_NAMES[ref.platform]} {ref.season}"
    except Exception:  # noqa: BLE001
        return label


def current_data(label: str):
    ref = deploy.ref_from_label(label)
    meta_path = store.league_dir(cfg, ref) / "meta.json"
    return load_league(ref.platform, ref.league_id, ref.season, str(meta_path.stat().st_mtime))


def open_form(key: str) -> None:
    with st.form(key):
        c = st.columns([1, 2, 1]) if key == "open_main" else [st.container()] * 3
        platform = c[0].selectbox("Platform", PLATFORMS, format_func=PLATFORM_NAMES.get, key=f"{key}_p")
        league = c[1].text_input("Sleeper username or league id · ESPN league id", key=f"{key}_l",
                                 placeholder="e.g. your Sleeper username")
        season = c[2].text_input("Season", value=config.DEFAULT_SEASON, key=f"{key}_s")
        refresh = False if site.public_mode else st.checkbox("Ignore cache lifetimes", key=f"{key}_r")
        if st.form_submit_button("Open league", type="primary") and league.strip():
            open_spec(deploy.LeagueSpec(platform, league.strip(), season.strip()), refresh=refresh)


def team_names(label: str) -> dict[int, str]:
    _, tables = current_data(label)
    return team_options(tables["teams"])


def team_picker(label: str, key: str) -> None:
    """'Your team' selectbox bound to my_teams()[label]; the sidebar and Home show the same setting."""
    names = team_names(label)
    if label in my_teams() and my_teams()[label] not in names:
        my_teams().pop(label)
        ss.setdefault("stale_teams", set()).add(label)    # Home says the link's team isn't in this league
    widget = f"{key}_{label}"
    ss[widget] = my_teams().get(label)

    def changed():
        if ss[widget] is None:
            my_teams().pop(label, None)
        else:
            my_teams()[label] = ss[widget]
        ss.get("linked_teams", set()).discard(label)
        sync_url()

    st.selectbox("Your team", [None, *names], key=widget, on_change=changed,
                 format_func=lambda t: "Choose your team" if t is None else names[t])


restore_session()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.subheader("Your leagues")
    if my_leagues():
        sel = ss.get("selected") if ss.get("selected") in my_leagues() else my_leagues()[0]
        shown = {label: league_label(label) for label in my_leagues()}   # computed once, in this session
        ss["selected"] = st.selectbox("Showing", my_leagues(), index=my_leagues().index(sel),
                                      format_func=shown.get, label_visibility="collapsed")
    else:
        st.caption("No leagues open in this browser yet.")
    if my_leagues():
        if ss["selected"] not in failed():
            team_picker(ss["selected"], "side_team")
        with st.expander("Open another league", expanded=bool(ss.get("choose_league"))):
            open_form("open_side")
            choose_league()
        if st.button("Forget this league on this device", type="tertiary"):
            label = ss["selected"]
            ss["forgotten"] = {"label": label, "name": display_name(label), "team": my_teams().pop(label, None)}
            forget_league(label)
            st.rerun()
    if ss.get("forgotten"):
        st.markdown(f"Removed {md_escape(ss['forgotten']['name'])} from this page.")
        if st.button("Undo"):
            f = ss.pop("forgotten")
            add_league(f["label"])
            if f["team"] is not None:
                my_teams()[f["label"]] = f["team"]
            sync_url()
            st.rerun()
    if site.owner_password:
        if ss.get("is_owner"):
            st.caption("Signed in as owner.")
            if st.button("Sign out", use_container_width=True):
                for label in ss.pop("owner_labels", []):   # hide the owner's leagues again
                    forget_league(label)
                for k in ("is_owner", "owner_loaded"):
                    ss.pop(k, None)
                st.rerun()
        else:
            with st.expander("Owner sign-in"):
                with st.form("owner_sign_in"):
                    pw = st.text_input("Password", type="password")
                    if st.form_submit_button("Sign in"):
                        if deploy.check_password(site, pw):
                            ss["is_owner"] = True
                            st.rerun()
                        else:
                            st.error("Wrong password.")
    for key, default in SETTING_KEYS.items():
        ss.setdefault(key, default)
    with st.expander("Settings"):
        params = {
            "close_margin": st.number_input("Close game: decided by (points) or less", 1.0, 50.0, step=1.0,
                                            key="set_close_margin"),
            "elo_k": st.number_input("Elo sensitivity", 1.0, 100.0, step=1.0, key="set_elo_k",
                                     help="How far one game moves a rating. Default 20."),
            "elo_start": float(cfg.metrics.elo_start),
            "include_playoffs": st.checkbox("Include playoff weeks", key="set_include_playoffs"),
        }
    st.caption("Dark mode: ⋮ (top right) → Dark.")


# ---------------------------------------------------------------- pages
def failed_view(label: str) -> bool:
    """For a league that didn't reload: say so and offer Try again. True when the page should stop here."""
    if label not in failed():
        return False
    ref = deploy.ref_from_label(label)
    try:
        name = current_data(label)[0]["name"]
    except Exception:  # noqa: BLE001 - nothing stored yet
        name = label
    st.warning(f"Couldn't reload {md_escape(name)}: {failed()[label]} didn't respond. It's still saved in this page's address.")
    if st.button("Try again", type="primary"):
        refresh_league(ref)
        st.rerun()
    return True


def welcome() -> None:
    st.title("Fantasy League Tracker")
    st.markdown("See how your fantasy team is really doing: luck, lineup choices, trades, draft and playoff odds, "
                "for any Sleeper league or public ESPN league.")
    open_form("open_main")
    choose_league()
    privacy()


def privacy() -> None:
    st.subheader("Privacy")
    st.markdown(
        "- Only leagues you open in this browser are listed. Other visitors never see your list.\n"
        "- Your leagues are saved in this page's address. Bookmark it to come back; nothing about you is stored "
        "on the server.\n"
        "- League data is public on Sleeper and in public ESPN leagues.")
    if my_leagues():
        st.code(str(st.context.url), language=None)


def choose_team(label: str, meta: dict, stale: bool) -> None:
    st.title(md_escape(meta["name"]))
    st.caption(f"{PLATFORM_NAMES[meta['platform']]}, {meta['season']}, {meta['num_teams']} teams, "
               f"data from {data_time(meta['ingested_at'])}")
    with st.container(border=True):
        st.subheader("Which team is yours?")
        st.markdown("Home shows your team's matchup each week. Pick yours; you can change it any time with the Your team picker at the top of Home.")
        if stale:
            st.caption(f"The team in this link isn't in {md_escape(meta['name'])} {meta['season']}.")
        names = team_names(label)
        choice = st.selectbox("Your team", [None, *names], key=f"pick_{label}",
                              format_func=lambda t: "Choose your team" if t is None else names[t])
        if st.button("Show my team", type="primary", disabled=choice is None):
            my_teams()[label] = choice
            ss.get("linked_teams", set()).discard(label)
            sync_url()
            st.rerun()
    st.markdown(f"To compare all {meta['num_teams']} teams, open Scores & luck.")


STATUS_CAPTION = {"final": "final scores", "stats_pending": "final scores", "in_progress": "games still being played",
                  "not_started": "games not started yet"}


def matchup_home(label: str, meta: dict, tables: dict) -> None:
    weeks = week_options(meta)
    latest = default_week(meta)
    head, team_col, week_col = st.columns([2.6, 1.3, 1.4], vertical_alignment="bottom")
    with team_col:
        team_picker(label, "home_team")
    team_id = my_teams()[label]
    with week_col:
        week = st.selectbox("Week", weeks, index=weeks.index(latest) if latest in weeks else len(weeks) - 1,
                            key=f"week_{label}",
                            format_func=lambda w: f"Week {w} (latest)" if w == latest else f"Week {w}")
    m = build_matchup(tables, meta, team_id, week, now_ms())
    with head:
        st.title(f"Week {week} · {m.playoff_label or 'playoffs'}" if m.phase == "playoff" else f"Week {week} matchup")
        st.caption(f"{md_escape(meta['name'])}, {STATUS_CAPTION[m.status]}, data from {data_time(meta['ingested_at'])}")
        show_settings_note(params)
    if label in ss.get("linked_teams", set()):
        row = st.container(horizontal=True, vertical_alignment="center", gap="small")
        row.caption(f"Showing {md_escape(m.team)}'s matchup. Not your team?", width="content")
        if row.button("Change team", type="tertiary"):
            my_teams().pop(label, None)
            ss["linked_teams"].discard(label)
            sync_url()
            st.rerun()
    url = {k: st.query_params[k] for k in st.query_params}
    render_matchup(m, page_query(url, label), first_game_day(tables.get("nfl_schedule"), week),
                   you=label not in ss.get("linked_teams", set()))
    with st.expander("Privacy and your saved link"):
        privacy()


def home() -> None:
    site_css.page_accent("home")
    label = ss.get("selected")
    if not label or label not in my_leagues():
        welcome()
        return
    if failed_view(label):
        return
    meta, tables = current_data(label)
    team = my_teams().get(label)
    if team is None or team not in set(tables["teams"].team_id.astype(int)):
        stale = team is not None or label in ss.get("stale_teams", set())
        my_teams().pop(label, None)
        sync_url()
        choose_team(label, meta, stale)
        return
    ss.get("stale_teams", set()).discard(label)
    matchup_home(label, meta, tables)


PAGE_TITLES = {"scores": "Scores & luck", "lineups": "Lineups", "draft": "Draft", "moves": "Trades & moves",
               "odds": "Odds & history"}


def home_alias() -> None:
    """/home forwards to Home with the address's leagues and team intact."""
    st.switch_page(PAGES["home"], query_params={k: st.query_params.get_all(k) for k in st.query_params})


def league_page(module, page: str):
    def run() -> None:
        site_css.page_accent(page)
        label = ss.get("selected")
        if not label or label not in my_leagues():
            st.info("Open a league first: type a Sleeper username or a league id on Home.")
            st.page_link(PAGES["home"], label="Go to Home")
            return
        if failed_view(label):
            return
        try:
            meta, tables = current_data(label)
        except Exception:  # noqa: BLE001
            logger.exception("Couldn't load stored league %s", label)
            st.error("Couldn't load this league. Try opening it again.")
            return
        team = my_teams().get(label)
        table_style.set_context(team_labels(tables["teams"]).get(team) if team is not None else None, page)
        st.title(PAGE_TITLES[page])
        st.caption(league_caption(meta))
        for w in meta.get("warnings", []):
            st.warning(w)
        show_settings_note(params)
        module.render(meta, tables, params)
    return guarded_page(run, page)


PAGES = {
    # Home is served at "/" (the default page). Its own path is "matchup", so "/home" is free for the
    # hidden page below, which forwards old and hand-typed /home links instead of "Page not found".
    "home": st.Page(guarded_page(home, "home"), title="Home", default=True, url_path="matchup"),
    "scores": st.Page(league_page(tier1, "scores"), title="Scores & luck", url_path="scores"),
    "lineups": st.Page(league_page(tier2, "lineups"), title="Lineups", url_path="lineups"),
    "draft": st.Page(league_page(draft, "draft"), title="Draft", url_path="draft"),
    "moves": st.Page(league_page(tier3, "moves"), title="Trades & moves", url_path="moves"),
    "odds": st.Page(league_page(tier4, "odds"), title="Odds & history", url_path="odds"),
    "home_alias": st.Page(home_alias, title="Home", url_path="home", visibility="hidden"),
}
site_css.inject()   # site-wide stylesheet and line colours (DESIGN.md); includes the nav focus ring
st.navigation(list(PAGES.values()), position="top").run()
