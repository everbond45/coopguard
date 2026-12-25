# CoopGuard

Backend architecture scaffold for a multi-tenant cooperative management platform.

**Status:** Architecture baseline; not production-ready software. The domain models, migrations, tenant authorization, PostgreSQL RLS, composite foreign keys, accounting posting, workers, and operational controls described here are not yet implemented.

## Architecture documents

- [Architecture overview](docs/architecture/README.md)
- [Database and data integrity](data/README.md)
- [Tenancy and tenant isolation](tenancy/README.md)
- [Accounting ledger](domains/accounting/README.md)
- [Infrastructure](infrastructure/README.md)
- [Operations](operations/README.md)
- [Testing strategy](tests/README.md)

## Stack and setup

Python 3.13, Django 5.2, Django REST Framework, and PostgreSQL. Install the project and dependencies in a Python 3.13 environment, copy `.env.example` to `.env`, configure PostgreSQL, then run `python manage.py check` and `python manage.py runserver`.

Database settings use `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, and `PGPORT`. The test settings also use PostgreSQL; SQLite does not validate the required database guarantees.

## Important implementation gate

The directories describe logical ownership, not active PostgreSQL schemas. Django does not automatically map apps to schemas. Before domain tables are introduced, prove and document schema-aware migrations, cross-schema foreign keys, test database lifecycle, RLS, and deployment ordering. Until then, physical tables may remain in `public` as a documented temporary deviation. Never treat a client-supplied cooperative ID as authorization.
