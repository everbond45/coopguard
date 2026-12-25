import os
import uuid

import psycopg
from django.db import connection
from django.test import TransactionTestCase

from data.database.tenant_sql import set_database_tenant
from tenancy.context.current_tenant import get_tenant_context
from tenancy.resolution.tenant_resolver import TenantResolver
from tenancy.unit_of_work import TenantUnitOfWork


TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")
ACTOR = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


class RuntimeConnectionMixin:
    def runtime_connection(self):
        return psycopg.connect(
            dbname=connection.settings_dict["NAME"],
            user=os.environ["PGRUNTIME_USER"],
            password=os.environ["PGRUNTIME_PASSWORD"],
            host=os.environ.get("PGHOST", "127.0.0.1"),
            port=os.environ.get("PGPORT", "55432"),
        )

    def set_tenant(self, cursor, cooperative_id):
        cursor.execute(
            "SELECT set_config('app.current_cooperative_id', %s, true)",
            [str(cooperative_id)],
        )


class PostgresTenantFoundationTests(RuntimeConnectionMixin, TransactionTestCase):
    reset_sequences = True

    def test_runtime_role_cannot_bypass_rls_or_bypass_catalog(self):
        with self.runtime_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT current_user, rolsuper, rolinherit, rolbypassrls "
                    "FROM pg_roles WHERE rolname = current_user"
                )
                role_name, superuser, inherit, bypass = cursor.fetchone()
                self.assertEqual(role_name, os.environ["PGRUNTIME_USER"])
                self.assertFalse(superuser)
                self.assertFalse(bypass)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT tableowner
                FROM pg_tables
                WHERE schemaname = 'public'
                  AND tablename = 'tenancy_tenant_probe'
                """
            )
            owner = cursor.fetchone()[0]
            self.assertNotEqual(owner, os.environ["PGRUNTIME_USER"])

    def test_missing_context_and_cross_tenant_reads_and_writes(self):
        parent_a = uuid.uuid4()
        with self.runtime_connection() as conn:
            with conn.transaction():
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_cooperative_id', '', true)"
                    )
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        cursor.execute(
                            "INSERT INTO tenancy_tenant_probe "
                            "(id, cooperative_id, name) VALUES (%s, %s, %s)",
                            [uuid.uuid4(), str(TENANT_A), "missing-context"],
                        )

            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_A)
                    cursor.execute(
                        "INSERT INTO tenancy_tenant_probe "
                        "(id, cooperative_id, name) VALUES (%s, %s, %s)",
                        [parent_a, str(TENANT_A), "Tenant A"],
                    )
                    cursor.execute(
                        "SELECT id FROM tenancy_tenant_probe "
                        "WHERE cooperative_id = %s",
                        [str(TENANT_A)],
                    )
                    self.assertEqual(cursor.fetchone()[0], parent_a)

            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_B)
                    cursor.execute(
                        "SELECT id FROM tenancy_tenant_probe "
                        "WHERE id = %s",
                        [parent_a],
                    )
                    self.assertIsNone(cursor.fetchone())
                    cursor.execute(
                        "UPDATE tenancy_tenant_probe "
                        "SET name = %s WHERE id = %s",
                        ["stolen", parent_a],
                    )
                    self.assertEqual(cursor.rowcount, 0)

    def test_mismatched_write_and_composite_foreign_key_are_rejected(self):
        parent_a = uuid.uuid4()
        with self.runtime_connection() as conn:
            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_A)
                    cursor.execute(
                        "INSERT INTO tenancy_tenant_probe "
                        "(id, cooperative_id, name) VALUES (%s, %s, %s)",
                        [parent_a, str(TENANT_A), "Tenant A"],
                    )
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                        cursor.execute(
                            "INSERT INTO tenancy_tenant_probe "
                            "(id, cooperative_id, name) VALUES (%s, %s, %s)",
                            [uuid.uuid4(), str(TENANT_B), "mismatch"],
                        )

            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_A)
                    with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                        cursor.execute(
                            "INSERT INTO tenancy_tenant_probe_child "
                            "(id, cooperative_id, parent_id, name) "
                            "VALUES (%s, %s, %s, %s)",
                            [uuid.uuid4(), str(TENANT_A), uuid.uuid4(), "cross-tenant"],
                        )

    def test_connection_reuse_does_not_leak_tenant_context(self):
        with self.runtime_connection() as conn:
            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_A)
                    cursor.execute(
                        "SELECT set_config('app.current_cooperative_id', %s, true)",
                        [str(TENANT_A)],
                    )
            with conn.transaction():
                with conn.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_cooperative_id', '', true)"
                    )
                    cursor.execute("SELECT COUNT(*) FROM tenancy_tenant_probe")
                    self.assertEqual(cursor.fetchone()[0], 0)

    def test_rls_catalog_and_policies(self):
        with connection.cursor() as cursor:
            for table in (
                "tenancy_tenant_probe",
                "tenancy_tenant_probe_child",
            ):
                cursor.execute(
                    """
                    SELECT relrowsecurity, relforcerowsecurity
                    FROM pg_class
                    WHERE oid = %s::regclass
                    """,
                    [table],
                )
                rls_enabled, rls_forced = cursor.fetchone()
                self.assertTrue(rls_enabled)
                self.assertTrue(rls_forced)

                cursor.execute(
                    """
                    SELECT polpermissive, polroles
                    FROM pg_policy
                    JOIN pg_class ON pg_class.oid = pg_policy.polrelid
                    WHERE pg_class.relname = %s
                    """,
                    [table],
                )
                policy = cursor.fetchall()
                self.assertEqual(len(policy), 1)
                self.assertTrue(policy[0][0])

    def test_context_restoration_and_authorization_gate(self):
        resolved = TenantResolver()
        calls = []

        context = resolved.resolve(
            cooperative_id=TENANT_A,
            actor_user_id=ACTOR,
            request_id="test-request",
            access_scope="cooperative",
            authorize=lambda item: calls.append(item),
        )
        self.assertEqual(len(calls), 1)

        uow = TenantUnitOfWork(
            cooperative_id=TENANT_A,
            actor_user_id=ACTOR,
            request_id="test-request",
            authorize=lambda item: None,
        )
        with uow.execute() as inside:
            self.assertEqual(get_tenant_context(), inside)
            set_database_tenant(TENANT_A)

        from tenancy.context.current_tenant import _current_tenant

        self.assertIsNone(_current_tenant.get())
