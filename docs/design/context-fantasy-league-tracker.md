# Fantasy League Tracker: season analytics for Sleeper and ESPN leagues

## Users

The owner is the only real user for now: the site is a learning project. It is designed as if it were public, so every group below is a design target.

- **The league owner.** A data analyst fluent in pandas and Power BI who checks the site weekly during the season and runs a full season review at the end. Reads method notes and expects every number to reconcile with Sleeper. Needs correctness first, then speed: a weekly check should take under a minute.
- **Leaguemates opening a shared link.** Managers in the same league who did not build the tool and know fantasy football, not statistics. They arrive on a link to one league, look up their own team, and leave. Terms such as all-play, par and points above replacement are new to them.
- **Managers of other leagues.** Anyone who enters their own Sleeper username or ESPN league id. No prior context, sometimes on a phone.
- Conditions that change a design decision:
  - **Device.** Phone visits, where a 16-team table with eight columns does not fit.
  - **Cold start.** The first visit after the server sleeps waits 20–60 seconds for a data pull.
  - **League depth.** A 16-team league makes every table 16 rows deep and every heatmap 16 × 16 cells.
  - **Season phase.** Mid-season (live odds, next week's matchups) and post-season (review, draft retrospective).

## Product

- A Streamlit web app on Streamlit Community Cloud, deployed from a public GitHub repository. Read-only against the public Sleeper, ESPN and FantasyCalc APIs.
- Six pages: Home, Scores & luck, Lineups, Draft, Trades & moves, Odds & history. Light and dark themes.
- No accounts. A visitor's leagues travel in the page URL. One optional owner sign-in loads the owner's saved leagues.
- The server keeps a shared data cache and sleeps when idle; its disk is cleared on restart.

## Constraints

- **Interface.** Streamlit with a site-wide stylesheet and custom HTML where needed (owner, 2026-12-19); no custom JavaScript. The theme switch sits in Streamlit's own menu, and there is no browser storage beyond the URL.
- **Hosting.** Free tier: the app sleeps when idle, and memory and CPU are limited.
- **Data terms.**
  - Sleeper's API is for non-commercial use.
  - FantasyCalc values carry attribution.
  - The ESPN API is undocumented and can change without notice.
- **Leagues.** Private ESPN leagues cannot be offered on the public site, because they would need a person's login cookies.
- **Team.** One owner plus an AI agent. Every change ships by pushing to `main`.

## Ethical stance

- No analytics, tracking or visitor logging. Nothing about a visitor is stored on the server.
- A visitor sees only leagues opened in their own browser. No league is listed for anyone else.
- No engagement mechanics: no streaks, notifications, badges or prompts to come back.
- Verdict labels (Hit, Bust, Luckiest, Unluckiest) describe picks, weeks and results. Copy never characterizes a manager as a person.
- Hindsight metrics (trade impact, points missed, best available) are labeled as hindsight wherever they appear.
- Every metric has its method one tab away, in plain language.

## Success

- **The owner** answers a weekly question (am I lucky, was my lineup right, how did that trade age, what are my playoff odds) in under a minute, on any device, without scrolling sideways. Every number matches Sleeper where Sleeper shows the same number.
- **A leaguemate on a shared link** finds their own team's story without asking the owner what a term means.
- **Any manager** can open their own league from the Home page and understand the wait while the data loads.

## Settled answers (grill-me, 2026-12-19)

- **Audience.** The owner is the real user; the site is designed for all three groups above, newcomers included.
- **Device.** Laptop-first. On a phone, default table columns fit without sideways scrolling; there are no phone-specific layouts.
- **Season phase.** Both views stay; the live weekly view has priority on Home and in the order of design work.
- **Wording.** All-play, par and points above replacement keep their names. Obscure, advanced-sounding or lesser-known terms and acronyms get plain-language names or explanations.
- **FAAB inside trades.** Listed, not valued.
- **Draft verdicts.** Hit/Fair/Bust thresholds stay as defined in `metrics/draft.py`.
- **Learning focus.** Both UI/UX and data and metrics. Metrics work hardens what exists first (ESPN trades and FAAB on a real league, multi-season history on real data, reconciliation with Sleeper); new metrics are added only when clearly pertinent, each proposed to the owner first.

## Open questions

None.
