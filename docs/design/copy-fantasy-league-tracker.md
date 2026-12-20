# FantasyEngine (formerly Fantasy League Tracker): copy for Home and the plain-language fixes

## Voice and Tone Framework

The site sounds like a sharp leaguemate who has run the numbers: direct, specific, and fair.

**Numbers first, then what they mean.**
- Lead with the figure the person can check against Sleeper or ESPN, then say what it means in one clause. Not a lecture, and no number without a meaning.
- Do: "You scored 152.7 in week 14: against every team you'd have gone 13–2." (the flip shows "3rd of 16 scores")
- Don't: "Your all-play win share for the period was 0.867."

**Results, never people.**
- Verdicts describe a score, a lineup, a pick or a trade. Copy never says what a manager is.
- Do: "Unlucky loss". "Your best lineup would have scored 131.4, enough to win."
- Don't: "Bad manager move". "You blew it".

**Honest about limits.**
- Hindsight is labelled as hindsight. Approximations say what they approximate. If something can't be done, say so and say what can.
- Do: "Trades (hindsight)". "Values are today's, not from the trade date."
- Don't: "Trade grade: F".

**Tone by context**

| Context | Tone | Example |
|---|---|---|
| Home matchup | Brief, factual, a little warm | "Lost by 15.0" |
| Verdicts | One or two words, no exclamation marks | "Unlucky loss", "Perfect" |
| Method tabs | Precise, complete, plain words before formulas | "All-play: each week, your score against every other team's." |
| Loading | Specific about what and how long | "Loading Yards of Fun (1 of 2). About 20 seconds." |
| Errors | What happened, then what to do. No blame, no codes | "We couldn't find a Sleeper user or league called 'davidtong' in 2026." |
| Empty states | Why it's empty, and when it won't be | "No trades yet this season. Completed trades appear here the day after they go through." |

## Terminology

| Term | What it means to the person | Don't use |
|---|---|---|
| All-play | Your weekly score against every other team's that week, not just your opponent's. | "Expected record" (without saying all-play) |
| Luck | Wins you got minus the wins your scores earned against everyone (all-play). | "Fortune", "variance" |
| Unlucky loss | A loss in a week you outscored at least half the league. | "Bad beat" |
| Lucky win | A win in a week you outscored fewer than half the league. | "Stolen win" |
| Best possible lineup | The highest-scoring legal lineup from your roster that week, in hindsight. | "Optimal", "optimum", "spec greedy" |
| Points left on the bench | Best possible lineup minus what your starters scored. | "Regret", "bench_left" |
| Par | The points of the player who finished at the rank a pick was drafted at (e.g. the RB7 finisher for the 7th RB taken). | "VOP" on screen |
| Points above replacement | A player's points minus what a freely available player at his position scored. | "PAR" on its own |
| Value over replacement | A player's trade value minus the value of a freely available player at his position. | "VOR" on its own |
| Hindsight | Judged with results nobody had at the time of the decision. | "Grade", "skill" |
| Spread | How much a team's weekly score moves around (standard deviation, in points). | "SD" on its own |
| Top-quarter week | A week in which you outscored at least 75% of the league. | "Boom" (clashes with draft verdicts) |
| Bottom-quarter week | A week in which you outscored at most 25% of the league. | "Bust" (reserved for draft picks) |
| Elo rating | A chess-style rating built from wins and losses only. 1500 is average. | "Elo" alone in column heads |
| League ID | The number that identifies a league on its platform. | "league_id", "id" |
| Data from | When the site last pulled this league from Sleeper or ESPN. | "Ingested", "data pulled" |

## Copy Deck

Strings marked ⟨x⟩ fill from data. Strings marked † run long in translation (more than 30% expansion in German); leave room.

### Home: no league open

| Element | Copy |
|---|---|
| Heading | FantasyEngine (on a solo board, with "Season" and the season in split-flap tiles) |
| Intro | See how your fantasy team is really doing: luck, lineup choices, trades, draft and playoff odds, for any Sleeper league or public ESPN league. † |
| Form heading | Open your league |
| Platform label | Platform |
| League field label (Sleeper) | Sleeper username or league ID |
| League field label (ESPN) | ESPN league ID |
| League field placeholder (Sleeper) | e.g. davidt0ng |
| League field hint (ESPN) | The number after leagueId= in your league's web address. |
| Season label | Season |
| Button | Open league |
| Button hint | The first pull takes about 20 seconds for Sleeper, a minute for ESPN. |
| Privacy heading | Privacy |
| Privacy points | Only leagues you open in this browser are listed. Other visitors never see your list. · Your leagues are saved in this page's address. Bookmark it to come back; nothing about you is stored on the server. · League data is public on Sleeper and in public ESPN leagues. |

