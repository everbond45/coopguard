from collections.abc import Callable
from uuid import UUID

from tenancy.context.context_validation import validate_tenant_context
from tenancy.context.current_tenant import TenantContext


class TenantResolver:
    """Resolve trusted context only after authorization has been supplied by the caller."""

    def resolve(
        self,
        *,
        cooperative_id: UUID,
        actor_user_id: UUID,
        request_id: str,
        access_scope: str,
        authorize: Callable[[TenantContext], None],
    ) -> TenantContext:
        context = TenantContext(
            cooperative_id=cooperative_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            access_scope=access_scope,
        )
        validate_tenant_context(context)
        authorize(context)
        return context
