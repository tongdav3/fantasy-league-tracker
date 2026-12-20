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
from metrics.matchup import playoff_label
from ui.tables import dataframe, my_team, spark_values, sparkline, with_my_team
from ui.common import P, chart, heat_color, load_league, md_escape, table, table_height, team_labels, theme_mode, you_axis, you_label, you_opacity, you_stroke
from ui.errors import guarded

N_SIMS = 10000

METHOD = """
**Score model.** Each team's weekly score ~ Normal(its mean, its SD) over the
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
ESPN's is rebuilt from the seeds (fixed bracket, top seeds get byes). *Your path to the title* reads the same
simulations: for each game on your side of the bracket, the share of simulations you play it, the share of those you
win, and who you meet there.

**Win probability.** Elo: P = 1 / (1 + 10^((R_opp − R)/400)), with ratings from the Elo on Scores & luck
through all completed games. Shown next to the score model's P(your score > their score).

**History.** A league's seasons are linked by Sleeper's previous-league link, or for ESPN by the
same league id in other seasons; the site shows the seasons it has stored. Managers are tracked by
their platform user id, and the tables show each manager's most recent team name. A season's final place comes from the playoff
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
    out["by_week"] = od.odds_by_week(m, sched, meta, reg)   # the chart ends at the same week as the table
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


def weeks_left_text(n: int) -> str:
    return f"{n} regular-season week{'' if n == 1 else 's'} left"


def seed_order(tb: pd.DataFrame) -> pd.DataFrame:
    """Playoff odds in seed order: playoff chance, then the 1 seed's chance, projected wins, points for."""
    keys = [k for k in ("p_playoffs", "p_top_seed", "exp_wins", "pf_now") if k in tb]
    return tb.sort_values(keys, ascending=False)


def default_tab(games_left: int, has_bracket: bool) -> str | None:
    """Once the regular season is over and the bracket is set, the live question is the title."""
    return "Championship odds" if games_left == 0 and has_bracket else None


def game_label(phase: str, bracket, meta: dict, team_id, week: int) -> str:
    if phase != "playoff":
        return "Regular season"
    label = playoff_label(bracket, meta, team_id, week)
    return label[0].upper() + label[1:] if label else "Playoffs"


def whole_percent(df: pd.DataFrame, cols: list[str]) -> tuple[pd.DataFrame, dict]:
    """Show 0–1 chances as whole percents (29%, not 29.61%): values x100 with a %.0f%% format."""
    df = df.copy()
    fmt = {}
    for c in [c for c in cols if c in df]:
        df[c] = df[c] * 100
        fmt[c] = st.column_config.NumberColumn(format="%.0f%%")
    return df, fmt


def team_names_for_managers(rows: pd.DataFrame) -> dict:
    """Manager name -> the team name that manager used most recently (History lists teams, not usernames)."""
    latest = rows.sort_values("season").groupby("manager_id").last()
    return dict(zip(latest.manager_name, latest.team_name))


def render(meta: dict, tables: dict, params: dict) -> None:
    key = f"{meta['platform']}:{meta['league_id']}:{meta['season']}:{meta['ingested_at']}"
    r = compute(key, tables, meta, params["include_playoffs"], params["elo_k"])
    labels = team_labels(tables["teams"])
    if "sim" not in r:
        st.info("Needs at least one completed week and the league schedule. Re-pull the league to get the schedule.")
    if int(meta.get("num_divisions") or 1) > 1:
        st.warning("This league has divisions. Playoff odds ignore division winners and seed on record + points.")
    left = int(r["sim"]["table"].games_left.max()) if "sim" in r else 1
    if "sim" in r:
        pws = meta.get("playoff_week_start")
        st.caption(f"After week {r['sim']['through_week']} · {weeks_left_text(left)}"
                   + (f" · playoffs from week {pws}" if pws else ""))
    bracket = tables.get("playoff_bracket")
    r["bracket"], r["meta"], r["matchups"] = bracket, meta, tables["matchups"]
    tabs = st.tabs(["Playoff odds", "Championship odds", "Win probability", "History", "Method"],
                   default=default_tab(left, bracket is not None and len(bracket) > 0), key="odds_tab",
                   bind="query-params")
    with tabs[0], guarded("Odds & history: Playoff odds"):
        if "sim" in r:
            playoff_tab(r, labels, meta)
    with tabs[1], guarded("Odds & history: Championship odds"):
        title_tab(r, labels, meta)
    with tabs[2], guarded("Odds & history: Win probability"):
        winprob_tab(r, labels)
    with tabs[3], guarded("Odds & history: History"):
        history_tab(meta)
    with tabs[4], guarded("Odds & history: Method"):
        st.markdown(METHOD)


