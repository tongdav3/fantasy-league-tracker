## Accessibility Audit — Per WCAG Principle

Measured on the running app (Streamlit 1.68, light and dark themes, 1366 px) and on the approved Home wireframes. The site's rule of Streamlit components only, with no custom JavaScript, holds for every change below. CSS added through `st.html` is used for one fix (keyboard focus).

### Perceivable

**High.** Captions that wrap their text in a `P.ink2` span are dimmed twice: Streamlit draws captions at 60% opacity, and the span then sets a grey. The result is 2.5:1 in light and 3.2:1 in dark, below the 4.5:1 that body text needs. These captions carry instructions ("Read across a row…" under the head-to-head grid, the optimal-lineup note on Lineups, the opponent line in Weekly awards).
- Fails: 1.4.3 Contrast (Minimum).
- Change: drop the colour span inside `st.caption` (`ui/tier2.py:335`, `ui/tier4.py:276`), and use `st.caption` instead of a `P.ink2` span inside `st.markdown` (`ui/tier1.py:281`). Plain captions measure 4.6:1 in light and 6.2:1 in dark.
- Test: no `unsafe_allow_html` caption sets a colour (`grep -n "ink2" ui/` finds only chart encodings), and a contrast check on each caption reads 4.5:1 or more in both themes.

**High.** In the draft's "Every pick" chart, Fair dots use `P.muted`: 1.8:1 on white and 2.7:1 on the dark surface. Verdicts are told apart by colour alone (blue, grey, red).
- Fails: 1.4.11 Non-text Contrast and 1.4.1 Use of Color.
- Change: add shape to the verdict encoding (Hit = circle, Fair = square, Bust = triangle). Set Fair's colour to `#8a8a8a` in both themes (3.5:1 on white, 5.1:1 on the dark surface), on the chart only. `P.muted` keeps its other uses.
- Test: the chart legend shows three shapes, and a contrast check on a Fair mark reads 3:1 or more in both themes.

**Medium.** The draft page's three charts have no table view, while the other pages offer "Table view" expanders. Altair charts render as a canvas that screen readers announce as a single image.
- Fails: 1.1.1 Non-text Content.
- Change: add a "Table view" expander under each draft chart with the plotted rows: Pick, Player, Team, Season points, Verdict for "Every pick"; the plotted values for the others.
- Test: every `st.altair_chart` call in `ui/` is followed by a "Table view" expander, or a table on the same tab holds the same values.

**Medium.** The Home lineup table, as wireframed, would render with `st.dataframe`, which is a canvas grid. Screen readers get no row and column headers for the slot-by-slot comparison.
- Fails: 1.3.1 Info and Relationships.
- Change: render the matchup and bench with `st.table`, which outputs an HTML `<table>` with header cells. The header row reads: your team, Pts, Slot, Pts, opponent.
- Test: the Home matchup is an HTML `table` element with `th` headers in the page's DOM.

**Keep.** Plain caption text: 4.6:1 in light and 6.2:1 in dark.

**Keep.** Luck chart bars: blue 4.1:1 and red 3.8:1 on white, 4.3:1 and 4.7:1 on dark. Bar direction (left or right of zero) carries the meaning as well as colour.

**Keep.** Headline-metric delta text: 8.2:1 in light and 10.1:1 in dark.

**Keep.** Names wrap instead of truncating on Home (state inventory, long names).

### Operable

**High.** The top navigation links show no focus indicator when reached with Tab. Keyboard focus measured `outline: none` and `box-shadow: none` on Home, Scores & luck, Lineups and the rest. A keyboard user can't see which page link is focused.
- Fails: 2.4.7 Focus Visible.
- Change: add one CSS rule through `st.html` in `app.py`: `[data-testid="stNavLink"]:focus-visible`, or the top-nav link selector the 1.68 DOM uses, gets `outline: 2px solid` in the theme's primary colour with a `2px` offset. Primary colour: `#257de0` in light (4.1:1 on white), `#338ced` in dark (5.1:1). No JavaScript.
- Test: tabbing from "Skip to main content" through the top bar shows a 2 px outline on each page link in both themes.

**Keep.** Streamlit's "Skip to main content" link is the first Tab stop on every page.

**Keep.** Sidebar buttons and expanders show a 3 px focus shadow in the primary colour.

### Understandable

**Low.** Headline metrics show an up arrow beside values that aren't changes: "Least efficient · ↑ 63.4% of optimal", "↑ 6 losses", "↑ R15 · +225 vs par". The arrow says "went up" next to a worst result.
- Fails: no WCAG criterion; it contradicts the label it sits beside.
- Change: pass `delta_arrow="off"` on every `st.metric` whose delta is a description, not a change. Today that is every call with `delta_color="off"`.
- Test: no headline metric on any page shows an arrow except where the value changed since an earlier week.

**Keep.** Every page's data caption states its week window and stat-correction status.

**Keep.** Verdict words describe results, defined in the copy deck's terminology.

### Robust

**Low.** Home's verdict rows (Luck, Lineup) each open their detail page. As links built with `st.page_link`, they read as "Luck, Unlucky loss" with no hint of the destination.
- Fails: 2.4.4 Link Purpose (In Context) is met by the visible text; this is an inclusive-design gap.
- Change: each row's link label ends with its destination: "Unlucky loss: more in Scores & luck".
- Test: a screen reader's links list on Home reads each verdict link with its page name.

**Keep.** Streamlit provides a `main` landmark and the top bar as navigation. Page titles render as the page's `h1`.

## Screen Reader Flow Documentation

| Change the person must hear | Announcement | Politeness |
|---|---|---|
| A league finishes loading | "⟨League⟩ loaded." | polite |
| A league fails to reload | "Couldn't reload ⟨league⟩." | assertive |
| A league is forgotten | "Removed ⟨league⟩ from this page. Undo." | polite |
| Pull still running after 30 seconds | "Taking longer than usual." | polite |

## Keyboard Navigation Map

| When | Focus lands on | Returns to |
|---|---|---|
| "Show my team" is pressed on Home | The page's `h1` ("Week ⟨n⟩ matchup") | — |
| A verdict row's link is followed | The destination page's `h1` | Back returns to Home's `h1` |
| Undo after forgetting a league | The sidebar League picker | — |

## Open Questions

- Streamlit decides how its toasts, warnings and reruns are announced and where focus goes after a rerun. Which of the announcements and focus targets above can Streamlit components meet, and which are dropped rather than built with custom JavaScript? The QA step checks each one with a screen reader.
