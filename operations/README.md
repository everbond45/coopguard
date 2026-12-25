# Operations — deployment, backup, monitoring, recovery

**Status:** Production-readiness specification; not evidence of a production deployment.

## Topology and environments

Initial deployment is stateless Django web instances, separate workers/schedulers, one managed PostgreSQL primary with backups/PITR, private object storage, and optional broker/cache. Keep application releases compatible with the deployed schema. Development, test, staging, and production use separate databases, credentials, buckets, and broker namespaces. Use synthetic/sanitized non-production data. `.env.example` contains safe placeholders only. Production startup must fail when required secrets/security settings are missing.

## Roles and release sequence

Use separate migration/owner, least-privilege runtime, optional restricted reporting, and backup identities. Runtime is not owner/superuser and has no `BYPASSRLS`. Force RLS and verify policies/grants in staging with the actual runtime role.

Build immutable artifacts and run tests; review SQL/schema diffs; verify backup for high-risk changes; apply backward-compatible expand migrations; deploy compatible code; backfill in bounded restartable batches; verify constraints/RLS/reconciliation; gate new behavior; remove old schema in a later contract release. Avoid blocking rewrites; use concurrent index creation/timeouts where appropriate. Irreversible destructive migrations require backup, rollback/forward-fix plan, and data-impact review.

## Recovery and monitoring

Define approved RPO/RTO, backup frequency/retention, PITR window, encryption/key controls, and off-account copies as appropriate. Back up PostgreSQL/configuration, object contents/metadata, deployment artifacts, key recovery material, and runbooks. Restore drills are mandatory and measure actual recovery time/data loss.

Recovery restores database and objects consistently, deploys matching code/schema, verifies integrity/RLS/roles, runs financial reconciliation and tenant-isolation tests, validates representative tenant/platform workflows, and routes traffic only after sign-off. Preserve evidence and document lessons.

Monitor app latency/errors/auth/tenant resolution; DB connections, locks, deadlocks, query plans, replication/backups/migrations; financial imbalance, duplicate postings and reconciliation; outbox/worker/cache/files; and actionable alerts with owners, severity, runbook, and threshold. Scale only against measured bottlenecks. Before launch, document deploy/rollback, migration recovery, secret rotation, restore, replay, projection rebuild, reconciliation, tenant lifecycle, cross-tenant incident response, object recovery, and DB saturation runbooks.
