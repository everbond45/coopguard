import os

from django.db import migrations

from data.migrations.tenant import quote_identifier


def grant_runtime_access(apps, schema_editor):
    runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
    quoted_role = quote_identifier(runtime_role)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"GRANT USAGE ON SCHEMA public TO {quoted_role}")
        cursor.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted_role}")
        for table in (
            "identity_user",
            "django_session",
            "platform_cooperatives",
        ):
            cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
                f"{quote_identifier(table)} TO {quoted_role}"
            )


def revoke_runtime_access(apps, schema_editor):
    runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
    quoted_role = quote_identifier(runtime_role)
    with schema_editor.connection.cursor() as cursor:
        for table in ("identity_user", "django_session"):
            cursor.execute(
                f"REVOKE ALL ON {quote_identifier(table)} FROM {quoted_role}"
            )


class Migration(migrations.Migration):
    dependencies = [
        ("identity", "0001_initial"),
        ("sessions", "0001_initial"),
        ("coopguard_platform", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(grant_runtime_access, revoke_runtime_access),
    ]
