# Sprint 4 — Delivery Report

Status snapshot: December 18, 2026.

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
- **CI/process:** Added the Ruff CI job and a manually triggered,
  staging-to-production promotion workflow. Repository settings consumed by
  the workflow are documented in the README.
- **Health and local delivery tooling:** Added a public `/health/` database
  readiness endpoint and a Docker Compose PostgreSQL/Django development setup.

## Verification

- Local SQLite suite: 154 tests passed, with two PostgreSQL-specific tests
  skipped.
- GitHub Actions PostgreSQL 16 suite: all 156 tests passed, including
  concurrent-registration and instant-matching coverage.
- Migration check: no changes detected.
- Script tests: 10 passed. Ruff CI rules passed.

## Working with agents

The agent found the remaining dashboard failure was caused by the real clock
moving the fixed December 2 drop beyond its next-drop cutoff. It changed the
test to run the dashboard under a pinned clock, which isolated the intended
match behavior from the calendar. We also asked the team for course nicknames
and kept those values out of code and secret configuration.

## Backlog changes

- Added no new product scope in this sprint.
- Added a lint CI job and a manual staging-to-production promotion workflow.
  The README documents the GitHub branch-protection, environment and secret
  settings used with these workflows.

## CI and promotion follow-up — December 18, 2026

- **Merged to `main`:** `.github/workflows/ci.yml` now runs Ruff checks, and
  `.github/workflows/promote.yml` is an active, manually triggered promotion
  workflow. It checks staging health and commit SHA, invokes the Render
  production deploy hook, and waits for production health at that SHA. The
  health endpoint reports Render's deployed commit for this check.
- **Current Render URLs:** [staging](https://small-world-9yx8.onrender.com/)
  and [production](https://small-world-production-tusk.onrender.com/).
- **Deployment path:** The team confirms staging auto-deploys from `main`,
  production runs the accepted release, and the Project board is set for final
  submission. Issues #1, #2 and #9 are closed.
- **Release controls:** The CI status checks, pull-request review policy,
  `production` environment, URL variables and deploy-hook secret are managed
  through GitHub Settings. The required values and workflow setup are listed
  in the README.
- **Production acceptance:** The team confirmed authenticated profile
  save/edit and weekly opt-in completed in production without issues on
  December 18, 2026. Production deployment issue #9 is closed.
- **Verification:** local SQLite ran 154 Django tests successfully and skipped
  2 PostgreSQL-specific tests. GitHub Actions on PostgreSQL 16 passed all 156
  Django tests, including concurrent registration and instant matching.
  Migration check, 10 script tests, and Ruff checks also passed. CI passed on
  `main` at `b03da70`.

## Staging acceptance

- **Skip flow passed:** The team tested with a different pair from the
  mutual-confirmation test. One participant chose to skip; both participants
  saw that the match had ended. The behavior was confirmed on staging.

### Interest tagging and demo chat acceptance

- **Root cause and fix.** The staging service lacked `OPENROUTER_API_KEY`.
  Questionnaire answers saved, but tagging skipped the OpenRouter call and
  matching reported that tags were not ready. The team configured the key on
  staging and explicitly set `OPENROUTER_MODEL=openai/gpt-4o-mini`,
  `SMALL_WORLD_TAG_ON_SAVE=1`, and `SMALL_WORLD_DEMO_INTERACTIONS=1`.
- **Deployment.** Render redeployed staging at `7d1a709` (PR #32).
  Startup reported no pending migrations. The fix used staging configuration.
  [Render deployment](https://dashboard.render.com/web/srv-dbqbftmtlv9c73e9pp00/deploys/dep-dce57f4ipgvc73932850)
- **Fresh-account walkthrough.** A new staging account saved a public sourdough
  answer and a private origami answer, selected School of Management and 2027,
  and entered Weekly drop. The normal matching flow selected Clara from the
  existing fictional pool. After the tester accepted, Clara automatically
  accepted. Confirming a simulated meeting triggered Clara's confirmation,
  revealed `sourdough baking`, and opened the chat. The test message about
  feeding a refrigerated starter received a contextual OpenRouter reply.
- **Persistence and privacy.** After refresh, both answers, the private
  checkbox, and the chat transcript were still present. The private origami
  answer did not appear in the hint, reveal, or chat. Code review confirmed
  that chat context uses the revealed public interest and recent messages, and
  that automatic acceptance and confirmation require the partner to belong
  to the `small-world-fictional-demo` group.
- **Remaining check.** The live requests verified that the key and model
  worked for this test. The remaining OpenRouter balance was not checked
  separately.

## Production interest tagging and AI chat acceptance

- **Configuration and deployment.** The production service was missing
  `OPENROUTER_API_KEY`. After adding the key, setting the model to
  `openai/gpt-4o-mini`, and enabling tagging on save and demo interactions,
  Render redeployed `main` at `7d1a709` (PR #32) using the existing production
  database. Startup checked migrations and reported `No migrations to apply`.
  [Render deployment](https://dashboard.render.com/web/srv-dbuu938n74is739erkqg/deploys/dep-dce5g8i9lscs73ejjb10)
- **Fresh-account walkthrough.** A new account registered, saved its interests,
  and matched on the first attempt without `tags_pending`. Clara, a fictional
  classmate, automatically accepted and confirmed the simulated meeting.
  The app revealed `sourdough baking` and opened the chat.
- **AI reply and persistence.** A question about when to use a sourdough starter
  received a contextual OpenRouter reply. The conversation was still present
  after a page refresh.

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

## A/B test reset and demo acceptance

- **Production A/B data reset:** Before the bot run, the production Neon
  `experiment_visit` table contained 702 visits dated December 2–11, 2026.
  These were manual tests and team-generated test traffic; no new visits were
  arriving. All rows were deleted in one transaction. No other tables were
  changed, and staging data was left untouched.
- **Reset verification:** The table count was zero after deletion. The
  production `/a7d994a/stats` endpoint returned zero impressions and clicks
  for both variants, handled the zero-visit case without error, and returned
  a valid `preferred` value. The cleanup was run directly in Neon because
  Render's free tier does not provide a shell for a Django management command.
- **Post-run verification (December 18, 2026):** The live production
  `/a7d994a/stats` endpoint returned `preferred: kudos`, with 320 impressions
  and 258 clicks for kudos and 280 impressions and 28 clicks for thanks.
  The read-only stats request made during this check did not create an
  impression. These are current endpoint totals; they do not independently
  establish the source of every visit.
- **Demo journey:** PR #32, [Build playful onboarding and a complete
  immediate-match demo journey](https://github.com/yuanlee218/small-world/pull/32),
  was merged to `main` on December 11, 2026. The complete flow was tested:
  registration, interest selection, matching, acceptance, meeting
  confirmation, and chat. Real AI-generated labels and chat replies worked,
  and data persisted after refresh. Desktop and mobile layouts and contrast
  were also checked. GitHub Actions CI passed.

## Deadline completion check

Status: **Complete** as of December 12, 2026.

- **Features and technical-challenge items:** Complete and deployed to
  production. The delivery includes weekly matching, acceptance and skip flows,
  meeting confirmation, private-interest reveal rules, match history, AI
  tagging and hints, demo chat, the public A/B page, health and Docker delivery
  tooling, and all five documented technical-challenge items.
- **Technical documentation:** `docs/mgt656/technical.md` is complete. It
  documents the implementation, evaluation sets, deployment configuration,
  testing strategy, delivery items, known limitations and live acceptance
  evidence without exposing secrets.
- **Sprint report:** `docs/mgt656/sprints/sprint-4.md` is preserved on `main`
  with delivery, verification and deployment evidence.
