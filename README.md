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
