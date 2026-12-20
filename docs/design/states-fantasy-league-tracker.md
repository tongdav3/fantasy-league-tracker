# Fantasy League Tracker: Home matchup and site-wide states

## State Inventory

Strings in quotes not found in `copy-fantasy-league-tracker.md` are added to its copy deck in the same change.

### Every page

| State | Where | What the person sees | What they can do | Recovery | Severity |
|---|---|---|---|---|---|
| A bookmarked league fails to reload | Opening a page whose URL holds several leagues, when one platform errors or times out | The leagues that loaded work as usual. The one that failed stays in the sidebar list, marked "Couldn't reload". Opening it shows: "Couldn't reload ⟨league⟩: ⟨Platform⟩ didn't respond. It's still saved in this page's address." with a Try again button. | Use the other leagues; retry this one; forget it on purpose | Try again re-pulls once. The league leaves the URL only when the person forgets it. Today the app drops it from the URL on any failure, which loses the bookmark. | Critical |
| Pull takes longer than expected | Any league pull, first open or reopen | 0–20 s: the loading notice from the copy deck. After 30 s it adds: "Taking longer than usual. ESPN can take up to two minutes the first time." After 120 s: "⟨Platform⟩ hasn't answered after two minutes." with Try again. | Wait, try again, or switch to another loaded league | Try again starts one new pull; a second pull for the same league never runs in parallel (the ingest lock already serialises them). | Major |
| Settings differ from defaults | Every league page | The data caption gains: "Your settings: close games ≤ ⟨x⟩ pts · Elo sensitivity ⟨k⟩ · playoffs included" (only the changed ones) and a Reset settings link. | Reset to defaults | Reset restores 10 pts, 20 and playoffs excluded. Settings are not saved in the URL, so a reload also resets them. | Major |
| League forgotten by mistake | Sidebar, "Forget this league on this device" | The league leaves the list. A notice in the sidebar: "Removed ⟨league⟩ from this page." with an Undo button. | Undo | Undo puts the league back in the list and the URL. The notice stays until the next league is opened or forgotten. | Major |
| Home opened at /home | Any link or bookmark to /home | Home, with no "Page not found" dialog | — | /home and / serve the same page. | Minor |
| Part of a page fails | Any page, or one tab of a league page, hits an unexpected error | In place of that page or tab: "Something went wrong showing this part of the page. The rest of the site still works. If it keeps happening, try reloading the page." Other tabs, the sidebar and the other pages work as usual. No traceback, error type or error text. | Use the other tabs and pages; reload | The full error goes to the app log (⋮ → Manage app). Anything that slips past is redacted by Streamlit (`client.showErrorDetails = "none"`). | Major |

### Home: choosing your team

| State | Where | What the person sees | What they can do | Recovery | Severity |
|---|---|---|---|---|---|
| Shared link carries someone else's team | A leaguemate opens the owner's link, which holds the owner's team | The owner's matchup, with the caption line: "Showing ⟨team⟩'s matchup. Not your team?" and a Change team link that opens the team picker. | Change team | The new choice replaces the team in this browser's URL only. | Major |
| Team in the URL no longer exists | A link from an earlier season, or a team ID that's not in this league | The "Which team is yours?" card, with the line: "The team in this link isn't in ⟨league⟩ ⟨season⟩." | Pick a team | The pick replaces the stale team in the URL. | Minor |
| League switched in the sidebar | The person changes League while on Home | The team chosen for that league, or the "Which team is yours?" card if none has been chosen for it. Each league keeps its own team. | Pick or keep | — | Minor |

### Home: the week and its matchup

