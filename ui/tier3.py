"""Tier 3 page: how teams were built, draft, waivers/FAAB, trades, values, trade finder."""
from __future__ import annotations

import datetime as dt

import altair as alt
import pandas as pd
import streamlit as st

import config
import fantasycalc as fc
from metrics import acquisitions as aq
from metrics import lineups as lu
from metrics import team_scores as ts
from metrics import trades as tr
from metrics import values as vl
from ui.common import INK_2, NEG, POS, chart, table_height, team_labels

# Reference palette categorical slots 1-5, fixed order (adjacent pairs validated).
SOURCE_COLORS = {"draft": "#257de0", "trade": "#f47230", "waiver": "#00b894", "free_agent": "#f2a600",
                 "commissioner": "#ee7fac", "other": "#c2c2c2"}
SOURCE_NAMES = {"draft": "Draft", "trade": "Trade", "waiver": "Waiver", "free_agent": "Free agent",
                "commissioner": "Commissioner", "other": "Other / unknown"}

METHOD = """
**Window.** Completed regular-season weeks.

**Waiver replacement baseline** (locked spec). For each week and position: the average
projection (league scoring) of the 5 best-projected players at that position who were on no
roster that week. Projections of 0 aren't stored, so if fewer than 5 have a projection
(e.g. bye weeks), the rest count as 0.

**How each team was built.** Each starter's points are credited to the latest way that player
joined the team on or before that week: trade, waiver, free agent or commissioner move.
With no such add, if the team drafted him it's *draft*; otherwise *other* (keepers, pre-draft adds).

**Draft retrospective.** A player's regular-season points (league scoring, for whichever
team he was on) compared with what his pick number usually produces in this draft: a
least-squares fit, points = a + b·ln(pick). Value over expectation (VOE) = points − expected.

**Waiver value / FAAB.** For each waiver or free-agent add: the starting points the acquiring
team got from that player through the end of the regular season. If the player was dropped
and re-added, each add only gets credit for its own stretch. Points per dollar is shown only
for bids of $1 or more.

**Trade impact** (locked spec, *a hindsight result, not a measure of trade skill*).
- **Window:** games played *after* the trade, through the last regular-season week.
  *Revised 2026-12-19:* in the trade week, a player's game counts only if it kicked off after
  the trade went through (NFL kickoff times). A baseline fill counts in the trade week only
  if the trade came before that week's first game.
- **Player value:** each player's total points over the window, started or not, even if later
  dropped or traded again. Weeks with no game count as 0.
- **Uneven trades:** the side receiving fewer players gets the waiver baseline each week for
  each missing player, at the position of an "extra" player on the larger side.
  *Revised 2026-12-19:* RB, WR and TE count as one interchangeable flex group, and every other
  position (QB, K, DEF) is its own group. Extras come only from groups where the larger side
  has more players. QB + WR for QB fills a WR (an even QB + WR vs QB + WR trade). 2 QB for 1 QB
  fills a QB. Within a group, the larger side's lowest scorers are the extras. **Fills count at
  75% of their projection** (`trade_fill_factor` in config.py), because projections ignore
  the injuries and byes a real fill-in would suffer.
- **Picks and FAAB** are listed but not valued. Trades that moved no players aren't scored.

**Paper vs. reality.** Paper = FantasyCalc value of the players each side received.
FantasyCalc only serves *current* values, so past trades are graded on today's values
(approximate: those values already know how the season went). Each ingest now saves a dated
values snapshot, so future trades will be graded on the value from on or before the trade date.

**Replacement-level values.** FantasyCalc returns the same values for 12 and 16 teams, so the
tool sets its own replacement level. Starters per position = teams × (dedicated slots + flex
slots × the share of this league's flex starts that went to that position). The replacement
value is the value of the next player after those starters. VOR = value − replacement, floored at 0.

**Trade finder** (a suggestion engine based on hindsight). Each player's weekly strength is his
points per game played this regular season (at least 4 games). A team's strength is its
optimal lineup of those numbers. Suggestions are 1-for-1 swaps where both teams' lineups gain
at least the minimum points per week and the FantasyCalc values are within the fairness
tolerance. It works from current rosters.
"""


