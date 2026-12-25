from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from access.models import (
    PlatformSupportGrant,
    Role,
    RolePermission,
    RoleAssignment,
)
from data.database.tenant_sql import set_database_tenant
from domains.membership.models import (
    CooperativeMembership,
    MemberIdentityLink,
)
from identity.models import User


class CooperativeAuthorizationService:
    @staticmethod
    @transaction.atomic
    def create_role(*, cooperative_id: UUID, code: str, name: str) -> Role:
        set_database_tenant(cooperative_id)
        role = Role.objects.create(
            cooperative_id=cooperative_id,
            code=code,
            name=name,
        )
        return role

    @staticmethod
    @transaction.atomic
    def grant_permission(*, cooperative_id: UUID, role: Role, permission) -> RolePermission:
        set_database_tenant(cooperative_id)
        return RolePermission.objects.create(
            cooperative_id=cooperative_id,
            role=role,
            permission=permission,
        )

    @staticmethod
    @transaction.atomic
    def assign_role(*, cooperative_id: UUID, role: Role, user: User) -> RoleAssignment:
        set_database_tenant(cooperative_id)
        return RoleAssignment.objects.create(
            cooperative_id=cooperative_id,
            role=role,
            user=user,
            status=RoleAssignment.Status.ACTIVE,
        )
    @staticmethod
    def effective_permissions(*, cooperative_id: UUID, user: User) -> set[str]:
        assignments = (
            RoleAssignment.objects.filter(
                cooperative_id=cooperative_id,
                user=user,
                status=RoleAssignment.Status.ACTIVE,
                role__is_active=True,
            )
            .select_related("role")
            .prefetch_related("role__permissions")
        )
        return {
            permission.codename
            for assignment in assignments
            for permission in assignment.role.permissions.all()
        }

    @staticmethod
    def has_cooperative_membership(*, cooperative_id: UUID, user: User) -> bool:
        return (
            MemberIdentityLink.objects.filter(
                cooperative_id=cooperative_id,
                user=user,
                status=MemberIdentityLink.Status.ACTIVE,
                member_profile__status="ACTIVE",
            )
            .filter(
                member_profile__membership_episodes__status=CooperativeMembership.Status.ACTIVE
            )
            .exists()
        )

    @staticmethod
    def require_permission(
        *,
        cooperative_id: UUID,
        user: User,
        permission: str,
    ) -> None:
        if permission not in CooperativeAuthorizationService.effective_permissions(
            cooperative_id=cooperative_id,
            user=user,
        ):
            raise PermissionDenied("The user lacks the required cooperative permission")

    @staticmethod
    def has_platform_support(
        *,
        cooperative_id: UUID,
        user: User,
        permission: str,
    ) -> bool:
        now = timezone.now()
        grants = PlatformSupportGrant.objects.filter(
            cooperative_id=cooperative_id,
            user=user,
            status=PlatformSupportGrant.Status.ACTIVE,
            starts_at__lte=now,
            expires_at__gt=now,
        )
        scoped_grant = False
        for grant in grants:
            if grant.scope == "*" or grant.scope == permission:
                scoped_grant = True
                break
            if permission.endswith(f".{grant.scope}"):
                scoped_grant = True
                break
        if not scoped_grant:
            return False
        return user.platform_role_assignments.filter(
            is_active=True,
            role__permissions__codename=permission,
        ).exists()
