from .current_tenant import TenantContext
from uuid import UUID


def validate_tenant_context(context: TenantContext) -> None:
    if context.access_scope not in {"cooperative", "platform"}:
        raise ValueError("Unsupported tenant access scope")
    if not context.request_id.strip():
        raise ValueError("A request or job correlation ID is required")
    if not isinstance(context.cooperative_id, UUID):
        raise ValueError("Cooperative ID must be a UUID")
    if not isinstance(context.actor_user_id, UUID):
        raise ValueError("Actor user ID must be a UUID")
