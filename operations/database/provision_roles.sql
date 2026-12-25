\echo 'Creating CoopGuard database roles'

SELECT CASE
  WHEN NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'owner_role')
  THEN format(
    'CREATE ROLE %I LOGIN PASSWORD %L',
    :'owner_role',
    :'owner_password'
  )
  ELSE format(
    'ALTER ROLE %I LOGIN PASSWORD %L',
    :'owner_role',
    :'owner_password'
  )
END
\gexec

SELECT CASE
  WHEN NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'runtime_role')
  THEN format(
    'CREATE ROLE %I LOGIN PASSWORD %L',
    :'runtime_role',
    :'runtime_password'
  )
  ELSE format(
    'ALTER ROLE %I LOGIN PASSWORD %L',
    :'runtime_role',
    :'runtime_password'
  )
END
\gexec
ALTER ROLE :"owner_role" NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
ALTER ROLE :"runtime_role" NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
