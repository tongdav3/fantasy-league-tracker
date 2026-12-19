"""Streamlit UI.  Run:  streamlit run app.py

Navigation runs along the top. The sidebar holds the visitor's own leagues, "Open a league",
optional owner sign-in, and settings. A visitor only ever sees leagues opened in their own
browser (see ui/deploy.py for the privacy model).
"""
from __future__ import annotations

import streamlit as st

import config
from core import store
from platforms import PLATFORMS
from ui import deploy, draft, tier1, tier2, tier3, tier4
from ui.common import load_league

st.set_page_config(page_title="League Tracker", page_icon="🏈", layout="wide")
cfg = config.Config()
site = deploy.load()
PLATFORM_NAMES = {"sleeper": "Sleeper", "espn": "ESPN"}
ss = st.session_state


# ---------------------------------------------------------------- the visitor's leagues
def my_leagues() -> list[str]:
    return ss.setdefault("my_leagues", [])


def sync_url() -> None:
    """Keep the visitor's leagues in the URL, so a bookmark or reload restores them on this device."""
    if my_leagues():
        st.query_params["l"] = ",".join(my_leagues())
    elif "l" in st.query_params:
        del st.query_params["l"]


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


def open_spec(spec: deploy.LeagueSpec, refresh: bool = False) -> None:
    with st.spinner("Pulling league data… about 20 seconds for Sleeper, a minute or more for ESPN the first time."):
        try:
            r = deploy.run_ingest(spec, refresh=refresh)
            add_league(r.ref.label)
            for w in r.warnings:
                st.warning(w)
            st.rerun()
        except Exception as e:  # noqa: BLE001 - show any pull failure to the visitor
            st.error(str(e))


def restore_session() -> None:
    """First run of a session: leagues from the URL, plus the owner's leagues once signed in."""
    if not ss.get("url_loaded"):
        ss["url_loaded"] = True
        for label in [x for x in st.query_params.get("l", "").split(",") if x]:
            ref = deploy.ref_from_label(label)
            if ref:
                try:
                    deploy.ensure_fresh(deploy.LeagueSpec(ref.platform, ref.league_id, ref.season), site)
                    add_league(ref.label)
                except Exception as e:  # noqa: BLE001
                    st.warning(f"Couldn't open {label}: {e}")
    if ss.get("is_owner") and not ss.get("owner_loaded"):
        ss["owner_loaded"] = True
        for spec in site.owner_leagues:
            try:
                label = deploy.ensure_fresh(spec, site)
                ss.setdefault("owner_labels", []).append(label)
                add_league(label)
            except Exception as e:  # noqa: BLE001
                st.warning(f"Couldn't refresh {spec.key}: {e}")
    # keep open leagues fresh (at most one re-pull per refresh period per server)
    for label in list(my_leagues()):
        ref = deploy.ref_from_label(label)
        if ref and not deploy.is_stored(ref):   # server restarted: pull again
            try:
                deploy.ensure_fresh(deploy.LeagueSpec(ref.platform, ref.league_id, ref.season), site)
            except Exception as e:  # noqa: BLE001
                st.warning(f"Couldn't reload {label}: {e}")
                forget_league(label)
    sync_url()  # page switches drop query params; put the leagues back so any page can be bookmarked


def league_label(label: str) -> str:
    ref = deploy.ref_from_label(label)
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


restore_session()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.subheader("Your leagues")
    if my_leagues():
        sel = ss.get("selected") if ss.get("selected") in my_leagues() else my_leagues()[0]
        ss["selected"] = st.selectbox("Showing", my_leagues(), index=my_leagues().index(sel),
                                      format_func=league_label, label_visibility="collapsed")
        if st.button("Forget this league on this device", use_container_width=True):
            forget_league(ss["selected"])
            st.rerun()
    else:
        st.caption("No leagues open in this browser yet.")
    with st.expander("Open a league", expanded=not my_leagues()):
        open_form("open_side")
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
    with st.expander("Settings"):
        params = {
            "close_margin": st.number_input("Close-game margin (points)", 1.0, 50.0,
                                            float(cfg.metrics.close_game_margin), 1.0),
            "elo_k": st.number_input("Elo K", 1.0, 100.0, float(cfg.metrics.elo_k), 1.0),
            "elo_start": float(cfg.metrics.elo_start),
            "include_playoffs": st.checkbox("Include playoff weeks", value=False),
        }
    st.caption("Dark mode: ⋮ (top right) → Settings → Theme.")


# ---------------------------------------------------------------- pages
def home() -> None:
    st.title("Fantasy League Tracker")
    st.markdown("Season analytics for any **Sleeper** or public **ESPN** league: luck, lineups, draft, "
                "trades, playoff odds and more.")
    open_form("open_main")
    if my_leagues():
        st.subheader("Your leagues on this device")
        for label in my_leagues():
            c = st.columns([4, 1])
            c[0].markdown(f"**{league_label(label)}**")
            if c[1].button("Open", key=f"go_{label}", use_container_width=True):
                ss["selected"] = label
                st.switch_page(PAGES["scores"])
    st.subheader("Privacy")
    st.markdown(
        "- Only leagues **you open in this browser** are listed. Other visitors never see your list.\n"
        "- To keep your leagues on this device, **bookmark this page**: your leagues are saved in its address "
        "(nothing about you is stored on the server). Anyone you give that link to can open the same leagues.\n"
        "- League data is public on Sleeper (and in public ESPN leagues), so anyone who knows a username or "
        "league id can look it up, here or on the platform itself.")
    if my_leagues():
        with st.expander("Your private link (bookmark or copy it)"):
            st.code(str(st.context.url), language=None)


def league_page(module):
    def run() -> None:
        label = ss.get("selected")
        if not label or label not in my_leagues():
            st.info("Open a league first: use the form on the Home page or in the sidebar.")
            return
        try:
            meta, tables = current_data(label)
        except Exception as e:  # noqa: BLE001
            st.error(f"Couldn't load this league ({e}). Try opening it again.")
            return
        st.title(meta["name"])
        st.caption(f"{PLATFORM_NAMES[meta['platform']]} · season {meta['season']} · {meta['num_teams']} teams · "
                   f"lineup {' / '.join(meta['starter_slots'])} · data pulled {meta['ingested_at'].replace('T', ' ')}")
        for w in meta.get("warnings", []):
            st.warning(w)
        module.render(meta, tables, params)
    return run


PAGES = {
    "home": st.Page(home, title="Home", icon=":material/home:", default=True, url_path="home"),
    "scores": st.Page(league_page(tier1), title="Scores & luck", icon=":material/scoreboard:", url_path="scores"),
    "lineups": st.Page(league_page(tier2), title="Lineups", icon=":material/groups:", url_path="lineups"),
    "draft": st.Page(league_page(draft), title="Draft", icon=":material/format_list_numbered:", url_path="draft"),
    "moves": st.Page(league_page(tier3), title="Trades & moves", icon=":material/swap_horiz:", url_path="moves"),
    "odds": st.Page(league_page(tier4), title="Odds & history", icon=":material/insights:", url_path="odds"),
}
st.navigation(list(PAGES.values()), position="top").run()
