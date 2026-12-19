## 2026-12-19 · Audience includes leaguemates arriving on a shared link
- Decided by: Intent (default)
- Why: The site is public, the privacy model supports sharing a league link, and the owner asked for design that works for people other than the builder.
- Rejected: Owner-only audience, because nothing in the deployment restricts viewers and the Home page invites any manager to open a league.
- Rests on: Conversation, 2026-12-19 (privacy and sharing requests); DEPLOY.md, Privacy section.

## 2026-12-19 · No analytics or visitor tracking
- Decided by: Intent (default)
- Why: The owner asked for more privacy than a shared default league; collecting visitor data would contradict that request.
- Rejected: Usage analytics to guide design, because the owner can describe their own use, and leaguemate use can be learned by asking them.
- Rests on: Conversation, 2026-12-19 ("I want more privacy than that").

## 2026-12-19 · Verdicts describe picks and results, never managers
- Decided by: Intent (default)
- Why: Labels such as Bust and Unluckiest appear next to real people's team names on a page their leaguemates can see; framing them as judgments of a person turns analytics into public shaming.
- Rejected: Manager-level grades ("worst drafter"), because a season of hindsight data does not measure skill, which the trade-impact spec already states.
- Rests on: Build prompt, trade impact section ("label it a hindsight result, not a measure of trade skill").

## 2026-12-19 · Weekly check under one minute without horizontal scrolling
- Decided by: Intent (default)
- Why: The owner named horizontally scrolling tables as the problem to fix and runs the tool weekly.
- Rejected: Data completeness on the first screen, because every column remains available behind "All columns".
- Rests on: Conversation, 2026-12-19 (tables that require horizontal scrolling).

## 2026-12-19 · Artifacts for this project
- Decided by: Intent (default)
- Why: Each follows from a context answer.
  - /evaluate: audit the live site against the success criteria. Called for by the owner's request to improve design, UI and navigation.
  - /articulate: rewrite metric names and method copy. Called for by leaguemates who meet all-play, par and points above replacement for the first time.
  - /transpose: phone layouts. Needed only if visits are mostly on a phone.
  - /fortify: cold-start, failed-pull and empty-league states. Called for by the server sleeping and the undocumented ESPN API.
- Rejected: /strategize and /investigate, because the problem and the users are already framed by the build prompt and the owner's own use.
- Rests on: context-fantasy-league-tracker.md.
