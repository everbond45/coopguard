#!/usr/bin/env sh
set -eu

CONTAINER=${COOPGUARD_PG_CONTAINER:-coopguard-pg}
DATABASE=${PGDATABASE:-coopguard_phase1}

if ! docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -tAc "SELECT 1 FROM pg_database WHERE datname = '${DATABASE}'" | grep -q 1; then
  docker exec "${CONTAINER}" createdb -U postgres "${DATABASE}"
fi

docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'coopguard_owner') THEN
    CREATE ROLE coopguard_owner;
  END IF;
END
\$\$;
ALTER ROLE coopguard_owner LOGIN PASSWORD 'owner-password'
  NOSUPERUSER CREATEDB NOCREATEROLE NOBYPASSRLS;

DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'coopguard_runtime') THEN
    CREATE ROLE coopguard_runtime;
  END IF;
END
\$\$;
ALTER ROLE coopguard_runtime LOGIN PASSWORD 'runtime-password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
SQL

docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d postgres \
  -c "GRANT CONNECT ON DATABASE ${DATABASE} TO coopguard_owner, coopguard_runtime"
docker exec "${CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d "${DATABASE}" <<SQL
GRANT ALL ON SCHEMA public TO coopguard_owner;
GRANT USAGE ON SCHEMA public TO coopguard_runtime;
SQL
