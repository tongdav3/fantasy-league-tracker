## 2026-12-19 · Audience includes leaguemates arriving on a shared link
- Decided by: Intent (default)
- Why: The site is public, the privacy model supports sharing a league link, and the owner asked for design that works for people other than the builder.
- Rejected: Owner-only audience, because nothing in the deployment restricts viewers and the Home page invites any manager to open a league.
- Rests on: Conversation, 2026-12-19 (privacy and sharing requests); DEPLOY.md, Privacy section.

## 2026-12-19 · No analytics or visitor tracking
- Decided by: Intent (default)
- Why: The owner asked for more privacy than a shared default league; collecting visitor data would contradict that request.
- Rejected: Usage analytics to guide design, because the owner can describe their own use, and leaguemate use can be learned by asking them.
- Rests on: Conversation, 2026-12-19 ("I want more privacy than that").

## 2026-12-19 · Verdicts describe picks and results, never managers
- Decided by: Intent (default)
- Why: Labels such as Bust and Unluckiest appear next to real people's team names on a page their leaguemates can see; framing them as judgments of a person turns analytics into public shaming.
- Rejected: Manager-level grades ("worst drafter"), because a season of hindsight data does not measure skill, which the trade-impact spec already states.
- Rests on: Build prompt, trade impact section ("label it a hindsight result, not a measure of trade skill").

## 2026-12-19 · Weekly check under one minute without horizontal scrolling
- Decided by: Intent (default)
- Why: The owner named horizontally scrolling tables as the problem to fix and runs the tool weekly.
- Rejected: Data completeness on the first screen, because every column remains available behind "All columns".
- Rests on: Conversation, 2026-12-19 (tables that require horizontal scrolling).

## 2026-12-19 · Artifacts for this project
- Decided by: Intent (default)
- Why: Each follows from a context answer.
  - /evaluate: audit the live site against the success criteria. Called for by the owner's request to improve design, UI and navigation.
  - /articulate: rewrite metric names and method copy. Called for by leaguemates who meet all-play, par and points above replacement for the first time.
  - /transpose: phone layouts. Needed only if visits are mostly on a phone.
  - /fortify: cold-start, failed-pull and empty-league states. Called for by the server sleeping and the undocumented ESPN API.
- Rejected: /strategize and /investigate, because the problem and the users are already framed by the build prompt and the owner's own use.
- Rests on: context-fantasy-league-tracker.md.

## 2026-12-19 · Designed as public, used by the owner alone
- Decided by: Owner (grill-me)
- Why: The site is a learning project the owner uses alone, but it is built as if it were a public deployment, so newcomers are a design target.
- Rejected: Owner-only design (analyst copy, no onboarding), because practicing public-facing design is part of the learning goal.
- Rests on: Grill-me session, 2026-12-19 (Q1, Q5 clarification). Widens the earlier "Audience includes leaguemates" entry to managers of other leagues.

## 2026-12-19 · Laptop-first; no phone layouts
- Decided by: Owner (grill-me)
- Why: Visits are mostly on a laptop. Phone use only needs default columns that fit without sideways scrolling.
- Rejected: Phone-first layouts (intent:transpose), because the extra work serves a minority of visits.
- Rests on: Grill-me session, 2026-12-19 (Q2, Q9).

## 2026-12-19 · Harden existing metrics before adding new ones
- Decided by: Owner (grill-me)
- Why: Data and metrics are a learning focus alongside UI/UX; known gaps (ESPN trades and FAAB, multi-season history on real data, Sleeper reconciliation) come first.
- Rejected: Valuing FAAB in trades, and changing the Hit/Bust thresholds: both stay as defined.
- Rests on: Grill-me session, 2026-12-19 (Q4, Q5, Q7, Q8).

## 2026-12-19 · Step 3 audit run on a local copy of the live code
- Decided by: Claude (environment constraint)
- Why: The session's network does not reach the streamlit.app host. The local app ran the same commit as the live site, with the same two leagues.
- Not covered: the hosted server's sleep and cold-start timing, and the `public_mode` form (the local form also shows "Ignore cache lifetimes"). Read from code instead: reopening bookmarked leagues shows a pull spinner.
- Rests on: docs/design/evaluation-live-site.md.

