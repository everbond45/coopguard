# Accounting domain — double-entry general ledger

**Status:** Phase 3 foundation implemented. Savings, shares, loans and penalties remain out of scope.

## Ownership and core records

Accounting owns chart of accounts, periods, journal entries/lines, posting-rule versions, closures, and rebuildable balance projections. Operational domains own deposits, repayments, stock movements, and other source records; they request postings through a controlled accounting service and never write journal lines directly.

Tenant-owned tables carry `cooperative_id NOT NULL`, RLS, and tenant-aware FKs. Chart accounts are unique by `(cooperative_id, code)` and `(cooperative_id, id)`, have type/normal balance/postability/status, and cannot form hierarchy cycles. Periods have date range and OPEN/CLOSING/CLOSED lifecycle, no unintended overlap, and privileged audited reopening. Journal headers preserve cooperative, journal number, source identity, period, transaction/effective date, currency, status, actor/timestamps, and optional reversal reference. Lines reference same-tenant journal/account, have unique line numbers, and non-negative debit/credit with exactly one positive side.

## Posting invariants

Every posted journal has at least two lines and balances independently per currency. Store currency on the journal and validate line currency. A row-level CHECK cannot validate aggregate totals. Use service validation plus a deferred database constraint trigger that validates final posted state at transaction end. Test inserts, updates, deletes, and status transitions. Runtime privileges/triggers must prevent direct rewrite of posted headers or lines; correct errors with a separate reversal and, if needed, replacement entry.

## Posting transaction

Within one `transaction.atomic()` and transaction-local tenant RLS context: validate actor and source tenant; lock source/period; verify source eligibility, idempotency, open period, and dates; resolve immutable posting-rule version; validate same-tenant active/postable accounts; construct amounts with `Decimal`; validate line count and per-currency balance; persist entry/lines; perform controlled POSTED transition; write outbox and required audit event; commit. Any required failure rolls back the financial source and journal together. Do not accept arbitrary account IDs or debit/credit lines from untrusted callers.

Source posting identity must be stable and unique under the posting policy. Reversal remains in the same cooperative, references original, preserves actor/time/reason, and does not silently backdate into a closed period. Creator/poster separation is enforced when policy requires it through action permissions and recorded decisions, not role-name checks.

## Phase 3 implementation

The chart, cooperative currency policies, posting-rule versions, periods, journal entries, journal lines, idempotency records and append-only audit events are tenant-owned PostgreSQL tables in `public` under the accepted temporary physical-schema baseline.

### Controlled posting contract

Future operational domains must call `ControlledJournalPostingService.post(JournalPostingRequest)` within the same outer `django.db.transaction.atomic()` used for the source business transaction. They must not insert `JournalEntry` or `JournalLine` records directly. `JournalPostingRequest` carries cooperative and actor IDs, a unique operation key, source transaction identity, posting-rule code/version, period, currency, transaction date and `JournalLineRequest` debit/credit lines.

The caller should establish the cooperative context only through `TenantUnitOfWork` or `set_database_tenant()` inside an active transaction. The posting service revalidates the actor and cooperative permission `accounting.post`, locks period/rule/accounts and creates the journal, lines, audit event and idempotency state atomically.

Reversals use `JournalReversalService.reverse(ReversalRequest)`. A reversal is a new balanced posted journal with opposite debit/credit sides and `reverse_of_id` pointing to the original journal. The original journal is marked `REVERSED` by a tenant-context and permission-checked security-definer database function.

### Database enforcement

- RLS and FORCE RLS protect all accounting tables.
- Composite foreign keys keep accounts, periods, posting-rule versions, journal entries and journal lines inside the same cooperative.
- A deferred constraint trigger verifies every posted journal has at least two lines and balances independently under the journal currency.
- A second trigger prevents runtime-role updates/deletes of posted/reversed journals and posted/reversed journal lines.
- Accounting audit events are append-only.
- Runtime privileges do not include updates or deletes for journal headers or lines.
- Period close/reopen operations use security-definer SQL functions that require tenant context and database-checked cooperative permissions.

### Currency policy

The repository does not seed a global currency chart or rounding policy. Each cooperative must explicitly create `CooperativeCurrency` records with ISO-style three-letter code, decimal places and one of `HALF_UP`, `HALF_EVEN`, or `DOWN`. Posting rejects amounts that cannot be represented exactly under the configured policy; it does not silently round financial facts.

## Close, balances, and tests

Closing locks the period, blocks new postings, checks journal balance and source reconciliations, reconciles control accounts, snapshots evidence, records actor/time/totals, then closes. Reopen requires explicit permission, reason, approval if configured, and audit.

Ledger balances are rebuildable projections, never direct financial facts. Verify trial balance, account opening + movement = closing, subledger control-account reconciliation, and deterministic rebuilds. PostgreSQL tests must cover balanced/unbalanced commits (including bypass of service validation), currencies, cross-tenant references, inactive accounts, closed periods, runtime-role immutability, reversal, concurrent duplicate posting, atomic rollback, projections, and Decimal rounding.
