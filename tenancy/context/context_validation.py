from .current_tenant import TenantContext


def validate_tenant_context(context: TenantContext) -> None:
    if context.access_scope not in {"cooperative", "platform"}:
        raise ValueError("Unsupported tenant access scope")
    if not context.request_id.strip():
        raise ValueError("A request or job correlation ID is required")
