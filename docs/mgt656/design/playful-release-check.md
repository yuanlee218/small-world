# Playful UI and demo conversation release check

Checked locally on December 11, 2026 (America/New_York), after incorporating
`origin/main` at `3ed2b3f`. This is local acceptance evidence, not a staging or
production deployment claim for that date. Later staging and production
acceptance is recorded in [Sprint 4](../sprints/sprint-4.md).

## Browser acceptance

A new, fictional account was created through `/signup/`; no existing user's
acceptance, meeting confirmation or messages were changed for this check.

| Step | Observed result |
| --- | --- |
| Register | Created account and redirected to questionnaire. |
| Minimum answers | Save with fewer than two answers stayed on the form with guidance. |
| Campus validation | Save with missing school/year opened the campus step and requested them. |
| Save interests | Public sourdough answer plus private origami answer saved; both received real OpenRouter tags (`source=llm`). |
| Persistence | Reloading the questionnaire retained both answers and the privacy toggle. |
| Next step | Successful save opened Weekly drop. |
| Immediate matching | Joining selected an existing eligible fictional classmate, Clara; browser click-to-match was 158 ms in this local run. No forced pairing or new partner was added. |
| Accept | One click recorded the user's acceptance and the trusted demo partner's response. |
| Confirm | One click confirmed a simulated meeting, revealed the public sourdough interest, and opened chat. |
| Chat | A Chinese message received a real OpenRouter reply (`source=llm`) in 1,856 ms in this run. Both messages survived reload. |
| Authentication | A separate new account completed signup, logout, and login with an uppercase version of its email. |
| Demo identity | One small Demo badge beside the name; no repeated Demo suffix in message authors. |

Timing measurements are observations of this local run, not latency guarantees.

## Layout and accessibility checks

At 1280 px and 390 px, checked signup, login, both questionnaire steps,
Weekly drop, the match card, dashboard and chat. No horizontal page overflow;
axe's WCAG 2 A/AA and 2.1 AA rule sets reported no violations in these states.
Screenshots were inspected for the signup form, questionnaire and chat.
These automated checks are not a complete accessibility certification.

## Automated validation

- Django: 156 tests, 154 passed and two PostgreSQL-only checks skipped on local SQLite.
- Standalone tagging script: 10 tests passed.
- Migration drift check: no changes detected; local migrations applied.
- Static collection and JavaScript syntax checks passed.
- The PR's CI now runs Django against PostgreSQL 16 so the two row-lock/concurrency checks execute as well. Consult the linked GitHub check for its current result.

Tests cover duplicate actions/messages, access control, CSRF, current public
interest eligibility, real users' independent decisions, AI failure recovery,
and preserving existing assignments.

## Deployment requirements and scope

- Apply migration `matching/0004_demo_chat_messages` and collect static files.
- Configure `OPENROUTER_API_KEY` on the server for new-answer tagging and AI replies.
- On a demo deployment, explicitly set `SMALL_WORLD_DEMO_INTERACTIONS=1` and run
  the existing seed command, which marks trusted fictional accounts with the
  `small-world-fictional-demo` group. Never use this group for real classmates.
- Outside DEBUG, automatic demo behavior defaults off. Real classmates still
  accept and confirm independently and use the email contact flow; in-app chat
  is currently for fictional demo partners only.
- Matching still requires an eligible available partner and a public shared
  interest. Empty/no-overlap pools show a retry state, not a fabricated match.
- Local keys, databases, test credentials and browser artifacts are excluded
  from Git. The change was subsequently merged and deployed; current live
  acceptance is recorded in Sprint 4.
