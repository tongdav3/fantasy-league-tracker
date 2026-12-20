"""Tier 3 page: how teams were built, draft, waivers/FAAB, trades, values, trade finder."""
from __future__ import annotations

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
from ui.tables import dataframe, my_team, team_index
from ui.common import P, chart, md_escape, table, table_height, team_labels, you_axis, you_opacity
from ui.errors import guarded, logger

SOURCES_ORDER = ["draft", "trade", "waiver", "free_agent", "commissioner", "other"]


def source_colors() -> dict:
    """Categorical slots 1-5 in fixed order (adjacent pairs validated), 'other' muted."""
    return dict(zip(SOURCES_ORDER, P.series[:5] + [P.muted]))


SOURCE_NAMES = {"draft": "Draft", "trade": "Trade", "waiver": "Waiver", "free_agent": "Free agent",
                "commissioner": "Commissioner", "other": "Other / unknown"}

METHOD = """
**Window.** Completed regular-season weeks.

**Waiver replacement baseline.** For each week and position: the average
projection (league scoring) of the 5 best-projected players at that position who were on no
roster that week. Projections of 0 aren't stored, so if fewer than 5 have a projection
(e.g. bye weeks), the rest count as 0.

**How each team was built.** Each starter's points are credited to the latest way that player
joined the team on or before that week: trade, waiver, free agent or commissioner move.
With no such add, if the team drafted him it's *draft*; otherwise *other* (keepers, pre-draft adds).

**Waiver value / FAAB.** For each waiver or free-agent add: the starting points the acquiring
team got from that player through the end of the regular season. If the player was dropped
and re-added, each add only gets credit for its own stretch. Points per dollar is shown only
for bids of $1 or more.

**Trade impact** (*a hindsight result, not a measure of trade skill*).
- **Window:** games played *after* the trade, through the last regular-season week.
  *Revised 2026-12-19:* in the trade week, a player's game counts only if it kicked off after
  the trade went through (NFL kickoff times). A baseline fill counts in the trade week only
  if the trade came before that week's first game.
- **Player value:** each player's total points over the window, started or not, even if later
  dropped or traded again. Weeks with no game count as 0.
  *Revised 2026-12-19:* **waiver floor.** Each player's points since the trade are compared with
  what a waiver pickup at his position would have scored over the same weeks (75% of the
  baseline), and the higher total counts: his manager would have dropped an injured or benched
  throw-in for a waiver player. When the waiver total is higher, his row shows the waiver
  pickup's points week by week. The comparison is over the whole window, not week by week.
- **Uneven trades:** the side receiving fewer players gets the waiver baseline each week for
  each missing player, at the position of an "extra" player on the larger side.
  *Revised 2026-12-19:* RB, WR and TE count as one interchangeable flex group, and every other
  position (QB, K, DEF) is its own group. Extras come only from groups where the larger side
  has more players. QB + WR for QB fills a WR (an even QB + WR vs QB + WR trade). 2 QB for 1 QB
  fills a QB. Within a group, the larger side's lowest scorers are the extras. **Fills count at
  75% of their projection**, because projections ignore
  the injuries and byes a real fill-in would suffer.
- **Picks and FAAB** are listed but not valued. Trades that moved no players aren't scored.

**Paper vs. reality.** Paper = FantasyCalc value of the players each side received.
FantasyCalc only serves *current* values, so past trades are graded on today's values
(approximate: those values already know how the season went). Each ingest now saves a dated
values snapshot, so future trades will be graded on the value from on or before the trade date.

**Replacement-level values.** FantasyCalc returns the same values for 12 and 16 teams, so the
tool sets its own replacement level. Starters per position = teams × (dedicated slots + flex
slots × the share of this league's flex starts that went to that position). The replacement
value is the value of the next player after those starters. Value over replacement = value − replacement, floored at 0.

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
    except Exception:  # noqa: BLE001 - values are optional
        logger.warning("FantasyCalc values unavailable for %s", league_key, exc_info=True)
        out["values_error"] = True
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
        st.warning("FantasyCalc values are unavailable right now, so the value features on this page are skipped.")
    tabs = st.tabs(["Trades", "Trade inspector", "Waivers & FAAB", "Team building", "Values", "Trade finder",
                    "Method"])
    with tabs[0], guarded("Trades & moves: Trades"):
        trades_tab(r, labels, name)
    with tabs[1], guarded("Trades & moves: Trade inspector"):
        inspector_tab(r, labels, name, weeks)
    with tabs[2], guarded("Trades & moves: Waivers & FAAB"):
        waivers_tab(r, labels, meta)
    with tabs[3], guarded("Trades & moves: Team building"):
        building_tab(r, labels)
    with tabs[4], guarded("Trades & moves: Values"):
        values_tab(r, tables, labels, name, meta)
    with tabs[5], guarded("Trades & moves: Trade finder"):
        finder_tab(r, tables, labels, name, meta, weeks)
    with tabs[6], guarded("Trades & moves: Method"):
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
    order_src = [SOURCE_NAMES[k] for k in source_colors() if k in set(s.source)]
    colors = [source_colors()[k] for k in source_colors() if k in set(s.source)]
    draft_share = s[s.source == "draft"].set_index("team").share
    order = draft_share.reindex(s.team.unique()).fillna(0).sort_values(ascending=False).index.tolist()
    bars = alt.Chart(s).mark_bar(height=16, stroke=P.surface, strokeWidth=2).encode(
        x=alt.X("share:Q", stack="normalize", title="Share of season starting points", axis=alt.Axis(format="%")),
        y=alt.Y("team:N", sort=order, title=None, axis=you_axis(labelLimit=180, labelOverlap=False)),
        color=alt.Color("Source:N", scale=alt.Scale(domain=order_src, range=colors),
                        legend=alt.Legend(title=None)),
        opacity=you_opacity(),
        order=alt.Order("source_order:Q"),
        tooltip=[alt.Tooltip("team:N", title="Team"), alt.Tooltip("Source:N"),
                 alt.Tooltip("points:Q", format=".1f", title="Starting points"),
                 alt.Tooltip("share:Q", format=".0%", title="Share")]).transform_calculate(
        source_order=f"indexof({order_src}, datum.Source)")
    st.altair_chart(chart(bars.properties(height=alt.Step(30))), use_container_width=True)
    st.caption("Sorted by draft share. Hover for points.")
    tv = s.pivot(index="team", columns="Source", values="points").reindex(index=order, columns=order_src).fillna(0)
    with st.expander("Table view (starting points)"):
        dataframe(tv.round(1), use_container_width=True, height=table_height(len(tv)))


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
    dataframe(bt[list(cols)].rename(columns=cols), hide_index=True, use_container_width=True,
                 height=table_height(len(bt)),
                 column_config={c: st.column_config.NumberColumn(format="%.1f")
                                for c in ["Starting pts from adds", "Best single add", "Pts from paid adds"]}
                 | {"Pts per $": st.column_config.NumberColumn(format="%.2f")})
    p = p.assign(type=p["type"].map(lambda x: SOURCE_NAMES.get(x, str(x).replace("_", " ").capitalize())))
    pc = ["week", "Team", "full_name", "position", "type", "waiver_bid", "weeks_started", "started_points",
          "rostered_points", "points_per_dollar"]
    ren = {"week": "Week", "full_name": "Player", "position": "Pos", "type": "Type", "waiver_bid": "Bid",
           "weeks_started": "Wks started", "started_points": "Starting pts", "rostered_points": "Pts while rostered",
           "points_per_dollar": "Pts per $"}
    nc = {c: st.column_config.NumberColumn(format="%.1f") for c in ["Starting pts", "Pts while rostered"]} \
        | {"Pts per $": st.column_config.NumberColumn(format="%.2f")}
    st.subheader("Best pickups")
    table(p.head(20).rename(columns=ren), "pickups", pin="Player",
          core=["Week", "Team", "Player", "Pos", "Type", "Bid", "Starting pts"],
          extra=["Wks started", "Pts while rostered", "Pts per $"], formats=nc, height=table_height(20))
    if meta.get("uses_faab"):
        paid = p[p.waiver_bid.fillna(0) >= 1]
        pc = ["week", "Team", "full_name", "waiver_bid", "started_points", "points_per_dollar"]  # half-width tables
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Best FAAB bids")
            st.caption("Most starting points per dollar.")
            dataframe(paid.nlargest(10, "points_per_dollar")[pc].rename(columns=ren), hide_index=True,
                         use_container_width=True, column_config=nc, height=table_height(10))
        with c2:
            st.subheader("Worst FAAB bids")
            st.caption("Biggest bids, fewest points per dollar.")
            worst = paid.assign(score=paid.points_per_dollar).sort_values(["score", "waiver_bid"],
                                                                          ascending=[True, False])
            worst = worst[worst.waiver_bid >= worst.waiver_bid.quantile(0.5)].head(10)
            dataframe(worst[pc].rename(columns=ren), hide_index=True, use_container_width=True,
                         column_config=nc, height=table_height(len(worst)))


TRADE_TABLE_COLS = ["transaction_id", "Week", "Team A", "A received", "Team B", "B received", "A value", "B value",
                    "Winner", "Margin", "A margin", "Note", "Picks/FAAB"]


WON_HELP = ("Trades that came out ahead or behind on points after the trade. Each trade counts once however big "
            "the margin, so a team can win more trades than it loses and still be down overall.")
NET_HELP = ("Every trade's margin added up: points received minus points given after each trade. One big loss can "
            "outweigh several small wins.")
TIED_HELP = ("Trades that came out level: the same points to 0.1, or no player on either side beat what a waiver "
             "pickup would have scored.")


def mine_first(t: pd.DataFrame, my_team: str) -> pd.DataFrame:
    """Only my_team's trades, with its side as Team A (and the margin from its side)."""
    t = t[(t["Team A"] == my_team) | (t["Team B"] == my_team)].copy()
    flip = t["Team B"] == my_team
    for a, b in (("Team A", "Team B"), ("A received", "B received"), ("A value", "B value"), ("A paper", "B paper")):
        if a in t and b in t:
            t.loc[flip, [a, b]] = t.loc[flip, [b, a]].to_numpy()
    t.loc[flip, "A margin"] = -pd.to_numeric(t.loc[flip, "A margin"], errors="coerce")
    return t


