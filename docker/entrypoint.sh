#!/bin/sh
# Applies database migrations, creates the first admin login if asked to, then starts the server.
set -eu

if [ "${DOCUTRUST_RUN_MIGRATIONS:-1}" = "1" ]; then
    # Neon: migrations should use the direct (non-pooled) connection when one is provided
    DATABASE_URL="${DATABASE_URL_UNPOOLED:-${DATABASE_URL:-}}" python manage.py migrate --noinput

    # Self-hosted: DOCUTRUST_ADMIN_USERNAME + DOCUTRUST_ADMIN_PASSWORD create the Django dashboard login once
    if [ -n "${DOCUTRUST_ADMIN_USERNAME:-}" ] && [ -n "${DOCUTRUST_ADMIN_PASSWORD:-}" ]; then
        DJANGO_SUPERUSER_USERNAME="$DOCUTRUST_ADMIN_USERNAME" \
        DJANGO_SUPERUSER_PASSWORD="$DOCUTRUST_ADMIN_PASSWORD" \
        DJANGO_SUPERUSER_EMAIL="${DOCUTRUST_ADMIN_EMAIL:-admin@localhost}" \
            python manage.py createsuperuser --noinput >/dev/null 2>&1 || true
    fi
fi

exec "$@"
