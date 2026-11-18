# Sprint 2 — Development

Status snapshot: November 18, 2026, 5:46 p.m. EST (America/New_York).

## Sprint goal

Deploy production with its own database, ship the first profile and weekly
opt-in stories through pull requests, and start AI interest tagging.

## Delivery and AI progress

- **Merged:** [PR #11](https://github.com/yuanlee218/small-world/pull/11)
  closed [profile story #3](https://github.com/yuanlee218/small-world/issues/3).
  Students can save and edit one interest answer; private answers are excluded
  from the querysets intended for matching and hints. The PR records passing
  tests and migration checks. Authenticated deployment acceptance is pending.
- **Production:** [the production app](https://small-world-production.onrender.com/)
  is public. [Deployment issue #9](https://github.com/yuanlee218/small-world/issues/9)
  records a separate Neon PostgreSQL database and successful grader sign-in.
- **Awaiting merge:** [weekly opt-in PR #10](https://github.com/yuanlee218/small-world/pull/10)
  implements registration and withdrawal for [story #4](https://github.com/yuanlee218/small-world/issues/4).
  Its author reports PostgreSQL tests and local browser checks; production
  acceptance remains pending.
- **AI started:** [PR #12](https://github.com/yuanlee218/small-world/pull/12),
  addressing [issue #8](https://github.com/yuanlee218/small-world/issues/8), is
  awaiting merge. A contributor ran the standalone OpenRouter command with
  `openai/gpt-4o-mini` at 22:25 UTC. A fictional answer about vintage camera
  repair, Japanese jazz records, and sourdough baking produced three
  corresponding tags. The PR contains the command and actual input/output.
  Ten mocked tests passed. Profile integration and matching are future work.

## What works on staging now

The [staging homepage](https://small-world-staging.onrender.com/),
[login form](https://small-world-staging.onrender.com/login), and
[database-backed A/B statistics](https://small-world-staging.onrender.com/a7d994a/stats)
returned HTTP 200 on recheck after initial timeouts. The equivalent production
endpoints also returned 200. These checks establish public availability;
profile save/edit and weekly opt-in still require authenticated acceptance
after their deployment. Grader credentials belong in the course submission,
not this repository.

## Working with agents

Codex implemented the AI command, tests, and instructions. The setup passed
inside the agent's environment but macOS blocked the contributor's first run
from Documents. We prepared the same branch under Projects and used the existing
Conda Python; the contributor then completed the real API call. We recorded
live evidence separately from the mocked tests.

## Next sprint backlog

Complete pending reviews and deployment acceptance, carrying unfinished
stories into Sprint 3. Connect tagging to eligible public profile answers,
check tag quality across more examples, and implement
[match assignment #5](https://github.com/yuanlee218/small-world/issues/5),
including known-classmate and prior-match exclusions.
