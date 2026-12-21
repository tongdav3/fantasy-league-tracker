# FantasyEngine: rules for this repo

Streamlit app (pinned 1.68) analysing Sleeper and ESPN fantasy leagues. `main` deploys to a public site on every push.

## Ship
- Work on a branch. Before asking to merge: full `pytest -q`, then `node tools/shots.js` (light + dark, every page,
  exit 0) on the exact commit. Ask before any merge or push to `main`.
- After a deploy, remind the owner to Reboot the app in Manage app (stale modules once caused an ImportError; DEPLOY.md).
- Never commit `.streamlit/secrets.toml` or `.claude/settings.local.json`.

## Locked definitions: ask before changing any
Trade groups · 0.75× fills and the waiver floor · post-trade games only · trade ties (margin rounds to 0.0, or every
player at the waiver floor) · schedule luck in points · the lineup solver · the privacy model · luck cut-off at half
the league · bust round weights 0.5 + 0.5× (steals unweighted) · draft +/- par measured above replacement.
Reasons and history: `docs/design/decisions.md`.

## Before you touch
- **Styling, tables, charts, navigation:** `docs/streamlit-notes.md` (the traps already paid for), then `DESIGN.md`.
  CSS through `st.html` only; no custom JavaScript.
- **Wording:** `docs/design/copy-fantasy-league-tracker.md`.
- **Any judgement call:** add a dated entry to `docs/design/decisions.md`.

## Working
- League data for local runs lives in git-ignored `data/leagues/`; `FL_QUERY` (the `l=...&t=...` from Home's
  address) points `tools/shots.js` at a league.
- CSS files are read at import: restart `streamlit run` after editing `ui/*.css`.
