#!/bin/sh
# Applies database migrations, creates the first admin login if asked to, then starts the server.
set -eu

# On ECS the load balancer checks each task by its private IP, so Django must accept that IP as a host name
if [ -n "${ECS_CONTAINER_METADATA_URI_V4:-}" ]; then
    task_ip="$(curl -fsS --max-time 2 "$ECS_CONTAINER_METADATA_URI_V4" \
        | python -c 'import json,sys; print(json.load(sys.stdin)["Networks"][0]["IPv4Addresses"][0])' 2>/dev/null || true)"
    if [ -n "$task_ip" ]; then
        export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:+$DJANGO_ALLOWED_HOSTS,}$task_ip"
    fi
fi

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
