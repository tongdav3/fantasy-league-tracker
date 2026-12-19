"""Tier 4 page: playoff odds, championship odds, win probabilities, multi-season history."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

import config
from core import store
from core.store import LeagueRef
from metrics import history as hi
from metrics import odds as od
from metrics import team_scores as ts
from ui.board import Cell, render_board
from ui.common import P, chart, load_league, table, table_height, team_labels

N_SIMS = 10000

METHOD = """
**Score model** (spec). Each team's weekly score ~ Normal(its mean, its SD) over the
regular-season weeks played so far. With fewer than 3 games, the team's SD is replaced by the
league-wide SD. Weeks are treated as independent, and injuries, byes and roster changes aren't
modeled beyond what's in the scores.

**Playoff odds.** 10,000 simulations of the remaining regular-season schedule (the real future
pairings). Standings = wins (a tie counts as half; plus a game against the weekly median if your
league has one), then points for. The top *N* make the playoffs. Divisions aren't modeled.
**Odds by week** replays the season, showing the odds as they stood after each week, using only
the data available at that point.

**Clinched / eliminated** are guaranteed from wins alone. *Clinched*: fewer than *N* other teams
can still reach your current wins. *Eliminated*: at least *N* teams already have more wins than
you can reach. A tie at the cutoff is left as *alive*, because the points-for tiebreak isn't
known yet. **If you win / if you lose**: your playoff odds, from the same simulations, depending on
next week's result.

**Championship odds.** The winners bracket is played out with the same score model (a two-week
round adds its two weeks). Games already played use the real result. The week in progress is
simulated in full; its partial scores are ignored. Sleeper's bracket comes straight from Sleeper.
ESPN's is rebuilt from the seeds (fixed bracket, top seeds get byes).

**Win probability.** Elo: P = 1 / (1 + 10^((R_opp − R)/400)), with ratings from the Elo in Tier 1
through all completed games. Shown next to the score model's P(your score > their score).