### Home: league open, no team chosen

| Element | Copy |
|---|---|
| Heading | ⟨League name⟩ |
| Caption | ⟨Platform⟩ · ⟨season⟩ · ⟨n⟩ teams · data from ⟨today, 3:13 AM⟩ |
| Card title | Which team is yours? |
| Card body | Home shows your team's matchup each week. Pick yours; you can change it any time in the sidebar. |
| Picker label | Your team |
| Picker empty option | Choose your team |
| Button | Show my team |
| Pointer line | To compare all ⟨n⟩ teams, open Scores & luck. |

### Home: your matchup

| Element | State | Copy |
|---|---|---|
| Heading | any | Week ⟨n⟩ matchup |
| Heading | playoff week | Week ⟨n⟩ · winners bracket / placement game / consolation (Week ⟨n⟩ · playoffs if unknown) |
| Caption | final | ⟨League⟩ · final scores · data from ⟨time⟩ |
| Caption | in progress | ⟨League⟩ · games still being played · data from ⟨time⟩ |
| Week picker label | any | Week |
| Week option | latest | Week ⟨n⟩ (latest) |
| Scoreboard team sub-line | your side | ⟨W–L⟩ · you |
| Scoreboard status | final | Final |
| Scoreboard status | in progress | In progress |
| Scoreboard result | won | Won by ⟨margin⟩ |
| Scoreboard result | lost | Lost by ⟨margin⟩ |
| Scoreboard result | tie | Tied |
| Scoreboard result | in progress, ahead | Leading by ⟨margin⟩ |
| Scoreboard result | in progress, behind | Trailing by ⟨margin⟩ |
| Bye | no game this week | ⟨Team⟩ has no game in week ⟨n⟩. Pick another week to see a matchup. |
| Luck row label | any | Luck |
| Luck verdict | won, beat at least half the league | Expected win |
| Luck verdict | won, beat fewer than half | Lucky win |
| Luck verdict | lost, beat at least half | Unlucky loss |
| Luck verdict | lost, beat fewer than half | Expected loss |
| Luck verdict | in progress | Not final |
| Luck line | final | You scored ⟨score⟩ in week ⟨n⟩: against every team you'd have gone ⟨W–L⟩. |
| Luck flip (back) | final | ⟨rank⟩ of ⟨N⟩ scores · Best of ⟨N⟩ scores |
| Luck line | in progress | Luck is judged once every game this week is final. |
| Luck link | any | More in Scores & luck |
| Lineup row label | any | Lineup |
| Lineup verdict | nothing left on the bench | Perfect |
| Lineup verdict | best lineup would have won the loss | Cost you the win |
| Lineup verdict | best lineup would have tied | Cost you a tie |
| Lineup verdict | points left, result unchanged | No cost |
| Lineup line | perfect | You started your best possible lineup. |
| Lineup line | cost you the win | Your best possible lineup would have scored ⟨opt⟩, enough to beat ⟨opponent⟩'s ⟨opp pts⟩. |
| Lineup line | no cost | Your best possible lineup would have scored ⟨opt⟩, not enough to change the result. |
| Lineup flip (back) | final | ⟨x⟩ on the bench |
| Lineup line | in progress | The lineup check runs once every game this week is final. |
| Lineup link | any | More in Lineups |
| Lineup table heads | any | ⟨your team⟩ · Pts · Slot · Pts · ⟨opponent⟩ |
| Lineup table total | any | Starters |
| Empty slot | starter missing | Empty slot |
| Bench heading | any | Your bench |
| Bench marker | bench player outscored a starter | Scored ⟨x⟩ more than ⟨starter⟩ |
| Phone bench button | any | Your bench |
| Season strip heading | any | Season so far |
| Season strip key | any flagged week | lucky win · unlucky loss (only those present) |
| Season strip detail | per week | Week ⟨n⟩ · Won/Lost ⟨score⟩–⟨opp score⟩ vs ⟨opponent⟩ · Lucky win / Unlucky loss / Playoffs |
| Privacy expander | any | Privacy and your saved link |

