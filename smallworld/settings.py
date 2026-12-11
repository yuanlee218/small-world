import os
import sys
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

# Local development only: read KEY=value lines from an untracked .env file.
# Deployed environments set real environment variables instead.
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _key, _value = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _value.strip().strip("'\""))

DEBUG = os.getenv("DJANGO_DEBUG") == "1"
SECRET_KEY = "local-development-only" if DEBUG else os.environ["SECRET_KEY"]
ALLOWED_HOSTS = ["localhost", "127.0.0.1", *os.getenv("ALLOWED_HOSTS", "").split()]
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "django.contrib.messages",
    "accounts",
    "drops",
    "experiment",
    "matching",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
ROOT_URLCONF = "smallworld.urls"
WSGI_APPLICATION = "smallworld.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "smallworld" / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {"default": dj_database_url.parse(
    os.getenv("DATABASE_URL", "sqlite:///db.sqlite3") if DEBUG else os.environ["DATABASE_URL"]
)}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "smallworld" / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": (
        "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    )},
}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"
USE_TZ = True
TIME_ZONE = "America/New_York"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
TEAM_NICKNAME = os.getenv("TEAM_NICKNAME", "")
TEAM_MEMBERS = os.getenv("TEAM_MEMBERS", "").split() or [
    "Yuan Lee",
    "Hugo Yu",
    "Olivia Qi",
    "Doris Zhang",
]

# Questionnaire storage. Set the environment variable to an empty string to
# fall back to the legacy single-answer page.
SMALL_WORLD_QUESTIONNAIRE_BACKEND = os.getenv(
    "SMALL_WORLD_QUESTIONNAIRE_BACKEND",
    "accounts.questionnaire_backend.QuestionnaireBackend",
)
# (key, question, placeholder). Keys are stored; wording and order are free
# to change. Answers to "teach" and "learn" drive complementary matching.
SMALL_WORLD_QUESTIONS = (
    ("niche_topic", "A niche topic I could talk about for 30 minutes…", "For example, the history of Japanese jazz records"),
    ("teach", "Something I could teach you in 20 minutes…", "For example, developing black-and-white film"),
    ("learn", "Something I've always wanted to learn…", "For example, how to serve in tennis"),
    ("childhood", "As a kid, I was obsessed with…", "For example, identifying every bird in my neighborhood"),
    ("collect", "Something I collect or hoard…", "For example, vintage transit maps"),
    ("replay", "I keep rewatching, rereading, or replaying…", "Name a film, book, show, game or piece of music"),
    ("place", "A place I've lived that I still miss…", "Name the place and one specific thing you miss"),
    ("weekend", "My most unusual weekend ritual…", "For example, repairing old mechanical clocks"),
)

# AI: every LLM call goes through OpenRouter from the server.
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
if "test" in sys.argv[1:2]:
    # Tests must never reach the real model, even when a developer has a key set.
    OPENROUTER_API_KEY = ""
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
# Tag a questionnaire right after it is saved. Leftovers are tagged at drop time.
SMALL_WORLD_TAG_ON_SAVE = os.getenv("SMALL_WORLD_TAG_ON_SAVE", "1") == "1"
# Off: a pair must share one specific tag. On: a shared broad theme also counts,
# at a reduced score. Kept off until the team agrees what "broad" means.
SMALL_WORLD_THEME_MATCHING = os.getenv("SMALL_WORLD_THEME_MATCHING", "0") == "1"

# Explicit simulator for trusted fictional partners; opt in on a demo deployment.
SMALL_WORLD_DEMO_INTERACTIONS = os.getenv("SMALL_WORLD_DEMO_INTERACTIONS", "1" if DEBUG else "0") == "1"
