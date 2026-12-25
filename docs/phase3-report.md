# Phase 3 implementation report

## Existing before implementation

- Phase 1 tenant GUC, unit of work, RLS POC and runtime role.
- Phase 2 identity, cooperative registry, membership and authorization.
- Accounting package with design documentation only.
- Public-schema physical table strategy as documented in ADR 0001.
- No chart, period, journal, posting, reversal or idempotency implementation.

## Implemented

- Cooperative-owned chart accounts with classifications, normal balances, parent/child structure and postability.
- Cooperative-owned currency policies with explicit scale and rounding mode.
- Accounting periods with strict dates and controlled close/reopen operations.
- Posting-rule version records.
- Journal entries and journal lines.
- Controlled application posting service and reversal service.
- Integration dataclasses for future savings, shares, loans and penalties.
- Cooperative-operation idempotency with request-hash validation and advisory locking.
- Append-only accounting audit events.
- Deferred PostgreSQL constraint trigger for posted-journal balance and period/currency validation.
- Runtime-role privileges, RLS, composite foreign keys and immutability triggers.
- Atomic source-posting transaction contract.

## Database migrations

- `accounting.0001_initial`
- `accounting.0002_accounting_tenant_security`

## Security measures

- Runtime role has no update/delete privilege for journal entries or lines.
- Posted and reversed journal headers and lines are protected by database triggers.
- Audit events are protected against update/delete.
- Period status updates are controlled by database functions.
- Deferred triggers reject unbalanced posted journals even if application validation is bypassed.
- Composite foreign keys reject cross-cooperative account, period, rule, reversal and journal relationships.
- RLS protects all accounting tenant tables.
- Idempotency requests use a tenant-operation unique key, request hash and PostgreSQL transaction advisory lock.

## Commands executed

```text
docker ps
python -m venv .venv
.venv/bin/pip install Django djangorestframework psycopg[binary]
operations/database/setup_phase1_postgres.sh
operations/database/migrate.sh --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.test_phase3 --settings=config.settings.test --verbosity=2
python manage.py test tenancy.tests tests.test_phase2 tests.test_phase3 --settings=config.settings.test --verbosity=1 --keepdb
```

## Test results

- Migration consistency: no changes detected.
- Django system check: no issues.
- Phase 3 PostgreSQL suite: 8 tests passed.
- Existing Phase 1/2 suite: previously 12 tests passed.
- Complete Phase 1-3 PostgreSQL suite: 20 tests passed with `--keepdb`.

Coverage includes chart duplicate and hierarchy validation, period boundaries/closure/reopening, balanced postings and reversals, unbalanced rejection, cross-tenant account rejection, idempotency, different request-hash rejection, rollback, concurrent duplicate posting, runtime mutation rejection, direct SQL unbalanced posting rejection, missing tenant context and RLS.

## Known limitations

- No savings, shares, loans or penalties source transaction implementation was added.
- No currency records are seeded; cooperatives must explicitly configure them.
- The decimal rounding policy remains a proposed cooperative-level policy rather than an approved global financial policy.
- Period close/reopen authorization is database/permission checked, but approval-workflow metadata is not implemented.
- Idempotency retention and cleanup policy remain unresolved.
- The public-schema physical layout remains a temporary accepted deviation.

## Decisions requiring approval

- Approved currency list per cooperative.
- Decimal places and rounding mode for each supported currency.
- Idempotency record retention and cleanup schedule.
- Reopening approval workflow and dual approval threshold.
- Whether journal source uniqueness should be operation-key based for all future modules.