def my_margin(t: pd.DataFrame, my_team: str | None) -> pd.Series:
    """Each trade's margin from my_team's side (+ = it came out ahead); NaN where my_team isn't in the trade."""
    if t.empty or not my_team:
        return pd.Series(float("nan"), index=t.index)
    a = pd.to_numeric(t["A margin"], errors="coerce")
    return a.where(t["Team A"] == my_team, (-a).where(t["Team B"] == my_team))


def _trade_table(sides: pd.DataFrame, labels: dict, name) -> pd.DataFrame:
    """One row per two-team trade. Trades with one side (ESPN sent no players) or three sides are left out,
    so the table can be empty; it keeps its columns either way."""
    rows = []
    for tid, g in sides.groupby("transaction_id", sort=False):
        if len(g) != 2:
            continue
        a, b = g.iloc[0], g.iloc[1]
        if "picks/FAAB only" in str(a.note):
            got = lambda s: ", ".join([*s.picks_received, *([f"${s.faab_received:g} FAAB"] if s.faab_received else [])])
            rows.append({"transaction_id": tid, "Week": a.week, "Team A": labels.get(a.team_id), "A received": got(a),
                         "Team B": labels.get(b.team_id), "B received": got(b), "A value": None, "B value": None,
                         "Winner": "Picks or FAAB only: not scored", "Margin": float("nan"), "A margin": float("nan"),
                         "Note": a.note, "Picks/FAAB": ""})
            continue
        row = {"transaction_id": tid, "Week": a.week,
               "Team A": labels.get(a.team_id), "A received": ", ".join(name(p) for p in a.players) or "—",
               "Team B": labels.get(b.team_id), "B received": ", ".join(name(p) for p in b.players) or "—",
               "A value": a.value, "B value": b.value,
               "Winner": "Tie" if bool(a.get("tie", False)) else (
                   labels.get(a.team_id) if a.won else (labels.get(b.team_id) if b.won else "—")),
               "Margin": abs(a.margin) if (a.won or b.won) else 0.0,
               "A margin": 0.0 if bool(a.get("tie", False)) else a.margin, "Note": a.note,
               "Picks/FAAB": "; ".join(x for x in [
                   f"A: {', '.join(a.picks_received)}" if a.picks_received else "",
                   f"B: {', '.join(b.picks_received)}" if b.picks_received else "",
                   f"A: ${a.faab_received:g}" if a.faab_received else "",
                   f"B: ${b.faab_received:g}" if b.faab_received else ""] if x)}
        if "paper_value" in g:
            row |= {"A paper": a.paper_value, "B paper": b.paper_value,
                    "Paper winner": labels.get(a.team_id) if a.paper_won else (
                        labels.get(b.team_id) if b.paper_won else "—"),
                    "Agree?": "" if a.note else ("—" if bool(a.get("tie", False)) else (
                        "Yes" if (a.won and a.paper_won) or (b.won and b.paper_won) else "No"))}
        rows.append(row)
    return pd.DataFrame(rows, columns=None if rows else TRADE_TABLE_COLS)


