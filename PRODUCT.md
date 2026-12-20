# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- The owner, a data analyst fluent in pandas and Power BI, checks the site weekly during the season (luck, lineup, trades, playoff odds) and runs a full season review at the end. Expects every number to reconcile with Sleeper.
- Leaguemates opening a shared link: managers in the same league who know fantasy football but not statistics. They look up their own team and leave.
- Managers of other leagues who enter their own Sleeper username or ESPN league ID, with no prior context, sometimes on a phone.
- In practice the owner is the only regular user; the site is built as if public.

## Product Purpose
Season analytics for Sleeper and public ESPN fantasy-football leagues: whether a team's record is luck or skill, how much its lineup choices cost, how its trades, waiver pickups and draft aged, and its playoff odds. Success: the owner answers a weekly question in under a minute without scrolling sideways, and a newcomer understands their own team's story without asking what a term means.

## Positioning
It reads a league's own data and judges it with the league's own scoring and lineup rules (best possible lineups solved exactly, trades valued on points scored after the trade, draft picks judged against where the league actually drafted), rather than generic rankings or projections.

## Operating Context
Opened from a bookmark once a week during the NFL season, mostly on a laptop; Home opens on the chosen team's weekly matchup. Leagues travel in the page address; nothing about a visitor is stored. A free Streamlit Community Cloud server that sleeps when idle; the first visit after sleep waits 20–60 seconds for a data pull.

## Capabilities and Constraints
- Streamlit 1.68 app (Python), pinned. Site-wide CSS through st.html and custom HTML for key views are allowed; no custom JavaScript.
- Pages: Home (weekly matchup), Scores & luck, Lineups, Draft, Trades & moves, Odds & history. Light and dark themes; the switch is in Streamlit's menu.
- Read-only against the public Sleeper, ESPN and FantasyCalc APIs. Sleeper's API is for non-commercial use; FantasyCalc values carry attribution. Private ESPN leagues aren't supported on the public site.
- Locked metric definitions live in README.md and docs/design/decisions.md; changing one needs the owner.
- Laptop-first; on a phone, default table columns must fit without sideways scrolling.

## Brand Commitments
- Name: FantasyEngine (renamed from Fantasy League Tracker on 2026-12-20; one constant, `config.APP_NAME`).
- Voice: numbers first, then what they mean; verdicts describe results, never people; honest about hindsight (docs/design/copy-fantasy-league-tracker.md).
- Terms kept as is: all-play, par, points above replacement, PF, PA, ADP, Elo.

## Evidence on Hand
- Real league data in data/ (git-ignored): a 16-team Sleeper league (Yards of Fun) and a 10-team public ESPN league, season 2026.
- Design history in docs/design/: evaluation, structure, wireframes, copy deck, state inventory, accessibility audit, visual direction, decision log.
- No testimonials, user research or usage analytics (none are collected, by design).

## Product Principles
- Correctness first: every number reconciles with the platform where the platform shows the same number.
- A metric's method is one tab away, in plain language.
- Privacy: no accounts, no tracking, no visitor's leagues listed for anyone else.
