# Skill sequence for the next phase of the site

Order to run the installed skills in, from settling open decisions to shipping. Each step names
what it produces and the condition for moving on.

## 1. Resume
- `handoff:pickup`: load the saved directive at the start of the next session.

## 2. Decide
- `supermatt:grilling` (the grill-me skill): one question at a time on the open questions in
  `context-fantasy-league-tracker.md`, plus the unsettled product rules:
  - Audience: owner only, or leaguemates too?
  - Device: mostly phone, or mostly laptop?
  - Season phase: live weekly view or end-of-season review first?
  - FAAB inside trades: valued or ignored?
  - Draft Hit/Bust thresholds.
  Answers go into the context file; reversals go into `decisions.md`.
  Done when the context file has no open questions.

## 3. Assess
- `intent:evaluate` (or the `vigil` agent): heuristic, anti-pattern and accessibility audit of the
  live site against the success criteria. Output: ranked findings, each with its fix.

## 4. Design (route each finding to its skill)
- `intent:organize`: page and tab structure, where a "My team" view lives, what Home shows.
- `intent:wireframe`: screen layouts for the reworked pages, at grayscale fidelity.
- `intent:articulate`: metric names (all-play, par, points above replacement), Method copy,
  empty, loading and error text.
- `intent:fortify`: cold-start wait, failed pulls, ESPN API changes, empty and partial leagues.
- `intent:include`: contrast in both themes, keyboard order, table views for every chart.
- `intent:transpose`: skipped. Step 2 settled on laptop-first.
- `frontend-design:frontend-design` with `dataviz`: visual direction within Streamlit's limits
  (type scale, spacing, chart styling). Impeccable is not in the plugin catalog; this replaces it.

## 4b. Harden metrics
- `superpowers:test-driven-development`: tests for ESPN trades and FAAB on a real league, multi-season
  history on real seasons, and reconciliation with Sleeper. New metrics only when pertinent, proposed
  to the owner first.

## 5. Plan
- `superpowers:brainstorming`: confirm the approved design is buildable in Streamlit.
- `superpowers:writing-plans`: an implementation plan with tasks and their tests.

## 6. Build
- `superpowers:test-driven-development` (or `supermatt:tdd`): every task test-first.
- `superpowers:executing-plans`: work the plan in order; `superpowers:subagent-driven-development`
  only for independent tasks.
- `superpowers:systematic-debugging` / `supermatt:diagnosing-bugs`: when a test or page breaks.

## 7. Verify
- `supermatt:qa`: click through the running app with Playwright, every requested behavior, both
  themes, a 16-team and a 10-team league.
- `superpowers:verification-before-completion`: full `pytest` run and screenshots before any claim.
- `code-review` and `security-review`: the site is public, so review before every push to `main`.
- `intent:evaluate` again: confirm the findings from step 3 are fixed.

## 8. Ship and close
- `superpowers:finishing-a-development-branch`: push to `main`, which redeploys the live site.
- `handoff:save`: at the end of each session.

## Not in this sequence
- `intent:strategize`, `intent:investigate`: the problem and users are already framed.
- `intent:specify`: the same session designs and builds, so no handoff package is needed.
- `intent:measure`: the ethical stance rules out analytics; success is checked by the owner.
