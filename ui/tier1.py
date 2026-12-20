"""Tier 1 page: everything from weekly team scores."""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from metrics import team_scores as ts
from ui.tables import dataframe, my_team, spark_values, sparkline, with_my_team
from ui.common import P, chart, heat_color, md_escape, me_name, spotlight, theme_mode, table, table_height, team_labels, you_axis, you_label, you_opacity, you_stroke
from ui.errors import guarded

METHOD = """
**Window.** Completed regular-season weeks only (week 1 through the last regular-season week,
excluding a week still being played). Playoffs are excluded
unless you tick *Include playoff weeks*.

**Ties.** An exactly equal score counts as half a win in every record on this page.

**All-play.** Each week, a team plays every other team. Win% = (W + ½T) / ((teams − 1) × weeks).

**Median record.** A win for scoring above that week's median, a loss below it. With an
even team count, the median is the midpoint of the two middle scores. Exactly equal to the
median counts as a tie. **True record** = head-to-head + median games (two results a week).

**Luck (primary).** Actual wins − expected wins, where expected wins = all-play win% × games played.

**Schedule luck (points).** The average score of the other teams that week, minus what your
opponent actually scored, averaged over the season. Positive = you faced weaker-than-average
opponents. A win-based version (average record across all schedules) isn't shown. With weekly
pairings it always equals (N−1)/N × luck, so it adds nothing.

**Schedule swap.** Cell [row i, column j] = team i's record had it played team j's
opponents, using the real weekly scores. If team j played team i that week, team i plays
team j instead. The diagonal is the real record.

**Close games.** Decided by the margin set in the sidebar or less (the boundary counts as close).

**Consistency.** Spread = the standard deviation of weekly scores, in points; spread ÷ average
compares teams that score at different levels. Each week, a team's all-play share = the fraction
of the other teams it outscored. A **top-quarter week** = share ≥ 0.75, a **bottom-quarter week**
= share ≤ 0.25.

**Elo.** Every team starts at 1500 and resets each season. K is set in the sidebar.
Updates use win/loss/tie only, with no margin-of-victory adjustment. Expected score =
1 / (1 + 10^((R_opp − R)/400)). A week's updates all use the ratings from before that week,
so results don't depend on processing order.

**Points rating.** 100 × √(PF index × all-play index). PF index = team points per game ÷
league average. All-play index = all-play win% ÷ 0.5. 100 = exactly league average. It is
shown alongside Elo, not blended with it.

**Awards.** *Luckiest win* = the lowest winning score below that week's median.
*Toughest loss* = the highest losing score with an all-play share ≥ 0.75.
"""


def render(meta: dict, tables: dict, params: dict) -> None:
    labels = team_labels(tables["teams"])
    m = tables["matchups"]
    weeks = ts.completed_weeks(m, meta, include_playoffs=params["include_playoffs"])
    if not weeks:
        st.info("No completed weeks yet.")
        return
    g = ts.games(m, weeks)
    summary = ts.season_summary(g, k=params["elo_k"], start=params["elo_start"],
                                close_margin=params["close_margin"])
    summary.insert(0, "team", summary.index.map(labels))
    summary["weekly"] = spark_values(g, "points", summary.index)

    in_progress = meta.get("current_week")
    st.caption(f"Weeks {weeks[0]}–{weeks[-1]} ({len(weeks)} weeks)"
               + (f" · week {in_progress} in progress, excluded" if in_progress else "")
               + (f" · weeks after {meta['final_through_week']} may still get stat corrections"
                  if meta.get("final_through_week", 99) < weeks[-1] else ""))

    tabs = st.tabs(["Standings & luck", "Schedule swap", "Close games", "Consistency",
                    "Power rankings", "Weekly awards", "Method"], key="scores_tab", bind="query-params")
    with tabs[0], guarded("Scores & luck: Standings & luck"):
        standings_tab(summary)
    with tabs[1], guarded("Scores & luck: Schedule swap"):
        swap_tab(g, labels)
    with tabs[2], guarded("Scores & luck: Close games"):
        close_tab(g, summary, labels, params["close_margin"])
    with tabs[3], guarded("Scores & luck: Consistency"):
        consistency_tab(summary)
    with tabs[4], guarded("Scores & luck: Power rankings"):
        power_tab(g, summary, labels, params)
    with tabs[5], guarded("Scores & luck: Weekly awards"):
        awards_tab(g, labels)
    with tabs[6], guarded("Scores & luck: Method"):
        st.markdown(METHOD)


