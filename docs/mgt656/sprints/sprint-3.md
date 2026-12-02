# Sprint 3 — Delivery Report

Status snapshot: December 2, 2026.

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
- The full Django suite passed locally on the merged code: 86 tests passed,
  with one skipped. The suite mocks model requests; it does not replace a live
  OpenRouter or PostgreSQL staging check.

## What works on staging now

Sprint 3 availability on Render is **not yet verified**. The code is merged to
`main`, but Render environment variables, the latest deployment logs, and the
PostgreSQL acceptance flow are still pending. Once deployed and configured,
students should be able to save the questionnaire and receive AI tags, while
an organizer can run a weekly drop and students can view their hints. The
previous [Sprint 2 report](sprint-2.md) recorded HTTP 200 responses for the
staging homepage, login, and A/B statistics on November 18; those endpoints
must be rechecked after the Sprint 3 deployment:
[staging app](https://small-world-staging.onrender.com/),
[A/B page](https://small-world-staging.onrender.com/a7d994a),
[A/B statistics](https://small-world-staging.onrender.com/a7d994a/stats),
and [production app](https://small-world-production.onrender.com/).

## Working with an AI agent

During review of PR #16, an AI reviewer found that the sensitive-interest
filter caught `sexuality` but missed phrases such as “sexual orientation” and
“financial situation.” The team expanded the filter and added a regression
test before merging. The full local suite then passed; the live model and
PostgreSQL checks remain separate team responsibilities.

## Next sprint backlog

Implement meeting confirmation and reveal the shared interest only after both
students confirm they met ([Sprint 4 issue #6](https://github.com/yuanlee218/small-world/issues/6)).
Add accept/skip and post-meeting feedback so matching can apply the agreed
re-pairing rules. Decide whether to automate the weekly run and whether to
enable broader-theme matching. Complete Render acceptance and establish
automated pull-request checks.