**History.** A league's seasons are linked by Sleeper's previous-league link, or for ESPN by the
same league id in other seasons. Pull them with `python ingest.py ... --history`. Managers are tracked
by their platform user id, not by team name. A season's final place comes from the playoff
placement games once they've been played.
"""


@st.cache_data(show_spinner="Simulating seasons…")
def compute(league_key: str, _tables: dict, meta: dict, include_playoffs: bool, elo_k: float) -> dict:
    t = _tables
    m, sched = t["matchups"], t.get("schedule")
    reg = ts.completed_weeks(m, meta)
    out = {"reg": reg}
    if sched is None or sched.empty or not reg:
        return out
    out["sim"] = od.simulate_season(m, sched, meta, through_week=reg[-1], n_sims=N_SIMS)
    out["status"] = od.clinch_status(out["sim"]["table"], int(meta.get("playoff_teams") or 0))
    out["scenarios"] = od.next_week_scenarios(out["sim"])
    out["by_week"] = od.odds_by_week(m, sched, meta, reg[:-1] if len(reg) > 1 else reg)
    dist = od.team_distributions(m, reg)
    out["dist"] = dist
    out["title"] = od.championship_odds(t.get("playoff_bracket"), m, meta, dist, n_sims=N_SIMS)
    weeks_elo = ts.completed_weeks(m, meta, include_playoffs=include_playoffs)
    el = ts.elo(ts.games(m, weeks_elo), k=elo_k)
    elo_now = el[el.week == el.week.max()].set_index("team_id").elo
    wk = od.upcoming_week(sched, m, meta)
    out["upcoming_week"] = wk
    out["winprob"] = od.win_probabilities(sched, wk, elo_now, dist) if wk else pd.DataFrame()
    return out


def render(meta: dict, tables: dict, params: dict) -> None:
    key = f"{meta['platform']}:{meta['league_id']}:{meta['season']}:{meta['ingested_at']}"
    r = compute(key, tables, meta, params["include_playoffs"], params["elo_k"])
    labels = team_labels(tables["teams"])
    if "sim" not in r:
        st.info("Needs at least one completed week and the league schedule. Re-pull the league to get the schedule.")
    if int(meta.get("num_divisions") or 1) > 1:
        st.warning("This league has divisions. Playoff odds ignore division winners and seed on record + points.")
    tabs = st.tabs(["Playoff odds", "Championship odds", "Win probability", "History", "Method"])
    with tabs[0]:
        if "sim" in r:
            playoff_tab(r, labels, meta)
    with tabs[1]:
        title_tab(r, labels, meta)
    with tabs[2]:
        winprob_tab(r, labels)
    with tabs[3]:
        history_tab(meta)
    with tabs[4]:
        st.markdown(METHOD)


# ----------------------------------------------------------------------------
def playoff_cells(tb: pd.DataFrame, scen: pd.DataFrame, labels: dict, n_po: int, left: int) -> list[Cell]:
    """League headline for Playoff odds: the playoff line, and the favorite when it isn't the bubble team."""
    if n_po <= 0 or tb.empty:
        return []
    t = tb.sort_values(["p_playoffs", "exp_wins"], ascending=False)
    if ((t.p_playoffs == 0) | (t.p_playoffs == 1)).all():
        cells = [Cell("Playoff field set", f"{int((t.p_playoffs == 1).sum())}", detail="teams in", tiles=True)]
        if "p_top_seed" in t and (t.p_top_seed == 1).any():
            cells.append(Cell("1 seed", str(labels.get(t.p_top_seed.idxmax(), t.p_top_seed.idxmax()))))
        return cells

    def cell(label: str, tid) -> Cell:
        back = ""
        if left > 0 and tid in scen.index:
            win, lose = scen.p_if_win[tid], scen.p_if_lose[tid]
            back = ("No game next week" if pd.isna(win) or pd.isna(lose)
                    else f"{win:.0%} if they win next, {lose:.0%} if they lose")
        return Cell(label, str(labels.get(tid, tid)), detail=f"{t.p_playoffs[tid]:.0%} to make the playoffs",
                    back=back)
    line = [t.index[n_po - 1]] if len(t) >= n_po else []
    out = [t.index[n_po]] if len(t) > n_po else []
    open_ = [tid for tid in t[t.p_playoffs < 1].index if tid not in line]
    cells = [cell("Playoff favorite", open_[0])] if open_ and open_[0] not in out else []
    cells += [cell("Last team in", tid) for tid in line] + [cell("First team out", tid) for tid in out]
    return cells


def title_cells(d: pd.DataFrame) -> list[Cell]:
    """League headline for Championship odds."""
    if d.empty:
        return []
    fav, fin = d.loc[d.p_title.idxmax()], d.loc[d.p_final.idxmax()]
    return [Cell("Title favorite", str(fav.team), detail=f"{fav.p_title:.0%} to win the title"),
            Cell("Most likely in the title game", str(fin.team), detail=f"{fin.p_final:.0%}")]