@st.cache_data(show_spinner="Computing acquisitions, trades and values…")
def compute(league_key: str, _tables: dict, meta: dict, weeks: tuple[int, ...]) -> dict:
    t, wk = _tables, list(weeks)
    cfg = config.Config()
    base = aq.waiver_baseline(t["player_projections"], t["roster_players"], t["players"], wk)
    att = aq.attribute_sources(t["roster_players"], t["transaction_moves"], t["draft_picks"], wk)
    out = {"baseline": base, "att": att, "building": aq.team_building(att)}
    if len(t["draft_picks"]):
        out["draft"], out["draft_fit"] = aq.draft_retrospective(t["draft_picks"], t["player_points"], att,
                                                                t["players"], wk)
    out["pickups"] = aq.pickups(att, t["transaction_moves"], t["players"])
    sides, detail = tr.trade_impact(t["transactions"], t["transaction_moves"], t["transaction_picks"],
                                    t["transaction_faab"], t["player_points"], base, t["players"], wk,
                                    fill_factor=cfg.metrics.trade_fill_factor,
                                    schedule=t.get("nfl_schedule"))
    out["detail"] = detail
    try:
        vals, label = fc.load_values(meta, cfg)
        shares = vl.flex_shares(t["lineups"][t["lineups"].week.isin(wk)], t["players"], meta["slot_eligibility"])
        spp = vl.starters_per_position(meta, shares)
        repl = vl.replacement_values(vals, spp)
        vals = vl.add_vor(vals, repl)
        out.update(values=vals, values_label=label, shares=shares, starters=spp, repl=repl)
        out["sides"] = tr.paper_vs_reality(sides, t["transactions"],
                                           lambda d: fc.load_values(meta, cfg, as_of=d))
    except Exception as e:  # noqa: BLE001 - values are optional
        out["values_error"] = str(e)
        out["sides"] = sides
    return out


def render(meta: dict, tables: dict, params: dict) -> None:
    weeks = ts.completed_weeks(tables["matchups"], meta, include_playoffs=False)
    if not weeks:
        st.info("No completed regular-season weeks yet.")
        return
    key = f"{meta['platform']}:{meta['league_id']}:{meta['season']}:{meta['ingested_at']}"
    r = compute(key, tables, meta, tuple(weeks))
    labels = team_labels(tables["teams"])
    pl = tables["players"].set_index("player_id")

    def name(pid):
        if pid is None or (isinstance(pid, float) and pd.isna(pid)):
            return "—"
        return f"{pl.full_name.get(pid, pid)} ({pl.position.get(pid) or '?'})"

    st.caption(f"Regular-season weeks {weeks[0]}–{weeks[-1]} · " + fc.ATTRIBUTION)
    if "values_error" in r:
        st.warning(f"FantasyCalc values unavailable ({r['values_error']}). Value features are skipped.")
    tabs = st.tabs(["Team building", "Draft", "Waivers & FAAB", "Trades", "Trade inspector", "Values",
                    "Trade finder", "Method"])
    with tabs[0]:
        building_tab(r, labels)
    with tabs[1]:
        draft_tab(r, labels)
    with tabs[2]:
        waivers_tab(r, labels, meta)
    with tabs[3]:
        trades_tab(r, labels, name)
    with tabs[4]:
        inspector_tab(r, labels, name, weeks)
    with tabs[5]:
        values_tab(r, tables, labels, name, meta)
    with tabs[6]:
        finder_tab(r, tables, labels, name, meta, weeks)
    with tabs[7]:
        st.markdown(METHOD)


