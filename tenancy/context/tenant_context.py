from contextlib import contextmanager
from collections.abc import Iterator

from .current_tenant import (
    TenantContext,
    reset_tenant_context,
    set_tenant_context,
)


@contextmanager
def tenant_context(context: TenantContext) -> Iterator[TenantContext]:
    """Set request/job-local context and reliably restore the previous value."""
    token = set_tenant_context(context)
    try:
        yield context
    finally:
        reset_tenant_context(token)
