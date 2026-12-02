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

## Deployment verification

The team reports that both Render environments were live and their deployment
logs showed migrations and seeding completing without errors on December 2,
2026. These existing service URLs were checked:
[staging app](https://small-world-staging.onrender.com/),
[staging login](https://small-world-staging.onrender.com/login),
[staging A/B page](https://small-world-staging.onrender.com/a7d994a),
[staging stats](https://small-world-staging.onrender.com/a7d994a/stats),
[production app](https://small-world-production.onrender.com/),
[production login](https://small-world-production.onrender.com/login),
[production A/B page](https://small-world-production.onrender.com/a7d994a), and
[production stats](https://small-world-production.onrender.com/a7d994a/stats).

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
or the course submission form, never in this repository. Screenshots were
reported as captured, but `docs/mgt656/sprints/img/` is not present in the
repository yet; add the evidence there and link it here when available.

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
re-pairing rules. Before Sprint 4's bot run, clear the production A/B exposure
and click test data, verify `/a7d994a/stats`, and tell the team not to generate
new test traffic after cleanup. Decide whether to automate the weekly run and
whether to enable broader-theme matching. Confirm whether branch protection
requires the CI check.
