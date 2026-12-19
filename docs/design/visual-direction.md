# Fantasy League Tracker: visual direction

## Direction

Minimal and sleek, with no sports styling. Hierarchy comes from type size and weight on a calm background, not from colour, panels or decoration. Two themes: a cool off-white light theme and a blue-black slate dark theme. The scoreboard is the one large moment: the two scores set big, the winning score heavy and the losing score light.

Reference mock: `visual-home.html` (open it with the repository checked out so the font loads; it follows the OS light or dark setting).

## Palette

| Role | Light | Dark | Used for |
|---|---|---|---|
| Page | `#f6f7f8` | `#12151a` | Background |
| Sidebar | `#eff1f3` | `#0e1115` | Sidebar background |
| Panel | `#eceef1` | `#1a1e25` | Quiet tags, inputs in dark |
| Field | `#ffffff` | `#1a1e25` | Inputs and selects |
| Ink | `#15181c` (16.6:1) | `#e7eaee` (15.2:1) | Text, winning scores, the result tag's fill |
| Ink, secondary | `#5b636d` (5.7:1) | `#98a1ac` (7.0:1) | Labels, captions, positions, losing scores |
| Line | `#dfe2e6` | `#272c34` | Row dividers, input borders, the nav's bottom edge |
| Accent | `#2d5bd7` (5.5:1) | `#7da2ff` (7.4:1) | Links and the focus ring only |

Contrast ratios are against the page colour. Charts keep the validated data palette in `ui/common.py`; its blue sits close to the accent, so links and the first data series read as one family.

## Type

- Geist for everything (variable font, weights 300–600 in use), self-hosted from `static/fonts/` under the SIL Open Font License (`OFL-Geist.txt`), so visitors' browsers never contact a font service.
- Tabular figures on (`font-feature-settings: "tnum"`), so scores and points line up.
- Scale: 12 (table heads, positions) · 13 (labels, tags) · 15 (body) · 16 (table points) · 30 (page heading, 600, −0.02em) · 72 (scores; winner 600, loser 300, −0.04em).
- Section labels are small secondary text (13 px, 500), not headings in a display size. Sentence case everywhere; no all-caps.

## Layout

- Content column max 1000 px, left-aligned, 64 px side padding on a laptop, 16 px on a phone.
- Top navigation is text only; the current page has a 1 px underline in ink.
- Scoreboard: no box. Team and record above each score, the status and result centred between them, a hairline below. On a phone the result moves under the scores.
- Verdict rows: secondary-ink question, a pill tag, the backing line, and the destination page in accent. A result verdict ("Unlucky loss") is a filled ink pill; a neutral one ("Perfect") a panel-coloured pill.
- Lineup table: no tinted columns. Positions and slots in 12 px secondary ink; in each row the higher score is ink at 600, the lower one secondary ink at 400.
- No shadows, no cards, no gradients, no motion.

## How it maps onto Streamlit

- `.streamlit/config.toml`: `backgroundColor`, `secondaryBackgroundColor`, `textColor`, `borderColor`, `primaryColor` (the accent) and sidebar colours for `[theme.light]` and `[theme.dark]` from the palette above. `[[theme.fontFaces]]` for `Geist-Variable.ttf` with `server.enableStaticServing = true`, and `font = "Geist"`. The build step confirms these keys against Streamlit 1.68.
- The scoreboard and the lineup tables are HTML with a scoped stylesheet, rendered with `st.html`. No JavaScript.
- The accessibility audit's focus rule uses the accent as its outline colour.
