from uuid import UUID

from django.db import connections


def set_database_tenant(cooperative_id: UUID, *, using: str = "default") -> None:
    connection = connections[using]
    if not connection.in_atomic_block:
        raise RuntimeError("Tenant database context requires an active transaction")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.current_cooperative_id', %s, true)",
            [str(cooperative_id)],
        )


def clear_database_tenant(*, using: str = "default") -> None:
    connection = connections[using]
    if not connection.in_atomic_block:
        raise RuntimeError("Tenant database context requires an active transaction")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.current_cooperative_id', '', true)",
            [],
        )