# ----------------------------------------------------------------------------
def playoff_tab(r: dict, labels: dict, meta: dict) -> None:
    sim, tb = r["sim"], r["sim"]["table"].copy()
    n_po = int(meta.get("playoff_teams") or 0)
    left = int(tb.games_left.max())
    st.subheader(f"Playoff odds ({n_po} of {len(tb)} teams make it)")
    st.caption(f"After week {sim['through_week']} · {weeks_left_text(left)} · {sim['n_sims']:,} simulations"
               + (" · the regular season is over, so these are final" if left == 0 else
                  " · a week still being played isn't counted until it's final"))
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
    bw_all = r["by_week"]
    if len(bw_all) and bw_all.week.nunique() > 1:
        tb["trend"] = spark_values(bw_all, "p_playoffs", tb.index)
        cols |= {"trend": "Odds by week"}
    if left > 0:
        cols |= {"p_if_win": "If win next", "p_if_lose": "If lose next"}
    show = seed_order(tb)[list(cols)].rename(columns=cols)
    show, pct = whole_percent(show, ["Playoffs", "1 seed", cols.get("p_bye", "_"), "If win next", "If lose next"])
    # Wins sits behind All columns (Standings has the records); the odds trend is the more telling fifth column.
    core = (["Team", "Playoffs", "Odds by week", "If win next", "If lose next"] if left > 0
            else ["Team", "Playoffs", "Odds by week", cols.get("p_bye", "1 seed"), "Status"])
    table(show, "odds", pin="Team", core=core, extra=[c for c in show.columns if c not in core],
          heat="Playoffs", heat_kind="sequential", bars=["Projected wins"],
          formats=pct | {c: st.column_config.NumberColumn(format="%.1f") for c in ["Avg score", "Spread (pts)", "Projected wins"]}
          | {"Odds by week": sparkline(help="Playoff odds after each week, from 0% to 100%.", y_min=0, y_max=1)})

    bw = r["by_week"]
    if len(bw) and bw.week.nunique() > 1:
        st.subheader("How the odds moved, week by week")
        bw = bw.assign(team=bw.team_id.map(labels))
        last = bw[bw.week == bw.week.max()].sort_values("p_playoffs", ascending=False)
        inv = {v: k for k, v in labels.items()}
        swing = bw.groupby("team").p_playoffs.agg(lambda x: x.max() - x.min()).sort_values(ascending=False)
        default = with_my_team(swing.index[:3].tolist(), sorted(inv), my_team())  # yours + the biggest movers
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
            dataframe((piv * 100).round(0).reindex(last.team), use_container_width=True,
                         height=table_height(len(piv)))


ROUND_NAMES = {0: "Title game", 1: "Semifinal", 2: "Quarterfinal"}


def _weeks_text(w: list[int]) -> str:
    return f"week {w[0]}" if len(w) == 1 else f"weeks {w[0]}–{w[-1]}"


def _who(opponents: list, labels: dict, n: int = 3) -> str:
    """'Charlie (62%), Delta (30%) or 2 others'; chances are of meeting each, given you get there."""
    if len(opponents) == 1:
        return md_escape(str(labels.get(opponents[0][0], opponents[0][0])))
    parts = [f"{md_escape(str(labels.get(t, t)))} ({p:.0%})" for t, p in opponents[:n]]
    rest = len(opponents) - n
    if rest > 0:
        parts.append(f"{rest} other{'s' if rest > 1 else ''}")
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " or " + parts[-1]


