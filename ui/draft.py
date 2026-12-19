"""Draft page: league overview, team-by-team profiles, rounds, hit/bust rates."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from metrics import acquisitions as aq
from metrics import draft as dr
from metrics import team_scores as ts
from metrics import values as vl
from ui.board import Cell, render_board
from ui.common import P, chart, md_escape, table, table_height, team_labels

METHOD = """
**Season points.** Regular-season fantasy points in your league's scoring, for whichever team
the player was on.

**Drafted as / finished as.** *Drafted as RB7* = the 7th running back taken in this draft.
*Finished as RB12* = 12th among all running backs in season points.

**Par and +/- par.** Par is what the player who *finished* at the drafted-as rank scored (the
RB7 finisher's points, for the 7th RB taken): what that pick would have returned in a perfect
hindsight draft. Beating par counts in full. A miss gets a grace zone that grows with the pick: it
is measured from the finisher at 1.5 × the drafted-as rank (WR1 → WR2, WR4 → WR6, WR20 → WR30),
and a finish between that and par counts as on par (0). The gaps between the very top finishers are
steep and unpredictable, so a WR1 who finishes WR3 isn't marked as a big miss. Only points above
a floor count: the first finisher past twice your league's starter line at the position (with 50
WR starters, about WR101). Everything below it is waiver-level, so a pick drafted as WR110 who
finishes WR188 scores 0, while a WR41 who finishes WR129 loses the gap down to the floor. The comparison is within a position, so late QBs don't look like steals just because QBs
score the most.

**Verdict.**
- **Hit:** finished at or better than drafted-as.
- **Bust:** finished worse than twice the drafted-as rank *and* outside your league's starter range
  at that position. Starter range = teams × starting slots, with flex counted by how your league
  actually used it.
- **Fair:** everything else.

**Points above replacement (PAR).** Points minus the replacement level at the position: the
points of the first player outside the starter range there. It puts positions on one scale.

**What else was there ("within reason").** At each pick: players still on the board whose
pre-season ADP was no later than half a round after the pick and, if your league drafted them,
who went within one round after the pick. So a player your league let fall much further doesn't
count as a realistic option at that pick. A player nobody drafted counts as taken after the last pick.
ADP comes from Sleeper's ADP, or ESPN's pre-season draft rankings. K/DEF without an ADP are
reachable only for K/DEF picks. The best alternative is the reachable player with the most PAR.
*Points missed* = his PAR − the pick's PAR (never below 0). This is hindsight, so every team
misses plenty.