# ----------------------------------------------------------------------------
def building_tab(r: dict, labels: dict) -> None:
    st.subheader("How each team was built: starting points by how the player was acquired")
    att = r["att"]
    s = att[att.is_starter].groupby(["team_id", "source"]).points.sum().reset_index()
    s["team"] = s.team_id.map(labels)
    s["Source"] = s.source.map(SOURCE_NAMES)
    tot = s.groupby("team").points.transform("sum")
    s["share"] = s.points / tot
    order_src = [SOURCE_NAMES[k] for k in SOURCE_COLORS if k in set(s.source)]
    colors = [SOURCE_COLORS[k] for k in SOURCE_COLORS if k in set(s.source)]
    draft_share = s[s.source == "draft"].set_index("team").share
    order = draft_share.reindex(s.team.unique()).fillna(0).sort_values(ascending=False).index.tolist()
    bars = alt.Chart(s).mark_bar(height=16, stroke="white", strokeWidth=2).encode(
        x=alt.X("share:Q", stack="normalize", title="Share of season starting points", axis=alt.Axis(format="%")),
        y=alt.Y("team:N", sort=order, title=None, axis=alt.Axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("Source:N", scale=alt.Scale(domain=order_src, range=colors),
                        legend=alt.Legend(title=None, orient="top")),
        order=alt.Order("source_order:Q"),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("Source:N"),
                 alt.Tooltip("points:Q", format=".1f", title="Starting points"),
                 alt.Tooltip("share:Q", format=".0%", title="Share")]).transform_calculate(
        source_order=f"indexof({order_src}, datum.Source)")
    st.altair_chart(chart(bars.properties(height=alt.Step(30))), use_container_width=True)
    st.caption("Sorted by draft share. Hover for points.")
    tv = s.pivot(index="team", columns="Source", values="points").reindex(index=order, columns=order_src).fillna(0)
    with st.expander("Table view (starting points)"):
        st.dataframe(tv.round(1), use_container_width=True, height=table_height(len(tv)))


def draft_tab(r: dict, labels: dict) -> None:
    if "draft" not in r:
        st.info("No draft data for this league.")
        return
    d = r["draft"].copy()
    d["team"] = d.team_id.map(labels)
    fit = r["draft_fit"]
    st.subheader("Draft retrospective: season points vs. pick")
    st.caption(f"Expected points by pick: {fit['a']:.1f} {fit['b']:+.1f}·ln(pick) "
               f"(R² {fit['r2']:.2f}). Above the line = beat the slot.")
    pts = alt.Chart(d).mark_circle(size=60, color=POS, opacity=0.8, stroke="white", strokeWidth=1).encode(
        x=alt.X("pick_no:Q", title="Overall pick"), y=alt.Y("season_points:Q", title="Regular-season points"),
        tooltip=[alt.Tooltip("pick_no:Q", title="Pick"), alt.Tooltip("full_name:N", title="Player"),
                 alt.Tooltip("position:N"), alt.Tooltip("team:N", title="Drafted by"),
                 alt.Tooltip("season_points:Q", format=".1f", title="Points"),
                 alt.Tooltip("expected:Q", format=".1f", title="Expected"),
                 alt.Tooltip("voe:Q", format="+.1f", title="VOE")])
    line = alt.Chart(d.sort_values("pick_no")).mark_line(color=INK_2, strokeWidth=2, strokeDash=[4, 3]).encode(
        x="pick_no:Q", y="expected:Q")
    st.altair_chart(chart((pts + line).properties(height=380)), use_container_width=True)
    cols = ["pick_no", "round", "team", "full_name", "position", "season_points", "expected", "voe",
            "started_for_drafter"]
    ren = {"pick_no": "Pick", "round": "Rd", "team": "Drafted by", "full_name": "Player", "position": "Pos",
           "season_points": "Points", "expected": "Expected", "voe": "VOE", "started_for_drafter": "Started for drafter"}
    cfgc = {c: st.column_config.NumberColumn(format="%.1f") for c in ["Points", "Expected", "VOE",
                                                                         "Started for drafter"]}
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Biggest steals**")
        st.dataframe(d.nlargest(10, "voe")[cols].rename(columns=ren), hide_index=True, use_container_width=True,
                     column_config=cfgc, height=table_height(10))
    with c2:
        st.markdown("**Biggest busts**")
        st.dataframe(d.nsmallest(10, "voe")[cols].rename(columns=ren), hide_index=True, use_container_width=True,
                     column_config=cfgc, height=table_height(10))
    st.markdown("**Draft by team** (sum of VOE across a team's picks)")
    bt = aq.draft_by_team(r["draft"])
    bt.insert(0, "Team", bt.index.map(labels))
    st.dataframe(bt.rename(columns={"picks": "Picks", "season_points": "Points", "expected": "Expected",
                                    "voe": "VOE", "started_for_drafter": "Started for drafter"}),
                 hide_index=True, use_container_width=True, height=table_height(len(bt)),
                 column_config={c: st.column_config.NumberColumn(format="%.1f")
                                for c in ["Points", "Expected", "VOE", "Started for drafter"]})


