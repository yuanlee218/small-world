# Sprint 3 — Delivery Report

Status snapshot: December 3, 2026.

## Sprint goal

Deliver the end-to-end student journey and AI-backed interest tagging and
matching, so students can complete a profile and receive a useful weekly
introduction.

## Delivery and AI progress

- **Merged:** [PR #14](https://github.com/yuanlee218/small-world/pull/14)
  delivered the frontend user journey and The Index visual design.
- **Merged:** [PR #15](https://github.com/yuanlee218/small-world/pull/15)
  delivered the school-based questionnaire v2 and its backend handoff.
- **Merged:** [PR #16](https://github.com/yuanlee218/small-world/pull/16)
  connected questionnaire storage to AI tagging, rarity-weighted matching,
  private hints, and organizer-run weekly drops. It closed
  [match-assignment issue #5](https://github.com/yuanlee218/small-world/issues/5).
- **Related groundwork:** Profile issue #3 and weekly opt-in issue #4 were
  delivered by merged [PR #11](https://github.com/yuanlee218/small-world/pull/11)
  and [PR #10](https://github.com/yuanlee218/small-world/pull/10).
  AI-tagging issue #8 was delivered by
  [PR #12](https://github.com/yuanlee218/small-world/pull/12).
- **Post-match consent:** [PR #24](https://github.com/yuanlee218/small-world/pull/24)
  delivered accept/skip and mutual meeting confirmation, revealing the shared
  interest only after both people confirm. PRs
  [#25](https://github.com/yuanlee218/small-world/pull/25) and
  [#27](https://github.com/yuanlee218/small-world/pull/27) added stable staging
  demo pairs and named logins; [PR #26](https://github.com/yuanlee218/small-world/pull/26)
  added a repair command for a demo pair in an already-published drop, and
  [PR #28](https://github.com/yuanlee218/small-world/pull/28) recovers existing
  Ines and Nina questionnaire accounts without discarding their answers.
- The full Django suite passed locally on the latest merged feature code:
  127 tests passed, with one skipped. The suite mocks model requests; it does
  not replace a live OpenRouter or PostgreSQL staging check.

## Deployment verification

The team reports that both Render environments were live and their deployment
logs showed migrations and seeding completing without errors on December 2,
2026. These existing service URLs were checked:
[staging app](https://small-world-9yx8.onrender.com/),
[staging login](https://small-world-9yx8.onrender.com/login),
[staging A/B page](https://small-world-9yx8.onrender.com/a7d994a),
[staging stats](https://small-world-9yx8.onrender.com/a7d994a/stats),
[production app](https://small-world-production-tusk.onrender.com/),
[production login](https://small-world-production-tusk.onrender.com/login),
[production A/B page](https://small-world-production-tusk.onrender.com/a7d994a), and
[production stats](https://small-world-production-tusk.onrender.com/a7d994a/stats).

The team also reports successful smoke tests in both environments:

- The grader account could sign in at the linked `/login` pages.
- The linked `/a7d994a` pages were public and returned HTTP 200, showed the
  team-member nicknames, and displayed one kudos/thanks button.
- In private browsing, a refresh and repeated button clicks counted as one
  exposure and one click for that visitor. A new private session counted as a
  new visitor, and the linked `/a7d994a/stats` pages showed a preferred
  variant.
- A demo account could save a questionnaire, and its answers remained after
  refreshing.
- With `OPENROUTER_API_KEY` configured, two accounts using differently worded
  answers received AI tags, were matched, and displayed their partner and
  shared interests on staging.
- Questionnaire saving was also checked without an OpenRouter key; it did not
  prevent the save. AI tagging and matching require the key.

These are team-reported live checks, not independently reproduced in this
documentation change. Passwords and API keys must remain in service settings
or the course submission form, never in this repository.

## Technical-challenge progress

The team has started the technical-challenge work listed in
[technical.md](../technical.md), beyond the core student journey:

- **Structured AI output and safe behavior:** Server-side schema validation,
  privacy filtering, canonical tags, hint leak checks, and explicit model
  failure handling were implemented in PR #16. The team reports live
  questionnaire tagging and matching on staging with `OPENROUTER_API_KEY`.
- **Model evaluation:** The tagging and hint evaluation harnesses and test
  sets are implemented. The December 2 real-model snapshot in
  [technical.md](../technical.md) reports tagging improved from 38/52 baseline
  cases to 61/66 and 64/66 in two runs; hint labels improved from 15/24 to
  24/24. These are small, variable snapshots, not a guarantee of future model
  output.
- **Organizer role and workflow:** Staff-only preview, recompute, and publish
  behavior is implemented and covered by automated tests; the team reports
  using the organizer workflow on staging. The PostgreSQL 16 CI suite now
  covers concurrent registration and instant matching; coverage boundaries
  for organizer preview/publish are recorded in the technical report.
- **Deployment and demo data:** Render staging/production configuration,
  repeatable seed data, named acceptance accounts, and the staging smoke tests
  above provide supporting deployment work. The live staging checks in this
  report were reported by the team.

## Post-match acceptance on staging

- **Passed:** The team tested the full mutual-consent flow on staging with one pair:
  A accepted, then B accepted; A confirmed the meeting alone and neither
  participant could see the complete shared interest; after B confirmed, both
  participants could see it.
- **At this sprint's snapshot, deferred:** The skip flow was postponed because
  the Wednesday 8:00 p.m. drop cutoff had passed and the following week's drop
  had not yet been published. It was subsequently tested and passed on staging
  during Sprint 4; see the Sprint 4 acceptance report.

## Working with an AI agent

During review of PR #16, an AI reviewer found that the sensitive-interest
filter caught `sexuality` but missed phrases such as “sexual orientation” and
“financial situation.” The team expanded the filter and added a regression
test before merging. The full local suite then passed. Later production acceptance and PostgreSQL
16 CI verification are recorded in the Sprint 4 report and technical report.

## Next sprint backlog (as of December 3, 2026)

Next week, publish a new drop and complete the deferred skip acceptance test:
either participant skips, and both see that the pairing is closed. The
mutual-consent/reveal flow is implemented and its staging acceptance has
passed; do not track it as unstarted work. Planned follow-up at that point included PostgreSQL concurrency checks,
clearing production A/B test data before the bot run, deciding whether to
automate weekly matching or enable broader-theme matching, and CI branch
protection. The production A/B data was reset and its post-run result is in the
Sprint 4 report; the PostgreSQL CI coverage and GitHub release-control setup
are described in the final technical report. Weekly matching remains an
organizer-controlled product workflow.
