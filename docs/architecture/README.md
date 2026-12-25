# CoopGuard backend architecture package

**Status:** Architecture baseline and implementation specification. It is not a claim that production software or security controls already exist.

## Decisions

1. One shared PostgreSQL database and shared tenant tables; no database-per-cooperative or schema-per-cooperative.
2. `platform.cooperatives` is the tenant root; each tenant-owned business row carries non-null `cooperative_id`.
3. Global identity is separate from cooperative member profiles and formal membership episodes.
4. One central cooperative general ledger receives postings from module-owned subledgers.
5. Begin as a modular monolith; domain boundaries are enforced by code/contracts, not microservices.
6. Tenant isolation layers authorization, immutable context, transaction-scoped PostgreSQL RLS, composite FKs, constraints, and adversarial testing.
7. PostgreSQL schemas are logical domain namespaces, never tenant boundaries.

## Ownership map

`platform`: cooperatives/subscriptions/configuration. `identity`: global users/credentials/sessions. `membership`: profiles, membership episodes, applications and identity links. `access`: roles, permissions, assignments and policies. `organization`, `savings`, `shares`, `loans`, `accounting`, `inventory`, `attendance`, `penalties`, `communication`, `workflow`, `audit`: respective domain-owned records. `infrastructure`: outbox/inbox, jobs, idempotency, files, retention and sequences.

Operational modules own their transactions. Accounting alone owns journal entries/lines. Cross-domain changes go through explicit domain services/contracts; do not mutate another domain's models directly.

## Schema implementation gate

Django does not provide a safe PostgreSQL multi-schema migration system merely because apps/packages are split. Before physical domain schemas, prove two schemas, cross-schema FKs, SQL quoting, `makemigrations`/`migrate` recorder and dependency ordering, test DB lifecycle, RLS/custom SQL, fresh install, and upgrade. If the schema-aware layer is not ready, keep tables in `public` temporarily and document the deviation; retain cooperative IDs, constraints, and RLS. Do not claim logical schemas are physically active until proven.

## Non-negotiable invariants

Never trust client tenant IDs as authority, query tenant rows without established context, rely only on application filters, or permit cross-tenant relationships. Never rewrite posted financial facts; reverse/correct them. Required source transaction and ledger posting commit atomically. Publish through an outbox only after commit. Projections/caches are not financial truth. Conversation membership and file ownership require resource-level authorization. Leaving/suspending a tenant never cascades away financial history.

## Implementation sequence

1. PostgreSQL roles/schema strategy, cooperative registry and global identity.
2. Tenant context, identity/membership links, authorization, RLS and composite-FK proof.
3. Accounting chart, periods, journals, posting and reversal.
4. Membership lifecycle, then savings, shares, loans and penalties.
5. Organization, attendance, inventory, communication and workflow.
6. Outbox/inbox, idempotency, audit integrity, projections and operational hardening.

Material changes require an ADR with context, decision, alternatives, consequences, security impact, and migration/rollback plan. Update the relevant design documents with contract changes.