## 2026-12-19 · Home becomes the weekly summary once a league is open
- Decided by: Owner (organize session)
- Why: The weekly check took four pages (evaluation, first major finding). The first page a returning visitor sees should answer all four weekly questions.
- Rejected: A seventh "This week" page, because the owner preferred not to add a nav item. A tab on Scores & luck, because the summary draws on four pages and would be hidden inside one.
- Rests on: docs/design/ia-weekly-summary.md, docs/design/evaluation-live-site.md.

## 2026-12-19 · Chosen team travels in the URL and is highlighted, not filtered
- Decided by: Intent (default)
- Why: The privacy model keeps visitor state out of the server, and detail pages exist for league-wide comparison.
- Rejected: Filtering detail pages to one team, because it hides the comparison those pages are for.
- Rests on: DEPLOY.md, Privacy section; docs/design/ia-weekly-summary.md.

## 2026-12-19 · Home summarizes one team, never the whole league
- Decided by: Owner (wireframe session)
- Why: Home answers "how is my team doing"; league-wide comparison is what the five detail pages are for.
- Rejected: A "Whole league" default on the team picker, because it made Home a second league overview.
- Rests on: docs/design/ia-weekly-summary.md. Replaces the "Whole league" default in that file.

## 2026-12-19 · Home's summary is a verdict checklist
- Decided by: Owner (wireframe session)
- Why: One row per weekly question, with a one-word verdict, a backing line and a link, makes the weekly check a single scan.
- Rejected (on docs/design/wireframes-weekly-summary-thumbnails.html): four number cards, because a number alone doesn't say good or bad; story of the week, because it's slower to scan; headline first, which the owner tried in full-page wireframes and dropped.
- Team and week: two plain pickers beside the heading (owner's choice).
- Rests on: docs/design/wireframes-weekly-summary.html.

## 2026-12-19 · Home is your weekly matchup, not a summary of every page
- Decided by: Owner (wireframe review)
- Why: The owner wants Home to open on the week's head-to-head: scoreboard, both starting lineups with player points, and the bench, as fantasy platforms' matchup screens do. Luck and lineup verdicts stay because the matchup answers them.
- Rejected: The verdict checklist with trades, playoffs and draft rows, because those questions belong to their own pages.
- Rests on: docs/design/wireframes-weekly-summary.html. Replaces the checklist entry above.

## 2026-12-19 · Home wireframes approved
- Decided by: Owner
- Why: The matchup structure is right. Visual polish (it "could be jazzed up") is deferred to the visual-direction step (frontend-design with dataviz), after wording, edge cases and accessibility.
- Rests on: docs/design/wireframes-weekly-summary.html.

## 2026-12-19 · Consistency "boom" and "bust" become top- and bottom-quarter weeks
- Decided by: Intent (default)
- Why: "Bust" is the draft verdict for a pick; the same word for a weekly score in Consistency gives one term two meanings on one site.
- Rejected: Keeping Boom/Bust with a tooltip, because the clash is in the label itself.
- Rests on: docs/design/copy-fantasy-league-tracker.md, Terminology.

## 2026-12-19 · Analyst terms kept: all-play, par, points above replacement, PF/PA, ADP, Elo
- Decided by: Owner (grill-me Q6), extended by Intent to the fantasy-standard abbreviations
- Why: The owner judged all-play, par and points above replacement self-explanatory. PF, PA and ADP are standard on Sleeper and ESPN, so they keep their names with column help. SD, CV, VOR and "Proj." are spelled out.
- Rests on: docs/design/copy-fantasy-league-tracker.md.

## 2026-12-19 · Weekly luck verdict cut-off is half the league
- Decided by: Owner
- Why: A loss is an Unlucky loss when your score beat at least half the other teams that week (all-play share ≥ 0.5); a win is a Lucky win when it beat fewer than half. Same basis as the all-play luck already shown.
- Rejected: A higher bar such as the top third, which would label fewer losses unlucky.
- Rests on: docs/design/copy-fantasy-league-tracker.md, Home luck verdicts.

## 2026-12-19 · A league that fails to reload stays in the URL
- Decided by: Intent (default)
- Why: Today a transient platform error drops the league from the URL, which is the visitor's only record of it (privacy model). The league now stays, marked "Couldn't reload", with Try again.
- Rests on: docs/design/states-fantasy-league-tracker.md; app.py restore_session.

## 2026-12-19 · Home's luck verdict covers regular-season weeks only
- Decided by: Intent (default)
- Why: Scores & luck excludes playoff weeks by default; Home follows the same window so the two never disagree.
- Rests on: docs/design/states-fantasy-league-tracker.md.

## 2026-12-19 · Between weeks, Home shows the upcoming matchup
- Decided by: Owner (fortify session)
- Why: Home is the live weekly view; once the platform moves to the next week, the coming matchup is the one to look at. Last week's verdicts stay one tap away on the Luck and Lineup rows.
- Rejected: Holding last week's final result until kickoff.
- Rests on: docs/design/states-fantasy-league-tracker.md.

## 2026-12-19 · One CSS rule for keyboard focus on the top navigation
- Decided by: Intent (default)
- Why: Streamlit 1.68's top-nav links show no focus indicator (WCAG 2.4.7). A CSS rule through st.html fixes it without JavaScript, which keeps within the "Streamlit components only, no custom JavaScript" constraint.
- Rejected: Leaving it, because keyboard users can't see which page link is focused.
- Rests on: docs/design/accessibility-fantasy-league-tracker.md.

## 2026-12-19 · Visual direction: minimal, Geist, off-white and slate
- Decided by: Owner (visual review)
- Why: The owner found the scoreboard-and-turf direction too football-coded and asked for minimalism, an off-white light theme and a blue-black dark theme.
- Rejected: Turf green, first-down yellow and Barlow Condensed (the first proposal, removed from static/fonts).
- Rests on: docs/design/visual-direction.md, docs/design/visual-home.html.

## 2026-12-19 · Consolation heading deferred
- Decided by: Claude (build)
- Why: The stored Sleeper data doesn't mark which playoff-week games are in the consolation bracket, so every playoff week reads "Week ⟨n⟩ · playoffs".
- Rests on: docs/superpowers/plans/2026-12-19-home-matchup.md, Review Focus.

## 2026-12-19 · /home still shows "Page not found"
- Decided by: Claude (build)
- Why: Streamlit serves the default page at / only; a /home request has no page to match. Fixing it needs either a second visible nav entry or a redirect, which belong with the site-wide fixes plan. The app never links to /home.
- Rests on: Task 5 check in the Home matchup plan.

## 2026-12-19 · Metrics hardened with tests; real-league checks wait for a suitable league
- Decided by: Owner (build without test leagues), Claude (scope)
- Why: Records, points for and against match both platforms exactly for every team, and Sleeper's scoring engine matches on all 3,757 checked player-weeks. tests/test_reconciliation.py checks both on the ingested leagues in data/ (git-ignored), so run it after each ingest; it is skipped in a fresh clone. The scoring check re-runs the current engine on the stored raw stats. ESPN trades, failed FAAB bids and multi-season history are tested on ESPN-shaped fixtures. A defensive fix: a transaction listed in more than one ESPN weekly feed is counted once, keeping its most final status (not observed in the real league's 691 transactions).
- Open: whether ESPN's and Sleeper's season records include playoff games. Re-run the records check after a week-16 ingest and note the answer. Leagues with a weekly median game are not compared (platform records include median results).
- Not done: checks on a real ESPN league with trades, and on a real league with linked earlier seasons. Neither the owner's stored leagues nor their username's earlier seasons have them; platforms aren't probed for other people's league IDs.
- Rests on: tests/test_reconciliation.py, tests/test_espn_adapter.py, tests/test_tier3.py, tests/test_tier4.py.

