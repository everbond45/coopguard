# Phase 1 implementation report

## Existing before implementation

- Django/PostgreSQL configuration existed but used one database credential.
- The tenant `ContextVar` existed.
- No tenant GUC helper, unit of work, RLS migration, composite foreign key or PostgreSQL role tests existed.

## Implemented

- Explicit runtime and migration environment variables.
- PostgreSQL owner/runtime role provisioning scripts.
- Transaction-local database tenant context helpers.
- `TenantResolver` and `TenantUnitOfWork`.
- Public-schema tenant POC models and migration.
- RLS policies with missing-context rejection.
- Composite foreign-key migration helper and POC constraint.
- Restricted runtime-role PostgreSQL integration tests.
- Phase 1 setup and migration scripts.
- ADR for the temporary public-schema decision.

## PostgreSQL and migration verification

Executed against PostgreSQL 16 in a disposable Docker container:

```text
django system check: 0 issues
makemigrations --check --dry-run: no changes detected
migrations: 6/6 tenant foundation test suite passed
```

The test suite explicitly verified:

- Runtime role is not superuser or `BYPASSRLS`.
- RLS is enabled and forced.
- Missing tenant context cannot expose or insert rows.
- Tenant A cannot read or modify Tenant B rows.
- Mismatched writes and cross-tenant child references are rejected.
- Composite foreign keys reject a cross-tenant parent.
- Connection reuse cannot retain tenant context.
- Python tenant context is restored after unit-of-work exit.

## Setup commands

```sh
./operations/database/setup_phase1_postgres.sh
./operations/database/migrate.sh --settings=config.settings.test
./operations/database/run_phase1_tests.sh --verbosity=2
```

Migration and test commands require `DJANGO_SECRET_KEY`, `PGDATABASE`, `PGHOST`, `PGPORT`, owner credentials and runtime credentials as described in `.env.example`.

## Known limitations

- `TenantProbe` and `TenantProbeChild` are POC records, not a cooperative registry or business domain.
- Authorization callbacks are caller supplied; identity and cooperative membership are Phase 2.
- Physical PostgreSQL domain schemas remain deferred under ADR 0001.
- Django's `public` physical-schema test is complete, but cross-schema migration behavior remains unproven.
- Async request/workers do not yet have a dedicated async unit-of-work adapter.

## Phase 1 acceptance

Phase 1 passed its executable PostgreSQL security POC and migration-state checks. It is ready for review before Phase 2 implementation.
