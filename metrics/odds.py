"""Tier 4: playoff odds, championship odds and win probabilities.

Conventions (shown in the UI):
- Score model (spec): each team's weekly score ~ Normal(its mean, its SD) over
  the regular-season weeks played so far. With fewer than 3 games, the team's
  SD is replaced by the league-wide SD of those weeks. Weeks are independent.
- Playoff odds: Monte Carlo over the remaining regular-season schedule (real
  future pairings). Standings = wins (ties half; plus a game vs the weekly
  median if the league has one), then points for. Top ``playoff_teams`` make
  it. Divisions are ignored (warned when a league has them).
- Clinched / eliminated: guaranteed bounds from wins alone. Clinched = fewer
  than ``playoff_teams`` other teams can still reach this team's current wins;
  eliminated = at least ``playoff_teams`` teams already have more wins than
  this team can reach. Ties at the cut are treated as unresolved (points-for
  tiebreak unknown), so the bounds are conservative.
- Next-week scenarios: playoff odds conditional on winning or losing next
  week's game, read off the same simulations.
- Championship odds: the bracket is played out with the same score model
  (a multi-week round sums its weeks). Games already decided use the real
  result. The week currently in progress is simulated in full (partial
  scores are ignored).
- Win probability: Elo, P = 1 / (1 + 10^((R_opp - R) / 400)), shown next to the
  score model's P(score > opponent's score).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from metrics import team_scores as ts


# ----------------------------------------------------------------------------
# Score model
# ----------------------------------------------------------------------------
def team_distributions(matchups: pd.DataFrame, weeks: list[int], min_games: int = 3) -> pd.DataFrame:
    m = matchups[matchups.week.isin(weeks)]
    g = m.groupby("team_id").points
    out = pd.DataFrame({"mean": g.mean(), "sd": g.std(ddof=1), "games": g.size()})
    league_sd = float(m.points.std(ddof=1)) if len(m) > 1 else 20.0
    out["sd"] = np.where((out.games < min_games) | out.sd.isna(), league_sd, out.sd)
    return out


def _wins_pf(g: pd.DataFrame, median_game: bool) -> tuple[pd.Series, pd.Series]:
    played = g.dropna(subset=["opp_id"])
    w = played.result.map({"W": 1.0, "T": 0.5, "L": 0.0}).groupby(played.team_id).sum()
    if median_game and len(g):
        med = ts.weekly_median(g)
        w = w.add(med.med_result.map({"W": 1.0, "T": 0.5, "L": 0.0}).groupby(med.team_id).sum(), fill_value=0)
    return w, g.groupby("team_id").points.sum()


# ----------------------------------------------------------------------------
# Regular-season simulation
# ----------------------------------------------------------------------------
def simulate_season(matchups: pd.DataFrame, schedule: pd.DataFrame, meta: dict, through_week: int,
                    n_sims: int = 10000, seed: int = 0) -> dict:
    """Simulate the regular season from the state after ``through_week``."""
    reg_end = int(meta["regular_season_weeks"][1])
    teams = sorted(int(t) for t in pd.concat([schedule.team_id, matchups.team_id]).unique())
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    played_weeks = sorted(w for w in matchups[matchups.phase == "regular"].week.unique() if w <= through_week)
    g = ts.games(matchups, played_weeks)
    w0, pf0 = _wins_pf(g, meta.get("median_game", False))
    wins0 = np.array([w0.get(t, 0.0) for t in teams])
    pf0_ = np.array([pf0.get(t, 0.0) for t in teams])
    dist = team_distributions(matchups, played_weeks).reindex(teams)
    mu = dist["mean"].fillna(dist["mean"].mean()).to_numpy()
    sd = dist["sd"].fillna(dist["sd"].mean()).to_numpy()

    rem = schedule[(schedule.phase == "regular") & (schedule.week > through_week) & (schedule.week <= reg_end)]
    weeks_left = sorted(rem.week.unique())
    rng = np.random.default_rng(seed)
    wins = np.tile(wins0, (n_sims, 1))
    pf = np.tile(pf0_, (n_sims, 1))
    next_game_win = None
    for k, w in enumerate(weeks_left):
        scores = rng.normal(mu, sd, size=(n_sims, n))
        wk = rem[rem.week == w]
        playing = np.zeros(n, dtype=bool)
        week_wins = np.zeros((n_sims, n))
        for _, pair in wk.groupby("matchup_id"):
            ids = [idx[int(t)] for t in pair.team_id]
            if len(ids) != 2:
                continue
            a, b = ids
            playing[[a, b]] = True
            week_wins[:, a] += (scores[:, a] > scores[:, b]) + 0.5 * (scores[:, a] == scores[:, b])
            week_wins[:, b] += (scores[:, b] > scores[:, a]) + 0.5 * (scores[:, a] == scores[:, b])
        if meta.get("median_game"):
            med = np.median(scores[:, playing], axis=1, keepdims=True)
            week_wins[:, playing] += (scores[:, playing] > med) + 0.5 * (scores[:, playing] == med)
        if k == 0:
            next_game_win = week_wins.copy()
        wins += week_wins
        pf += scores * playing
    # rank: wins, then points for
    key = wins * 1e7 + pf
    order = np.argsort(-key, axis=1)
    seed_of = np.empty_like(order)
    seed_of[np.arange(n_sims)[:, None], order] = np.arange(1, n + 1)
    p_teams = int(meta.get("playoff_teams") or 0)
    made = seed_of <= p_teams
    out = pd.DataFrame({
        "team_id": teams, "wins_now": wins0, "pf_now": pf0_, "games_left": [
            int((rem.team_id == t).sum()) for t in teams],
        "mean": mu, "sd": sd, "exp_wins": wins.mean(axis=0),
        "p_playoffs": made.mean(axis=0), "p_top_seed": (seed_of == 1).mean(axis=0),
        "p_last": (seed_of == n).mean(axis=0),
    }).set_index("team_id")
    byes = (1 << max(p_teams - 1, 0).bit_length()) - p_teams if p_teams > 1 else 0
    if byes:
        out["p_bye"] = (seed_of <= byes).mean(axis=0)
    seed_dist = pd.DataFrame([(seed_of == s).mean(axis=0) for s in range(1, n + 1)],
                             index=range(1, n + 1), columns=teams).T
    return {"table": out, "seed_dist": seed_dist, "made": made, "next_game_win": next_game_win,
            "next_week": weeks_left[0] if weeks_left else None, "teams": teams, "byes": byes,
            "through_week": through_week, "n_sims": n_sims}


def odds_by_week(matchups: pd.DataFrame, schedule: pd.DataFrame, meta: dict, weeks: list[int],
                 n_sims: int = 3000, seed: int = 0) -> pd.DataFrame:
    """Playoff odds as they stood after each completed regular-season week."""
    rows = []
    for k in weeks:
        r = simulate_season(matchups, schedule, meta, k, n_sims=n_sims, seed=seed + k)
        rows += [{"week": k, "team_id": t, "p_playoffs": p} for t, p in r["table"].p_playoffs.items()]
    return pd.DataFrame(rows)


def clinch_status(table: pd.DataFrame, playoff_teams: int) -> pd.Series:
    """'clinched' / 'eliminated' / 'alive' from guaranteed win bounds."""
    w, left = table.wins_now, table.games_left
    if (left == 0).all():  # season over: standings are final
        rank = (w * 1e7 + table.pf_now).rank(ascending=False, method="first")
        return pd.Series(np.where(rank <= playoff_teams, "clinched", "eliminated"), index=table.index)
    out = {}
    for t in table.index:
        others = table.drop(t)
        can_reach = int(((others.wins_now + others.games_left) >= w[t]).sum())
        already_above = int((others.wins_now > w[t] + left[t]).sum())
        out[t] = "clinched" if can_reach < playoff_teams else (
            "eliminated" if already_above >= playoff_teams else "alive")
    return pd.Series(out)


def next_week_scenarios(sim: dict) -> pd.DataFrame:
    """P(playoffs | win next week) and P(playoffs | lose next week)."""
    if sim["next_game_win"] is None:
        return pd.DataFrame(columns=["p_if_win", "p_if_lose", "swing"])
    rows = {}
    for i, t in enumerate(sim["teams"]):
        won = sim["next_game_win"][:, i] >= 1  # head-to-head win (median win adds on top)
        made = sim["made"][:, i]
        rows[t] = {"p_if_win": made[won].mean() if won.any() else np.nan,
                   "p_if_lose": made[~won].mean() if (~won).any() else np.nan}
    out = pd.DataFrame.from_dict(rows, orient="index")
    out["swing"] = out.p_if_win - out.p_if_lose
    return out


# ----------------------------------------------------------------------------
# Championship odds
# ----------------------------------------------------------------------------
def _actual_result(matchups: pd.DataFrame, weeks: list[int], a: int, b: int) -> tuple[int, int] | None:
    m = matchups[matchups.week.isin(weeks) & matchups.team_id.isin([a, b])]
    if m.empty or set(m.team_id) != {a, b}:
        return None
    pts = m.groupby("team_id").points.sum()
    if pts[a] == pts[b]:
        return None
    return (a, b) if pts[a] > pts[b] else (b, a)


def _play_bracket(bracket: pd.DataFrame, matchups: pd.DataFrame, meta: dict, dist: pd.DataFrame,
                  n_sims: int, seed: int) -> dict:
    """Play out the bracket n_sims times. Per game: the two sides and the winner (team index arrays), whether the
    result is already known, and its weeks."""
    pws, rw = int(meta["playoff_week_start"]), int(meta.get("playoff_round_weeks") or 1)
    cur = meta.get("current_week")
    teams = sorted(dist.index)
    idx = {t: i for i, t in enumerate(teams)}
    mu = dist["mean"].reindex(teams).to_numpy() * rw
    sd = dist["sd"].reindex(teams).to_numpy() * math.sqrt(rw)
    rng = np.random.default_rng(seed)
    b = bracket.sort_values(["round", "game"])
    winner, loser = {}, {}   # game -> array (n_sims,) of team index
    sides, decided, game_weeks = {}, {}, {}
    title_game = b[b.place == 1].game.max() if (b.place == 1).any() else b.game.max()

    def slot(row, k):
        fixed = row[f"t{k}"]
        if pd.notna(fixed):
            return np.full(n_sims, idx.get(int(fixed), -1))
        src, gm = row[f"t{k}_from"], row[f"t{k}_from_game"]
        return (winner if src == "w" else loser)[int(gm)]

    for row in b.to_dict("records"):
        a, c = slot(row, 1), slot(row, 2)
        weeks = [pws + (int(row["round"]) - 1) * rw + i for i in range(rw)]
        done = cur is None or max(weeks) < cur
        w_arr = np.empty(n_sims, dtype=int)
        if pd.notna(row.get("winner")):   # platform recorded result
            w_arr[:] = idx[int(row["winner"])]
        elif done and (a == a[0]).all() and (c == c[0]).all() and a[0] >= 0 and c[0] >= 0:
            res = _actual_result(matchups, weeks, teams[a[0]], teams[c[0]])
            w_arr[:] = idx[res[0]] if res else -1
        else:
            w_arr[:] = -1
        undecided = w_arr < 0
        if undecided.any():
            sa = rng.normal(mu[a], sd[a])
            sc = rng.normal(mu[c], sd[c])
            w_arr = np.where(undecided, np.where(sa >= sc, a, c), w_arr)
        winner[row["game"]] = w_arr
        loser[row["game"]] = np.where(w_arr == a, c, a)
        sides[row["game"]], decided[row["game"]], game_weeks[row["game"]] = (a, c), not undecided.any(), weeks
    return {"teams": teams, "b": b, "winner": winner, "loser": loser, "sides": sides, "decided": decided,
            "weeks": game_weeks, "title_game": title_game}


def championship_odds(bracket: pd.DataFrame, matchups: pd.DataFrame, meta: dict, dist: pd.DataFrame,
                      n_sims: int = 10000, seed: int = 0) -> pd.DataFrame:
    """P(title), P(reach title game) per team by playing out the winners bracket."""
    if bracket is None or bracket.empty:
        return pd.DataFrame(columns=["p_title", "p_final"])
    sim = _play_bracket(bracket, matchups, meta, dist, n_sims, seed)
    teams, winner, loser, title_game = sim["teams"], sim["winner"], sim["loser"], sim["title_game"]
    final_w, final_l = winner[title_game], loser[title_game]
    out = pd.DataFrame({"p_title": [(final_w == i).mean() for i in range(len(teams))],
                        "p_final": [((final_w == i) | (final_l == i)).mean() for i in range(len(teams))]},
                       index=teams)
    return out[(out.p_final > 0) | out.index.isin(set(bracket.t1.dropna()) | set(bracket.t2.dropna()))]


def title_path(bracket: pd.DataFrame, matchups: pd.DataFrame, meta: dict, dist: pd.DataFrame, team_id,
               n_sims: int = 10000, seed: int = 0) -> list[dict]:
    """One team's possible games on the way to the title, in bracket order, from the same simulations as
    championship_odds. Per game: its weeks, whether it's the title game, whether the result is already known, the
    chance the team plays it, its chance to win it if it does, and who it would face there (each with the chance of
    meeting them, given the team plays). Games the team can no longer reach are left out."""
    if bracket is None or bracket.empty or team_id not in dist.index:
        return []
    sim = _play_bracket(bracket, matchups, meta, dist, n_sims, seed)
    teams, b, title_game = sim["teams"], sim["b"], sim["title_game"]
    me = teams.index(team_id)
    rows = {int(r["game"]): r for r in b.to_dict("records")}
    path, todo = set(), [int(title_game)]
    while todo:   # the title game and every winners'-side game that feeds it
        g = todo.pop()
        path.add(g)
        todo += [int(rows[g][f"t{k}_from_game"]) for k in (1, 2) if rows[g].get(f"t{k}_from") == "w"]
    title_round = int(rows[int(title_game)]["round"])
    out = []
    for g in sorted(path, key=lambda g: (int(rows[g]["round"]), g)):
        a, c = sim["sides"][g]
        here = (a == me) | (c == me)
        if not here.any():
            continue
        opp = np.where(a == me, c, a)[here]
        vals, counts = np.unique(opp[opp >= 0], return_counts=True)
        opponents = sorted(((teams[v], n / here.sum()) for v, n in zip(vals, counts)), key=lambda x: -x[1])
        out.append({"game": g, "round": int(rows[g]["round"]), "to_title": title_round - int(rows[g]["round"]),
                    "weeks": sim["weeks"][g], "title_game": g == int(title_game), "decided": sim["decided"][g],
                    "p_play": float(here.mean()), "p_win": float((sim["winner"][g][here] == me).mean()),
                    "opponents": opponents})
    return out


# ----------------------------------------------------------------------------
# Win probabilities
# ----------------------------------------------------------------------------
def upcoming_week(schedule: pd.DataFrame, matchups: pd.DataFrame, meta: dict) -> int | None:
    cur = meta.get("current_week")
    if cur is not None:
        return int(cur)
    future = sorted(set(schedule.week) - set(ts.completed_weeks(matchups, meta, include_playoffs=True)))
    return future[0] if future else None


def win_probabilities(schedule: pd.DataFrame, week: int, elo_now: pd.Series, dist: pd.DataFrame) -> pd.DataFrame:
    rows = []
    wk = schedule[schedule.week == week]
    for mid, pair in wk.groupby("matchup_id"):
        ids = [int(t) for t in pair.team_id]
        if len(ids) != 2:
            continue
        a, b = sorted(ids)
        ra, rb = float(elo_now.get(a, 1500)), float(elo_now.get(b, 1500))
        p_elo = ts.elo_win_prob(ra, rb)
        da, db = dist.loc[a] if a in dist.index else None, dist.loc[b] if b in dist.index else None
        p_score = np.nan
        if da is not None and db is not None:
            spread = math.sqrt(da["sd"] ** 2 + db["sd"] ** 2)
            diff = da["mean"] - db["mean"]
            p_score = (0.5 * (1 + math.erf(diff / spread / math.sqrt(2))) if spread > 0
                       else float(diff > 0) + 0.5 * float(diff == 0))
        rows.append({"week": week, "matchup_id": mid, "team_a": a, "team_b": b, "elo_a": ra, "elo_b": rb,
                     "p_a_elo": p_elo, "p_a_score": p_score,
                     "phase": pair.phase.iloc[0]})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Home: one matchup's win probability (pre-game and live)
# ----------------------------------------------------------------------------
def _normal_p(diff: float, spread: float) -> float:
    if spread <= 0:
        return 1.0 if diff > 0 else (0.0 if diff < 0 else 0.5)
    return 0.5 * (1 + math.erf(diff / spread / math.sqrt(2)))


def history_before(matchups: pd.DataFrame, week: int) -> pd.DataFrame:
    """Regular-season games played before `week` (the score model's evidence)."""
    m = matchups[matchups.week < week]
    return m[m.phase == "regular"] if "phase" in m else m


def pregame_win_prob(matchups: pd.DataFrame, team_a: int, team_b: int, week: int) -> float | None:
    """P(team_a outscores team_b) from each team's earlier scoring (the Odds page's score model).
    None when either team has no earlier game."""
    m = history_before(matchups, week)
    weeks = sorted(int(w) for w in m.week.unique())
    if not weeks:
        return None
    dist = team_distributions(m, weeks)
    if team_a not in dist.index or team_b not in dist.index:
        return None
    a, b = dist.loc[team_a], dist.loc[team_b]
    return _normal_p(float(a["mean"] - b["mean"]), math.sqrt(a["sd"] ** 2 + b["sd"] ** 2))


def live_win_prob(now_a: float, left_a: float, now_b: float, left_b: float,
                  sd_a: float, sd_b: float, frac_a: float, frac_b: float) -> float:
    """P(A wins) mid-week: expected finals = points so far + remaining starters' projections; each team's
    weekly spread shrinks with the share of its starters still to play (sd · √frac)."""
    spread = math.sqrt((sd_a * math.sqrt(max(frac_a, 0))) ** 2 + (sd_b * math.sqrt(max(frac_b, 0))) ** 2)
    return _normal_p((now_a + left_a) - (now_b + left_b), spread)