def playoff_tab(r: dict, labels: dict, meta: dict) -> None:
    sim, tb = r["sim"], r["sim"]["table"].copy()
    n_po = int(meta.get("playoff_teams") or 0)
    left = int(tb.games_left.max())
    render_board(playoff_cells(tb, r["scenarios"], labels, n_po, left), "Playoff odds headline")
    st.subheader(f"Playoff odds ({n_po} of {len(tb)} teams make it)")
    st.caption(f"After week {sim['through_week']} · {left} regular-season week(s) left · "
               f"{sim['n_sims']:,} simulations"
               + (" · the regular season is over, so these are final" if left == 0 else ""))
    tb["Team"] = tb.index.map(labels)
    tb["Status"] = r["status"].reindex(tb.index).map({"clinched": "Clinched", "eliminated": "Eliminated",
                                                      "alive": "Alive"})
    sc = r["scenarios"].reindex(tb.index)
    tb = tb.join(sc)
    cols = {"Team": "Team", "wins_now": "Wins", "games_left": "Games left", "mean": "Avg score", "sd": "Spread (pts)",
            "exp_wins": "Projected wins", "p_playoffs": "Playoffs", "p_top_seed": "1 seed"}
    if "p_bye" in tb:
        cols["p_bye"] = f"Bye (top {sim['byes']})"
    cols |= {"Status": "Status"}
    if left > 0:
        cols |= {"p_if_win": "If win next", "p_if_lose": "If lose next"}
    show = tb.sort_values(["p_playoffs", "exp_wins"], ascending=False)[list(cols)].rename(columns=cols)
    pct = {c: st.column_config.NumberColumn(format="percent") for c in
           ["Playoffs", "1 seed", cols.get("p_bye", "_"), "If win next", "If lose next"]}
    core = ["Team", "Wins", "Projected wins", "Playoffs", cols.get("p_bye", "1 seed"), "Status"] + \
        (["If win next", "If lose next"] if left > 0 else [])
    table(show, "odds", pin="Team", core=core, extra=[c for c in show.columns if c not in core],
          formats=pct | {c: st.column_config.NumberColumn(format="%.1f") for c in ["Avg score", "Spread (pts)", "Projected wins"]})

    bw = r["by_week"]
    if len(bw) and bw.week.nunique() > 1:
        st.subheader("How the odds moved, week by week")
        bw = bw.assign(team=bw.team_id.map(labels))
        last = bw[bw.week == bw.week.max()].sort_values("p_playoffs", ascending=False)
        inv = {v: k for k, v in labels.items()}
        swing = bw.groupby("team").p_playoffs.agg(lambda x: x.max() - x.min()).sort_values(ascending=False)
        default = swing.index[:3].tolist()  # the three teams whose odds moved the most
        picks = st.multiselect("Highlight up to 3 teams", sorted(inv), default=default, max_selections=3,
                               key="odds_pick")
        base = alt.Chart(bw[~bw.team.isin(picks)]).mark_line(strokeWidth=1, color=P.muted).encode(
            x=alt.X("week:Q", title="After week", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("p_playoffs:Q", title="Playoff odds", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
            detail="team:N",
            tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("week:Q", title="After week"),
                     alt.Tooltip("p_playoffs:Q", format=".0%", title="Playoff odds")])
        hl = alt.Chart(bw[bw.team.isin(picks)]).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=40)).encode(
            x="week:Q", y="p_playoffs:Q",
            color=alt.Color("team:N", scale=alt.Scale(domain=picks, range=P.series[:len(picks)]),
                            legend=alt.Legend(title=None, orient="top")),
            tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("week:Q", title="After week"),
                     alt.Tooltip("p_playoffs:Q", format=".0%", title="Playoff odds")])
        st.altair_chart(chart((base + hl).properties(height=380)), use_container_width=True)
        with st.expander("Table view"):
            piv = bw.pivot(index="team", columns="week", values="p_playoffs")
            piv.columns = [f"Wk {c}" for c in piv.columns]
            st.dataframe((piv * 100).round(0).reindex(last.team), use_container_width=True,
                         height=table_height(len(piv)))


def title_tab(r: dict, labels: dict, meta: dict) -> None:
    ch = r.get("title")
    if ch is None or ch.empty:
        st.info("No playoff bracket yet: it appears once the platform has set the playoff seeds.")
        return
    d = ch.reset_index().rename(columns={"index": "team_id"})
    d["team"] = d.team_id.map(labels)
    render_board(title_cells(d), "Championship odds headline")
    st.subheader("Championship odds")
    st.caption(f"{N_SIMS:,} simulations of the winners bracket from its current state "
               f"(playoffs start in week {meta['playoff_week_start']}).")
    bars = alt.Chart(d).mark_bar(cornerRadiusEnd=4, height=14, color=P.series[0]).encode(
        x=alt.X("p_title:Q", title="Chance to win the title", axis=alt.Axis(format="%")),
        y=alt.Y("team:N", sort="-x", title=None, axis=alt.Axis(labelLimit=180, labelOverlap=False)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("p_title:Q", format=".1%", title="Title"),
                 alt.Tooltip("p_final:Q", format=".1%", title="Reach title game")])
    st.altair_chart(chart(bars.properties(height=alt.Step(30))), use_container_width=True)
    st.dataframe(d.sort_values("p_title", ascending=False)[["team", "p_final", "p_title"]]
                 .rename(columns={"team": "Team", "p_final": "Reach title game", "p_title": "Win title"}),
                 hide_index=True, use_container_width=True, height=table_height(len(d)),
                 column_config={c: st.column_config.NumberColumn(format="percent")
                                for c in ["Reach title game", "Win title"]})