# ----------------------------------------------------------------------------
def standings_tab(s: pd.DataFrame) -> None:
    st.subheader("Luck: actual wins minus all-play expected wins")
    with spotlight("standings"):
        d = s.assign(actual=s.W + 0.5 * s["T"])[["team", "record", "all_play", "expected_wins", "actual", "luck"]]
        d = d.assign(sign=(d.luck >= 0).map({True: "Luckier than all-play", False: "Unluckier than all-play"}))
        lo, hi = int(np.floor(min(d.luck.min(), 0))), int(np.ceil(max(d.luck.max(), 0)))
        order = d.sort_values("luck", ascending=False).team.tolist()   # an explicit order: a layered chart drops sort="-x"
        bars = alt.Chart(d).mark_bar(cornerRadiusEnd=4, height=14, strokeWidth=1.5).encode(
            x=alt.X("luck:Q", title="Wins above (+) or below (−) all-play expectation",
                    axis=alt.Axis(values=list(range(lo, hi + 1)), format="+d")),
            y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
            color=alt.Color("sign:N", scale=alt.Scale(domain=["Luckier than all-play", "Unluckier than all-play"],
                                                      range=[P.pos, P.neg]), legend=alt.Legend(title=None)),
            opacity=you_opacity(), stroke=you_stroke(),
            tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("record:N", title="Record"),
                     alt.Tooltip("all_play:N", title="All-play"),
                     alt.Tooltip("expected_wins:Q", title="Expected wins", format=".2f"),
                     alt.Tooltip("actual:Q", title="Actual wins", format=".1f"),
                     alt.Tooltip("luck:Q", title="Luck (wins)", format="+.2f")])
        rule = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=P.axis).encode(x="x:Q")
        mine = d[d.team == me_name()]
        right = mine.empty or float(mine.luck.iloc[0]) >= 0
        you = you_label(d, "team", x="luck:Q", y=alt.Y("team:N", sort=order),
                        text=lambda r: f"You · {r.luck:+.2f} wins", dx=8 if right else -8, align="left" if right else "right")
        st.altair_chart(chart((bars + rule + you).properties(height=alt.Step(30))), use_container_width=True)

    st.subheader("Standings")
    cols = {"team": "Team", "record": "Record", "PF": "PF", "PA": "PA", "all_play": "All-play",
            "ap_win_pct": "All-play %", "median_record": "Median rec.", "true_record": "Record + median",
            "expected_wins": "Exp. wins", "luck": "Luck", "opp_ppg": "Opp PPG",
            "schedule_luck_pts": "Easier schedule (pts)", "best_schedule_record": "Best sched.",
            "worst_schedule_record": "Worst sched.", "weekly": "Weekly scores"}
    table(s[list(cols)].rename(columns=cols), "standings", pin="Team", heat="Luck", bars=["PF"], select="Team",
          core=["Team", "Luck", "Record", "Exp. wins", "PF"],
          extra=["Weekly scores", "All-play %", "Record + median", "Easier schedule (pts)", "PA", "All-play",
                 "Median rec.", "Opp PPG", "Best sched.", "Worst sched."],
          formats={"Weekly scores": sparkline(help="Points scored each week, on one scale for every team.",
                                              y_min=min(min(w) for w in s.weekly if w), y_max=max(max(w) for w in s.weekly if w)),
                   "PF": st.column_config.NumberColumn(format="%.1f", help="Points for"),
                   "PA": st.column_config.NumberColumn(format="%.1f", help="Points against"),
                   "All-play %": st.column_config.NumberColumn(format="percent"),
                   "Exp. wins": st.column_config.NumberColumn(format="%.2f"),
                   "Luck": st.column_config.NumberColumn(format="%+.2f"),
                   "Opp PPG": st.column_config.NumberColumn(format="%.1f"),
                   "Easier schedule (pts)": st.column_config.NumberColumn(
                       format="%+.1f", help="How many fewer points your opponents scored than the league average "
                                            "that week, averaged over the season. Positive = an easier schedule. "
                                            "It's in points, so it can point the other way from Luck, which is in wins."),
                   "Record + median": st.column_config.TextColumn(
                       help="Head-to-head games plus a win or loss each week for beating the league's median score: "
                            "two results a week.")})


