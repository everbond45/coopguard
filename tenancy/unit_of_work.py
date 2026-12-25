from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import UUID

from django.db import transaction

from data.database.tenant_sql import clear_database_tenant, set_database_tenant
from tenancy.context.context_validation import validate_tenant_context
from tenancy.context.current_tenant import (
    TenantContext,
    reset_tenant_context,
    set_tenant_context,
)


class TenantUnitOfWork:
    """Authorize once, set transaction-local RLS context, and restore Python context."""

    def __init__(
        self,
        *,
        cooperative_id: UUID,
        actor_user_id: UUID,
        request_id: str,
        access_scope: str = "cooperative",
        authorize: Callable[[TenantContext], None],
        using: str = "default",
    ) -> None:
        self.context = TenantContext(
            cooperative_id=cooperative_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            access_scope=access_scope,
        )
        self.authorize = authorize
        self.using = using

    @contextmanager
    def execute(self) -> Iterator[TenantContext]:
        validate_tenant_context(self.context)
        self.authorize(self.context)

        token = set_tenant_context(self.context)
        try:
            with transaction.atomic(using=self.using):
                set_database_tenant(self.context.cooperative_id, using=self.using)
                try:
                    yield self.context
                finally:
                    clear_database_tenant(using=self.using)
        finally:
            reset_tenant_context(token)
