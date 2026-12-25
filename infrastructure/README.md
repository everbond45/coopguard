# Infrastructure — events, jobs, idempotency, cache, storage

**Status:** Contract baseline; infrastructure adapters and database tables are not implemented.

## Outbox, inbox, and idempotency

Write business changes, required accounting effects, outbox event, and transactionally coupled audit facts in one DB transaction. Never publish to a broker while holding that transaction. Dispatch bounded batches with row locks/`SKIP LOCKED`; delivery is at least once because a crash may occur after publish but before marking success. Consumers need an inbox unique on `(consumer_name, event_id)` and must apply receipt plus database effect transactionally where possible.

Command idempotency uses `(cooperative_id, operation_type, idempotency_key)` and a canonical request hash, actor/client, state, result, and retention metadata. Same key/same hash returns original result; same key/different hash conflicts. Unique constraints/locking serialize retries. Financial records must outlive relevant retry, dispute, and reconciliation periods.

## Jobs and scheduling

Workers run separately from web processes. Job envelopes carry job/cooperative/actor IDs, type/version, correlation ID, and payload, but are not authorization proof. Validate message schema, resolve cooperative, recheck lifecycle/permission, establish fresh tenant context and DB transaction, execute idempotently, record outcome, and retry only classified transient errors. Use bounded exponential backoff with jitter, maximum attempts/age, dead-letter and audited replay. Scheduled work enumerates eligible tenants through a controlled platform service, then enqueues separate tenant jobs.

## Cache and files

Cache is disposable and never authorizes or decides funds availability. Tenant cache keys include cooperative, domain/resource, representation/version, and authorization scope when private. Invalidate after commit, preferably from outbox consumers. Cache misses/failures must remain safe.

Use private object storage, random object IDs, tenant-scoped prefixes, actual content/size validation, checksum, malware scan where appropriate, and encryption/TLS. Authorize ownership and permission before issuing short-lived signed URLs. Polymorphic `(owner_domain, owner_record_id)` is not an FK; use domain association tables or an enforced registry when integrity is required. Retention/deletion respects legal holds.

## Audit and observability

Audit records include actor/system, cooperative, action/resource, timestamp, correlation ID, outcome/reason, and minimal safe before/after data. Runtime roles cannot rewrite audit history. Hash chains need independently protected checkpoints. Structured logs/metrics avoid passwords, tokens, national IDs, full financial payloads, signed URLs, and high-cardinality tenant labels. Monitor outbox age, queue/dead letters, retries, idempotency conflicts, DB saturation/locks, RLS violations, cache lag, and file failures.