| State | Where | What the person sees | What they can do | Recovery | Severity |
|---|---|---|---|---|---|
| Games over, stats not final | Week picker defaults to the latest week; the platform still marks it not final (both test leagues show week 14 this way) | Scoreboard status "Final, stats may still change" instead of "Final". Verdicts show as usual; the luck rank and bench marks use current stats. | — | Status switches to "Final" once the platform marks the week final. | Major |
| Upcoming week, not started | Between weeks: the platform's current week has matchups but no game has kicked off. Home defaults to this week (owner's choice). | Status "Not started · first game ⟨day⟩". Both lineups as set now, each player "Yet to play", with projected points in place of points where the platform has projections, labelled "Proj." in the column head. Luck and Lineup rows read "Not started" with the line "Last week: ⟨verdict⟩." linking to Week ⟨n−1⟩. | Pick last week to see its result | Becomes "In progress" at the first kickoff. | Major |
| Games in progress | Latest week, some players still to play | Status "In progress". Each player who hasn't played shows "Yet to play" instead of a score. Luck and Lineup verdicts read "Not final" with their in-progress lines. Result reads "Leading by" or "Trailing by". | Pick a completed week | Updates at the next data pull (refresh period). The caption's "data from ⟨time⟩" says how fresh it is. | Major |
| Player on bye or not playing | A starter whose NFL team has no game, or who played no snaps | "Bye" for an NFL bye week (from the NFL schedule); otherwise 0.0 with nothing added | — | — | Minor |
| Empty starting slot | A starter slot with no player | "Empty slot" with 0.0 | — | — | Minor |
| Playoff week | A week after the regular season | Heading "Week ⟨n⟩ · playoffs". The Luck row reads "Regular season only" with the line "Luck is judged on regular-season weeks, as on Scores & luck." The Lineup row works as usual. | — | — | Major |
| Consolation game | Sleeper pairs eliminated teams in a consolation bracket | Heading "Week ⟨n⟩ · consolation" | — | — | Minor |
| Playoff bye | ESPN shows a top seed in a one-team matchup | Scoreboard shows the team alone with "Bye: through to week ⟨n+1⟩". No lineup table for an opponent; your lineup and bench still show. | Pick another week | — | Major |
| Eliminated, no game | No matchup for this team in this week | "⟨Team⟩'s season is over: no game in week ⟨n⟩." with links to Week ⟨last game⟩ and to Odds & history. | Pick an earlier week | — | Minor |
| Regular-season bye | League schedule gives the team no game in a regular-season week | "⟨Team⟩ has no game in week ⟨n⟩. Pick another week to see a matchup." | Pick another week | — | Minor |
| Before week 1 | League pulled before any game is played | The card: "Your matchup appears here once week 1 starts." with the draft link if the draft is done: "Your draft is in: see it on Draft." | Open Draft | — | Major |
| Long team or player names | Scoreboard and lineup table | Names wrap to two lines in the table. The scoreboard wraps team names under the score; it never truncates. | — | — | Minor |

### Trades & moves

| State | Where | What the person sees | What they can do | Recovery | Severity |
|---|---|---|---|---|---|
| Picks or FAAB only | Trades table | The row lists what moved ("2027 round 2 pick", "$15 FAAB") and reads "Picks or FAAB only: not scored" in the Winner column, with no margin. | Open the trade inspector | — | Minor |

## Edge Case Catalog

| Scenario | What the design does now | Change | Severity |
|---|---|---|---|
| A Sleeper username belongs to several leagues | An error lists league IDs to type back in | Show the leagues as a picker under the form ("⟨user⟩ is in ⟨n⟩ Sleeper leagues in ⟨season⟩. Which one?"); picking one opens it. The copy deck's text-only error stays as the fallback. | Major |
| Two tabs with different leagues | Each tab's URL holds its own list | No change: the URL is the state, so tabs don't interfere. | — |
| Server restarts while the page is open | Next interaction re-pulls the league | Covered by "A bookmarked league fails to reload" and the long-pull rows. | — |
| ESPN changes its API | Pull fails with a technical error | Covered by the reload row's "didn't respond" message; the technical detail goes to logs, not the page. | — |