### Home: reopening a bookmarked league

| Element | Copy |
|---|---|
| Title | Loading ⟨league⟩ (⟨i⟩ of ⟨n⟩) |
| Body | The server was asleep, so it's pulling your leagues again. This takes about 20 seconds for Sleeper and a minute for ESPN. † |

### Home and sidebar: states from the state inventory

| Trigger | Copy |
|---|---|
| Upcoming week status | Not started · first game ⟨day⟩ |
| Win chance, not started | Win chance: ⟨p⟩% |
| Win chance, in progress | Live win chance: ⟨p⟩% |
| Win chance, final | Win chance before kickoff: ⟨p⟩% |
| Upcoming week verdict | Not started |
| Upcoming week verdict line | Last week: ⟨verdict⟩. |
| Projected points column | Proj. |
| Stats not final | Final, stats may still change |
| Player yet to play | Yet to play |
| Player's game, before kickoff | ⟨pos⟩ · vs ⟨TEAM⟩ · Sun 1:00 PM (away: @ ⟨TEAM⟩; date-only schedule: the day alone). Replaces "Yet to play". |
| Player's game, after kickoff | ⟨pos⟩ · vs ⟨TEAM⟩ |
| Game time note (under the lineups, when any time shows) | Game times are US Eastern. |
| Injury tag (weeks not over yet; screen readers hear the word) | Q Questionable · D Doubtful · O Out · IR Injured reserve · PUP PUP list · SUS Suspended · DTD Day-to-day · NA Not active |
| Player on NFL bye | Bye |
| Playoff week heading | Week ⟨n⟩ · playoffs |
| Consolation heading | Week ⟨n⟩ · consolation |
| Luck verdict, playoff week | Regular season only |
| Luck line, playoff week | Luck is judged on regular-season weeks, as on Scores & luck. |
| Playoff bye | Bye: through to week ⟨n+1⟩ |
| Eliminated | ⟨Team⟩'s season is over: no game in week ⟨n⟩. |
| Before week 1 | Your matchup appears here once week 1 starts. |
| Before week 1, draft done | Your draft is in: see it on Draft. |
| Shared link's team | Showing ⟨team⟩'s matchup. Not your team? · Change team |
| Stale team in link | The team in this link isn't in ⟨league⟩ ⟨season⟩. |
| League failed to reload (sidebar) | Couldn't reload |
| League failed to reload (page) | Couldn't reload ⟨league⟩: ⟨Platform⟩ didn't respond. It's still saved in this page's address. · Try again |
| Pull after 30 s | Taking longer than usual. ESPN can take up to two minutes the first time. |
| Pull after 120 s | ⟨Platform⟩ hasn't answered after two minutes. · Try again |
| Settings changed | Your settings: ⟨changed settings⟩ · Reset settings |
| League forgotten | Removed ⟨league⟩ from this page. · Undo |
| Several Sleeper leagues | ⟨user⟩ is in ⟨n⟩ Sleeper leagues in ⟨season⟩. Which one? |
| Part of a page fails | Something went wrong showing this part of the page. The rest of the site still works. If it keeps happening, try reloading the page. |
| Trades tab, no two-team trades | No two-team trades yet. Trades between three or more teams, and trades ESPN sent without their players, aren't shown here. |

### Errors when opening a league

| Trigger | Copy |
|---|---|
| Sleeper name not found | We couldn't find a Sleeper user or league called "⟨input⟩" in ⟨season⟩. Check the spelling, or paste the league ID from your league's web address (sleeper.com/leagues/⟨ID⟩). |
| Sleeper user in several leagues | ⟨user⟩ is in ⟨n⟩ Sleeper leagues in ⟨season⟩. Enter the ID of the one you want: ⟨list: name · ID⟩ |
| Empty field | Enter a Sleeper username or league ID. |
| ESPN league not found | We couldn't find ESPN league ⟨ID⟩ for ⟨season⟩. Check the number after leagueId= in your league's web address, and the season. |
| ESPN league is private (public site) | ESPN league ⟨ID⟩ is private. This site can open public ESPN leagues only. A league manager can make it public in ESPN's league settings. |
| ESPN text instead of number | ESPN league IDs are numbers: copy the number after leagueId= in your league's web address. |
| ESPN season before 2018 | ESPN seasons before 2018 can't be opened here. Pick 2018 or later. |
| Platform not responding | ⟨Platform⟩ didn't respond. Your leagues are still saved in this page's address; try again in a minute. |

