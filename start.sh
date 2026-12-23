#!/bin/sh
# Container entry point. Migrations run here, not in a pre-deploy hook, because
# free hosting tiers don't offer one. Both steps do nothing when already applied.
set -e
python manage.py migrate --noinput
python manage.py bootstrap
python manage.py demo_data
exec gunicorn crowdfunding_projectt.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --threads 4 --timeout 60