def trades_tab(r: dict, labels: dict, name) -> None:
    sides = r["sides"]
    if sides is None or len(sides) == 0:
        st.info("No completed trades.")
        return
    st.subheader("Trade impact (hindsight)")
    st.caption("Points each side's players scored from the trade week to the end of the regular season, plus "
               "waiver-baseline fills for empty slots, and a waiver floor for players who scored below it. This is a "
               "hindsight result, not a measure of trade skill.")
    t = _trade_table(sides, labels, name)
    if t.empty:
        st.info("No two-team trades yet. Trades between three or more teams, and trades ESPN sent without "
                "their players, aren't shown here.")
        return
    scored = t[t.Note == ""]
    if "Agree?" in t:
        decided = scored[scored["Agree?"] != "—"]          # a tie has no winner to agree with
        agree = (decided["Agree?"] == "Yes").sum()
        st.caption(f"Paper vs. reality: FantasyCalc's value favorite also won on points in {agree} of "
                   f"{len(decided)} scored trades with a winner. Basis: {sides.value_basis.iloc[0]}.")
    mine = my_team()
    only_mine = bool(mine) and st.checkbox("Only my trades", key="trades_mine",
                                           help=f"Show only {mine}'s trades, with {mine} on the left and the "
                                                f"margin from {mine}'s side.")
    if only_mine:
        # Your margin only here, where every row is yours: Streamlit prints "None" in an empty number cell.
        t = mine_first(t, mine)
        t.insert(t.columns.get_loc("Winner") + 1, "Your margin", my_margin(t, mine))
    table(t, "trades", core=["Week", "Team A", "Team B", "Winner", "Your margin" if only_mine else "Margin"],
          bars=[] if only_mine else ["Margin"],
          extra=["A received", "B received", "Margin" if only_mine else "", "A value", "B value", "A paper", "B paper",
                 "Paper winner", "Agree?", "Picks/FAAB", "Note"],
          formats={c: st.column_config.NumberColumn(format="%.1f") for c in ["A value", "B value", "Margin"]}
          | {"Your margin": st.column_config.NumberColumn(format="%+.1f", help="How this trade came out for your "
                                                          "team: points received minus points given after it."),
             "Winner": st.column_config.TextColumn(width="medium")}
          | {c: st.column_config.NumberColumn(format="%.0f") for c in ["A paper", "B paper"]}
          | {"Week": st.column_config.NumberColumn(width="small"),
             "A received": st.column_config.TextColumn(width="medium"),
             "B received": st.column_config.TextColumn(width="medium")})
    st.caption("Use the Trade inspector tab to see any trade week by week.")