def winprob_tab(r: dict, labels: dict) -> None:
    wp = r.get("winprob")
    if wp is None or wp.empty:
        st.info("No upcoming matchups in the schedule.")
        return
    st.subheader(f"Week {r['upcoming_week']} win probabilities")
    st.caption("Elo uses only wins and losses so far. The score model uses each team's average and spread. "
               "When they disagree, one team has been luckier or unluckier than its scores.")
    d = wp.assign(**{"Team A": wp.team_a.map(labels), "Team B": wp.team_b.map(labels)})
    d = d.assign(**{"Game": d.phase.map({"playoff": "Playoff / consolation", "regular": "Regular season"})})
    st.dataframe(d[["Game", "Team A", "elo_a", "p_a_elo", "p_a_score", "Team B", "elo_b"]]
                 .rename(columns={"elo_a": "Elo rating A", "p_a_elo": "A wins (by Elo)", "p_a_score": "A wins (by scores)",
                                  "elo_b": "Elo rating B"}),
                 hide_index=True, use_container_width=True, height=table_height(len(d)),
                 column_config={"Elo rating A": st.column_config.NumberColumn(format="%.0f"),
                                "Elo rating B": st.column_config.NumberColumn(format="%.0f"),
                                "A wins (by Elo)": st.column_config.NumberColumn(format="percent"),
                                "A wins (by scores)": st.column_config.NumberColumn(format="percent")})