def swap_tab(g: pd.DataFrame, labels: dict) -> None:
    st.subheader("Schedule swap: your scores against another team's opponents")
    st.caption("Row = team, column = whose schedule it plays. Color = wins gained (blue) or lost "
               "(red) compared with the team's real record. The diagonal is the real record.")
    sw = ts.schedule_swap(g)
    real = sw[sw.team_id == sw.schedule_of].set_index("team_id").wins
    sw["delta"] = sw.wins - sw.team_id.map(real)
    sw["team"] = sw.team_id.map(labels)
    sw["schedule"] = sw.schedule_of.map(labels)
    sw["record"] = [ts.record_str(w, l, t) for w, l, t in zip(sw.W, sw.L, sw["T"])]
    sw["is_real"] = sw.team_id == sw.schedule_of
    order = real.sort_values(ascending=False).index.map(labels).tolist()
    lim = max(1.0, float(sw.delta.abs().max()))
    base = alt.Chart(sw).encode(
        x=alt.X("schedule:N", sort=order, title="Playing this team's schedule",
                axis=alt.Axis(labelAngle=-40, orient="top", labelLimit=140, labelOverlap=False)),
        y=alt.Y("team:N", sort=order, title=None, axis=alt.Axis(labelLimit=180, labelOverlap=False)))
    cells = base.mark_rect(stroke=P.surface, strokeWidth=2).encode(
        color=alt.Color("delta:Q", scale=alt.Scale(domain=[-lim, 0, lim], range=[P.diverging[4], P.diverging[2],
                                                                                   P.diverging[0]]),
                        legend=alt.Legend(title="Wins vs. real record", orient="top", gradientLength=220)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("schedule:N", title="Schedule of"),
                 alt.Tooltip("record:N", title="Record"), alt.Tooltip("delta:Q", title="Wins vs. real", format="+.1f")])
    diag = base.transform_filter("datum.is_real").mark_rect(fill=None, stroke=P.ink, strokeWidth=2)
    text = base.mark_text(fontSize=10).encode(
        text="record:N",
        color=alt.condition(f"abs(datum.delta) >= {lim * 0.6}", alt.value(P.cell_text_strong), alt.value(P.cell_text)))
    st.altair_chart(chart((cells + diag + text).properties(height=alt.Step(32), width=alt.Step(46))),
                    use_container_width=False)
    with st.expander("Table view"):
        piv = sw.pivot(index="team", columns="schedule", values="record").reindex(index=order, columns=order)
        dataframe(piv, use_container_width=True)


def close_tab(g: pd.DataFrame, s: pd.DataFrame, labels: dict, margin: float) -> None:
    st.subheader(f"Close games (decided by ≤ {margin:g} points)")
    t = s[["team", "close_record", "close_W", "close_L"]].assign(close_games=s.close_W + s.close_L + s.close_T)
    cg = ts.close_games(g, margin)
    t = t.join(cg[["avg_win_margin", "avg_loss_margin"]])
    dataframe(t.drop(columns=["close_W", "close_L"]).sort_values("close_games", ascending=False)
                 .rename(columns={"team": "Team", "close_record": "Close record", "close_games": "Close games",
                                  "avg_win_margin": "Avg win margin", "avg_loss_margin": "Avg loss margin"}),
                 bars=["Close games"], hide_index=True, use_container_width=True, height=table_height(len(t)),
                 column_config={"Avg win margin": st.column_config.NumberColumn(format="%.1f"),
                                "Avg loss margin": st.column_config.NumberColumn(format="%.1f")})

    st.subheader("Every game's margin")
    st.caption("One dot per game, from that team's side. The shaded band marks close games.")
    d = g.dropna(subset=["opp_id"]).assign(team=lambda x: x.team_id.map(labels),
                                            opp=lambda x: x.opp_id.astype(int).map(labels),
                                            outcome=lambda x: x.result.map({"W": "Win", "L": "Loss", "T": "Tie"}))
    order = s.team.tolist()
    outcomes = ["Win", "Loss"] + (["Tie"] if (d.outcome == "Tie").any() else [])
    band = alt.Chart(pd.DataFrame({"a": [-margin], "b": [margin]})).mark_rect(color=P.grid, opacity=0.7).encode(
        x="a:Q", x2="b:Q")
    dots = alt.Chart(d).mark_circle(size=70, stroke=P.surface, strokeWidth=1).encode(
        x=alt.X("margin:Q", title="Margin (points)"),
        y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("outcome:N", scale=alt.Scale(domain=outcomes, range=[P.pos, P.neg, P.muted][:len(outcomes)]),
                        legend=alt.Legend(title=None)),
        opacity=you_opacity(),
        tooltip=[alt.Tooltip("week:O", title="Week"), alt.Tooltip("team:N", title="Team"),
                 alt.Tooltip("opp:N", title="Opponent"), alt.Tooltip("points:Q", format=".2f", title="Points"),
                 alt.Tooltip("opp_points:Q", format=".2f", title="Opp points"),
                 alt.Tooltip("margin:Q", format="+.2f", title="Margin")])
    st.altair_chart(chart((band + dots).properties(height=alt.Step(30))), use_container_width=True)