def inspector_tab(r: dict, labels: dict, name, weeks: list[int]) -> None:
    sides, det = r["sides"], r["detail"]
    if sides is None or len(sides) == 0 or det.empty:
        st.info("No scored trades.")
        return
    st.subheader("Net from trades")
    st.caption("Per team, over every scored trade: points received minus points given after each trade "
               "(with the waiver floor and empty-slot fills). Hindsight, not a measure of trade skill.")
    net = tr.net_by_team(sides)
    net.insert(0, "Team", net.team_id.map(labels))
    net = net.drop(columns="team_id").rename(columns={"trades": "Trades", "won": "Won", "lost": "Lost",
                                                      "tied": "Tied", "net": "Net points"})
    dataframe(net[["Team", "Net points", "Won", "Lost", "Tied"]], heat="Net points",   # trades = won + lost + tied
                 hide_index=True, use_container_width=True, height=table_height(len(net)),
                 column_config={"Net points": st.column_config.NumberColumn(format="%+.1f", help=NET_HELP),
                                "Won": st.column_config.NumberColumn(help=WON_HELP),
                                "Lost": st.column_config.NumberColumn(help=WON_HELP),
                                "Tied": st.column_config.NumberColumn(help=TIED_HELP)})
    st.subheader("Trade inspector")
    st.caption("Every number behind one trade's impact, so you can check it by hand.")
    t = _trade_table(sides, labels, name)
    t = t[t.Note == ""]
    if t.empty:
        st.info("No scored two-team trades to inspect.")
        return
    opts = {row.transaction_id: f"Week {row.Week}: {row['Team A']} ⇄ {row['Team B']} "
                                f"({row['A received'][:40]} / {row['B received'][:40]})" for _, row in t.iterrows()}
    mine = my_team()
    first_mine = next((i for i, row in enumerate(t.itertuples()) if mine in (row[t.columns.get_loc("Team A") + 1],
                                                                             row[t.columns.get_loc("Team B") + 1])), 0)
    tid = st.selectbox("Trade", list(opts), index=first_mine, format_func=opts.get, key="trade_pick")
    d = det[det.transaction_id == tid].copy()
    d["Team"] = d.team_id.map(labels)
    factor = config.Config().metrics.trade_fill_factor
    scored = d[d.kind == "player"].groupby("player_id").raw_points.sum() if "raw_points" in d else {}
    floored = d.get("floored", pd.Series(False, index=d.index)).fillna(False).astype(bool)
    d["Line"] = [(f"{name(p)} → waiver {pos} × {factor:g} (he scored {scored.get(p, 0):.1f})" if fl else name(p))
                 if k == "player" else f"Waiver baseline {pos} × {factor:g} (empty slot for {name(f)})"
                 for k, p, pos, f, fl in zip(d.kind, d.player_id, d.position,
                                             d.get("fill_for", [None] * len(d)), floored)]
    s = sides[sides.transaction_id == tid]
    cols = st.columns(len(s))
    for col, row in zip(cols, s.itertuples()):
        with col:
            verdict = "won" if row.won else ("lost" if any(s.won) else "tied")
            st.markdown(f"**{md_escape(labels.get(row.team_id))}** received · weeks {row.window} · **{verdict}**")
            piv = d[d.team_id == row.team_id].pivot_table(index="Line", columns="week", values="points",
                                                          aggfunc="sum", fill_value=0.0)
            piv.columns = [f"Wk {c}" for c in piv.columns]
            piv["Total"] = piv.sum(axis=1)
            piv.loc["Side total"] = piv.sum()
            dataframe(piv.round(2), use_container_width=True, height=table_height(len(piv)))
            fills = f" (includes empty-slot fills {row.baseline_points:.2f})" if row.baseline_points else ""
            st.caption(f"Side total **{row.value:.2f}**{fills} · margin {row.margin:+.2f}")
    pre = d[d.before_trade_points.notna() & (d.before_trade_points != 0)] if "before_trade_points" in d else d.iloc[0:0]
    if len(pre):
        st.caption("Not counted (game kicked off before the trade): " + "; ".join(
            f"{name(p)} week {w}: {v:.2f}" for p, w, v in zip(pre.player_id, pre.week, pre.before_trade_points)))
    b = r["baseline"]
    used = sorted({p for fs in s.fills for p in fs} | set(d[floored].position.dropna()))
    if used:
        with st.expander("Waiver baseline used (top-5 unrostered projections)"):
            bb = b[b.position.isin(used) & b.week.isin(weeks)][["week", "position", "baseline", "players"]].copy()
            bb["players"] = bb.players.apply(lambda ps: ", ".join(name(p) for p in ps))
            dataframe(bb.rename(columns={"week": "Week", "position": "Pos", "baseline": "Baseline",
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
    dataframe(rv.rename(columns={"players": "Players", "valued_players": "Valued", "total_value": "Total value",
                                    "total_vor": "Value over replacement", "starter_value": "Best-lineup value",
                                    "rank_total": "Rank (value)", "rank_vor": "Rank (over replacement)"}),
                 hide_index=True, use_container_width=True, height=table_height(len(rv)),
                 column_config={c: st.column_config.NumberColumn(format="%.0f")
                                for c in ["Total value", "Value over replacement", "Best-lineup value"]})

    st.subheader("Trade analyzer")
    st.caption("Pick a team for each side, then the players it gives. Totals use FantasyCalc value; value over "
               "replacement subtracts what a free-agent player at that position is worth in this league.")
    vmap = vals.set_index("player_id").value
    team_names = {labels.get(t, str(t)): t for t in sorted(ros.team_id.unique(), key=lambda t: labels.get(t, ""))}
    options = list(team_names) + ["Free agents"]
    n = st.session_state.setdefault("an_sides", 2)
    cols = st.columns(n)
    sides = []
    for i, col in enumerate(cols):
        with col:
            team = st.selectbox(f"Side {chr(65 + i)} team", options, index=min(i, len(options) - 1), key=f"an_team_{i}")
            ids = vl.team_players(ros, vals, team_names.get(team))
            sides.append(st.multiselect("Gives", ids, key=f"an_give_{i}",
                                        format_func=lambda p: f"{name(p)} ({float(vmap.get(p, 0)):.0f})"))
    add, _ = st.columns([1, 3])
    if n < 4 and add.button("Add another team", type="tertiary"):
        st.session_state["an_sides"] = n + 1
        st.rerun()
    if any(sides):
        res = vl.side_totals(vals, sides)
        m = st.columns(len(sides) + (1 if len(sides) == 2 else 0))
        for i, r_ in enumerate(res):
            m[i].metric(f"Side {chr(65 + i)} gives", f"{r_['value']:.0f}", f"{r_['vor']:.0f} over replacement",
                        delta_color="off", delta_arrow="off")
        if len(sides) == 2:
            diff = res[0]["value"] - res[1]["value"]
            m[2].metric("Difference (A − B)", f"{diff:+.0f}",
                        "even" if abs(diff) <= 0.1 * max(res[0]["value"], res[1]["value"], 1) else
                        ("A gives more" if diff > 0 else "B gives more"), delta_color="off", delta_arrow="off")
        else:
            total = sum(r_["value"] for r_ in res) or 1.0
            st.caption("Share of all value traded: " + ", ".join(
                f"Side {chr(65 + i)} {r_['value'] / total:.0%}" for i, r_ in enumerate(res)))
        unvalued = [p for r_ in res for p in r_["unvalued"]]
        if unvalued:
            st.caption("No FantasyCalc value (counted as 0): " + ", ".join(name(p) for p in unvalued))


def finder_tab(r: dict, tables: dict, labels: dict, name, meta: dict, weeks: list[int]) -> None:
    if "values" not in r:
        st.info("FantasyCalc values unavailable.")
        return
    st.subheader("Trade finder")
    st.caption("1-for-1 swaps where both teams' best weekly lineup improves (points per game this season) and "
               "FantasyCalc values are close. Uses current rosters. Treat these as ideas, not verdicts.")
    c = st.columns(3)
    inv = {v: k for k, v in labels.items()}
    opts = ["All teams"] + sorted(inv)
    team = c[0].selectbox("Team", opts, index=team_index(opts, my_team()), key="finder_team")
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
    table(f.head(50).rename(columns={"a_gain": "A gain/wk", "b_gain": "B gain/wk", "a_gives_value": "A gives value",
                                     "b_gives_value": "B gives value"}), "finder",
          core=["Team A", "A gives", "Team B", "B gives", "A gain/wk", "B gain/wk"],
          extra=["A gives value", "B gives value", "A rank at incoming pos", "B rank at incoming pos"],
          height=table_height(min(len(f), 50)),
          formats={"A gain/wk": st.column_config.NumberColumn(format="%+.2f"),
                   "B gain/wk": st.column_config.NumberColumn(format="%+.2f")})
    st.caption("Rank at incoming position = that team's season positional-strength rank at the position it "
               "receives (from Lineups › Positional strength). A weak rank there is why the trade helps.")