def history_tab(meta: dict) -> None:
    cfg = config.Config()
    ref = LeagueRef(meta["platform"], str(meta["league_id"]), str(meta["season"]))
    chain = store.lineage(cfg, ref)
    st.subheader("League history")
    st.caption("Seasons stored for this league: " + ", ".join(r.season for r in chain))
    data = []
    listing = {l["ref"]: l for l in store.list_ingested(cfg)}
    for c in chain:
        m, t = load_league(c.platform, c.league_id, c.season, listing.get(c, {}).get("ingested_at", ""))
        data.append((m, t))
    rows = pd.concat([hi.season_rows(m, t) for m, t in data], ignore_index=True)
    if len(chain) < 2:
        st.info("Only one season is stored for this league, so there's no history yet. Pull earlier seasons with "
                f"`python ingest.py --platform {meta['platform']} --league {meta['league_id']} "
                f"--season {meta['season']} --history`. "
                + ("This league has no previous season on Sleeper." if meta["platform"] == "sleeper"
                   and not meta.get("previous_league_id") else "")
                + ("ESPN lists no previous seasons for this league." if meta["platform"] == "espn"
                   and not meta.get("previous_seasons") else ""))
    at = hi.all_time(rows)
    at["best_finish"] = at.best_finish.map(lambda x: "—" if pd.isna(x) else f"{int(x)}")
    st.markdown("**All-time standings**")
    table(at.rename(columns={"manager": "Manager", "seasons": "Seasons", "win_pct": "Win %",
                             "pf_per_season": "PF / season", "ap_win_pct": "All-play %", "luck": "Luck (wins)",
                             "playoffs": "Playoffs", "titles": "Titles", "best_finish": "Best finish",
                             "avg_reg_rank": "Avg reg. rank"}), "alltime", pin="Manager",
          core=["Manager", "Seasons", "W", "L", "Win %", "Playoffs", "Titles", "Best finish"],
          extra=["T", "PF", "PF / season", "All-play %", "Luck (wins)", "Avg reg. rank"],
          formats={"Win %": st.column_config.NumberColumn(format="%.3f"),
                   "All-play %": st.column_config.NumberColumn(format="%.3f"),
                   "PF": st.column_config.NumberColumn(format="%.1f"),
                   "PF / season": st.column_config.NumberColumn(format="%.1f"),
                   "Luck (wins)": st.column_config.NumberColumn(format="%+.2f"),
                   "Avg reg. rank": st.column_config.NumberColumn(format="%.1f")})
    st.markdown("**Manager by season**")
    names = rows.groupby("manager_id").manager_name.last()
    rows["Manager"] = rows.manager_id.map(names)
    rows["Record"] = [ts.record_str(w, l, t) for w, l, t in zip(rows.W, rows.L, rows["T"])]
    rows["Finish"] = [("🏆 1st" if c else f"{int(p)}") if pd.notna(p) else ("in progress" if not done else "—")
                      for c, p, done in zip(rows.champion, rows.final_place, rows.season_complete)]
    piv = rows.pivot_table(index="Manager", columns="season", values="reg_rank", aggfunc="first")
    table(rows.sort_values(["season", "reg_rank"], ascending=[False, True])
          .rename(columns={"season": "Season", "team_name": "Team", "ap_win_pct": "All-play %", "luck": "Luck",
                           "reg_rank": "Reg. rank", "made_playoffs": "Playoffs"}), "byseason", pin="Manager",
          core=["Season", "Manager", "Record", "Reg. rank", "Playoffs", "Finish"],
          extra=["Team", "PF", "All-play %", "Luck"], max_height=600,
          formats={"PF": st.column_config.NumberColumn(format="%.1f"),
                   "All-play %": st.column_config.NumberColumn(format="%.3f"),
                   "Luck": st.column_config.NumberColumn(format="%+.2f")})
    if len(chain) > 1:
        with st.expander("Regular-season rank by season"):
            st.dataframe(piv, use_container_width=True)
    st.markdown("**Head to head** (every game, all stored seasons, playoffs included)")
    h2h = hi.head_to_head(data, include_playoffs=True)
    if h2h.empty:
        st.info("No completed games.")
        return
    h2h["record"] = [ts.record_str(w, l, t) for w, l, t in zip(h2h.W, h2h.L, h2h["T"])]
    order = at.manager.tolist()
    h2h["A"], h2h["B"] = h2h.manager_a.map(names), h2h.manager_b.map(names)
    h2h["net"] = h2h.W - h2h.L
    cells = alt.Chart(h2h).mark_rect(stroke=P.surface, strokeWidth=2).encode(
        x=alt.X("B:N", sort=order, title="Opponent",
                axis=alt.Axis(orient="top", labelAngle=-40, labelLimit=140, labelOverlap=False)),
        y=alt.Y("A:N", sort=order, title=None, axis=alt.Axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("net:Q", scale=alt.Scale(domain=[-max(1, h2h.net.abs().max()), 0, max(1, h2h.net.abs().max())],
                                                 range=[P.diverging[4], P.diverging[2], P.diverging[0]]),
                        legend=alt.Legend(title="Wins − losses", orient="top")),
        tooltip=[alt.Tooltip("A:N", title="Manager"), alt.Tooltip("B:N", title="vs"),
                 alt.Tooltip("record:N", title="Record"), alt.Tooltip("avg_margin:Q", format="+.1f", title="Avg margin")])
    lim = max(1, h2h.net.abs().max())
    text = alt.Chart(h2h).mark_text(fontSize=10).encode(
        x=alt.X("B:N", sort=order), y=alt.Y("A:N", sort=order), text="record:N",
        color=alt.condition(f"abs(datum.net) >= {lim * 0.6}", alt.value(P.cell_text_strong), alt.value(P.cell_text)))
    st.altair_chart(chart((cells + text).properties(height=alt.Step(30), width=alt.Step(46))),
                    use_container_width=False)
    st.caption("Read across a row: that manager's record against each opponent.")
