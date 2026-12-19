# Fantasy League Tracker: structure with a weekly summary on Home

## Site Map / Navigation Structure

```
Home  (default page, served at / and /home)
├── No league open in this browser  → Welcome
│     ├── What the site does (one line)
│     ├── Open a league (the site's only open-a-league form in this state)
│     └── Privacy
└── A league is open  → Weekly summary for the chosen league, team and week
      ├── Week picker (defaults to the latest completed week)
      ├── Team picker (or "Whole league")
      ├── 1 Result and luck          → links to Scores & luck
      ├── 2 Lineup                   → links to Lineups
      ├── 3 Trades and moves         → links to Trades & moves
      ├── 4 Playoff odds             → links to Odds & history
      ├── Draft (season view only)   → links to Draft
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
- **The summary's four sections follow the four weekly questions in the context file's success criteria**, in that order: luck, lineup, trades, odds. Each section links to the page that holds its detail, so the five detail pages keep their roles and tabs.
- **The team picker is one setting shown in two places**: on Home, where it is used most, and in the sidebar, where it carries to every page. Changing it in either updates both.
- **The chosen team travels in the URL** next to the leagues (`t=` per league), so a bookmark reopens the same team, matching the privacy model of no server-side visitor state.
- **On the detail pages the chosen team is highlighted** in tables and charts. That's a highlight, not a filter: league-wide comparison is those pages' job.
- **"Whole league" is the team picker's default.** Without a chosen team, each section shows the week's league-wide headline (highest and lowest score, luckiest result, biggest bench miss, odds movers). A leaguemate on a shared link or a stranger gets a useful page before they choose anything.
- **Draft appears only once the season is over or the chosen week is the last completed week**, because the draft is a season-review question, and the live weekly view has priority (context file, Settled answers).

## Navigation Specification

- **Pattern:** global top navigation with six pages, unchanged in number and order, plus a dashboard on Home that drills down into the five detail pages.
- **Global:** the top bar lists Home, Scores & luck, Lineups, Draft, Trades & moves, Odds & history. The current page is marked. Labels are unchanged.
- **Local:** tabs within each detail page, unchanged. Home has no tabs. Its sections stack in the order above.
- **Context carried everywhere:** league, team and week. League and team live in the URL and the sidebar. The week applies only to Home; detail pages keep their own season windows.
- **States the wireframes must draw:**
  - Home with no league.
  - Home with a league and "Whole league".
  - Home with a team chosen.
  - Home after the regular season ends, with final odds and the Draft section.
  - Home while a league is still loading.
- **Small screens:** the top bar collapses into the sidebar (Streamlit's behaviour). The wireframes must show how a phone visitor reaches the detail pages from Home. The section links already provide a path.

## Labeling Guide

- **Page labels stay as they are.** "Home" keeps its name in both states. A label that changes with state would make the top bar move under a returning visitor.
- **Summary section headings are the weekly questions, worded as results**, not as metric names. For example "Did luck help or hurt?" rather than "All-play delta". Exact wording belongs to the articulate step.
- **Link labels name the destination page:** "More in Lineups", not "Details".
- **The team picker's empty choice is "Whole league"**, not "None" or "All".
- **New controls are named for what the person chooses:** "Week", "Your team", "League".

## Open Questions

- Should the summary's week picker also set the window on the detail pages, or stay a Home-only choice?
