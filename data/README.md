# Database architecture and data integrity

**Status:** Baseline specification. Phase 1 adds a public-schema PostgreSQL POC migration for RLS and tenant-aware composite foreign keys; production domain safeguards remain to be implemented.

## Topology and ownership

Use one PostgreSQL database with shared tenant tables. `platform.cooperatives` is the tenant root; every tenant-owned row carries `cooperative_id UUID NOT NULL`. Global identity records have no tenant ID. Logical ownership domains include `platform`, `identity`, `membership`, `access`, `organization`, `savings`, `shares`, `loans`, `accounting`, `inventory`, `attendance`, `penalties`, `communication`, `workflow`, `audit`, and `infrastructure`. Schemas are not tenant boundaries.

Django package/app names and `Meta.db_table` do not provide a complete PostgreSQL schema migration system. Before activating multiple schemas, prove two-schema and cross-schema FKs, SQL quoting, migration recorder/dependency behavior, test database setup/teardown, RLS/custom SQL, and fresh install/upgrade. Until then keep physical tables in `public` as an explicitly documented deviation. Do not use schema-per-tenant tooling.

## Keys and constraints

Tenant-owned parents expose `UNIQUE (cooperative_id, id)` for tenant-aware references. Use composite FKs containing both cooperative and parent ID. Enforce registration and member-number uniqueness, one active membership episode via partial unique index, and idempotency through a tenant-scoped unique key. Use checks for row-level invariants, service validation for business policy, and deferred triggers for cross-row invariants such as balanced posted journals.

Enable and force RLS on every tenant-owned table. Keep migration ownership separate from a least-privilege runtime role. Use reviewed PostgreSQL SQL migrations for RLS, composite FKs, partial indexes, triggers, grants, and deferred constraints. Test fresh install and upgrades; large changes use expand/migrate/contract.

## Transactions, concurrency and money

Use `transaction.atomic()` for multi-record business operations. Financial source record, required journal, idempotency result, outbox event, and transactionally coupled audit record commit together or all roll back. Never call a broker, email service, or network API inside a financial database transaction; use an outbox.

Lock authoritative account/balance rows or use carefully designed conditional updates; re-read funds inside the transaction. Define deterministic lock ordering. Posted transactions/movements are authoritative; balances are rebuildable projections. Use `Decimal`/`NUMERIC`, explicit currency and rounding policy, timezone-aware timestamps, and retain effective/transaction/creation times and historical terms when policy requires them.

## Retention, indexes, and boundaries

Choose indexes from query patterns and verify with real plans. Do not partition until volume and retention evidence justify the added complexity. Financial and audit history is not cascade-deleted when a member leaves or tenant is suspended. Use approved retention, legal-hold, correction, and archival processes.

Services expose domain operations: operational domains own source transactions, accounting owns journals, workflow owns approvals, and audit owns audit facts. Cross-domain mutation is prohibited except through explicit documented contracts.
