import uuid

from django.db import models
from django.utils import timezone

from identity.models import User
from coopguard_platform.models import Cooperative


class Permission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codename = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = "access_permissions"


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="roles",
    )
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    permissions = models.ManyToManyField(
        Permission,
        through="RolePermission",
        related_name="roles",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "access_roles"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="role_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "code"),
                name="role_cooperative_code_uk",
            ),
        ]


class RolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="role_permissions",
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.PROTECT)

    class Meta:
        db_table = "access_role_permissions"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "role", "permission"),
                name="role_permission_cooperative_role_permission_uk",
            ),
        ]


class RoleAssignment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="role_assignments",
    )
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="cooperative_role_assignments",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    granted_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "access_role_assignments"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="role_assignment_cooperative_id_id_uk",
            ),
        ]


class PlatformPermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codename = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)

    class Meta:
        db_table = "access_platform_permissions"


class PlatformRole(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    permissions = models.ManyToManyField(
        PlatformPermission,
        through="PlatformRolePermission",
        related_name="roles",
    )

    class Meta:
        db_table = "access_platform_roles"


class PlatformRolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(PlatformRole, on_delete=models.CASCADE)
    permission = models.ForeignKey(PlatformPermission, on_delete=models.PROTECT)

    class Meta:
        db_table = "access_platform_role_permissions"
        constraints = [
            models.UniqueConstraint(
                fields=("role", "permission"),
                name="platform_role_permission_uk",
            ),
        ]


class PlatformRoleAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="platform_role_assignments",
    )
    role = models.ForeignKey(PlatformRole, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)
    granted_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "access_platform_role_assignments"
        constraints = [
            models.UniqueConstraint(
                fields=("user", "role"),
                name="platform_role_assignment_user_role_uk",
            ),
        ]


class PlatformSupportGrant(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="support_grants",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="platform_support_grants",
    )
    reason = models.TextField()
    scope = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    starts_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "access_platform_support_grants"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="support_grant_cooperative_id_id_uk",
            ),
        ]