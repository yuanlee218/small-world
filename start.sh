#!/bin/sh
set -eu
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed
exec gunicorn smallworld.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --worker-class gthread --threads 4 --timeout 120 --access-logfile -
