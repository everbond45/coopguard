# 2. Accounting currency and period policy

Date: 2026-12-25

## Status

Proposed for approval. The implementation supports the policy shape but does not assume a global currency or rounding standard.

## Context

The approved architecture requires currency-aware journal balancing and controlled accounting periods, but it did not specify supported currencies, decimal precision or a rounding mode.

## Decision

For this implementation, `CooperativeCurrency` records are cooperative-owned and mandatory before posting. Each record defines:

- a three-letter currency code;
- decimal places from 0 through 8; and
- an explicit rounding mode: half-up, half-even or round toward zero.

Amounts are converted with Python `Decimal`; the posting service rejects rather than silently rounds a value that cannot be represented exactly under the configured currency policy.

Accounting periods are owned by each cooperative, have strict start-before-end dates, cannot overlap, and require explicit close/reopen services. The reopen operation requires `accounting.period.reopen`, a reason and audit evidence.

## Alternatives considered

1. A global two-decimal currency policy would be simple but could incorrectly represent currencies with zero, three or more decimal places.
2. Floating-point values were rejected because they cannot provide deterministic financial arithmetic.
3. Silent rounding was rejected because it can change financial facts.

## Consequences

- Future module integrations must configure a currency policy before posting.
- The approved decimal places and rounding mode remain business decisions for real currencies.
- Cooperative-specific policy changes do not rewrite historical journals.
- Journal balancing remains exact within the configured scale.

## Security impact

Runtime database privileges, RLS and deferred constraint triggers enforce tenant and balance invariants. Period close/reopen functions verify cooperative tenant context and database permissions.

## Migration and rollback

The accounting foundation migrations add cooperative-owned policy records and are backward-compatible with no prior accounting data. Rolling back removes accounting tables, triggers, functions, RLS and grants; it must not be used after financial facts exist.
