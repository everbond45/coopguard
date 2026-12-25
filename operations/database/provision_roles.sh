#!/usr/bin/env sh
set -eu

: "${PGHOST:=localhost}"
: "${PGPORT:=5432}"
: "${PGADMIN_DATABASE:=postgres}"
: "${PGADMIN_USER:=postgres}"
: "${PGMIGRATION_USER:=coopguard_owner}"
: "${PGMIGRATION_PASSWORD:?PGMIGRATION_PASSWORD is required}"
: "${PGRUNTIME_USER:=coopguard_runtime}"
: "${PGRUNTIME_PASSWORD:?PGRUNTIME_PASSWORD is required}"
: "${PGPASSWORD:?PGADMIN_PASSWORD is required}"

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

psql \
  "host=${PGHOST} port=${PGPORT} dbname=${PGADMIN_DATABASE} user=${PGADMIN_USER}" \
  --set=ON_ERROR_STOP=1 \
  --set="owner_role=${PGMIGRATION_USER}" \
  --set="owner_password=${PGMIGRATION_PASSWORD}" \
  --set="runtime_role=${PGRUNTIME_USER}" \
  --set="runtime_password=${PGRUNTIME_PASSWORD}" \
  --file="${SCRIPT_DIR}/provision_roles.sql"