def path_lines(path: list[dict], labels: dict, team: str) -> list[str]:
    """Markdown lines for one team's path to the title (metrics.odds.title_path), from now to the title game."""
    if not path:
        return [f"{md_escape(team)} isn't in the winners bracket, so there's no path to the title."]
    live = [p for p in path if not p["decided"]]
    if not live:
        last = path[-1]
        return [f"{md_escape(team)} won the title." if last["title_game"] and last["p_win"] == 1 else
                f"{md_escape(team)} is out of the title race."]
    lines = []
    for i, p in enumerate(live):
        name = f"**{ROUND_NAMES.get(p['to_title'], 'Round ' + str(p['round']))}** ({_weeks_text(p['weeks'])})"
        sure = p["p_play"] >= 0.999
        if i == 0 and sure:
            opp = p["opponents"]
            vs = _who(opp, labels)
            lines.append(f"{name}: vs {vs}, {p['p_win']:.0%} to win.")
        elif i == 1 and live[0]["p_play"] >= 0.999:
            lines.append(f"{name}: win and you play {_who(p['opponents'], labels)}.")
        else:
            lines.append(f"{name}: {p['p_play']:.0%} to get there, most likely against {_who(p['opponents'], labels)}.")
    return lines


def path_section(r: dict, labels: dict) -> None:
    """Your path through the bracket, for the visitor's team; nothing when no team is chosen."""
    me = my_team()
    inv = {v: k for k, v in labels.items()}
    if me is None or me not in inv or "dist" not in r:
        return
    path = od.title_path(r.get("bracket"), r["matchups"], r["meta"], r["dist"], inv[me], n_sims=N_SIMS)
    st.subheader("Your path to the title")
    st.markdown("\n".join(f"- {line}" for line in path_lines(path, labels, me)))
    st.caption("From the same simulations as the chart. Percents next to a team are the chance of meeting them, "
               "if you get there. A week still being played counts from season scores, not live ones.")


def title_tab(r: dict, labels: dict, meta: dict) -> None:
    ch = r.get("title")
    if ch is None or ch.empty:
        st.info("No playoff bracket yet: it appears once the platform has set the playoff seeds.")
        return
    d = ch.reset_index().rename(columns={"index": "team_id"})
    d["team"] = d.team_id.map(labels)
    st.subheader("Championship odds")
    st.caption(f"{N_SIMS:,} simulations of the winners bracket from its current state "
               f"(playoffs start in week {meta['playoff_week_start']}).")
    order = d.sort_values("p_title", ascending=False).team.tolist()   # an explicit order: a layered chart drops sort="-x"
    bars = alt.Chart(d).mark_bar(cornerRadiusEnd=4, height=14, strokeWidth=1.5).encode(
        color=heat_color("p_title"),   # blues like the odds tables; the x axis is the legend
        x=alt.X("p_title:Q", title="Chance to win the title", axis=alt.Axis(format="%")),
        y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
        stroke=you_stroke(),   # no dimming: it muddies a colour scale
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("p_title:Q", format=".1%", title="Title"),
                 alt.Tooltip("p_final:Q", format=".1%", title="Reach title game")])
    you = you_label(d, "team", x="p_title:Q", y=alt.Y("team:N", sort=order), text=lambda r: f"You · {r.p_title:.0%}")
    st.altair_chart(chart((bars + you).properties(height=alt.Step(30))), use_container_width=True)
    path_section(r, labels)
    shown, pct = whole_percent(d.sort_values("p_title", ascending=False)[["team", "p_final", "p_title"]]
                               .rename(columns={"team": "Team", "p_final": "Reach title game", "p_title": "Win title"}),
                               ["Reach title game", "Win title"])
    dataframe(shown, bars=["Win title"], hide_index=True, use_container_width=True, height=table_height(len(d)),
              column_config=pct)


