import os

from django.db import migrations, models

from data.migrations.tenant import install_composite_foreign_key, install_tenant_rls


TABLES = (
    "tenancy_tenant_probe",
    "tenancy_tenant_probe_child",
)


def apply_tenant_security(apps, schema_editor):
    for table in TABLES:
        install_tenant_rls(
            table=table,
            policy=f"{table}_cooperative_policy",
        )

    install_composite_foreign_key(
        constraint_name="tenant_probe_child_parent_same_tenant_fk",
        child_table="tenancy_tenant_probe_child",
        parent_table="tenancy_tenant_probe",
        foreign_columns=("cooperative_id", "parent_id"),
        parent_columns=("cooperative_id", "id"),
    )

    runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
    from data.migrations.tenant import quote_identifier

    quoted_role = quote_identifier(runtime_role)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"GRANT USAGE ON SCHEMA public TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
            f"{quote_identifier('tenancy_tenant_probe')} TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
            f"{quote_identifier('tenancy_tenant_probe_child')} TO {quoted_role}"
        )


def remove_tenant_security(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "ALTER TABLE tenancy_tenant_probe_child "
            "DROP CONSTRAINT IF EXISTS tenant_probe_child_parent_same_tenant_fk"
        )
        for table in TABLES:
            cursor.execute(f"DROP POLICY IF EXISTS {table}_cooperative_policy ON {table}")
            cursor.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            cursor.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="TenantProbe",
            fields=[
                (
                    "id",
                    models.UUIDField(primary_key=True, serialize=False),
                ),
                ("cooperative_id", models.UUIDField()),
                ("name", models.CharField(max_length=100)),
            ],
            options={
                "db_table": "tenancy_tenant_probe",
            },
        ),
        migrations.AddConstraint(
            model_name="tenantprobe",
            constraint=models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="tenant_probe_cooperative_id_id_uk",
            ),
        ),
        migrations.CreateModel(
            name="TenantProbeChild",
            fields=[
                (
                    "id",
                    models.UUIDField(primary_key=True, serialize=False),
                ),
                ("cooperative_id", models.UUIDField()),
                ("parent_id", models.UUIDField()),
                ("name", models.CharField(max_length=100)),
            ],
            options={
                "db_table": "tenancy_tenant_probe_child",
            },
        ),
        migrations.AddConstraint(
            model_name="tenantprobechild",
            constraint=models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="tenant_probe_child_cooperative_id_id_uk",
            ),
        ),
        migrations.RunPython(apply_tenant_security, remove_tenant_security),
    ]