def consistency_tab(s: pd.DataFrame) -> None:
    st.subheader("Scoring level vs. volatility")
    st.caption("Right = scores more. Up = swings more from week to week. Hover for top- and bottom-quarter weeks.")
    d = s[["team", "PF", "sd", "cv", "boom_rate", "bust_rate"]].assign(ppg=s.PF / s.weeks)
    pts = alt.Chart(d).mark_circle(size=110, strokeWidth=2, opacity=1).encode(   # Vega-Lite defaults circles to 0.7
        color=heat_color("boom_rate", "Top-quarter weeks"),   # the heat column of the table below
        stroke=you_stroke(),   # no dimming: it muddies a colour scale
        x=alt.X("ppg:Q", title="Points per game", scale=alt.Scale(zero=False)),
        y=alt.Y("sd:Q", title="Week-to-week spread (points)", scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("ppg:Q", format=".2f", title="Points per game"),
                 alt.Tooltip("sd:Q", format=".2f", title="Spread (pts)"), alt.Tooltip("cv:Q", format=".3f", title="Spread ÷ average"),
                 alt.Tooltip("boom_rate:Q", format=".0%", title="Top-quarter weeks"),
                 alt.Tooltip("bust_rate:Q", format=".0%", title="Bottom-quarter weeks")])
    ends = set(d.nlargest(2, "ppg").team) | set(d.nsmallest(2, "ppg").team)   # label the extremes, not all 16
    lbl = alt.Chart(d[d.team.isin(ends) & (d.team != me_name())]).mark_text(
        align="left", dx=8, fontSize=11, color=P.ink2).encode(x="ppg:Q", y="sd:Q", text="team:N")
    you = you_label(d, "team", x="ppg:Q", y="sd:Q", text=lambda r: f"You · {r.ppg:.1f} a game")
    st.altair_chart(chart((pts + lbl + you).properties(height=420)), use_container_width=True)
    dataframe(d[["team", "ppg", "sd", "cv", "boom_rate", "bust_rate"]].sort_values("sd")
                 .rename(columns={"team": "Team", "ppg": "Points per game", "sd": "Spread (pts)",
                                  "cv": "Spread ÷ average", "boom_rate": "Top-quarter weeks",
                                  "bust_rate": "Bottom-quarter weeks"}),
                 heat="Top-quarter weeks", heat_kind="sequential", bars=["Points per game"], hide_index=True, use_container_width=True, height=table_height(len(d)),
                 column_config={"Points per game": st.column_config.NumberColumn(format="%.1f"),
                                "Spread (pts)": st.column_config.NumberColumn(format="%.1f"),
                                "Spread ÷ average": st.column_config.NumberColumn(format="%.3f"),
                                "Top-quarter weeks": st.column_config.NumberColumn(format="percent"),
                                "Bottom-quarter weeks": st.column_config.NumberColumn(format="percent")})


