import os

from django.db import migrations

from data.migrations.tenant import install_composite_foreign_key, install_tenant_rls, quote_identifier


TENANT_TABLES = (
    "membership_member_profiles",
    "membership_cooperative_memberships",
    "membership_member_identity_links",
)


def apply_security(apps, schema_editor):
    for table in TENANT_TABLES:
        install_tenant_rls(table=table, policy=f"{table}_cooperative_policy")

    install_composite_foreign_key(
        constraint_name="membership_episode_profile_same_tenant_fk",
        child_table="membership_cooperative_memberships",
        parent_table="membership_member_profiles",
        foreign_columns=("cooperative_id", "member_profile_id"),
        parent_columns=("cooperative_id", "id"),
    )
    install_composite_foreign_key(
        constraint_name="member_identity_profile_same_tenant_fk",
        child_table="membership_member_identity_links",
        parent_table="membership_member_profiles",
        foreign_columns=("cooperative_id", "member_profile_id"),
        parent_columns=("cooperative_id", "id"),
    )

    runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
    quoted_role = quote_identifier(runtime_role)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"GRANT USAGE ON SCHEMA public TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted_role}"
        )
        for table in TENANT_TABLES:
            cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
                f"{quote_identifier(table)} TO {quoted_role}"
            )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS membership_one_active_episode
            ON membership_cooperative_memberships (cooperative_id, member_profile_id)
            WHERE status = 'ACTIVE'
            """
        )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS identity_one_active_link_per_profile
            ON membership_member_identity_links (cooperative_id, member_profile_id)
            WHERE status = 'ACTIVE'
            """
        )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS identity_one_active_link_per_user
            ON membership_member_identity_links (cooperative_id, user_id)
            WHERE status = 'ACTIVE'
            """
        )


def remove_security(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        for index in (
            "membership_one_active_episode",
            "identity_one_active_link_per_profile",
            "identity_one_active_link_per_user",
        ):
            cursor.execute(f"DROP INDEX IF EXISTS {index}")
        cursor.execute(
            "ALTER TABLE membership_cooperative_memberships "
            "DROP CONSTRAINT IF EXISTS membership_episode_profile_same_tenant_fk"
        )
        cursor.execute(
            "ALTER TABLE membership_member_identity_links "
            "DROP CONSTRAINT IF EXISTS member_identity_profile_same_tenant_fk"
        )
        for table in TENANT_TABLES:
            cursor.execute(f"DROP POLICY IF EXISTS {table}_cooperative_policy ON {table}")
            cursor.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            cursor.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")


class Migration(migrations.Migration):
    dependencies = [
        ("membership", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_security, remove_security),
    ]