## 2026-12-19 · Site-wide CSS allowed; "Streamlit components only" dropped
- Decided by: Owner
- Why: The look barely changed because five of six pages are Streamlit's stock components. A site-wide stylesheet (through st.html) and custom HTML for key views give room for a real redesign, with Impeccable as the design tool.
- Kept: no custom JavaScript (Streamlit's st.html doesn't run it, and nothing needs it yet). Streamlit 1.68 stays pinned, because site-wide CSS targets its data-testid attributes, which can change between versions.
- Rests on: owner's request, 2026-12-19; replaces the "Streamlit components only" constraint in the context file and DEPLOY.md.

## 2026-12-19 · Home shows win probability: pre-game, then live
- Decided by: Owner
- Why: Before kickoff Home shows the scoring model's pre-game win probability; during games, a live estimate from points so far plus the remaining players' projections; after the game, the pre-game number as context.
- Rests on: owner's answer (Q1); the scoring model on Odds & history.

## 2026-12-19 · Draft "best available" needs ADP and the league to agree
- Decided by: Owner
- Why: A player is a reachable alternative only if his ADP is within half a round after the pick and, if this league drafted him, he went within one round after the pick. The old rule (ADP within a round) suggested Jordan Love (ADP 143) at pick 127 though the league took him at 201: hindsight, not a realistic option.
- Rests on: owner's answer (Q2). Changes the draft method; Method tab updated with it.