def waivers_tab(r: dict, labels: dict, meta: dict) -> None:
    p = r["pickups"].copy()
    if p.empty:
        st.info("No waiver or free-agent adds.")
        return
    p["Team"] = p.team_id.map(labels)
    st.subheader("Waiver & free-agent value by team")
    bt = aq.waiver_value_by_team(r["pickups"])
    bt.insert(0, "Team", bt.index.map(labels))
    cols = {"Team": "Team", "adds": "Adds", "started_points": "Starting pts from adds",
            "best_pickup_points": "Best single add"}
    if meta.get("uses_faab"):
        cols |= {"faab_spent": "FAAB spent", "paid_started_points": "Pts from paid adds",
                 "points_per_dollar": "Pts per $"}
    st.dataframe(bt[list(cols)].rename(columns=cols), hide_index=True, use_container_width=True,
                 height=table_height(len(bt)),
                 column_config={c: st.column_config.NumberColumn(format="%.1f")
                                for c in ["Starting pts from adds", "Best single add", "Pts from paid adds"]}
                 | {"Pts per $": st.column_config.NumberColumn(format="%.2f")})
    pc = ["week", "Team", "full_name", "position", "type", "waiver_bid", "weeks_started", "started_points",
          "rostered_points", "points_per_dollar"]
    ren = {"week": "Week", "full_name": "Player", "position": "Pos", "type": "Type", "waiver_bid": "Bid",
           "weeks_started": "Wks started", "started_points": "Starting pts", "rostered_points": "Pts while rostered",
           "points_per_dollar": "Pts per $"}
    nc = {c: st.column_config.NumberColumn(format="%.1f") for c in ["Starting pts", "Pts while rostered"]} \
        | {"Pts per $": st.column_config.NumberColumn(format="%.2f")}
    st.subheader("Best pickups")
    st.dataframe(p.head(20)[pc].rename(columns=ren), hide_index=True, use_container_width=True,
                 column_config=nc, height=table_height(20))
    if meta.get("uses_faab"):
        paid = p[p.waiver_bid.fillna(0) >= 1]
        pc = ["week", "Team", "full_name", "waiver_bid", "started_points", "points_per_dollar"]  # half-width tables
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Best FAAB bids** (most starting points per dollar)")
            st.dataframe(paid.nlargest(10, "points_per_dollar")[pc].rename(columns=ren), hide_index=True,
                         use_container_width=True, column_config=nc, height=table_height(10))
        with c2:
            st.markdown("**Worst FAAB bids** (biggest bids, fewest points per dollar)")
            worst = paid.assign(score=paid.points_per_dollar).sort_values(["score", "waiver_bid"],
                                                                          ascending=[True, False])
            worst = worst[worst.waiver_bid >= worst.waiver_bid.quantile(0.5)].head(10)
            st.dataframe(worst[pc].rename(columns=ren), hide_index=True, use_container_width=True,
                         column_config=nc, height=table_height(len(worst)))


