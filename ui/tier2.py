"""Tier 2 page: lineups, start/sit decisions and player-level scoring."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from metrics import lineups as lu
from metrics import team_scores as ts
from ui.tables import dataframe, my_team, team_index
from ui.common import P, chart, heat_color, spotlight, table, table_height, team_labels, theme_mode, you_axis, you_label, you_opacity, you_stroke
from ui.errors import guarded


METHOD = """
**Window.** Completed regular-season weeks, the same as Scores & luck.

**Best possible lineup.** Fill the single-position slots (QB, RB, WR, TE, K, DEF)
with the highest-scoring eligible players, then fill the flex slots greedily from the best
remaining eligible players, most restrictive flex first (e.g. WR/TE flex before
RB/WR/TE flex before superflex). Ties are broken by player id. Every team-week is also solved
exactly as an assignment problem. Greedy can only fall short when a player is eligible at
two positions; when it does, the exact lineup is used and counted in the solver check below.

**Who's in the pool.** Every rostered player that week except IR and taxi. This is hindsight:
a player picked up after his game had started is in the pool, though he couldn't have been
started. A slot is always filled when someone eligible exists, even with negative points
(you can't bench your DEF to dodge −1).

**Efficiency** = actual starting points ÷ optimal points. **Points left on the bench** =
optimal − actual. **Optimal would have won** = a loss in which the optimal score beats the
opponent's actual score (the opponent's lineup is unchanged).

**Regret log.** Each week's gap is split into swaps: "started X, should have started Y".
Benched players are paired with the starters they should have replaced, using only direct
swaps (the benched player can play that slot) wherever possible. Higher-scoring benched
players are matched to lower-scoring starters. A swap that only works through a chain of
flex moves is marked *indirect*. A week's swaps add up exactly to its points left on the bench.

**Dead slot.** A starting slot that was empty, or filled by a player with no game that week.
*Bye* if no player from his NFL team has a stat line that week, otherwise *inactive*. NFL team
is the player's current team, so a mid-season NFL trade can mislabel one.

**Projected points.** The platform's weekly projection in league scoring (Sleeper projections
scored with your league's settings; ESPN's own). A missing projection counts as 0.