## 2026-12-19 · Biggest steals and busts weighted by round
- Decided by: Owner
- Why: Bust score = points below par × early-round weight (round 1 = 1, last round = 1/rounds); steal score = points above par × late-round weight (the reverse). "Biggest busts/steals" rank by these. Hit/Fair/Bust labels unchanged. A last-round flier (Tom Brady, pick 239) no longer ranks as a top bust.
- Rests on: owner's answer (Q3).

## 2026-12-19 · Trade impact: waiver floor for each traded player (locked definition changed)
- Decided by: Owner
- Why: A traded player who scores less, over his post-trade weeks, than 0.75 × the waiver baseline for his position over the same weeks is counted at that floor: the manager would have dropped him for a waiver pickup. Compared over the whole period, not week by week; same 0.75 factor as empty-slot fills.
- Rests on: owner's answer (Q4). Updates the locked trade-impact spec (fills at 0.75×, post-trade games only stay as they were).

## 2026-12-19 · "Power ratings" renamed "Power rankings"; trade analyzer picks by team
- Decided by: Owner
- Why: Tab label renamed. The trade analyzer gets a team picker per side that narrows the player list to that team, plus "Add another team" for multi-team trades.
- Rests on: owner's request, 2026-12-19.

## 2026-12-19 · Draft "best available": an undrafted player counts as taken after the last pick
- Decided by: Claude (review finding; owner can overrule)
- Why: The owner's rule says "if this league drafted him"; an undrafted player slipped through it. Bryce Young, undrafted in a 240-pick draft, was the suggested alternative at 67 picks (5 of the owner's). The league passed on him all draft, which is the hindsight the owner wanted out.
- Rests on: owner's Q2 answer and its stated intent; tests/test_draft.py::test_undrafted_counts_as_taken_after_the_last_pick.

## 2026-12-19 · Trade floor shown as one row per player; draft weights halved
- Decided by: Owner
- Why: A floored player is one row: the higher of his points or the waiver pickup's points over the same weeks, shown week by week (the pickup's weekly 0.75 × baseline), not his points plus a lump-sum top-up in the last week. Draft weights were too aggressive: weight = 0.5 + 0.5 × the plain round weight, so a last-round bust or a first-round steal counts about half rather than about 1/15.
- Rests on: owner's feedback with a screenshot of the Lloyd/Ferguson trade, 2026-12-19.