**Biggest steals and busts.** Ranked by points over or under par, weighted by draft capital: a
bust counts fully in round 1 and about half in the last round; a steal the reverse. (Weight =
0.5 + 0.5 × the round's share, so early busts and late steals count more without erasing the rest.)
"""

VERDICT_ORDER = ["Hit", "Fair", "Bust"]


@st.cache_data(show_spinner="Grading every pick…")
def compute(league_key: str, _t: dict, meta: dict) -> dict:
    wk = ts.completed_weeks(_t["matchups"], meta)
    pts = dr.season_points(_t["player_points"], wk)
    shares = vl.flex_shares(_t["lineups"][_t["lineups"].week.isin(wk)], _t["players"], meta["slot_eligibility"])
    spp = vl.starters_per_position(meta, shares)
    att = aq.attribute_sources(_t["roster_players"], _t["transaction_moves"], _t["draft_picks"], wk)
    started = att[att.is_starter & (att.source == "draft")].groupby(["team_id", "player_id"]).points.sum()
    adp = _t.get("player_adp", pd.DataFrame(columns=["player_id", "adp", "source"]))
    g = dr.grade_picks(_t["draft_picks"], pts, _t["players"], adp, spp, int(meta["num_teams"]), started)
    return {"g": g, "teams": dr.team_summary(g), "rounds": dr.round_summary(g), "weeks": wk,
            "adp_source": adp.source.iloc[0] if len(adp) else None}


def render(meta: dict, tables: dict, params: dict) -> None:
    if tables["draft_picks"].empty:
        st.info("No draft data for this league.")
        return
    key = f"{meta['platform']}:{meta['league_id']}:{meta['season']}:{meta['ingested_at']}"
    r = compute(key, tables, meta)
    labels = team_labels(tables["teams"])
    pl = tables["players"].set_index("player_id")

    def name(pid):
        return "—" if pid is None or (isinstance(pid, float) and pd.isna(pid)) else str(pl.full_name.get(pid, pid))

    g = r["g"].copy()
    g["team"] = g.team_id.map(labels)
    g["player"] = g.player_id.map(name)
    g["drafted"] = g.position + g.drafted_as.astype(str)
    g["finished"] = [f"{p}{int(f)}" if pd.notna(f) else "—" for p, f in zip(g.position, g.finished_as)]
    src = {"sleeper_adp_ppr": "Sleeper ADP", "espn_draft_rank_ppr": "ESPN draft rank (PPR)",
           "espn_draft_rank_standard": "ESPN draft rank", "espn_draft_rank_superflex": "ESPN draft rank (SF)"}
    st.caption(f"Regular-season weeks {r['weeks'][0]}–{r['weeks'][-1]} · {len(g)} picks · alternatives use "
               f"{src.get(r['adp_source'], 'this draft’s own order (no ADP available)')}")
    tabs = st.tabs(["Overview", "Team profiles", "Rounds", "Hit & bust rates", "Method"])
    with tabs[0]:
        overview(g, r, labels, name)
    with tabs[1]:
        profiles(g, r, labels, name)
    with tabs[2]:
        rounds(g, r, name)
    with tabs[3]:
        rates(g)
    with tabs[4]:
        st.markdown(METHOD)


def verdict_scale():
    # Fair is #8a8a8a in both themes: P.muted fails 3:1 against the surface (accessibility audit)
    return alt.Scale(domain=VERDICT_ORDER, range=[P.pos, "#8a8a8a", P.neg])


# ----------------------------------------------------------------------------
def draft_overview_cells(g: pd.DataFrame, teams: pd.DataFrame, labels: dict) -> list[Cell]:
    """League headline for Overview: teams is sorted best draft first (metrics.draft)."""
    if g.empty or teams.empty:
        return []
    best = teams.iloc[0]
    cells = [Cell("Best draft (points over par)", str(labels.get(best.name, best.name)), detail=f"{best.vop:+.0f} pts",
                  back=f"{int(best.hits)} hits, {int(best.busts)} busts"),
             Cell("League hit rate", f"{(g.verdict == 'Hit').mean():.0%}", tiles=True),
             Cell("League bust rate", f"{(g.verdict == 'Bust').mean():.0%}", tiles=True)]
    if g.steal_score.notna().any():
        steal = g.loc[g.steal_score.idxmax()]
        cells.append(Cell("Biggest steal", str(steal.player),
                          detail=f"Round {steal['round']} · {steal.vop:.0f} points over par"))
    return cells


def draft_profile_cells(s: pd.Series, n_teams: int) -> list[Cell]:
    """Team headline for Team profiles (team-focused)."""
    started = s.get("started_for_drafter")
    missing = started is None or pd.isna(started)
    return [Cell("Draft rank", f"{int(s.vop_rank)} of {n_teams}"), Cell("+/- par", f"{s.vop:+.0f}", tiles=True),
            Cell("Hits / busts", f"{int(s.hits)} / {int(s.busts)}"),
            Cell("Started pts from draft", "—" if missing else f"{started:.0f}", tiles=not missing),
            Cell("Points missed (hindsight)", f"{s.points_missed:.0f}", tiles=True)]


def overview(g: pd.DataFrame, r: dict, labels: dict, name) -> None:
    ts_ = r["teams"].copy()
    render_board(draft_overview_cells(g, ts_, labels), "Draft headline")

    st.subheader("Every pick: season points vs. draft slot")
    pts = alt.Chart(g).mark_point(size=70, opacity=0.9, filled=True, stroke=P.surface, strokeWidth=1).encode(
        x=alt.X("pick_no:Q", title="Overall pick"), y=alt.Y("points:Q", title="Season points"),
        color=alt.Color("verdict:N", scale=verdict_scale(), legend=alt.Legend(title=None, orient="top")),
        shape=alt.Shape("verdict:N", scale=alt.Scale(domain=VERDICT_ORDER, range=["circle", "square", "triangle-up"]),
                        legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("pick_no:Q", title="Pick"), alt.Tooltip("player:N", title="Player"),
                 alt.Tooltip("team:N", title="Drafted by"), alt.Tooltip("drafted:N", title="Drafted as"),
                 alt.Tooltip("finished:N", title="Finished as"), alt.Tooltip("points:Q", format=".1f", title="Points"),
                 alt.Tooltip("vop:Q", format="+.1f", title="+/- par"), alt.Tooltip("verdict:N", title="Verdict")])
    st.altair_chart(chart(pts.properties(height=360)), use_container_width=True)
    with st.expander("Table view"):
        st.dataframe(g.sort_values("pick_no")[["pick_no", "player", "team", "points", "verdict"]]
                     .rename(columns={"pick_no": "Pick", "player": "Player", "team": "Team",
                                      "points": "Season points", "verdict": "Verdict"}),
                     hide_index=True, use_container_width=True,
                     column_config={"Season points": st.column_config.NumberColumn(format="%.1f")})

    st.subheader("Draft rankings by team")
    ts_["Team"] = ts_.index.map(labels)
    ts_["Best pick"] = ts_.best_pick.map(name)
    ts_["Worst pick"] = ts_.worst_pick.map(name)
    ts_["hit_rate"] = ts_.hit_rate * 100
    show = ts_[["Team", "vop", "hits", "busts", "hit_rate", "started_for_drafter", "Best pick", "Worst pick"]]
    st.dataframe(show.rename(columns={"vop": "+/- par", "hits": "Hits", "busts": "Busts", "hit_rate": "Hit rate",
                                      "started_for_drafter": "Started pts"}),
                 hide_index=True, use_container_width=True, height=table_height(len(show)),
                 column_config={"Team": st.column_config.TextColumn(pinned=True),
                                "+/- par": st.column_config.NumberColumn(format="%+.0f"),
                                "Hit rate": st.column_config.NumberColumn(format="%.0f%%"),
                                "Started pts": st.column_config.NumberColumn(format="%.0f")})

    c1, c2 = st.columns(2)
    cols = ["round", "pick_no", "player", "team", "drafted", "finished", "vop"]
    ren = {"round": "Rd", "pick_no": "Pick", "player": "Player", "team": "Team", "drafted": "As",
           "finished": "Finish", "vop": "+/- par", "steal_score": "Weighted", "bust_score": "Weighted"}
    cfg = {"+/- par": st.column_config.NumberColumn(format="%+.0f"),
           "Weighted": st.column_config.NumberColumn(format="%+.0f", help="+/- par weighted by round")}
    with c1:
        st.markdown("**Biggest steals**")
        st.dataframe(g.nlargest(10, "steal_score")[cols + ["steal_score"]].rename(columns=ren), hide_index=True,
                     use_container_width=True, height=table_height(10), column_config=cfg)
    with c2:
        st.markdown("**Biggest busts**")
        st.dataframe(g.nsmallest(10, "bust_score")[cols + ["bust_score"]].rename(columns=ren), hide_index=True,
                     use_container_width=True, height=table_height(10), column_config=cfg)
    st.caption("Ranked by +/- par weighted by draft capital: early busts and late steals count most.")


def profiles(g: pd.DataFrame, r: dict, labels: dict, name) -> None:
    inv = {v: k for k, v in labels.items()}
    team = st.selectbox("Team", sorted(inv), key="draft_team")
    tid = inv[team]
    t = g[g.team_id == tid].sort_values("pick_no")
    s = r["teams"].loc[tid]
    render_board(draft_profile_cells(s, len(r["teams"])), f"{team}: draft headline")

    st.subheader(f"Every pick: {md_escape(team)}")
    t = t.assign(**{
        "Alternative": [f"{name(a)} ({ap:.0f})" if a else "—" for a, ap in zip(t.best_alt, t.best_alt_points)],
        "Same position": [f"{name(a)} ({ap:.0f})" if a else "—"
                          for a, ap in zip(t.best_alt_same_pos, t.best_alt_same_pos_points)],
    })
    cols = {"round": "Rd", "pick_no": "Pick", "player": "Player", "drafted": "As", "finished": "Finish",
            "points": "Pts", "vop": "+/- par", "verdict": "Verdict", "Alternative": "Best available (pts)",
            "Same position": "Best same pos. (pts)", "points_missed": "Missed"}
    table(t.rename(columns=cols), "draft_profile", pin="Player",
          core=["Rd", "Player", "As", "Finish", "Pts", "+/- par", "Verdict", "Best available (pts)"],
          extra=["Pick", "Best same pos. (pts)", "Missed"],
          formats={"Pts": st.column_config.NumberColumn(format="%.0f"),
                   "+/- par": st.column_config.NumberColumn(format="%+.0f"),
                   "Missed": st.column_config.NumberColumn(format="%.0f"),
                   "Rd": st.column_config.NumberColumn(width="small")})
    st.caption("Best available = the most points above replacement among players still on the board whose ADP was "
               "within half a round after the pick and, if your league took them, who went within a round of it. Missed = how many more points above replacement he gave.")

    with st.expander("Top 3 alternatives at each pick"):
        rows = []
        for x in t.itertuples():
            for i, (pid, pts_, adp, taken) in enumerate(x.alternatives, 1):
                rows.append({"Pick": x.pick_no, "Took": x.player, "#": i, "Alternative": name(pid),
                             "Pts": pts_, "ADP": adp, "Went at": "undrafted" if pd.isna(taken) else int(taken)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
                     column_config={"Pts": st.column_config.NumberColumn(format="%.0f"),
                                    "ADP": st.column_config.NumberColumn(
                                        format="%.0f", help="Average draft position before the season")})


def rounds(g: pd.DataFrame, r: dict, name) -> None:
    rs = r["rounds"].copy()
    st.subheader("Round by round")
    long = g.groupby(["round", "verdict"]).size().rename("n").reset_index()
    bars = alt.Chart(long).mark_bar(stroke=P.surface, strokeWidth=2).encode(
        x=alt.X("round:O", title="Round", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("n:Q", stack="normalize", title="Share of picks", axis=alt.Axis(format="%")),
        color=alt.Color("verdict:N", scale=verdict_scale(), sort=VERDICT_ORDER,
                        legend=alt.Legend(title=None, orient="top")),
        order=alt.Order("vorder:Q"),
        tooltip=[alt.Tooltip("round:O", title="Round"), alt.Tooltip("verdict:N"),
                 alt.Tooltip("n:Q", title="Picks")]).transform_calculate(
        vorder=f"indexof({VERDICT_ORDER}, datum.verdict)")
    st.altair_chart(chart(bars.properties(height=280)), use_container_width=True)
    with st.expander("Table view (picks by verdict)"):
        st.dataframe(long.pivot_table(index="round", columns="verdict", values="n", fill_value=0)
                     .reindex(columns=VERDICT_ORDER, fill_value=0).rename_axis("Round").reset_index(),
                     hide_index=True, use_container_width=True)
    rs["hit_rate"], rs["bust_rate"] = rs.hit_rate * 100, rs.bust_rate * 100
    rs["Best pick"] = rs.best_pick.map(name)
    rs["Worst pick"] = rs.worst_pick.map(name)
    st.dataframe(rs.reset_index()[["round", "avg_points", "avg_vop", "hit_rate", "bust_rate", "Best pick", "Worst pick",
                                   "mix"]]
                 .rename(columns={"round": "Rd", "avg_points": "Avg pts", "avg_vop": "Avg +/- par",
                                  "hit_rate": "Hit rate", "bust_rate": "Bust rate", "mix": "Positions taken"}),
                 hide_index=True, use_container_width=True, height=table_height(len(rs)),
                 column_config={"Avg pts": st.column_config.NumberColumn(format="%.0f"),
                                "Avg +/- par": st.column_config.NumberColumn(format="%+.0f"),
                                "Hit rate": st.column_config.NumberColumn(format="%.0f%%"),
                                "Bust rate": st.column_config.NumberColumn(format="%.0f%%")})


def rates(g: pd.DataFrame) -> None:
    def stacked(df: pd.DataFrame, key: str, title: str, sort=None):
        long = df.reset_index().melt(id_vars=[key, "picks"], value_vars=VERDICT_ORDER, var_name="verdict",
                                     value_name="share")
        c = alt.Chart(long).mark_bar(height=16, stroke=P.surface, strokeWidth=2).encode(
            y=alt.Y(f"{key}:N", title=None, sort=sort, axis=alt.Axis(labelLimit=180, labelOverlap=False)),
            x=alt.X("share:Q", stack="normalize", title=title, axis=alt.Axis(format="%")),
            color=alt.Color("verdict:N", scale=verdict_scale(), sort=VERDICT_ORDER,
                            legend=alt.Legend(title=None, orient="top")),
            order=alt.Order("vorder:Q"),
            tooltip=[alt.Tooltip(f"{key}:N"), alt.Tooltip("verdict:N"),
                     alt.Tooltip("share:Q", format=".0%", title="Share"), alt.Tooltip("picks:Q", title="Picks")]
        ).transform_calculate(vorder=f"indexof({VERDICT_ORDER}, datum.verdict)")
        st.altair_chart(chart(c.properties(height=alt.Step(28))), use_container_width=True)
        with st.expander(f"Table view ({title.lower()})"):
            st.dataframe(df.reset_index()[[key, "picks", *VERDICT_ORDER]], hide_index=True, use_container_width=True,
                         column_config={v: st.column_config.NumberColumn(format="percent") for v in VERDICT_ORDER})

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("By position")
        bp = dr.rates_by(g, "position")
        stacked(bp[bp.picks >= 3], "position", "Share of picks")
    with c2:
        st.subheader("By round group")
        g = g.assign(band=pd.cut(g["round"], [0, 3, 6, 10, 99], labels=["Rounds 1–3", "Rounds 4–6", "Rounds 7–10",
                                                                         "Rounds 11+"]).astype(str))
        stacked(dr.rates_by(g, "band"), "band", "Share of picks")
    st.subheader("By team")
    bt = dr.rates_by(g, "team").sort_values("Hit", ascending=False)
    stacked(bt, "team", "Share of the team's picks", sort=bt.index.tolist())
