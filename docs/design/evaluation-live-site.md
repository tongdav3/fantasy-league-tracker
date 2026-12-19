# Fantasy League Tracker: all six pages, light and dark, laptop and phone

## Anti-Pattern Verdict
Clean. No deceptive, urgency, engagement or consent patterns. Verdicts label picks and results, not managers, and hindsight metrics carry the hindsight label.

## Priority Issues

### Major (significant friction, potential user harm)

**The weekly check is spread across four pages, with no "my team" anchor**
- **What happens:** The four weekly questions (luck, lineup, trade, playoff odds) live on Scores & luck, Lineups, Trades & moves and Odds & history. Each opens on a league-wide season summary. Nowhere can you mark your own team, so it has to be found again in a 10- or 16-row list on every page.
- **Why it matters:** The owner's under-a-minute weekly check takes four page loads and four scans, and a leaguemate on a shared link has no "my team's story" to land on.
- **Breaks:** flexibility and efficiency of use; recognition rather than recall.
- **Change:** Give each league a weekly summary that leads with the latest week and answers the four questions for one chosen team, with links into the detail pages. The chosen team is carried in the URL like the leagues are.

**Visible copy uses code names and unexplained statistics**
- **What happens:** Visitors see internal names and unexplained stats:
  - Lineups caption: "spec greedy matched the exact optimum in 140 of 140".
  - Scores Method tab: "playoff_week_start".
  - Bad-id error: "is not a Sleeper league_id".
  - Unexplained abbreviations: "VOR" (Trade finder), "SD" (Consistency), "Elo K" (Settings), "Proj. wins" (Odds) and "R15 · +225 vs par" (Draft).
- **Why it matters:** A newcomer, now an explicit design target, meets developer vocabulary at the points where they need to trust a number. All-play, par and points above replacement are fine as they are; these other terms are not.
- **Breaks:** match between system and real world.
- **Change:** Replace code names with plain words, spell out or explain each lesser-known abbreviation where it appears, and keep the solver detail in the Method tab only.

### Minor (degraded experience, recoverable)

**On a phone, the page list is hidden and the league title fills the first screen**
- **What happens:** At 390 px the top navigation collapses into the hidden sidebar behind a `>>` icon. The league name wraps to three lines of 40 px type. Tab rows run off-screen behind a small chevron.
- **Why it matters:** On a phone, the six pages are invisible until the sidebar is opened, and every page starts with a screen of title before any number.
- **Breaks:** visibility of system status; aesthetic and minimalist design.
- **Change:** Use a smaller league heading, keep a visible way to switch pages on narrow screens, and let tab rows fit or wrap rather than scroll.

**Table cells and headline values are cut off**
- **What happens:** Trades table "A received" and "B received" cells end mid-name ("Tre' Harris (WR), Tyler Warren (TE"). Headline metrics truncate team and player names ("David's Daring T…", "Luis's Loud …", "Chuba Hub…").
- **Why it matters:** "How did that trade age" starts with which players moved, and that is the text being cut.
- **Breaks:** recognition rather than recall.
- **Change:** List traded players one per line or wrap the cell, and give headline metrics room for a full team name.

**Arrows on headline metrics point up beside the worst results**
- **What happens:** "Least efficient · ↑ 63.4% of optimal" and "Most losses the bench would have won · ↑ 6 losses" show an up arrow, as do neutral facts such as "↑ R15 · +225 vs par".
- **Why it matters:** An up arrow reads as "good" or "rising", which contradicts the label next to it.
- **Breaks:** consistency and standards.
- **Change:** Drop the arrow from headline metrics that are not changes, and keep it only where a value went up or down.

**Pick- or FAAB-only trades appear as blank, zero-margin rows**
- **What happens:** In the Sleeper league, a week-1 trade shows "—" for both sides, "—" as winner and a margin of 0.0. The note saying it was not scored sits behind "All columns".
- **Why it matters:** It reads as a broken row or a tie, not as "only picks or FAAB moved".
- **Breaks:** visibility of system status.
- **Change:** Show what moved (picks, FAAB) and say plainly in the row that the trade is not scored.