def power_tab(g: pd.DataFrame, s: pd.DataFrame, labels: dict, params: dict) -> None:
    st.subheader("Power rankings")
    st.caption("Two ratings shown side by side and never blended. See the Method tab for formulas.")
    el = ts.elo(g, k=params["elo_k"], start=params["elo_start"])
    t = s[["team", "record", "elo", "points_rating"]].copy()
    t["elo_by_week"] = spark_values(el, "elo", t.index)
    t["elo_rank"] = t.elo.rank(ascending=False, method="min").astype(int)
    t["pr_rank"] = t.points_rating.rank(ascending=False, method="min").astype(int)
    dataframe(t.sort_values("elo", ascending=False)
                 .rename(columns={"team": "Team", "record": "Record", "elo": "Elo rating", "elo_rank": "Elo rank",
                                  "points_rating": "Points rating", "pr_rank": "Points rank",
                                  "elo_by_week": "Elo by week"}),
                 heat="Elo rating", heat_kind="sequential", bars=["Points rating"], hide_index=True, use_container_width=True, height=table_height(len(t)),
                 column_config={"Elo rating": st.column_config.NumberColumn(
                                    format="%.0f", help="Chess-style rating from wins and losses. 1500 is average."),
                                "Points rating": st.column_config.NumberColumn(format="%.1f"),
                                "Elo by week": sparkline(help="Elo after each week, on one scale for every team.",
                                                         y_min=float(el.elo.min()), y_max=float(el.elo.max()))})

    st.subheader("Elo by week")
    el["team"] = el.team_id.map(labels)
    final = el[el.week == el.week.max()].sort_values("elo", ascending=False)
    default = with_my_team(final.team.head(3).tolist(), final.team.tolist(), my_team())
    picks = st.multiselect("Highlight up to 3 teams", final.team.tolist(), default=default, max_selections=3,
                           key="elo_pick")
    el["highlight"] = el.team.where(el.team.isin(picks), "Other teams")
    domain = picks + ["Other teams"]
    rng = P.series[:len(picks)] + [P.muted]
    others = alt.Chart(el[~el.team.isin(picks)]).mark_line(strokeWidth=1, color=P.muted).encode(
        x=alt.X("week:Q", title="Week", axis=alt.Axis(tickMinStep=1, format="d")),
        y=alt.Y("elo:Q", title="Elo", scale=alt.Scale(zero=False)), detail="team:N",
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("week:Q", title="Week"),
                 alt.Tooltip("elo:Q", format=".1f", title="Elo")])
    hl = el[el.team.isin(picks)]
    lines = alt.Chart(hl).mark_line(strokeWidth=2).encode(
        x="week:Q", y="elo:Q",
        color=alt.Color("highlight:N", scale=alt.Scale(domain=domain, range=rng),
                        legend=alt.Legend(title=None, orient="top")))
    hover = alt.selection_point(fields=["week"], nearest=True, on="pointerover", empty=False)
    pts = alt.Chart(hl).mark_circle(size=64).encode(
        x="week:Q", y="elo:Q", color=alt.Color("highlight:N", scale=alt.Scale(domain=domain, range=rng), legend=None),
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("week:Q", title="Week"),
                 alt.Tooltip("elo:Q", format=".1f", title="Elo")]).add_params(hover)
    start = alt.Chart(pd.DataFrame({"y": [params["elo_start"]]})).mark_rule(color=P.axis, strokeDash=[4, 4]) \
        .encode(y="y:Q")
    st.altair_chart(chart((start + others + lines + pts).properties(height=420)), use_container_width=True)
    with st.expander("Table view"):
        dataframe(el.pivot(index="team", columns="week", values="elo").round(1)
                     .reindex(final.team), use_container_width=True)


def awards_tab(g: pd.DataFrame, labels: dict) -> None:
    aw = ts.weekly_awards(g)
    aw["Team"] = aw.team_id.map(labels)
    aw["Opponent"] = aw.opp_id.map(lambda x: labels.get(int(x)) if pd.notna(x) else "")
    weeks = sorted(aw.week.unique())
    wk = st.select_slider("Week", options=weeks, value=weeks[-1])
    cur = aw[aw.week == wk]
    cols = st.columns(len(cur))
    for col, r in zip(cols, cur.itertuples()):
        col.markdown(f"**{r.award}**  \n{md_escape(r.Team)}")
        col.caption(f"{r.detail}" + (f" vs {md_escape(r.Opponent)}" if r.Opponent else ""))
    st.subheader("Season award counts")
    counts = aw.pivot_table(index="Team", columns="award", values="week", aggfunc="count", fill_value=0)
    dataframe(counts.sort_values("Top score", ascending=False) if "Top score" in counts else counts,
                 use_container_width=True, height=table_height(len(counts)))
    with st.expander("All weekly awards"):
        dataframe(aw[["week", "award", "Team", "Opponent", "detail"]]
                     .rename(columns={"week": "Week", "award": "Award", "detail": "Detail"}),
                     hide_index=True, use_container_width=True)