### Plain-language fixes on the other pages

| Page and place | Now | Becomes |
|---|---|---|
| Lineups, data caption | spec greedy matched the exact optimum in 140 of 140 | (removed from the caption; Method keeps: "Best possible lineups are checked with an exact solver.") |
| Scores & luck, Method, window | week 1 through the week before `playoff_week_start` | week 1 through the last regular-season week (week ⟨n⟩ in this league) |
| Scores & luck, headline metrics | Luckiest team · Unluckiest team | Luckiest team · Unluckiest team (unchanged) |
| Scores & luck, Consistency columns | PPG · SD · CV · Boom rate · Bust rate | Points per game · Spread (pts) · Spread ÷ average · Top-quarter weeks · Bottom-quarter weeks |
| Scores & luck, Consistency axis | Weekly SD (points) | Week-to-week spread (points) |
| Scores & luck, Power rankings | Elo · Elo rank | Elo rating · Elo rank, with column help "Chess-style rating from wins and losses. 1500 is average." |
| Scores & luck, Standings | PF · PA | PF · PA, with column help "Points for" and "Points against" |
| Sidebar, Settings | Elo K | Elo sensitivity, with help "How far one game moves a rating. Default 20." |
| Sidebar, Settings | Close-game margin (points) | Close game: decided by (points) or less |
| Draft, headline metric | Best draft (+/- par) | Best draft (points over par) |
| Draft, headline metric delta | R15 · +225 vs par | Round 15 · 225 points over par |
| Draft, best-available columns | ADP | ADP, with column help "Average draft position before the season" |
| Trades & moves, Values | Rank (VOR) | Rank (over replacement) |
| Trades & moves, Trade finder caption | VOR subtracts this league's replacement level. | Value over replacement subtracts what a free-agent player at that position is worth in this league. |
| Trades & moves, Trade finder metrics | VOR ⟨n⟩ | ⟨n⟩ over replacement |
| Trades & moves, trade table | a picks- or FAAB-only trade shown as blanks and 0.0 | Picks or FAAB only: not scored |
| Odds & history, Playoff odds columns | Wins · Left · Avg score · SD · Proj. wins · Playoffs · 1 seed | Wins · Games left · Avg score · Spread (pts) · Projected wins · Playoffs · 1 seed |
| Odds & history, Win probability columns | Elo A · A wins (Elo) · A wins (scores) | Elo rating A · A wins (by Elo) · A wins (by scores) |
| Odds & history, bracket caption | playoffs start week ⟨playoff_week_start⟩ | playoffs start in week ⟨n⟩ |
| Every page, data caption | data pulled 2026-12-19 03:13:08 | data from today, 3:13 AM |

### Added 2026-12-20 (visual review and feature ideas)

| Element | State | Copy |
|---|---|---|
| Browser tab | any | FantasyEngine |
| Dark-mode hint (sidebar) | any | Dark mode: ⋮ (top right) → Dark. |
| Row-select hint (Standings, Efficiency, Draft rankings) | any | Select a row (the box at its left) to spotlight that team in the chart. |
| Chart label on a spotlit team | another team selected | ⟨Team⟩ · ⟨figure⟩ (your own team stays "You · ⟨figure⟩") |
| Sparkline columns | any | Weekly scores · Elo by week · Odds by week |
| Championship odds section | team chosen | Your path to the title |
| Path line | this week, sure to play | **⟨Round⟩** (week ⟨n⟩): vs ⟨opponent⟩, ⟨p⟩ to win. |
| Path line | next round | **⟨Round⟩** (week ⟨n⟩): win and you play ⟨A (p)⟩ or ⟨B (p)⟩. |
| Path line | later round | **⟨Round⟩** (week ⟨n⟩): ⟨p⟩ to get there, most likely against ⟨A (p)⟩, ⟨B (p)⟩ or ⟨k⟩ others. |
| Path line | out | ⟨Team⟩ is out of the title race. |
| Path line | not in bracket | ⟨Team⟩ isn't in the winners bracket, so there's no path to the title. |
| Path caption | any | From the same simulations as the chart. Percents next to a team are the chance of meeting them, if you get there. A week still being played counts from season scores, not live ones. |
