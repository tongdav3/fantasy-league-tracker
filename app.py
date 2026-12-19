"""Streamlit UI.  Run:  streamlit run app.py"""
from __future__ import annotations

import streamlit as st

import config
from core import store
from platforms import PLATFORMS
from ui import deploy, tier1, tier2, tier3, tier4
from ui.common import load_league

st.set_page_config(page_title="League Tracker", layout="wide")
cfg = config.Config()
PLATFORM_NAMES = {"sleeper": "Sleeper", "espn": "ESPN"}

site = deploy.load()               # website settings (Streamlit secrets); empty when run locally
for err in deploy.auto_pull(site):  # pull the site's default league(s) on first visit / when stale
    st.warning(err)

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("League")
    leagues = store.list_ingested(cfg)
    with st.expander("Add or refresh a league", expanded=not leagues):
        with st.form("ingest"):
            spec = None
            if site.leagues and not site.allow_any_league:
                spec = st.selectbox("League", site.leagues,
                                    format_func=lambda l: f"{PLATFORM_NAMES[l.platform]} {l.league} ({l.season})")
            else:
                platform = st.selectbox("Platform", PLATFORMS, format_func=PLATFORM_NAMES.get)
                league = st.text_input("League id (Sleeper also accepts a username)")
                season = st.text_input("Season", value=config.DEFAULT_SEASON)
                if league:
                    spec = deploy.LeagueSpec(platform, league.strip(), season.strip())
            refresh = False if site.public_mode else st.checkbox("Ignore cache lifetimes (re-fetch live data)")
            go = st.form_submit_button("Pull data")
        if go and spec:
            with st.spinner("Pulling league data… a first pull can take a minute or two (ESPN longer)."):
                try:
                    r = deploy.run_ingest(spec, refresh=refresh)
                    st.success(f"{r.meta['name']}: {r.network_requests} requests, {r.cache_hits} from cache.")
                    for w in r.warnings:
                        st.warning(w)
                    st.session_state["selected"] = r.ref.label
                    leagues = store.list_ingested(cfg)
                except Exception as e:  # noqa: BLE001 - show any ingest failure to the user
                    st.error(str(e))
    if not leagues:
        st.info("Pull a league to begin.")
        st.stop()
    leagues = sorted(leagues, key=lambda l: l["ingested_at"] or "", reverse=True)  # newest first
    options = {l["ref"].label: l for l in leagues}
    labels = {k: f"{v['name']} · {PLATFORM_NAMES[v['ref'].platform]} · {v['ref'].season}"
              for k, v in options.items()}
    keys = list(options)
    sel = st.session_state.get("selected", keys[0])
    choice = st.selectbox("Showing", keys, index=keys.index(sel) if sel in keys else 0,
                          format_func=labels.get)
    st.session_state["selected"] = choice

    PAGES = {"Team scores (Tier 1)": tier1, "Lineups & players (Tier 2)": tier2,
             "Acquisitions, trades & values (Tier 3)": tier3,
             "Odds & history (Tier 4)": tier4}
    page = st.radio("Page", list(PAGES), key="page")

    st.header("Settings")
    params = {
        "close_margin": st.number_input("Close-game margin (points)", 1.0, 50.0,
                                        float(cfg.metrics.close_game_margin), 1.0),
        "elo_k": st.number_input("Elo K", 1.0, 100.0, float(cfg.metrics.elo_k), 1.0),
        "elo_start": float(cfg.metrics.elo_start),
        "include_playoffs": st.checkbox("Include playoff weeks", value=False),
    }

ref = options[choice]["ref"]
meta, tables = load_league(ref.platform, ref.league_id, ref.season, options[choice]["ingested_at"])

st.title(meta["name"])
st.caption(f"{PLATFORM_NAMES[ref.platform]} · season {meta['season']} · {meta['num_teams']} teams · "
           f"lineup {' / '.join(meta['starter_slots'])} · data pulled {meta['ingested_at']}")
for w in meta.get("warnings", []):
    st.warning(w)

PAGES[page].render(meta, tables, params)