def _trade_table(sides: pd.DataFrame, labels: dict, name) -> pd.DataFrame:
    rows = []
    for tid, g in sides.groupby("transaction_id", sort=False):
        if len(g) != 2:
            continue
        a, b = g.iloc[0], g.iloc[1]
        row = {"transaction_id": tid, "Week": a.week,
               "Team A": labels.get(a.team_id), "A received": ", ".join(name(p) for p in a.players) or "—",
               "Team B": labels.get(b.team_id), "B received": ", ".join(name(p) for p in b.players) or "—",
               "A value": a.value, "B value": b.value,
               "Winner": labels.get(a.team_id) if a.won else (labels.get(b.team_id) if b.won else "—"),
               "Margin": abs(a.margin) if (a.won or b.won) else 0.0, "Note": a.note,
               "Picks/FAAB": "; ".join(x for x in [
                   f"A: {', '.join(a.picks_received)}" if a.picks_received else "",
                   f"B: {', '.join(b.picks_received)}" if b.picks_received else "",
                   f"A: ${a.faab_received:g}" if a.faab_received else "",
                   f"B: ${b.faab_received:g}" if b.faab_received else ""] if x)}
        if "paper_value" in g:
            row |= {"A paper": a.paper_value, "B paper": b.paper_value,
                    "Paper winner": labels.get(a.team_id) if a.paper_won else (
                        labels.get(b.team_id) if b.paper_won else "—"),
                    "Agree?": "" if a.note else ("Yes" if (a.won and a.paper_won) or (b.won and b.paper_won)
                                                 else "No")}
        rows.append(row)
    return pd.DataFrame(rows)


def trades_tab(r: dict, labels: dict, name) -> None:
    sides = r["sides"]
    if sides is None or len(sides) == 0:
        st.info("No completed trades.")
        return
    st.subheader("Trade impact (hindsight)")
    st.caption("Points each side's players scored from the trade week to the end of the regular season, plus "
               "waiver-baseline fills for empty slots. This is a hindsight result, not a measure of trade skill.")
    t = _trade_table(sides, labels, name)
    scored = t[t.Note == ""]
    if "Agree?" in t:
        agree = (scored["Agree?"] == "Yes").sum()
        st.caption(f"Paper vs. reality: FantasyCalc's value favorite also won on points in {agree} of "
                   f"{len(scored)} scored trades. Basis: {sides.value_basis.iloc[0]}.")
    show = [c for c in ["Week", "Team A", "A received", "Team B", "B received", "A value", "B value", "Winner",
                        "Margin", "A paper", "B paper", "Paper winner", "Agree?", "Picks/FAAB", "Note"] if c in t]
    st.dataframe(t[show], hide_index=True, use_container_width=True, height=table_height(len(t)),
                 column_config={c: st.column_config.NumberColumn(format="%.1f")
                                for c in ["A value", "B value", "Margin"]}
                 | {c: st.column_config.NumberColumn(format="%.0f") for c in ["A paper", "B paper"]})
    st.caption("Use the Trade inspector tab to see any trade week by week.")


