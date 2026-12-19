# Fantasy League Tracker: structure with a weekly summary on Home

## Site Map / Navigation Structure

```
Home  (default page, served at / and /home)
├── No league open in this browser  → Welcome
│     ├── What the site does (one line)
│     ├── Open a league (the site's only open-a-league form in this state)
│     └── Privacy
└── A league is open  → Your team's matchup for the chosen week
      ├── Team picker and week picker (week defaults to the latest week with games)
      ├── Scoreboard: both teams, both scores, result and margin
      ├── Luck verdict              → links to Scores & luck
      ├── Lineup verdict            → links to Lineups
      ├── Both starting lineups, slot by slot, with points
      ├── Your bench, with any player who'd have outscored a starter marked
      └── Privacy and your link (collapsed)
Scores & luck     (unchanged tabs)
Lineups           (unchanged tabs)
Draft             (unchanged tabs)
Trades & moves    (unchanged tabs)
Odds & history    (unchanged tabs)
Sidebar
├── League picker
├── Team picker            (the same choice as Home's; one setting, two places)
├── Open another league    (collapsed; the only form once a league is open)
├── Forget this league     (secondary, below the form)
├── Owner sign-in
└── Settings
```

Decisions, with reasons:

- **Home is the summary once a league is open.** The owner chose it in the organize session on 2026-12-19. The evaluation's first major finding is that the weekly check takes four pages; the first page a returning visitor sees now answers all four questions. Depends on: the league being loaded, which `restore_session` already does before any page renders.
- **The open-a-league form moves to the sidebar once a league is open.** Home does one job in each state, and the site shows one form at a time, which fixes the evaluation's duplicate-form finding.
- **Home shows your weekly matchup, plus only the luck and lineup verdicts (owner's choice, 2026-12-19).** Those are the two questions one matchup answers. Trades, playoff odds and draft stay on their own pages and are not summarized on Home.
- **The team picker is one setting shown in two places**: on Home, where it is used most, and in the sidebar, where it carries to every page. Changing it in either updates both.
- **The chosen team travels in the URL** next to the leagues (`t=` per league), so a bookmark reopens the same team, matching the privacy model of no server-side visitor state.
- **On the detail pages the chosen team is highlighted** in tables and charts. That's a highlight, not a filter: league-wide comparison is those pages' job.
- **Home is about one team only (owner's choice, 2026-12-19).** League-wide views are the detail pages' job. Until a team is chosen, the summary area is replaced by a team picker asking "Which team is yours?", so a newcomer's first action on a new league is picking their team.

## Navigation Specification

- **Pattern:** global top navigation with six pages, unchanged in number and order, plus a dashboard on Home that drills down into the five detail pages.
- **Global:** the top bar lists Home, Scores & luck, Lineups, Draft, Trades & moves, Odds & history. The current page is marked. Labels are unchanged.
- **Local:** tabs within each detail page, unchanged. Home has no tabs. Its sections stack in the order above.
- **Context carried everywhere:** league, team and week. League and team live in the URL and the sidebar. The week applies only to Home (owner's choice, 2026-12-19); detail pages keep their own season windows.
- **States the wireframes must draw:**
  - Home with no league.
  - Home with a league open and no team chosen yet.
  - Home with a team chosen (the matchup).
  - Home mid-week, with live scores ("In progress").
  - Home while a league is still loading.
- **Small screens:** the top bar collapses into the sidebar (Streamlit's behaviour). The wireframes must show how a phone visitor reaches the detail pages from Home. The section links already provide a path.

## Labeling Guide

- **Page labels stay as they are.** "Home" keeps its name in both states. A label that changes with state would make the top bar move under a returning visitor.
- **Verdict rows are named for the question** (Luck, Lineup), and the verdict is a result ("Unlucky loss", "Perfect"), not a metric name. Exact wording belongs to the articulate step.
- **Link labels name the destination page:** "More in Lineups", not "Details".
- **The team picker has no empty choice once a team is set**; before that it reads "Which team is yours?".
- **New controls are named for what the person chooses:** "Week", "Your team", "League".
