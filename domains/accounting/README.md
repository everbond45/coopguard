# Accounting domain — double-entry general ledger

**Status:** Design baseline; no accounting models, posting service, or database trigger are implemented. Build this foundation before savings/loans accounting integrations.

## Ownership and core records

Accounting owns chart of accounts, periods, journal entries/lines, posting-rule versions, closures, and rebuildable balance projections. Operational domains own deposits, repayments, stock movements, and other source records; they request postings through a controlled accounting service and never write journal lines directly.

Tenant-owned tables carry `cooperative_id NOT NULL`, RLS, and tenant-aware FKs. Chart accounts are unique by `(cooperative_id, code)` and `(cooperative_id, id)`, have type/normal balance/postability/status, and cannot form hierarchy cycles. Periods have date range and OPEN/CLOSING/CLOSED lifecycle, no unintended overlap, and privileged audited reopening. Journal headers preserve cooperative, journal number, source identity, period, transaction/effective date, currency, status, actor/timestamps, and optional reversal reference. Lines reference same-tenant journal/account, have unique line numbers, and non-negative debit/credit with exactly one positive side.

## Posting invariants

Every posted journal has at least two lines and balances independently per currency. Store currency on the journal and validate line currency. A row-level CHECK cannot validate aggregate totals. Use service validation plus a deferred database constraint trigger that validates final posted state at transaction end. Test inserts, updates, deletes, and status transitions. Runtime privileges/triggers must prevent direct rewrite of posted headers or lines; correct errors with a separate reversal and, if needed, replacement entry.

## Posting transaction

Within one `transaction.atomic()` and transaction-local tenant RLS context: validate actor and source tenant; lock source/period; verify source eligibility, idempotency, open period, and dates; resolve immutable posting-rule version; validate same-tenant active/postable accounts; construct amounts with `Decimal`; validate line count and per-currency balance; persist entry/lines; perform controlled POSTED transition; write outbox and required audit event; commit. Any required failure rolls back the financial source and journal together. Do not accept arbitrary account IDs or debit/credit lines from untrusted callers.

Source posting identity must be stable and unique under the posting policy. Reversal remains in the same cooperative, references original, preserves actor/time/reason, and does not silently backdate into a closed period. Creator/poster separation is enforced when policy requires it through action permissions and recorded decisions, not role-name checks.

## Close, balances, and tests

Closing locks the period, blocks new postings, checks journal balance and source reconciliations, reconciles control accounts, snapshots evidence, records actor/time/totals, then closes. Reopen requires explicit permission, reason, approval if configured, and audit.

Ledger balances are rebuildable projections, never direct financial facts. Verify trial balance, account opening + movement = closing, subledger control-account reconciliation, and deterministic rebuilds. PostgreSQL tests must cover balanced/unbalanced commits (including bypass of service validation), currencies, cross-tenant references, inactive accounts, closed periods, runtime-role immutability, reversal, concurrent duplicate posting, atomic rollback, projections, and Decimal rounding.