def inspector_tab(r: dict, labels: dict, name, weeks: list[int]) -> None:
    sides, det = r["sides"], r["detail"]
    if sides is None or len(sides) == 0 or det.empty:
        st.info("No scored trades.")
        return
    st.subheader("Trade inspector")
    st.caption("Every number behind one trade's impact, so you can check it by hand.")
    t = _trade_table(sides, labels, name)
    t = t[t.Note == ""]
    opts = {row.transaction_id: f"Week {row.Week}: {row['Team A']} ⇄ {row['Team B']} "
                                f"({row['A received'][:40]} / {row['B received'][:40]})" for _, row in t.iterrows()}
    tid = st.selectbox("Trade", list(opts), format_func=opts.get, key="trade_pick")
    d = det[det.transaction_id == tid].copy()
    d["Team"] = d.team_id.map(labels)
    factor = config.Config().metrics.trade_fill_factor
    d["Line"] = [name(p) if k == "player" else f"Waiver baseline {pos} × {factor:g} (empty slot for {name(f)})"
                 for k, p, pos, f in zip(d.kind, d.player_id, d.position, d.get("fill_for", [None] * len(d)))]
    s = sides[sides.transaction_id == tid]
    cols = st.columns(len(s))
    for col, row in zip(cols, s.itertuples()):
        with col:
            verdict = "won" if row.won else ("lost" if any(s.won) else "tied")
            st.markdown(f"**{labels.get(row.team_id)}** received · weeks {row.window} · **{verdict}**")
            piv = d[d.team_id == row.team_id].pivot_table(index="Line", columns="week", values="points",
                                                          aggfunc="sum", fill_value=0.0)
            piv.columns = [f"Wk {c}" for c in piv.columns]
            piv["Total"] = piv.sum(axis=1)
            piv.loc["Side total"] = piv.sum()
            st.dataframe(piv.round(2), use_container_width=True, height=table_height(len(piv)))
            st.caption(f"Players {row.player_points:.2f} + baseline {row.baseline_points:.2f} = "
                       f"**{row.value:.2f}** · margin {row.margin:+.2f}")
    if "before_trade_points" in d and (d.before_trade_points != 0).any():
        pre = d[d.before_trade_points != 0]
        st.caption("Not counted (game kicked off before the trade): " + "; ".join(
            f"{name(p)} week {w}: {v:.2f}" for p, w, v in zip(pre.player_id, pre.week, pre.before_trade_points)))
    b = r["baseline"]
    used = sorted({p for fs in s.fills for p in fs})
    if used:
        with st.expander("Waiver baseline used (top-5 unrostered projections)"):
            bb = b[b.position.isin(used) & b.week.isin(weeks)][["week", "position", "baseline", "players"]].copy()
            bb["players"] = bb.players.apply(lambda ps: ", ".join(name(p) for p in ps))
            st.dataframe(bb.rename(columns={"week": "Week", "position": "Pos", "baseline": "Baseline",
                                            "players": "Players averaged (÷5)"}), hide_index=True,
                         use_container_width=True, column_config={"Baseline": st.column_config.NumberColumn(
                             format="%.2f")})


def values_tab(r: dict, tables: dict, labels: dict, name, meta: dict) -> None:
    if "values" not in r:
        st.info("FantasyCalc values unavailable.")
        return
    vals = r["values"]
    st.subheader("Roster value ranking")
    st.caption(f"FantasyCalc {r['values_label']}, redraft, {fc.params_for(meta)['numTeams']} teams, "
               f"{fc.params_for(meta)['numQbs']} QB. Replacement level per position (value of the first "
               f"non-starter): " + ", ".join(f"{p} {v:.0f}" for p, v in r["repl"].items() if p in
                                             ("QB", "RB", "WR", "TE")) + ". " + fc.ATTRIBUTION)
    ros = vl.current_rosters(tables["roster_players"])
    rv = vl.roster_values(ros, vals, tables["players"], meta)
    rv.insert(0, "Team", rv.index.map(labels))
    st.dataframe(rv.rename(columns={"players": "Players", "valued_players": "Valued", "total_value": "Total value",
                                    "total_vor": "Value over replacement", "starter_value": "Best-lineup value",
                                    "rank_total": "Rank (value)", "rank_vor": "Rank (VOR)"}),
                 hide_index=True, use_container_width=True, height=table_height(len(rv)),
                 column_config={c: st.column_config.NumberColumn(format="%.0f")
                                for c in ["Total value", "Value over replacement", "Best-lineup value"]})

    st.subheader("Trade analyzer")
    st.caption("Pick any players. Totals use FantasyCalc value; VOR subtracts this league's replacement level.")
    owner = ros.set_index("player_id").team_id
    pool = sorted(set(vals.player_id) | set(ros.player_id), key=lambda p: -float(
        vals.set_index("player_id").value.get(p, 0)))
    lab = {p: f"{name(p)} · {labels.get(owner.get(p), 'free agent')}" for p in pool}
    c1, c2 = st.columns(2)
    a = c1.multiselect("Side A gives", pool, format_func=lab.get, key="an_a")
    b = c2.multiselect("Side B gives", pool, format_func=lab.get, key="an_b")
    if a or b:
        res = vl.compare_sides(vals, a, b)
        m = st.columns(3)
        m[0].metric("Side A gives", f"{res['a_value']:.0f}", f"VOR {res['a_vor']:.0f}", delta_color="off")
        m[1].metric("Side B gives", f"{res['b_value']:.0f}", f"VOR {res['b_vor']:.0f}", delta_color="off")
        m[2].metric("Difference (A − B)", f"{res['diff']:+.0f}",
                    "even" if abs(res["diff"]) <= 0.1 * max(res["a_value"], res["b_value"], 1) else
                    ("A gives more" if res["diff"] > 0 else "B gives more"), delta_color="off")
        if res["unvalued"]:
            st.caption("No FantasyCalc value (counted as 0): " + ", ".join(name(p) for p in res["unvalued"]))


