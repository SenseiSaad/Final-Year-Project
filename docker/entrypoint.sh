#!/bin/sh
# Applies database migrations, then starts the server (or whatever command was given).
set -eu

if [ "${DOCUTRUST_RUN_MIGRATIONS:-1}" = "1" ]; then
    # Neon: migrations should use the direct (non-pooled) connection when one is provided
    DATABASE_URL="${DATABASE_URL_UNPOOLED:-${DATABASE_URL:-}}" python manage.py migrate --noinput
fi

exec "$@"
