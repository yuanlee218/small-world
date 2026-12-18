# Elm & Bean

Every week, meet a classmate you barely know who shares something surprisingly specific with you.

## Local development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1 TEAM_NICKNAME=bright-forest TEAM_MEMBERS='demo-one demo-two demo-three'
python manage.py migrate
GRADER_PASSWORD='local-only-demo' python manage.py seed
python manage.py runserver
```

Log in at `/login` as `grader` with the local demo password above. Local development defaults to SQLite. The example team uses `/211c220` and `/211c220/stats`.

## Docker Compose development

To run Django and PostgreSQL together:

```sh
docker compose up --build
```

The app listens on `http://localhost:8000`, migrations and repeatable demo seed
data run during startup, and `/health/` reports database readiness. The Compose
database credentials are local development values only.

## Standalone AI tagging experiment — Sprint 2 / Issue #8

This standalone Python script is the original OpenRouter experiment. The
deployed app now tags saved questionnaire answers and uses eligible public tags
for matching; see [Tags and matching](#tags-and-matching) and the
[technical report](docs/mgt656/technical.md). The script remains a small,
isolated way to inspect structured model output with fictional text.

After installing `requirements.txt` in the local virtual environment above, run:

```sh
python scripts/tag_interests.py --prompt-key
```

Paste your OpenRouter API key at the hidden prompt and press Enter. The demo does
not save the key. Alternatively, configure `OPENROUTER_API_KEY` in your environment
and omit `--prompt-key`. Keep keys out of Git, terminal commands, and PR evidence.

The default fictional input is:

> I spend weekends repairing vintage film cameras, collecting Japanese jazz records, and baking sourdough bread.

The default model is `openai/gpt-4o-mini`. To choose another model supporting
structured outputs or change the fictional input:

```sh
python scripts/tag_interests.py --prompt-key --model openai/gpt-4o-mini --text "I collect Japanese jazz records and repair old film cameras."
```

`OPENROUTER_MODEL` can also set the model. A successful run prints JSON containing
the timestamp, input, requested and served model, request ID, and actual tag
output. Output varies by model; the code does not substitute hand-written tags
if the API fails.
The script rejects empty or oversized input, malformed output, duplicate tags,
and incomplete responses. It reports key, credit, rate-limit, and connection
errors without printing credentials.

Run the automated tests without a key or network requests:

```sh
python -m unittest discover -s scripts -p 'test_*.py' -v
```

The tests mock the API and cover parsing, input validation, failure handling,
and the command-line flow. They do not measure the quality of the model's tags;
inspect the real demo output for that. The production integration and its
evaluation set are described in the technical report.

API references: [chat completions](https://openrouter.ai/docs/api/reference/overview)
and [structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs).

## Tags and matching

Questionnaire answers are tagged through OpenRouter, students who share a
rare, specific tag are paired once a week, and each pair gets a hint that does
not name the interest. Rules, weights and teammate notes are in
the archived collaboration handoff is in
[docs/mgt656/handoff/part1-tags-matching.md](docs/mgt656/handoff/part1-tags-matching.md),
and the shipped implementation is described in
[docs/mgt656/technical.md](docs/mgt656/technical.md).

For local development, copy these into an untracked `.env` file in the project
root (it is read only when present, and is ignored by git):

```sh
DJANGO_DEBUG=1
GRADER_PASSWORD=choose-a-local-password
ORGANIZER_PASSWORD=choose-a-local-password
DEMO_PASSWORD=choose-a-local-password
OPENROUTER_API_KEY=
```

Then `python manage.py migrate && python manage.py seed`, sign in as
`organizer`, and preview, then publish, the matching at `/staff/drops/`. Without an OpenRouter
key everything still runs: seeded students are already tagged, and new
answers simply wait to be tagged.

## Staging deployment

The official course team nickname is `muddy-sea`. Set `TEAM_NICKNAME=muddy-sea` to serve `/a7d994a` and `/a7d994a/stats`.

Create a Python web service backed by staging PostgreSQL. Set the build command to `pip install -r requirements.txt` and the start command to `sh start.sh`. The start command applies migrations, seeds the grader, and starts Gunicorn on the platform's port.

Set these in the host's environment settings:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Staging PostgreSQL connection URL |
| `SECRET_KEY` | A randomly generated Django secret |
| `ALLOWED_HOSTS` | Public hostname, without scheme or path (automatically included on Render) |
| `GRADER_PASSWORD` | Unique demo password |
| `GRADER_USERNAME` | Optional, defaults to `grader` |
| `TEAM_NICKNAME` | Exact team nickname from the course site |
| `OPENROUTER_API_KEY` | Server-side key for tagging and hints. Optional, but new answers are not tagged without it. |
| `OPENROUTER_MODEL` | Optional, defaults to `openai/gpt-4o-mini`. Must support structured output. |
| `ORGANIZER_PASSWORD` | Creates the staff account `organizer`, which can run matching. |
| `DEMO_PASSWORD` | Optional. Shared password that lets the eight named demo accounts sign in. |
| `SMALL_WORLD_DEMO_INTERACTIONS` | Set to `1` only on a demo deployment to enable fictional partners’ automatic acceptance, confirmation and chat. Defaults off outside DEBUG. |
| `SEED_DEMO_DATA` | Optional. Set to `0` to skip the fictional students. |
| `TEAM_MEMBERS` | Optional space-separated override. Defaults to the four team members’ full names. |

Leave `DJANGO_DEBUG` unset on staging. Use HTTPS for login and A/B verification. Keep the grader password out of Git and provide it privately in the course submission.

After deploying, sign in, sign out, and use a private window for the A/B page. Refresh it and submit the button twice, checking that the same variant is shown and that stats increase by exactly one impression and one click. Verify with a fresh private session that a new visitor is counted. A tied click rate uses kudos.

## CI and promotion

Pull requests and pushes to `main` run migration checks, the Django suite,
script tests, and Ruff lint. Before production promotion, repository
administrators should:

1. Require the `lint` and `test` status checks in the `main` branch protection
   rules and require at least one approving review.
2. Create a GitHub Environment named `production` and add one or more required
   reviewers.
3. Set repository variables:
   - `SMALL_WORLD_STAGING_URL=https://small-world-9yx8.onrender.com`
   - `SMALL_WORLD_PRODUCTION_URL=https://small-world-production-tusk.onrender.com`
4. Set repository secret `RENDER_PRODUCTION_DEPLOY_HOOK` to the Render
   production service deploy hook.

Run `.github/workflows/promote.yml` on `main` only after staging acceptance is
complete. It requires staging to report the selected commit SHA, triggers the
Render production deploy hook, and waits for production `/health/` to report
that same SHA.

## Frontend components

See [The Index adaptation and backend handoff](docs/mgt656/design/the-index.md) for visual-reference estimates, local setup and match-card integration. With `DJANGO_DEBUG=1`, authenticated developers can inspect all eight match states at `/dev/ui/`. Real profile and opt-in actions remain at `/dashboard` and `/weekly-drop/`.

The original multi-question design proposal is retained in the archived [Questionnaire v2 handoff](docs/mgt656/contracts/questionnaire-v2/README.md). With DEBUG enabled, `/dev/questionnaire/` is a validation-only preview; the deployed questionnaire stores real answers at `/questionnaire/`.

## Public registration

`/signup/` lets a visitor create a normal account with a display name, any valid email address and a password. The normalized email is used as the unique Django username (maximum 150 characters); passwords use Django's creation form, validators and password hashing. Registration signs the user in and opens the questionnaire, or the legacy dashboard when that backend is disabled. Existing seeded username logins still work at `/login`; new accounts log in with their email, case-insensitively.

No database migration or extra deployment secret is required. This is immediate registration: email ownership verification and password-reset email delivery are not added. This change does not broaden the Yale school list or known-classmate-email questionnaire rules. No public signup can set staff or superuser status. The unique username constraint also handles simultaneous same-email signups; duplicate existing account emails are rejected by form validation.

Registration PR baseline validation: full Django suite 93 tests (92 passed; one PostgreSQL-only test skipped with SQLite), plus browser signup using a fictional non-school email, automatic questionnaire redirect, logout, email login, and 390px mobile layout. Signup is now deployed; fresh-account registration and questionnaire acceptance are recorded in the Sprint 4 report.

### Immediate matching in the UI

After saving the questionnaire, choose **Join this drop & find my match**. The
server immediately tries the current pool and opens the saved match if one is
eligible. Existing matches are never reshuffled. No overlap, missing tags or an
empty pool leaves a clear retry state. The organizer's unpublished preview is
not automatically published by a student.

The existing `seed` command supplies fictional profiles, tags and hints for
local/staging demonstrations. With two browser profiles, use `demo-alex` and
`demo-sam` (the `DEMO_PASSWORD` configured when seeding) to try accepting and
meeting confirmation from both sides. Demo emails are disabled. Never treat a
seeded demo as a real AI request. New free-text answers need a server-side
`OPENROUTER_API_KEY`; no key is sent to the browser.

Both participants accept before account-email contact links become available.
For real classmates, the app opens the user's email client; it does not send email.
The in-app conversation below is available only for trusted fictional demo partners.
Both participants confirm the actual meeting before the shared interest is
revealed. Active match pages update when the other participant responds.

### Automatic demo responses and conversation

With `SMALL_WORLD_DEMO_INTERACTIONS=1`, a trusted fictional partner automatically
accepts after the user's acceptance, and automatically confirms after the user's
demo meeting confirmation. The flag defaults on for local DEBUG and off otherwise.
The dedicated `small-world-fictional-demo` group is required; a username prefix
alone does not grant simulator access. Real participants still decide independently.

After both confirmations, the demo opens `/matches/<id>/chat/` with the revealed
public interest and a labelled virtual conversation. Messages persist in
`DemoChatMessage` (apply migrations on deployment). AI replies use OpenRouter,
the revealed public interest and at most eight recent chat messages. Private
questionnaire answers and account emails are not included in the prompt. API
failures produce an explicitly offline fallback. This is fictional demo chat,
not real peer messaging; no email is sent.

Server checks enforce match membership, published/revealed state, demo eligibility,
current public-interest availability, CSRF and message length. Client tokens
prevent duplicate message persistence when retrying. Forms also work without
JavaScript. The earlier manual simulation buttons have been removed.

Current end-to-end release checks: [December 11 validation](docs/mgt656/design/playful-release-check.md).
