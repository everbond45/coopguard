# ADR 0001: Start with the PostgreSQL public schema

## Status

Accepted for Phase 1.

## Context

CoopGuard requires shared tenant tables and cross-domain relationships. Django's migration behavior does not automatically implement a complete PostgreSQL domain-schema strategy.

## Decision

Keep tenant POC and future domain tables in the PostgreSQL `public` schema until a migration proof of concept proves Django migration, cross-schema FK, RLS, test-database and upgrade behavior.

Logical domain ownership remains in Django application packages. No database-per-cooperative or schema-per-cooperative will be added.

## Consequences

- RLS and composite foreign keys can be implemented and tested first.
- Physical domain schemas remain an explicit future migration.
- Django app labels must remain stable even if physical table placement later changes.