def winprob_tab(r: dict, labels: dict) -> None:
    wp = r.get("winprob")
    if wp is None or wp.empty:
        st.info("No upcoming matchups in the schedule.")
        return
    st.subheader(f"Week {r['upcoming_week']} win probabilities")
    st.caption("Elo uses only wins and losses so far. The score model uses each team's average and spread. "
               "When they disagree, one team has been luckier or unluckier than its scores.")
    d = wp.assign(**{"Team A": wp.team_a.map(labels), "Team B": wp.team_b.map(labels)})
    wk = int(r["upcoming_week"])
    d = d.assign(Game=[game_label(ph, r.get("bracket"), r.get("meta") or {}, a, wk)
                       for ph, a in zip(d.phase, d.team_a)])
    show, pct = whole_percent(d[["Game", "Team A", "elo_a", "p_a_elo", "p_a_score", "Team B", "elo_b"]]
                              .rename(columns={"elo_a": "Elo rating A", "p_a_elo": "A wins (by Elo)",
                                               "p_a_score": "A wins (by scores)", "elo_b": "Elo rating B"}),
                              ["A wins (by Elo)", "A wins (by scores)"])
    pct["A wins (by Elo)"]["help"] = ("From Elo ratings, which use only wins and losses so far: a team that keeps "
                                      "winning close games rates higher than its scores suggest.")
    pct["A wins (by scores)"]["help"] = ("From each team's scores this season (average and spread), the same model as "
                                         "Home's chance before kickoff. Home's live chance also counts points already "
                                         "scored this week, so it can differ.")
    dataframe(show, hide_index=True, use_container_width=True, height=table_height(len(d)),
              column_config={"Elo rating A": st.column_config.NumberColumn(format="%.0f"),
                             "Elo rating B": st.column_config.NumberColumn(format="%.0f")} | pct)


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
        st.caption("Only one season is stored for this league, so there's no history yet. "
                   + ("This league has no previous season on Sleeper." if meta["platform"] == "sleeper"
                      and not meta.get("previous_league_id") else "")
                   + ("ESPN lists no previous seasons for this league." if meta["platform"] == "espn"
                      and not meta.get("previous_seasons") else ""))
    team_of = team_names_for_managers(rows)
    at = hi.all_time(rows)
    at["best_finish"] = at.best_finish.map(lambda x: "—" if pd.isna(x) else f"{int(x)}")
    at.insert(0, "Team", at.manager.map(team_of).fillna(at.manager))
    st.subheader("All-time standings")
    table(at.rename(columns={"manager": "Manager", "seasons": "Seasons", "win_pct": "Win %",
                             "pf_per_season": "PF / season", "ap_win_pct": "All-play %", "luck": "Luck (wins)",
                             "playoffs": "Playoffs", "titles": "Titles", "best_finish": "Best finish",
                             "avg_reg_rank": "Avg reg. rank"}), "alltime", pin="Team", heat="Luck (wins)", bars=["Win %"],
          core=["Team", "Manager", "Seasons", "W", "L", "Win %", "Playoffs", "Titles", "Best finish"],
          extra=["T", "PF", "PF / season", "All-play %", "Luck (wins)", "Avg reg. rank"],
          formats={"Win %": st.column_config.NumberColumn(format="percent"),
                   "All-play %": st.column_config.NumberColumn(format="percent"),
                   "PF": st.column_config.NumberColumn(format="%.1f"),
                   "PF / season": st.column_config.NumberColumn(format="%.1f"),
                   "Luck (wins)": st.column_config.NumberColumn(format="%+.2f"),
                   "Avg reg. rank": st.column_config.NumberColumn(format="%.1f")})
    st.subheader("Team by season")
    names = rows.groupby("manager_id").manager_name.last()
    rows["Manager"] = rows.manager_id.map(names)
    rows["Record"] = [ts.record_str(w, l, t) for w, l, t in zip(rows.W, rows.L, rows["T"])]
    rows["made_playoffs"] = rows.made_playoffs.map(lambda x: "Yes" if x is True or x == 1 else "—")
    rows["Finish"] = [("🏆 1st" if c else f"{int(p)}") if pd.notna(p) else ("in progress" if not done else "—")
                      for c, p, done in zip(rows.champion, rows.final_place, rows.season_complete)]
    piv = rows.pivot_table(index="Manager", columns="season", values="reg_rank", aggfunc="first")
    table(rows.sort_values(["season", "reg_rank"], ascending=[False, True])
          .rename(columns={"season": "Season", "team_name": "Team", "ap_win_pct": "All-play %", "luck": "Luck",
                           "reg_rank": "Reg. rank", "made_playoffs": "Playoffs"}), "byseason", pin="Team",
          core=["Season", "Team", "Manager", "Record", "Reg. rank", "Playoffs", "Finish"],
          extra=["PF", "All-play %", "Luck"], max_height=600,
          formats={"PF": st.column_config.NumberColumn(format="%.1f"),
                   "All-play %": st.column_config.NumberColumn(format="percent"),
                   "Luck": st.column_config.NumberColumn(format="%+.2f")})
    if len(chain) > 1:
        with st.expander("Regular-season rank by season"):
            dataframe(piv, use_container_width=True)
    st.subheader("Head to head")
    st.caption("Every game, all stored seasons, playoffs included.")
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