**Settings change numbers on every page, with no sign on the page**
- **What happens:** Close-game margin, Elo K and "Include playoff weeks" sit in a collapsed sidebar expander. Changing them alters tables everywhere, and no page notes that the settings differ from the defaults.
- **Why it matters:** A number that no longer matches Sleeper looks like a bug, and the owner's first success criterion is reconciliation with Sleeper.
- **Breaks:** visibility of system status.
- **Change:** When any setting differs from its default, say so in each page's data caption, with a one-step reset.

**"Forget this league" is one click away from the league picker, with no undo**
- **What happens:** The full-width "Forget this league on this device" button sits directly under the sidebar's league picker. One click removes the league from the URL and the list.
- **Why it matters:** Getting it back means retyping a username or league id. For a visitor, the URL was the only record of it.
- **Breaks:** error prevention; user control and freedom.
- **Change:** Move forgetting behind a less prominent control, and offer an undo or confirmation.

**The Home page's own address opens a "Page not found" dialog**
- **What happens:** Home is registered at `/home` but served at `/`. Opening `/home?l=…` shows "Page not found… Running the app's main page" over the Home page.
- **Why it matters:** A typed or shared `/home` link greets the visitor with an error, even though the page works underneath.
- **Breaks:** help users recognize, diagnose, and recover from errors.
- **Change:** Make `/home` and `/` the same page, with no error.

**The draft page's charts have no table view**
- **What happens:** Five charts across Scores and Lineups offer a "Table view". The draft page's three charts, including the every-pick Hit/Fair/Bust scatter, do not. The scatter separates verdicts by colour alone (blue, grey, red).
- **Why it matters:** Screen-reader and keyboard users, and anyone who confuses grey with red, can't read the verdict of a pick from the chart.
- **Breaks:** WCAG 1.1.1 non-text content and 1.4.1 use of color; consistency and standards.
- **Change:** Give every chart a table view, and encode Hit/Fair/Bust by shape as well as colour.

**Two identical "Open a league" forms**
- **What happens:** Home shows the open-a-league form, and the sidebar shows the same form, expanded whenever no league is open.
- **Why it matters:** A first-time visitor sees two forms and two "Open league" buttons on one screen, and errors from the sidebar copy appear in a narrow column.
- **Breaks:** aesthetic and minimalist design.
- **Change:** Show one form on Home for first visits, and keep the sidebar to switching leagues.

### Cosmetic (polish, not blocking)

**The theme switch is three levels deep**
- **What happens:** Dark mode is reached through ⋮ → Settings → Theme, explained by a sidebar caption.
- **Why it matters:** It's findable only by reading the caption, but Streamlit offers no other placement without custom code.
- **Breaks:** recognition rather than recall.
- **Change:** Keep it as it is; revisit only if Streamlit adds a themable control.

## Positive Findings
- Every page has a Method tab that defines each metric precisely, including edge cases such as ties and median games.
- Trade impact is labelled as hindsight, not as a measure of trade skill.
- The data caption states the window ("week 15 in progress, excluded · weeks after 13 may still get stat corrections"). Protect this.
- Opening a league shows a realistic wait ("about 20 seconds for Sleeper, a minute or more for ESPN").
- A bad id gets a specific error that names the input and the season.
- "All columns" keeps default tables narrow, so the Odds table fits a phone width without sideways scrolling.
- The privacy copy on Home says exactly what is and isn't stored, and who a shared link exposes leagues to.
- Light and dark themes are consistent, and charts use the same palette in both.

## Status after the site-wide fixes (branch site-wide-fixes)

- The weekly check spread across four pages: fixed by Home as the weekly matchup (merged earlier).
- Code names and unexplained statistics: fixed; a scan test renders every page for every stored league and fails on them.
- On a phone, the page list is hidden and the title fills the first screen: not fixed (Streamlit's own top bar and title sizes).
- Table cells and headline values cut off: Home's matchup wraps names; the other pages' tables still truncate long cells.
- Arrows on headline metrics: fixed.
- Pick- or FAAB-only trades: fixed.
- Settings change numbers with no sign: fixed (note and reset).
- Forget with no undo: fixed.
- /home opens "Page not found": not fixed; see decisions.md.
- Draft charts without a table view, colour-only verdicts: fixed.
- Two identical "Open a league" forms: fixed (Home only until a league is open).
- Theme switch three levels deep: kept (Streamlit's menu).