## 2026-12-19 · Draft +/- par measured above replacement; net from trades per team
- Decided by: Owner
- Why: Below the replacement level (the first non-starter at the position) every finish is waiver-level, so +/- par = max(points − replacement, 0) − max(par − replacement, 0). A drafted-WR70 who finished WR188 now shows 0 instead of −70.7, while a WR20 who finished WR30 keeps its −27.1. Hit/Fair/Bust labels (rank-based) are unchanged. The Trade inspector adds a per-team "Net from trades" table: trades, won, lost and net points (the sum of each trade's margin).
- Rests on: owner's question and answer, 2026-12-19.

## 2026-12-19 · Draft +/- par: grace zone for misses that scales with rank; cutoff at 0.75 × replacement
- Decided by: Owner
- Why: Measuring every miss from the exact par rank priced the gaps between the very top finishers too highly: Amon-Ra (WR1 → WR3) was −80 and 10th on the busts list, Chase (WR2 → WR4) a team's worst pick. A miss is now measured from the finisher at 1.5 × the drafted-as rank, rounded up (WR1 → WR2, WR4 → WR6); a finish between that and par is 0; gains still count from par. Points count above 0.75 × replacement instead of the full replacement level. On the owner's league: Amon-Ra −37 (19th), Chase −8, Jefferson −35 (21st), none a team's worst pick; Achane, Lamar Jackson and A.J. Brown stay the top three busts. Smoothing the par curve was tried and made the top gaps worse. Hit/Fair/Bust labels unchanged.
- Rests on: owner's feedback and answer, 2026-12-19; tests/test_draft.py.

## 2026-12-19 · Draft +/- par floor: twice the starter line (replaces 0.75 × replacement)
- Decided by: Owner
- Why: The floor was too high, so early picks that fell out of the starters entirely lost little. The floor is now the first finisher past twice the league's starter line at the position (in the owner's league: QB33, RB82, WR102, TE44), instead of 0.75 × the replacement level (about QB25, RB54, WR72, TE34). Pittman (WR41 → WR129, 24 pts) goes from −9 to −36. Noted to the owner: Warren (TE4 → TE14) vs Herbert (QB9 → QB21) doesn't move, because both scored above any floor; that gap is about Herbert falling out of the starters, still open.
- Rests on: owner's request and answer, 2026-12-19; tests/test_draft.py.

## 2026-12-19 · Home: injury tags and each player's game and kickoff
- Decided by: Owner
- Why: Each player on Home shows his injury status (Q, D, O, IR and so on, with the full word for screen readers) and his game (vs or @ the opponent) with the kickoff day and time in US Eastern until it starts. Injury tags show only for weeks not yet over: the platforms give today's status, which says nothing about a finished week. The schedule now stores opponent, home/away and whether the time is set; a league pulled before this shows kickoff times without the opponent until its next pull.
- Rests on: owner's request, 2026-12-19.

