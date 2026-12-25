from contextvars import ContextVar, Token
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class TenantContext:
    cooperative_id: UUID
    actor_user_id: UUID
    request_id: str
    access_scope: str


_current_tenant: ContextVar[TenantContext | None] = ContextVar(
    "coopguard_current_tenant", default=None
)


def set_tenant_context(context: TenantContext) -> Token[TenantContext | None]:
    return _current_tenant.set(context)


def get_tenant_context() -> TenantContext:
    context = _current_tenant.get()
    if context is None:
        raise RuntimeError("Tenant context is required for this operation")
    return context


def reset_tenant_context(token: Token[TenantContext | None]) -> None:
    _current_tenant.reset(token)
