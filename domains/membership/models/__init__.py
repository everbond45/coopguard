import uuid

from django.db import models
from django.utils import timezone

from identity.models import User
from coopguard_platform.models import Cooperative


class MemberProfile(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="member_profiles",
    )
    member_number = models.CharField(max_length=100)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "membership_member_profiles"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="member_profile_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "member_number"),
                name="member_profile_cooperative_member_number_uk",
            ),
        ]


class CooperativeMembership(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    member_profile = models.ForeignKey(
        MemberProfile,
        on_delete=models.PROTECT,
        related_name="membership_episodes",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "membership_cooperative_memberships"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="membership_cooperative_id_id_uk",
            ),
        ]


class MemberIdentityLink(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(
        Cooperative,
        on_delete=models.PROTECT,
        related_name="identity_links",
    )
    member_profile = models.ForeignKey(
        MemberProfile,
        on_delete=models.PROTECT,
        related_name="identity_links",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="member_identity_links",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    linked_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "membership_member_identity_links"