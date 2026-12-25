# Tenancy and tenant isolation

**Status:** Phase 1 foundation implemented. PostgreSQL RLS and composite-FK POC are executable through migrations and PostgreSQL tests. The tenant context is execution-local state, not authorization; production authorization is still implemented in later phases.

## Identity and tenant access

`platform.cooperatives` is the canonical tenant root. Every tenant-owned row must have a non-null `cooperative_id UUID`. Global login identities remain separate from cooperative-specific member profiles, formal membership episodes, and access assignments. A cooperative selector supplied by a client is never proof of access.

Resolve tenant access by authenticating the identity, loading the cooperative, checking lifecycle state, verifying active membership or an applicable staff assignment, evaluating the requested permission and resource-level access, then establishing tenant context. Platform access must use a separate explicit authorization path.

## Context and database boundary

Use an immutable context containing cooperative, actor, request/job ID, and explicit scope. Set it only after authorization and always restore it in `finally`. Jobs must carry a cooperative ID and revalidate tenant state and authorization when executed.

Every tenant database unit of work must open `transaction.atomic()`, set `app.current_tenant_id` using transaction-local `set_config(..., true)`, perform all tenant queries, and commit or roll back. Do not set a connection-wide GUC in middleware. Do not return lazy querysets whose evaluation outlives the transaction-local RLS context.

Enable and `FORCE ROW LEVEL SECURITY` on every tenant-owned table. The runtime role must not own tables, be superuser, or have `BYPASSRLS`; use separate migration/owner and runtime roles. Missing context must fail closed. A custom GUC is defense in depth, not cryptographic user authentication.

## Tenant-aware relationships

Parents referenced across domains should expose `UNIQUE (cooperative_id, id)`. Tenant-owned references use composite foreign keys, e.g. `(cooperative_id, member_profile_id)` references `(cooperative_id, id)`. Apply the pattern to accounts, periods, warehouses, conversations, and other tenant-owned parents. Global user identity FKs are distinct from tenant-owned profile links.

RLS does not replace explicit tenant filters. Avoid cross-domain direct writes; call domain-owned services. Cache keys, files, events, and jobs must include tenant scope, and authorization must be checked before private data or signed file URLs are returned.

## Lifecycle and acceptance gate

Pending tenants are limited to onboarding. Active tenants use normal permissions. Suspended tenants cannot initiate prohibited new operations; preserve support, reconciliation, and legal access. Closed tenants retain immutable history. Membership termination revokes future membership-based access but never deletes financial history.

Before financial domain work, test with the production-like non-owner PostgreSQL runtime role: absent context, forged IDs, ORM/raw SQL cross-tenant reads and writes, mismatched inserts, cross-tenant FKs, connection reuse, multi-tenant identities, terminated memberships, and platform support audit paths. The current scaffold has no RLS policies or composite-FK migrations and must not be presented as passing these tests.
