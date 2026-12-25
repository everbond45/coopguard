from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from data.database.tenant_sql import set_database_tenant
from domains.membership.models import (
    CooperativeMembership,
    MemberIdentityLink,
    MemberProfile,
)
from identity.models import User
from coopguard_platform.models import Cooperative


class MembershipService:
    @staticmethod
    @transaction.atomic
    def create_profile(
        *,
        cooperative: Cooperative,
        member_number: str,
        first_name: str,
        last_name: str,
        email: str = "",
        phone: str = "",
    ) -> MemberProfile:
        set_database_tenant(cooperative.id)
        if cooperative.status not in {Cooperative.Status.PENDING, Cooperative.Status.ACTIVE}:
            raise ValidationError("Member profiles cannot be created for suspended or closed cooperatives")
        profile = MemberProfile(
            cooperative=cooperative,
            member_number=member_number.strip(),
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            email=email.strip(),
            phone=phone.strip(),
            status=MemberProfile.Status.ACTIVE,
        )
        profile.full_clean()
        profile.save()
        return profile

    @staticmethod
    @transaction.atomic
    def link_identity(
        *,
        cooperative: Cooperative,
        profile: MemberProfile,
        user: User,
    ) -> MemberIdentityLink:
        set_database_tenant(cooperative.id)
        if profile.cooperative_id != cooperative.id:
            raise ValidationError("Profile does not belong to the cooperative")
        if not user.is_active:
            raise ValidationError("Inactive users cannot be linked")
        if MemberIdentityLink.objects.filter(
            cooperative=cooperative,
            user=user,
            status=MemberIdentityLink.Status.ACTIVE,
        ).exists():
            raise ValidationError("User already has an active identity link in this cooperative")
        if MemberIdentityLink.objects.filter(
            cooperative=cooperative,
            member_profile=profile,
            status=MemberIdentityLink.Status.ACTIVE,
        ).exists():
            raise ValidationError("Member profile already has an active identity link")
        link = MemberIdentityLink(
            cooperative=cooperative,
            member_profile=profile,
            user=user,
            status=MemberIdentityLink.Status.ACTIVE,
        )
        link.save()
        return link

    @staticmethod
    @transaction.atomic
    def activate_membership(
        *,
        cooperative: Cooperative,
        profile: MemberProfile,
        starts_on: date,
    ) -> CooperativeMembership:
        set_database_tenant(cooperative.id)
        if profile.cooperative_id != cooperative.id:
            raise ValidationError("Profile does not belong to the cooperative")
        if cooperative.status != Cooperative.Status.ACTIVE:
            raise ValidationError("Membership cannot be activated for an inactive cooperative")
        if CooperativeMembership.objects.filter(
            cooperative=cooperative,
            member_profile=profile,
            status=CooperativeMembership.Status.ACTIVE,
        ).exists():
            raise ValidationError("Profile already has an active membership episode")

        profile.status = MemberProfile.Status.ACTIVE
        profile.save(update_fields=("status", "updated_at"))
        episode = CooperativeMembership(
            cooperative=cooperative,
            member_profile=profile,
            status=CooperativeMembership.Status.ACTIVE,
            starts_on=starts_on,
        )
        episode.save()
        return episode

    @staticmethod
    @transaction.atomic
    def terminate_membership(
        *,
        cooperative: Cooperative,
        profile: MemberProfile,
        reason: str,
        ends_on: date,
    ) -> CooperativeMembership:
        set_database_tenant(cooperative.id)
        if not reason.strip():
            raise ValidationError("Membership termination reason is required")
        episode = CooperativeMembership.objects.select_for_update().filter(
            cooperative=cooperative,
            member_profile=profile,
            status__in={
                CooperativeMembership.Status.ACTIVE,
                CooperativeMembership.Status.SUSPENDED,
            },
        ).first()
        if episode is None:
            raise ValidationError("No active membership episode exists")
        episode.status = CooperativeMembership.Status.TERMINATED
        episode.ends_on = ends_on
        episode.reason = reason.strip()
        episode.save(update_fields=("status", "ends_on", "reason", "updated_at"))

        profile.status = MemberProfile.Status.TERMINATED
        profile.save(update_fields=("status", "updated_at"))

        MemberIdentityLink.objects.filter(
            cooperative=cooperative,
            member_profile=profile,
            status=MemberIdentityLink.Status.ACTIVE,
        ).update(
            status=MemberIdentityLink.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        return episode

    @staticmethod
    @transaction.atomic
    def suspend_membership(
        *,
        cooperative: Cooperative,
        profile: MemberProfile,
        reason: str,
    ) -> CooperativeMembership:
        set_database_tenant(cooperative.id)
        if not reason.strip():
            raise ValidationError("Membership suspension reason is required")
        episode = CooperativeMembership.objects.select_for_update().filter(
            cooperative=cooperative,
            member_profile=profile,
            status=CooperativeMembership.Status.ACTIVE,
        ).first()
        if episode is None:
            raise ValidationError("No active membership episode exists")
        episode.status = CooperativeMembership.Status.SUSPENDED
        episode.reason = reason.strip()
        episode.save(update_fields=("status", "reason", "updated_at"))

        profile.status = MemberProfile.Status.SUSPENDED
        profile.save(update_fields=("status", "updated_at"))
        return episode

    @staticmethod
    @transaction.atomic
    def reactivate_membership(
        *,
        cooperative: Cooperative,
        profile: MemberProfile,
    ) -> CooperativeMembership:
        set_database_tenant(cooperative.id)
        if cooperative.status != Cooperative.Status.ACTIVE:
            raise ValidationError("Membership cannot be reactivated for an inactive cooperative")
        episode = CooperativeMembership.objects.select_for_update().filter(
            cooperative=cooperative,
            member_profile=profile,
            status=CooperativeMembership.Status.SUSPENDED,
        ).first()
        if episode is None:
            raise ValidationError("No suspended membership episode exists")
        episode.status = CooperativeMembership.Status.ACTIVE
        episode.save(update_fields=("status", "updated_at"))

        profile.status = MemberProfile.Status.ACTIVE
        profile.save(update_fields=("status", "updated_at"))
        return episode