def finder_tab(r: dict, tables: dict, labels: dict, name, meta: dict, weeks: list[int]) -> None:
    if "values" not in r:
        st.info("FantasyCalc values unavailable.")
        return
    st.subheader("Trade finder")
    st.caption("1-for-1 swaps where both teams' best weekly lineup improves (points per game this season) and "
               "FantasyCalc values are close. Uses current rosters. Treat these as ideas, not verdicts.")
    c = st.columns(3)
    inv = {v: k for k, v in labels.items()}
    team = c[0].selectbox("Team", ["All teams"] + sorted(inv), key="finder_team")
    min_gain = c[1].number_input("Min gain per team (pts/week)", 0.0, 20.0, 0.5, 0.5)
    fairness = c[2].slider("Value tolerance", 0.05, 0.5, 0.2, 0.05, format="%.2f",
                           help="Max value gap as a share of the larger value")
    ros = vl.current_rosters(tables["roster_players"])
    ppg = vl.per_game(tables["player_points"], weeks)
    f = vl.trade_finder(ros, tables["players"], ppg, r["values"], meta, min_gain=min_gain, fairness=fairness,
                        team=None if team == "All teams" else inv[team])
    if f.empty:
        st.info("No mutually beneficial 1-for-1 swaps at these settings.")
        return
    ps = lu.positional_strength(tables["lineups"], tables["players"], weeks).set_index(["team_id", "position"])["rank"]
    pos = tables["players"].set_index("player_id").position
    f["Team A"] = f.team_a.map(labels)
    f["A gives"] = f.a_gives.map(name)
    f["Team B"] = f.team_b.map(labels)
    f["B gives"] = f.b_gives.map(name)
    f["A rank at incoming pos"] = [ps.get((a, pos.get(p)), None) for a, p in zip(f.team_a, f.b_gives)]
    f["B rank at incoming pos"] = [ps.get((b, pos.get(p)), None) for b, p in zip(f.team_b, f.a_gives)]
    st.dataframe(f[["Team A", "A gives", "Team B", "B gives", "a_gain", "b_gain", "a_gives_value", "b_gives_value",
                    "A rank at incoming pos", "B rank at incoming pos"]].head(50)
                 .rename(columns={"a_gain": "A gain/wk", "b_gain": "B gain/wk", "a_gives_value": "A gives value",
                                  "b_gives_value": "B gives value"}),
                 hide_index=True, use_container_width=True, height=table_height(min(len(f), 50)),
                 column_config={"A gain/wk": st.column_config.NumberColumn(format="%+.2f"),
                                "B gain/wk": st.column_config.NumberColumn(format="%+.2f")})
    st.caption("Rank at incoming position = that team's season positional-strength rank at the position it "
               "receives (Tier 2). A weak rank there is why the trade helps.")
