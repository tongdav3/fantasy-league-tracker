# Fantasy League Tracker: visual direction

## Subject and the one bold element

Weekly fantasy-football matchups. The vernacular is the stadium scoreboard and the broadcast's yellow first-down line, on turf green. The scoreboard on Home is the only bold element: a green slab with large condensed numerals and a yellow rule under the winning score. Everything else stays quiet: white page, rows separated by hairlines, no shadows and no card grid.

Reference mock: `visual-home.html` (open it with the repository checked out so the fonts load; it follows the OS light or dark setting).

## Palette

| Role | Light | Dark | Used for |
|---|---|---|---|
| Page | `#ffffff` | `#121614` | Background |
| Panel | `#f2f5f1` | `#1b211e` | Slot column, hover rows, sidebar inputs |
| Sidebar | `#f7f9f6` | `#0e1210` | Sidebar background |
| Ink | `#17211c` | `#eaf0ec` | Text |
| Ink, secondary | `#56625b` (6.4:1) | `#9eaca4` (7.7:1) | Captions, positions, losing scores in the table |
| Line | `#dde3dd` | `#2a332e` | Row dividers, input borders |
| Turf | `#1e7a4c` (5.3:1) | `#4fb682` (7.3:1) | Primary colour: links, buttons, focus ring |
| Scoreboard | `#123d2b` | `#0d2c1f` with a `#2e6b4c` 1 px edge | The scoreboard slab only |
| Scoreboard ink | `#ffffff` (12.2:1) / dim `#a9c4b4` (6.5:1) | same / dim `#8fb19d` (6.4:1) | Winning score / losing score and sub-lines |
| First-down yellow | `#f2c230` (7.3:1 on the slab) | same | The 4 px rule under the winning score, nowhere else |

Charts keep the validated data palette in `ui/common.py` (blue and red series, diverging and sequential ramps). Turf is the interface colour, not a data colour, so a chart never needs to choose between them.

## Type

- Barlow for body text and controls: Regular 400, Medium 500, SemiBold 600. 16 px body, 15 px secondary, 13–14 px captions.
- Barlow Condensed for headings and every number: SemiBold 600 for headings (page 44 px, section 24 px), 600–700 for scores. Numerals use tabular figures (`font-variant-numeric: tabular-nums`) so scores line up.
- Scale: 13 · 15 · 16 · 20 · 24 · 44 · 76 (scoreboard).
- Fonts are self-hosted from `static/fonts/` (SIL Open Font License, `OFL-Barlow.txt`), so visitors' browsers never contact Google: this keeps the no-third-party privacy model.
- Sentence case everywhere. No all-caps labels, no monospace labels.

## Layout

- Content column max 1040 px, left-aligned, 64 px side padding on a laptop, 16 px on a phone.
- Scoreboard: `team | score | status | score | team` on a laptop; on a phone the status moves above and the scores sit under the team names.
- Lineup table: your player and points left, the slot in a narrow tinted centre column, the opponent's points and player right. In each row the higher score is ink and bold, the lower one secondary ink; the slot column and the bold weight carry the comparison, not colour alone.
- Verdict rows: question, tag, backing line with the destination page in turf, chevron. A result verdict ("Unlucky loss") has an ink-bordered tag; a neutral one ("Perfect") a quiet line-bordered tag.
- Captions on Home use commas, not middle dots.

## How it maps onto Streamlit

- `.streamlit/config.toml`: `primaryColor`, `backgroundColor`, `secondaryBackgroundColor`, `textColor`, `borderColor`, sidebar colours, for both `[theme.light]` and `[theme.dark]`, from the palette above. `[[theme.fontFaces]]` entries for the Barlow files, served with `server.enableStaticServing = true`; `font` and `headingFont` set to Barlow and Barlow Condensed. The build step confirms these keys against Streamlit 1.68.
- The scoreboard and the lineup tables are HTML with a scoped stylesheet, rendered with `st.html`. No JavaScript.
- The accessibility audit's focus rule uses Turf as its outline colour.
- Motion: none. Hover on verdict rows changes the background only; `prefers-reduced-motion` is respected by having no transitions.
