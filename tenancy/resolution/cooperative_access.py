from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction

from access.services.cooperative_authorization import CooperativeAuthorizationService
from data.database.tenant_sql import set_database_tenant
from identity.models import User
from coopguard_platform.models import Cooperative
from tenancy.context.current_tenant import TenantContext


@transaction.atomic
def resolve_cooperative_access(
    *,
    cooperative_id: UUID,
    actor_user_id: UUID,
    request_id: str,
    required_permission: str | None = None,
    platform_support_permission: str | None = None,
) -> TenantContext:
    cooperative = Cooperative.objects.filter(id=cooperative_id).first()
    if cooperative is None:
        raise PermissionDenied("Cooperative not found")

    user = User.objects.filter(id=actor_user_id, is_active=True).first()
    if user is None:
        raise PermissionDenied("Active user identity not found")

    set_database_tenant(cooperative_id)

    if cooperative.status == Cooperative.Status.CLOSED:
        raise PermissionDenied("Closed cooperatives cannot initiate operations")
    if cooperative.status == Cooperative.Status.SUSPENDED:
        raise PermissionDenied("Suspended cooperatives cannot initiate operations")
    if cooperative.status != Cooperative.Status.ACTIVE:
        raise PermissionDenied("Cooperative is not active")

    membership_access = CooperativeAuthorizationService.has_cooperative_membership(
        cooperative_id=cooperative_id,
        user=user,
    )
    if membership_access:
        if required_permission is not None:
            CooperativeAuthorizationService.require_permission(
                cooperative_id=cooperative_id,
                user=user,
                permission=required_permission,
            )
        return TenantContext(
            cooperative_id=cooperative_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            access_scope="cooperative",
        )

    if (
        platform_support_permission is not None
        and CooperativeAuthorizationService.has_platform_support(
            cooperative_id=cooperative_id,
            user=user,
            permission=platform_support_permission,
        )
    ):
        return TenantContext(
            cooperative_id=cooperative_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            access_scope="platform",
        )

    raise PermissionDenied("User is not authorized for this cooperative")