## 2026-12-19 · Departure board world replaces the Geist minimal look
- Decided by: Owner (direction, chosen over five alternates in two rounds of sketches; lineup columns centred; focal-board rule), Claude (build details, rulings in the redesign plan's ledger)
- Why: The earlier restyle barely changed the site. The owner wanted a bolder, more interactive pass that stays minimal and sleek, off-white in light and blue-black in dark, and not obviously football. Each page now has one dark board for its focal numbers (a team's headline on team-focused tabs, the league's on league tabs), a line colour per page (nav dot, current-page underline, tab bar), split-flap score tiles, and verdict cells that flip on hover, keyboard focus or tap to show the number behind them. Barlow replaces Geist, self-hosted. CSS and st.html only; no JavaScript.
- Kept: every metric and its definition; copy-deck wording; the privacy model; Streamlit 1.68 pinned (the site CSS pins the data-testid names it targets in ui/site.py).
- Rests on: .impeccable/surfaces/app-py.md (direction contract), docs/superpowers/plans/2026-12-19-departure-board-redesign.md, DESIGN.md.

## 2026-12-19 · Headline boards removed from the league pages; Home keeps its board
- Decided by: Owner
- Why: The dark headline board at the top of Scores & luck, Lineups, Draft, Trades & moves and Odds & history read as a banner and the pages looked better without it. Home's matchup board stays. The league pages keep the rest of the departure board world (line colours, nav, tabs, type, captions). The headline numbers those boards showed (luckiest team, most efficient manager, best draft and so on) are not shown separately any more; the same facts remain in each tab's chart and table.
- Rests on: owner's request after reviewing the screenshot tour, 2026-12-19; DESIGN.md "One Board Rule"; tests/test_app_smoke.py::test_league_pages_have_no_headline_board.

## 2026-12-20 · Tables: your team highlighted, signed numbers coloured, one heat column, bars on totals
- Decided by: Owner (chose option B of three prototypes on the Standings table), Claude (key column per table)
- Why: The many plain tables were hard to focus on. Every league-page table now tints the visitor's own row in the page's line colour, colours signed numbers blue or red, puts a heat scale on its one key column (luck, efficiency, +/- par, net points, playoff odds, Elo, top-quarter weeks, all-time luck) and a thin bar behind totals and shares. Streamlit draws tables on a canvas, so this uses a pandas Styler and ProgressColumn; values, sorting and search are unchanged. Colours follow the theme at render time (a mid-visit theme switch recolours tables on the next interaction).
- Rests on: owner's choice, 2026-12-20; ui/tables.py; tests/test_tables.py.

## 2026-12-20 · Errors: a friendly line for visitors, details in the app logs
- Decided by: Owner (hide tracebacks, show a generic message), Claude (per-tab scope and wording)
- Why: A failure on the public site showed every visitor a full Python traceback. Now each page and each tab of a league page runs inside a guard (ui/errors.py): if it fails, that page or tab shows "Something went wrong showing this part of the page. The rest of the site still works. If it keeps happening, try reloading the page." and the full exception is logged server-side (⋮ → Manage app → logs). One failing tab no longer takes down the page. Anything outside a guard is redacted by Streamlit (`client.showErrorDetails = "none"` in .streamlit/config.toml). "Reloading the page" rather than "the league" because reloading is an action every visitor knows; a reload re-pulls a league that has gone stale. Other messages that quoted raw error text (a stored league that won't load, FantasyCalc values unavailable, the owner's league refresh) now say what happened without it and log the details.
- Rejected: An error code or reference number for the visitor to quote, because the copy deck rules out codes and the owner reads the logs directly.
- Rests on: owner's request, 2026-12-20; DEPLOY.md, Problems; tests/test_errors.py.

## 2026-12-20 · Trade ties: display precision, and everyone at the waiver floor (locked definition changed)
- Decided by: Owner
- Why: A level trade (week 6, both sides 34.70) was scored as a win because the two totals differed by about 0.00000000000001. Sides are now compared at 0.01 points, so a margin that rounds to 0.0 is a tie. The owner also asked that a trade be a tie when every player in it did worse than the waiver wire: both managers would have replaced them all with waiver pickups, so a small gap that comes only from the positions' different waiver baselines doesn't decide it. A tie has no winner, margin 0, and counts as "Tied" in Net from trades (new column). On the owner's league this turns two of davidt0ng's five trades into ties (record 1–2–2, net −47.2).
- Also: an "Only my trades" checkbox keeps the chosen team's trades with its side on the left and adds "Your margin" (signed from that side; shown only there, because Streamlit prints "None" in an empty number cell); Won, Lost, Tied and Net points carry hover help explaining why wins and net can disagree.
- Rests on: owner's message, 2026-12-20; metrics/trades.py decide_winners; tests/test_tier3.py, tests/test_tier3_tables.py.

## 2026-12-20 · Steals unweighted; best and worst picks agree with the verdicts (locked definitions changed)
- Decided by: Owner
- Why: With steals weighted toward late rounds, a +30 steal in round 14 outranked a +50 pick in round 2, though a high-end starter is worth more than a late flex steal. Steal score is now points above par with no round weight; bust weighting (0.5 + 0.5 × the round's share) is unchanged. The fresh-user review found "Biggest busts" listing Fair picks and teams' "Worst pick" being a Fair pick while the team had Busts. Now Biggest busts lists only Bust picks and Biggest steals only Hit picks, each with a Verdict column; a team's or round's worst pick is its worst Bust and best pick its best Hit, falling back to any verdict only when there is none. The +/- par and Hit rate columns carry hover help explaining why they can disagree (the owner judged that disagreement fair).
- Rests on: owner's message, 2026-12-20; metrics/draft.py capital_scores, pick_by_verdict, biggest_busts, biggest_steals; tests/test_draft.py.

## 2026-12-20 · Pinned Team column stays faded (open for the owner)
- Decided by: Claude, pending the owner
- Why: The design review asked for the pinned Team column in full ink. Streamlit 1.68 draws every pinned dataframe column in its "faded" style, and a pandas Styler colour can't override it. Full-ink names would mean unpinning the column, which loses the sticky names when a wide table scrolls sideways on a phone. Kept pinned.
- Rests on: Streamlit's DataFrame bundle (pinned cells use style "faded"); checked in the browser.

## 2026-12-20 · Visual review: high, medium and low findings, and the four bigger ideas
- Decided by: Owner (implement all of them), Claude (how)
- What changed: page titles name the page and the caption names the league; section headings readable; dark board lifted off the page (board #172032, tile #222d42); heat left off the neutral middle, the lowest dark sequential step and any column with two or fewer values; one focus ring in the page colour; controls press 1px; quieter chrome (tabs, multiselect tags with each team's line colour, notices, forms, toolbar, board-style chart tooltips, link-style quiet buttons); viewer toolbar; phone nav in the line colours, no page icons, sidebar collapsed once a league is open, a title that scales; kickoff times never split; Perfect gets the solid front; flip backs add a number the sentence doesn't (so the luck and no-cost lines were reworded); split-flap favicon and full tab title; select a table row to spotlight that team in the chart; sparklines; a welcome screen on the board.
- Judgement calls: Playoff odds keeps five default columns, so Wins moved behind All columns to make room for Odds by week (Standings already shows records). The spotlight is offered where a table and a you-highlighting chart share a tab (Standings, Efficiency, Draft rankings); Trades and Playoff odds have no such chart. While building it, layered team bar charts were found listing teams A-Z (Vega-Lite drops sort="-x" across layers since the "You" label layer was added); they now pass an explicit order.
- Rests on: owner's message, 2026-12-20; design review artifact; tests/test_site_css.py, test_heat_and_dark.py, test_spotlight.py, test_charts.py.

## 2026-12-20 · Feature ideas: your path to the title, and the season strip
- Decided by: Owner (ideas 2 and 3), Claude (form)
- Why: Championship odds now says, for your team, this week's opponent and win chance, who you'd meet next if you win, and your chance of reaching the title game, all read from the same bracket simulations as the chart (so they add up to its numbers). Home gains a strip of the season's finished weeks under the board: W or L, with a yellow dot for a lucky win and a red one for an unlucky loss (Home's own weekly luck verdict), the week's score and opponent on hover or tap, and a ring on the week on show. The detail appears as a line under the strip rather than a bubble over a mark, so it never runs off a phone screen.
- Rests on: owner's message, 2026-12-20; metrics/odds.py title_path, metrics/matchup.py season_strip; tests/test_title_path.py, tests/test_matchup.py, tests/test_home_render.py.

## 2026-12-20 · Renamed to FantasyEngine; charts coloured like their tables; no grey fade while updating
- Decided by: Owner (a name like FantasyLife or FantasyEngine; charts with more pop; the greying page), Claude (FantasyEngine, how)
- Name: "Fantasy League Tracker" describes almost every fantasy app. The owner offered FantasyLife and FantasyEngine; "Fantasy Life" is an existing fantasy-football media brand, so FantasyEngine ("the site runs the numbers on your league"). The name is one constant, `config.APP_NAME`; the favicon's F tile still fits. Older design records keep the old name.
- Charts: lineup efficiency, scoring level vs volatility and championship odds were slate, and every chart dimmed other teams to 45%, which read as grey. Those three now use the tables' sequential blues on the same measure as the table's heat column (efficiency, top-quarter weeks, title chance), at full opacity with no dimming (dimming muddies a colour scale; your team keeps its outline, bold axis label and "You" label). Elsewhere other teams dim to 70% instead of 45%.
- Fade: Streamlit fades every element to 33% half a second into a rerun (any click, or a league page computing), which looked like the page greying out. Elements now stay at full strength, and a 3px bar in the page's colour runs along the top while the page updates.
- Rests on: owner's message, 2026-12-20; ui/site.css; ui/common.py heat_color; tests/test_site_css.py, tests/test_charts.py.
