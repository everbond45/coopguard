import re
from collections.abc import Iterable

from django.db import connection


ROLE_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_$]*$")


def quote_identifier(identifier: str) -> str:
    if not ROLE_RE.fullmatch(identifier):
        raise ValueError("Invalid PostgreSQL identifier")
    return connection.ops.quote_name(identifier)


def install_tenant_rls(
    *,
    table: str,
    policy: str,
    cooperative_column: str = "cooperative_id",
) -> None:
    quoted_table = quote_identifier(table)
    quoted_policy = quote_identifier(policy)
    quoted_column = quote_identifier(cooperative_column)
    with connection.cursor() as cursor:
        cursor.execute(f"ALTER TABLE {quoted_table} ENABLE ROW LEVEL SECURITY")
        cursor.execute(f"ALTER TABLE {quoted_table} FORCE ROW LEVEL SECURITY")
        cursor.execute(f"DROP POLICY IF EXISTS {quoted_policy} ON {quoted_table}")
        cursor.execute(
            f"""
            CREATE POLICY {quoted_policy} ON {quoted_table}
            USING (
                {quoted_column} =
                NULLIF(current_setting('app.current_cooperative_id', true), '')::uuid
            )
            WITH CHECK (
                {quoted_column} =
                NULLIF(current_setting('app.current_cooperative_id', true), '')::uuid
            )
            """
        )


def install_composite_foreign_key(
    *,
    constraint_name: str,
    child_table: str,
    parent_table: str,
    foreign_columns: Iterable[str],
    parent_columns: Iterable[str],
) -> None:
    child = quote_identifier(child_table)
    parent = quote_identifier(parent_table)
    constraint = quote_identifier(constraint_name)
    child_columns = ", ".join(quote_identifier(column) for column in foreign_columns)
    parent_columns_sql = ", ".join(
        quote_identifier(column) for column in parent_columns
    )
    with connection.cursor() as cursor:
        cursor.execute(
            f"ALTER TABLE {child} DROP CONSTRAINT IF EXISTS {constraint}"
        )
        cursor.execute(
            f"""
            ALTER TABLE {child}
            ADD CONSTRAINT {constraint}
            FOREIGN KEY ({child_columns})
            REFERENCES {parent} ({parent_columns_sql})
            """
        )
