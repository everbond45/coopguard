# Testing strategy — security, financial integrity, scalability

**Status:** Required test plan; these checks have not been implemented or passed.

## Database test environment

PostgreSQL is required for RLS, composite FKs, deferred triggers, locking, migration, and connection reuse tests. Use a disposable supported PostgreSQL version with separate owner/migration and application runtime roles. Run security tests as the non-owner runtime role with RLS enabled and forced. Use `TransactionTestCase` or equivalent for commit/rollback, connection reuse, and concurrency; use independent DB connections for lock races. SQLite is not an acceptable substitute for database guarantees.

## Tenant security

Seed two tenants with isolated records and verify ORM and raw-SQL reads/updates/deletes, missing-context inserts, mismatched cooperative inserts, forged selectors, cross-tenant FKs, multi-membership identities, revoked membership, private conversations/files, jobs, caches, and support operations. Assert absence of side effects, not only response codes. Catalog coverage tests enumerate tenant tables and require non-null `cooperative_id`, enabled/forced RLS, both visibility and write-check policy semantics, and a runtime role without ownership or bypass.

## Accounting and financial integrity

Test journals with at least two lines, per-currency balanced totals, invalid zero/zero, negative and both-positive lines, same-tenant accounts/period, active/postable accounts, open periods, reversals, immutability, and trial balance. Force journal failure after preparing an operational source and prove the whole transaction including idempotency/outbox rolls back. Concurrent same-source requests create one journal and return original or deterministic conflict. Use Decimal expectations for rounding boundaries, large amounts, allocation, and repayments.

## Concurrency and infrastructure

Use real connections/barriers for withdrawals, installment allocation, duplicate keys/postings, period close, and stock issue races; assert final persisted state. Test outbox rollback/commit, crash-after-publish idempotency, inbox duplicates, bounded dead lettering and audited replay. Test tenant cache separation and authorization scope, private-file authorization/content validation, and worker tenant revalidation/idempotency.

## Operations and release gates

Exercise fresh install and previous-release upgrade, migration retry/failure, RLS/grant persistence, schema-aware cross-schema behavior if activated, restore drills, object reconciliation, projection rebuild, and outbox replay. Performance tests include RLS and composite constraints, skewed tenant sizes, concurrency, DB/lock/query metrics, and projection/worker throughput.

A green unit suite alone is not production approval. Release gates include unit/service tests, PostgreSQL integration and isolation suites, RLS coverage, cross-tenant FK checks, financial atomicity/integrity, concurrency/idempotency, migration upgrade, static/type/dependency checks, agreed performance thresholds, and restore drills.
