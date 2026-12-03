#!/bin/sh
set -e
APP_USER="${POSTGRES_APP_USER:-scgv_app_user}"
APP_PASS="${POSTGRES_APP_PASSWORD:-$POSTGRES_PASSWORD}"
if [ -n "$APP_PASS" ]; then
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
        -c "ALTER ROLE ${APP_USER} WITH PASSWORD '${APP_PASS}';"
fi
