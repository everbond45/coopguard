import os

from django.db import migrations

from data.migrations.tenant import install_composite_foreign_key, install_tenant_rls, quote_identifier


TENANT_TABLES = (
    "access_roles",
    "access_role_permissions",
    "access_role_assignments",
    "access_platform_support_grants",
)


def apply_security(apps, schema_editor):
    for table in TENANT_TABLES:
        install_tenant_rls(table=table, policy=f"{table}_cooperative_policy")

    install_composite_foreign_key(
        constraint_name="role_permission_role_same_tenant_fk",
        child_table="access_role_permissions",
        parent_table="access_roles",
        foreign_columns=("cooperative_id", "role_id"),
        parent_columns=("cooperative_id", "id"),
    )
    install_composite_foreign_key(
        constraint_name="role_assignment_role_same_tenant_fk",
        child_table="access_role_assignments",
        parent_table="access_roles",
        foreign_columns=("cooperative_id", "role_id"),
        parent_columns=("cooperative_id", "id"),
    )

    runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
    quoted_role = quote_identifier(runtime_role)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"GRANT USAGE ON SCHEMA public TO {quoted_role}")
        cursor.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted_role}")
        for table in TENANT_TABLES:
            cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
                f"{quote_identifier(table)} TO {quoted_role}"
            )
        for table in (
            "access_permissions",
            "access_platform_permissions",
            "access_platform_roles",
            "access_platform_role_permissions",
            "access_platform_role_assignments",
        ):
            cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
                f"{quote_identifier(table)} TO {quoted_role}"
            )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS role_assignment_one_active_role
            ON access_role_assignments (cooperative_id, user_id, role_id)
            WHERE status = 'ACTIVE'
            """
        )


def remove_security(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP INDEX IF EXISTS role_assignment_one_active_role")
        cursor.execute(
            "ALTER TABLE access_role_permissions "
            "DROP CONSTRAINT IF EXISTS role_permission_role_same_tenant_fk"
        )
        cursor.execute(
            "ALTER TABLE access_role_assignments "
            "DROP CONSTRAINT IF EXISTS role_assignment_role_same_tenant_fk"
        )
        for table in TENANT_TABLES:
            cursor.execute(f"DROP POLICY IF EXISTS {table}_cooperative_policy ON {table}")
            cursor.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            cursor.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")


class Migration(migrations.Migration):
    dependencies = [
        ("access", "0002_initial"),
    ]

    operations = [
        migrations.RunPython(apply_security, remove_security),
    ]
