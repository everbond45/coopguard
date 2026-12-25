#!/usr/bin/env sh
set -eu

CONTAINER=${COOPGUARD_PG_CONTAINER:-coopguard-pg}
DATABASE=${PGDATABASE:-coopguard_phase1}

if ! docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -tAc "SELECT 1 FROM pg_database WHERE datname = '${DATABASE}'" | grep -q 1; then
  docker exec "${CONTAINER}" createdb -U postgres "${DATABASE}"
fi

if ! docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -tAc "SELECT 1 FROM pg_roles WHERE rolname = 'coopguard_owner'" | grep -q 1; then
  docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
    -c "CREATE ROLE coopguard_owner"
fi
docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -c "ALTER ROLE coopguard_owner LOGIN PASSWORD 'owner-password' NOSUPERUSER CREATEDB NOCREATEROLE NOBYPASSRLS"

if ! docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -tAc "SELECT 1 FROM pg_roles WHERE rolname = 'coopguard_runtime'" | grep -q 1; then
  docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
    -c "CREATE ROLE coopguard_runtime"
fi
docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -c "ALTER ROLE coopguard_runtime LOGIN PASSWORD 'runtime-password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS"

docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -c "GRANT CONNECT ON DATABASE ${DATABASE} TO coopguard_owner, coopguard_runtime"
docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d "${DATABASE}" <<SQL
GRANT ALL ON SCHEMA public TO coopguard_owner;
ALTER SCHEMA public OWNER TO coopguard_owner;
GRANT USAGE ON SCHEMA public TO coopguard_runtime;
SQL
