# Small World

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

## AI interest tags — Sprint 2 / Issue #8

This standalone Python demo sends fictional interest text to OpenRouter and
prints interest tags. It does not need Django, a database, or the profile page.
It is an initial AI experiment; saving tags to profiles and using them in
matching are future work.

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
output. Copy that output and the exact command into the PR for #8. Output varies
by model; the code does not substitute hand-written tags if the API fails.
The script rejects empty or oversized input, malformed output, duplicate tags,
and incomplete responses. It reports key, credit, rate-limit, and connection
errors without printing credentials.

Run the automated tests without a key or network requests:

```sh
python -m unittest discover -s scripts -p 'test_*.py' -v
```

The tests mock the API and cover parsing, input validation, failure handling,
and the command-line flow. They do not measure the quality of the model's tags;
inspect the real demo output for that. Tests do not count as the real OpenRouter
call required by #8.

API references: [chat completions](https://openrouter.ai/docs/api/reference/overview)
and [structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs).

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
| `TEAM_MEMBERS` | Optional space-separated override. Defaults to the four team members’ full names. |

Leave `DJANGO_DEBUG` unset on staging. Use HTTPS for login and A/B verification. Keep the grader password out of Git and provide it privately in the course submission.

After deploying, sign in, sign out, and use a private window for the A/B page. Refresh it and submit the button twice, checking that the same variant is shown and that stats increase by exactly one impression and one click. Verify with a fresh private session that a new visitor is counted. A tied click rate uses kudos.

## Frontend components

See [The Index adaptation and backend handoff](docs/mgt656/design/the-index.md) for visual-reference estimates, local setup and match-card integration. With `DJANGO_DEBUG=1`, authenticated developers can inspect all eight match states at `/dev/ui/`. Real profile and opt-in actions remain at `/dashboard` and `/weekly-drop/`.

The multi-question frontend and school-based profile handoff are documented in [Questionnaire v2](docs/mgt656/contracts/questionnaire-v2/README.md). With DEBUG enabled, `/dev/questionnaire/` is a validation-only preview; real storage must be supplied by the backend adapter before enabling `/questionnaire/`.
