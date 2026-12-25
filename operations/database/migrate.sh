#!/usr/bin/env sh
set -eu

: "${PGMIGRATION_USER:?PGMIGRATION_USER is required}"
: "${PGMIGRATION_PASSWORD:?PGMIGRATION_PASSWORD is required}"

export PGUSER="${PGMIGRATION_USER}"
export PGPASSWORD="${PGMIGRATION_PASSWORD}"

exec python manage.py migrate "$@"
