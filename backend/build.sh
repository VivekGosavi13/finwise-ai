#!/usr/bin/env bash
# Render build command: pip install, collect static files, migrate.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
