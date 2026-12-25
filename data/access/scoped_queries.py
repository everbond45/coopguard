from typing import TypeVar

from django.db.models import QuerySet

from tenancy.context.current_tenant import get_tenant_context

ModelT = TypeVar("ModelT")


def for_current_tenant(queryset: QuerySet[ModelT]) -> QuerySet[ModelT]:
    """Scope a tenant-owned queryset; callers must still establish DB RLS context."""
    cooperative_id = get_tenant_context().cooperative_id
    return queryset.filter(cooperative_id=cooperative_id)