**Positional strength.** Season starting points by the *player's* position (a WR in a FLEX
slot counts as a WR), ranked across teams. 1 = most points.
"""


@st.cache_data(show_spinner="Solving optimal lineups…")
def compute(league_key: str, _tables: dict, meta: dict, weeks: tuple[int, ...]) -> dict:
    t, wk = _tables, list(weeks)
    g = ts.games(t["matchups"], wk)
    opt, chk = lu.optimal_lineups(t["roster_players"], t["players"], meta, wk)
    eff = lu.efficiency(g, opt)
    lineups = t["lineups"][t["lineups"].week.isin(wk)]
    return {
        "opt": opt, "chk": chk, "eff": eff, "summary": lu.efficiency_summary(eff),
        "regret": lu.regret_log(lineups, opt, eff, t["players"], meta["slot_eligibility"]),
        "dead": lu.dead_slots(t["lineups"], t["player_points"], t["players"], wk),
        "avp": lu.actual_vs_projected(t["lineups"], t["player_projections"], wk),
        "pos": lu.positional_strength(t["lineups"], t["players"], wk),
        "by_player": lu.points_by_player(t["roster_players"], t["players"], wk),
    }


def render(meta: dict, tables: dict, params: dict) -> None:
    weeks = ts.completed_weeks(tables["matchups"], meta, include_playoffs=params["include_playoffs"])
    if not weeks:
        st.info("No completed weeks yet.")
        return
    key = f"{meta['platform']}:{meta['league_id']}:{meta['season']}:{meta['ingested_at']}"
    r = compute(key, tables, meta, tuple(weeks))
    labels = team_labels(tables["teams"])
    pl = tables["players"].set_index("player_id")
    name = lambda pid: "—" if pid is None or pd.isna(pid) else (  # noqa: E731
        f"{pl.full_name.get(pid, pid)} ({pl.position.get(pid) or '?'})")

    chk = r["chk"]
    st.caption(f"Weeks {weeks[0]}–{weeks[-1]}, best possible lineups for {len(chk)} team-weeks")
    if tables["player_projections"].empty:
        st.warning("No projections in the data: the Projected vs. actual tab is empty.")

    tabs = st.tabs(["Efficiency", "Regret log", "Dead slots", "Projected vs. actual", "Positional strength",
                    "Players", "Lineup inspector", "Method"], key="lineups_tab", bind="query-params")
    with tabs[0], guarded("Lineups: Efficiency"):
        efficiency_tab(r, labels)
    with tabs[1], guarded("Lineups: Regret log"):
        regret_tab(r, labels, name)
    with tabs[2], guarded("Lineups: Dead slots"):
        dead_tab(r, labels, name)
    with tabs[3], guarded("Lineups: Projected vs. actual"):
        projected_tab(r, labels)
    with tabs[4], guarded("Lineups: Positional strength"):
        positional_tab(r, labels)
    with tabs[5], guarded("Lineups: Players"):
        players_tab(r, labels)
    with tabs[6], guarded("Lineups: Lineup inspector"):
        inspector_tab(r, tables, labels, name, weeks)
    with tabs[7], guarded("Lineups: Method"):
        st.markdown(METHOD)
        st.markdown(f"**This league's lineup:** {' / '.join(meta['starter_slots'])}")


# ----------------------------------------------------------------------------
def efficiency_tab(r: dict, labels: dict) -> None:
    s = r["summary"].copy()
    s.insert(0, "team", s.index.map(labels))

    st.subheader("Season efficiency: actual ÷ best possible starting points")
    with spotlight("efficiency"):
        lo = max(0.0, float(s.efficiency.min()) - 0.03)
        order = s.sort_values("efficiency", ascending=False).team.tolist()   # an explicit order: a layered chart drops sort="-x"
        dots = alt.Chart(s).mark_circle(size=110, strokeWidth=2, opacity=1).encode(   # Vega-Lite defaults circles to 0.7
            color=heat_color("efficiency"),   # same blues as the Efficiency column below; the x axis is the legend
            stroke=you_stroke(),   # no dimming: it muddies a colour scale
            x=alt.X("efficiency:Q", title="Efficiency (actual ÷ best possible)", axis=alt.Axis(format="%"),
                    scale=alt.Scale(domain=[lo, 1.0])),
            y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
            tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("efficiency:Q", format=".1%", title="Efficiency"),
                     alt.Tooltip("bench_left:Q", format=".1f", title="Bench points left"),
                     alt.Tooltip("perfect_weeks:Q", title="Perfect weeks"),
                     alt.Tooltip("losses_optimal_would_win:Q", title="Losses your best lineup would have won")])
        stems = alt.Chart(s).mark_rule(color=P.axis, strokeWidth=1).encode(
            x=alt.X("efficiency:Q", scale=alt.Scale(domain=[lo, 1.0])), x2=alt.datum(1.0),
            y=alt.Y("team:N", sort=order))
        you = you_label(s, "team", x="efficiency:Q", y=alt.Y("team:N", sort=order),
                        text=lambda r: f"You · {r.efficiency:.1%}", dx=10)
        st.altair_chart(chart((stems + dots + you).properties(height=alt.Step(30))), use_container_width=True)
    st.caption("Each line runs from the team's efficiency to a perfect 100%. Shorter = closer to the best possible lineup.")

    table(s[["team", "efficiency", "bench_left", "losses_optimal_would_win", "actual", "optimal", "avg_bench_left",
             "perfect_weeks"]]
          .rename(columns={"team": "Team", "actual": "Actual", "optimal": "Best possible",
                           "bench_left": "Bench pts left", "avg_bench_left": "Per week",
                           "efficiency": "Efficiency", "perfect_weeks": "Perfect weeks",
                           "losses_optimal_would_win": "Losses your best lineup would have won"}),
          "efficiency", pin="Team", heat="Efficiency", heat_kind="sequential", bars=["Bench pts left"], select="Team",
          core=["Team", "Efficiency", "Bench pts left", "Losses your best lineup would have won"],
          extra=["Actual", "Best possible", "Per week", "Perfect weeks"],
          formats={c: st.column_config.NumberColumn(format="%.1f")
                   for c in ["Actual", "Best possible", "Bench pts left", "Per week"]}
          | {"Efficiency": st.column_config.NumberColumn(format="percent")})

    st.subheader("Bench points left, by week")
    e = r["eff"].assign(team=lambda x: x.team_id.map(labels))
    order = s.team.tolist()
    heat = alt.Chart(e).mark_rect(stroke=P.surface, strokeWidth=2).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("bench_left:Q", title="Points left",
                        scale=alt.Scale(range=P.cost, domainMin=0),   # points wasted read as a cost
                        legend=alt.Legend(orient="top", gradientLength=220)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("week:O", title="Week"),
                 alt.Tooltip("actual:Q", format=".2f", title="Actual"),
                 alt.Tooltip("optimal:Q", format=".1f", title="Best possible"),
                 alt.Tooltip("bench_left:Q", format=".2f", title="Left on bench"),
                 alt.Tooltip("result:N", title="Result"),
                 alt.Tooltip("optimal_would_win:N", title="Best lineup would have won")])
    flips = alt.Chart(e[e.optimal_would_win]).mark_text(text="●", fontSize=9, color=P.cell_text_strong).encode(
        x="week:O", y=alt.Y("team:N", sort=order))
    st.altair_chart(chart((heat + flips).properties(height=alt.Step(28))), use_container_width=True)
    st.caption("● = a loss your best possible lineup would have won.")


def regret_tab(r: dict, labels: dict, name) -> None:
    reg = r["regret"].copy()
    if reg.empty:
        st.info("No start/sit regrets: every lineup was the best possible one.")
        return
    reg["Team"] = reg.team_id.map(labels)
    reg["Started"] = reg.started_id.map(name)
    reg["Should have started"] = reg.benched_id.map(name)
    opts = ["All teams"] + sorted(reg.Team.unique())
    team = st.selectbox("Team", opts, index=team_index(opts, my_team()), key="regret_team")
    if team != "All teams":
        reg = reg[reg.Team == team]
    only_costly = st.checkbox("Only decisions in losses your best possible lineup would have won")
    if only_costly:
        reg = reg[reg.optimal_would_win]
    reg["Cost you the win?"] = reg.optimal_would_win.map({True: "Yes", False: ""})
    reg["Swap"] = reg.direct_swap.map({True: "direct", False: "indirect (via flex)"})
    st.caption(f"{len(reg)} decisions, {reg.points_lost.sum():.1f} points in total. Worst first. "
               "'Cost you the win?' = yes when your best possible lineup would have won that loss.")
    table(reg.rename(columns={"week": "Wk", "slot": "Slot", "started_points": "Pts", "benched_points": "Bench pts",
                              "points_lost": "Lost", "result": "Result"}), "regret", pin="Team",
          core=["Wk", "Team", "Started", "Pts", "Should have started", "Bench pts", "Lost", "Cost you the win?"],
          extra=["Slot", "Result", "Swap"], max_height=700,
          formats={c: st.column_config.NumberColumn(format="%.1f") for c in ["Pts", "Bench pts", "Lost"]})


def dead_tab(r: dict, labels: dict, name) -> None:
    d = r["dead"].copy()
    teams = pd.Series(labels)
    counts = d.groupby(["team_id", "reason"]).size().unstack(fill_value=0).reindex(teams.index, fill_value=0)
    counts["Total"] = counts.sum(axis=1)
    counts.insert(0, "Team", counts.index.map(labels))
    st.subheader("Dead or empty starting slots")
    st.caption("A starter who had no game that week (bye or inactive), or a slot left empty. "
               "In a deep league these are expected, not data errors.")
    dataframe(counts.sort_values("Total", ascending=False), hide_index=True, use_container_width=True,
                 height=table_height(len(counts)))
    if len(d):
        d["Team"] = d.team_id.map(labels)
        d["Player"] = d.player_id.map(name)
        dataframe(d[["week", "Team", "slot", "Player", "nfl_team", "reason"]].fillna("—")
                     .rename(columns={"week": "Week", "slot": "Slot", "nfl_team": "NFL team", "reason": "Reason"}),
                     hide_index=True, use_container_width=True, height=min(table_height(len(d)), 600))


def projected_tab(r: dict, labels: dict) -> None:
    a = r["avp"]
    if a.empty or a.projected.sum() == 0:
        st.info("No projection data for these weeks.")
        return
    s = a.groupby("team_id")[["actual", "projected"]].sum()
    s["diff"] = s.actual - s.projected
    s["per_week"] = s["diff"] / a.groupby("team_id").week.nunique()
    s["team"] = s.index.map(labels)
    s["sign"] = (s["diff"] >= 0).map({True: "Beat projection", False: "Fell short"})
    st.subheader("Starting points vs. projection, season total")
    proj_order = s.sort_values("diff", ascending=False).team.tolist()
    bars = alt.Chart(s).mark_bar(cornerRadiusEnd=4, height=14).encode(
        x=alt.X("diff:Q", title="Actual − projected starting points"),
        y=alt.Y("team:N", sort=proj_order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("sign:N", scale=alt.Scale(domain=["Beat projection", "Fell short"], range=[P.pos, P.neg]),
                        legend=alt.Legend(title=None)),
        opacity=you_opacity(), stroke=you_stroke(),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("actual:Q", format=".1f", title="Actual"),
                 alt.Tooltip("projected:Q", format=".1f", title="Projected"),
                 alt.Tooltip("diff:Q", format="+.1f", title="Difference"),
                 alt.Tooltip("per_week:Q", format="+.2f", title="Per week")])
    rule = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=P.axis).encode(x="x:Q")
    st.altair_chart(chart((bars + rule).properties(height=alt.Step(30))), use_container_width=True)
    w = a.assign(team=a.team_id.map(labels)).pivot(index="team", columns="week", values="diff").round(1)
    with st.expander("By week (actual − projected)"):
        dataframe(w, use_container_width=True, height=table_height(len(w)))


def positional_tab(r: dict, labels: dict) -> None:
    p = r["pos"].copy()
    p = p[p.position.isin(["QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB"])]
    p["team"] = p.team_id.map(labels)
    order_pos = [x for x in ["QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB"] if x in set(p.position)]
    total = p.groupby("team").points.sum().sort_values(ascending=False).index.tolist()
    n = p.team_id.nunique()
    st.subheader("Positional strength: rank by season starting points")
    st.caption("1 = most starting points at that position. The strongest color marks rank 1. Hover for points.")
    base = alt.Chart(p).encode(
        x=alt.X("position:N", sort=order_pos, title=None, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("team:N", sort=total, title=None, axis=alt.Axis(labelLimit=180, labelOverlap=False)))
    cells = base.mark_rect(stroke=P.surface, strokeWidth=2).encode(
        color=alt.Color("rank:Q", scale=alt.Scale(domain=[1, n], range=[P.sequential[-1], P.sequential[0]]),
                        legend=alt.Legend(title="Rank", orient="top", gradientLength=220)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("position:N", title="Position"),
                 alt.Tooltip("points:Q", format=".1f", title="Starting points"),
                 alt.Tooltip("rank:Q", title="Rank")])
    text = base.mark_text(fontSize=11).encode(
        text="rank:Q", color=alt.condition(f"datum.rank <= {max(1, n // 2)}", alt.value(P.cell_text_strong),
                                           alt.value(P.cell_text)))
    st.altair_chart(chart((cells + text).properties(height=alt.Step(30), width=alt.Step(70))),
                    use_container_width=False)
    with st.expander("Table view (starting points)"):
        tv = p.pivot(index="team", columns="position", values="points").reindex(index=total, columns=order_pos)
        dataframe(tv.round(1), use_container_width=True, height=table_height(len(tv)))


def players_tab(r: dict, labels: dict) -> None:
    bp = r["by_player"].copy()
    bp["team"] = bp.team_id.map(labels)
    opts = sorted(bp.team.unique())
    team = st.selectbox("Team", opts, index=team_index(opts, my_team()), key="players_team")
    t = bp[bp.team == team].sort_values("started_points", ascending=False)
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Points by player")
        dataframe(t.assign(nfl_team=t.nfl_team.fillna("—"))[["full_name", "position", "nfl_team", "weeks_rostered",
                                                               "weeks_started", "started_points",
                        "bench_points", "total_points"]]
                     .rename(columns={"full_name": "Player", "position": "Pos", "nfl_team": "NFL",
                                      "weeks_rostered": "Wks rostered", "weeks_started": "Wks started",
                                      "started_points": "Started pts", "bench_points": "Bench pts",
                                      "total_points": "Total pts"}),
                     hide_index=True, use_container_width=True, height=min(table_height(len(t)), 700),
                     column_config={c: st.column_config.NumberColumn(format="%.1f")
                                    for c in ["Started pts", "Bench pts", "Total pts"]})
    with c2:
        st.subheader("Points by position")
        pos = t.groupby("position")[["started_points", "bench_points"]].sum().rename_axis("Position").sort_values(
            "started_points", ascending=False)
        pos["share_of_starting"] = pos.started_points / pos.started_points.sum()
        dataframe(pos.rename(columns={"started_points": "Started pts", "bench_points": "Bench pts",
                                         "share_of_starting": "Share"}),
                     use_container_width=True,
                     column_config={"Started pts": st.column_config.NumberColumn(format="%.1f"),
                                    "Bench pts": st.column_config.NumberColumn(format="%.1f"),
                                    "Share": st.column_config.NumberColumn(format="percent")})


def inspector_tab(r: dict, tables: dict, labels: dict, name, weeks: list[int]) -> None:
    st.subheader("Lineup inspector")
    st.caption("Check any team-week against the platform: real lineup vs. the best possible one, the bench, and the regret swaps.")
    c = st.columns(2)
    inv = {v: k for k, v in labels.items()}
    opts = sorted(inv)
    team = c[0].selectbox("Team", opts, index=team_index(opts, my_team()), key="insp_team", bind="query-params")
    week = c[1].selectbox("Week", weeks[::-1], key="insp_week", bind="query-params")
    tid = inv[team]
    e = r["eff"][(r["eff"].week == week) & (r["eff"].team_id == tid)]
    if e.empty:
        st.info("No game for this team-week.")
        return
    e = e.iloc[0]
    act = tables["lineups"][(tables["lineups"].week == week) & (tables["lineups"].team_id == tid)]
    opt = r["opt"][(r["opt"].week == week) & (r["opt"].team_id == tid)]
    side = pd.DataFrame({"Slot": act.slot.values, "Started": act.player_id.map(name).values,
                         "Pts": act.points.values, "Best possible": opt.player_id.map(name).values,
                         "Best possible pts": opt.points.values})
    dataframe(side, hide_index=True, use_container_width=True, height=table_height(len(side)),
                 column_config={"Pts": st.column_config.NumberColumn(format="%.1f"),
                                "Best possible pts": st.column_config.NumberColumn(format="%.1f")})
    rp = tables["roster_players"]
    bench = rp[(rp.week == week) & (rp.team_id == tid) & ~rp.is_starter].sort_values("points", ascending=False)
    st.markdown("**Bench / IR:** " + (", ".join(f"{name(p)} {v:.1f}" + (" [IR]" if s == "IR" else "")
                                                for p, v, s in zip(bench.player_id, bench.points, bench.slot))
                                      or "none"))
    reg = r["regret"][(r["regret"].week == week) & (r["regret"].team_id == tid)]
    if len(reg):
        st.markdown("**Regret swaps:** " + "; ".join(
            f"started {name(a)} ({ap:.1f}) over {name(b)} ({bp:.1f}): −{lost:.1f}"
            for a, ap, b, bp, lost in zip(reg.started_id, reg.started_points, reg.benched_id,
                                          reg.benched_points, reg.points_lost)))
    else:
        st.markdown("**Regret swaps:** none. This was the best possible lineup.")
    st.caption("Best-possible slots are filled independently, so a player may "
               "appear in a different slot than the one he started in.")
