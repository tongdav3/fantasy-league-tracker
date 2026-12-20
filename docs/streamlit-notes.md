# Streamlit 1.68 notes: what this app relies on, and the traps already paid for

Read this before styling, adding a table or chart, or touching navigation. Each entry says what happens, why, and
what to do instead. Streamlit stays pinned at 1.68 (`tests/test_site_css.py` fails on a bump), so these hold until
someone upgrades on purpose and re-checks them.

## Styling (CSS through `st.html`, no JavaScript)

- **A `<style>` block vanishes if its text looks like a tag.** `st.html`'s sanitiser drops the whole element when
  its text contains `<` followed by a letter or `/`, even inside a CSS comment (`/* ...on <body>... */` killed the
  entire site stylesheet). Write "the body", not `<body>`. Guarded by `test_stylesheets_have_nothing_that_looks_like_a_tag`.
- **Every `data-testid` the CSS targets must be in `TESTIDS` in `ui/site.py`.** The test checks each one exists in
  the installed bundle. Button ids are built at runtime (`stBaseButton-` + kind: `tertiary`, `primary`,
  `elementToolbar`, ...), so the test checks the prefix and the kind instead.
- **Ids that exist in 1.68** (found in the DOM, not the docs): `stTopNavLink`, `stTopNavSection` (the "N more"
  overflow button), `stSidebarNavLink` (phone nav), `stTab` with `aria-selected`, `stAlertContainer`, `stForm`,
  `stHeaderActionElements` (heading link icons), `stElementToolbar`, `stSelectbox`, `stMultiSelect`,
  `stTextInputRootElement`, `stNumberInputContainer`, `stMainMenuItem-theme-Dark`. Multiselect tags are
  `[data-tag]` with `data-tag-index`, not BaseWeb's `[data-baseweb="tag"]`. Widgets with a `key` get the class
  `st-key-<key>` on their container, which is the way to style one widget.
- **Theme colours:** `ui/theme.py` emits `light-dark()` pairs on `[data-testid="stApp"]`, where Streamlit sets
  `color-scheme`. Anything outside stApp gets only the light value: Vega's chart tooltip lives on the page body, so
  `ui/site.py` sets the board tokens on `#vg-tooltip-element` itself.
- **CSS files are read when the module is imported.** After editing `ui/*.css`, restart `streamlit run`;
  a browser reload is not enough.
- **The main menu offers System / Light / Dark directly** (⋮ → Dark); there is no Settings → Theme step to describe.
- `client.toolbarMode = "viewer"` hides Deploy and the developer items from visitors; `client.showErrorDetails =
  "none"` hides tracebacks (see `ui/errors.py`).

## Tables (`st.dataframe` is a canvas: CSS can't reach cells)

- **Style cells with a pandas Styler, format with `column_config`.** Everything goes through `ui/tables.py`.
- **A Styler turns off Streamlit's own number tidying,** so `ui/tables.py` re-applies it (`_tidy`) to float columns
  without an explicit format. A column with a `column_config` format keeps that format whatever the Styler says.
- **Pinned columns are always drawn faded,** and no Styler colour overrides it. Unpinning is the only way to get full
  ink (decisions.md, 2026-12-20).
- **An empty number cell shows a faded "None",** with or without a Styler, and `na_rep` doesn't change it. Avoid
  NaN in shown number columns: show the column only where every row has a value (Trades' "Your margin"), or
  use a text column when sorting doesn't matter. Text columns: `fillna("—")`.
- **Row selection:** `on_select="rerun", selection_mode="single-row", key=...`. The selection lives in
  `st.session_state[key]["selection"]["rows"]` as positions in the dataframe passed in (not the sorted view), and it
  is readable before the table draws on the next run, so a chart above the table can use it (`ui.common.spotlight`).
- **Sparklines:** `st.column_config.LineChartColumn(y_min=, y_max=, color=)` with a list per cell; give the column
  one shared y-range so rows compare (`ui.tables.sparkline`, `spark_values`).
- `ProgressColumn(color=, format=)` draws the bars on totals.

## Charts (Altair 6 / Vega-Lite)

- **`.configure()` replaces the whole config,** so `ui.common.chart()` calls it first and the axis, legend and view
  settings after it. Put it last and every axis setting silently disappears.
- **A layered chart ignores `sort="-x"`** on a shared category axis and lists teams A–Z. Pass an explicit list:
  `order = df.sort_values(v, ascending=False).team.tolist()`; `alt.Y("team:N", sort=order)` in every layer.
  Guarded by `test_layered_team_charts_keep_their_value_order`.
- **Conditions:** use string tests (`f"datum[{json.dumps(field)}] === {json.dumps(value)}"`); `alt.FieldEqualPredicate`
  doesn't serialise into the spec Streamlit sends.
- **Chart data travels apart from the spec,** and non-ASCII text in the spec is escaped: test for field names
  (`"_you"`), not label text.

## Navigation and state

- `st.navigation(position="top")`; pages are `st.Page(..., url_path=...)`, with no `icon=` (the CSS draws dots).
  Home is the default page at `/` (url_path `matchup`); `/home` is a hidden page (`visibility="hidden"`) that
  forwards with `st.switch_page(page, query_params=...)`.
- `st.tabs(..., key=, default=, bind="query-params")` and `st.selectbox(..., bind="query-params")` put the choice in
  the URL; the key is the query-parameter name. Home's verdict links use this to open a tab and a team directly.
- `st.set_page_config(initial_sidebar_state=...)` runs before anything else; it can read `st.query_params`.

## Testing

- `AppTest` runs pages without a browser. A dataframe's `proto.id` ends with `-<key>` and `proto.selection_mode` is set
  when selection is on. Chart specs: `json.loads(chart.proto.spec)`.
- While working, run only the tests for the file being changed (`pytest tests/test_tables.py -q`); run the full
  suite once before each commit (about 90 s).
- Screenshots and a smoke check of every page: `node tools/shots.js` (options at the top of the file). Use
  `--clip stDataFrame` or `--clip .strip` to shoot only what changed; a full page costs far more to read.
