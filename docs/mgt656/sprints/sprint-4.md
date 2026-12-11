# Sprint 4 — Delivery Report

Status snapshot: December 11, 2026.

## Sprint goal

Complete the Sprint 4 delivery report, stabilize the date-sensitive dashboard
test, finalize course documentation, and verify that the completed work is
preserved on `main`.

## Delivery

- **Published match history:** [PR #29](https://github.com/yuanlee218/small-world/pull/29)
  added a history list to the weekly drop page. It shows each signed-in
  student's published matches from earlier drops, newest first, with the
  partner's name and a link to the existing access-controlled match page.
- The backend limits results to published matches involving the signed-in
  student and earlier than the current drop. The personalized response is not
  cached.
- Regression tests cover history ordering and filtering out unpublished,
  unrelated, and current-drop matches.
- **Merged to `main`:** PR #29, merge commit `043c9b1`.
- **Fixed-date dashboard regression:** Pinning the test clock removes a
  calendar-dependent match-expiration failure. The fixed test is in
  `matching/tests.py`, and the complete Django suite passes.
- **Course documentation:** Added `docs/mgt656/retrospective.md` and corrected
  the four member nicknames in `docs/mgt656/team.yaml`.
- **CI/process documentation:** Updated `docs/mgt656/technical.md` with the
  confirmed CI behavior, the absence of branch protection, and the lack of a
  separate lint or staging-to-production promotion workflow.
- **Health and local delivery tooling:** Added a public `/health/` database
  readiness endpoint and a Docker Compose PostgreSQL/Django development setup.

## Verification

- Full Django suite: 127 tests passed, with one PostgreSQL-specific test skipped.
- Migration check: no changes detected.
- GitHub Actions CI passed.

## Working with agents

The agent found the remaining dashboard failure was caused by the real clock
moving the fixed December 2 drop beyond its next-drop cutoff. It changed the
test to run the dashboard under a pinned clock, which isolated the intended
match behavior from the calendar. We also asked the team for course nicknames
and kept those values out of code and secret configuration.

## Backlog changes

- Added no new product scope in this sprint.
- Retained CI branch protection, linting, and a deliberate deployment promotion
  workflow as process follow-up items.

## Staging acceptance

- **Skip flow passed:** The team tested with a different pair from the
  mutual-confirmation test. One participant chose to skip; both participants
  saw that the match had ended. The behavior was confirmed on staging.

## Public environment verification

- **Staging:** The public homepage, login, migrations/seed, public A/B page,
  A/B stats, and grader login were verified successfully. The public A/B route
  showed exactly one `kudos`/`thanks` button and the live database-backed
  impression and click counts behaved correctly.
- **Production:** The public homepage, login, migrations/seed, public A/B page,
  A/B stats, and grader login were also verified successfully. Staging and
  production use separate deployed environments and databases.
- **No secrets in this report:** Passwords and API keys are not included here;
  grader access is provided through the course submission form.
