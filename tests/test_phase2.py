import os
import uuid
from datetime import date
from datetime import timedelta

import psycopg
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from access.models import (
    Permission,
    PlatformPermission,
    PlatformRole,
    PlatformRoleAssignment,
    PlatformRolePermission,
    PlatformSupportGrant,
)
from coopguard_platform.models import Cooperative
from coopguard_platform.services import CooperativeLifecycleService
from domains.membership.models import (
    CooperativeMembership,
    MemberIdentityLink,
    MemberProfile,
)
from domains.membership.services import MembershipService
from identity.services import AuthenticationService
from access.services import CooperativeAuthorizationService
from data.database.tenant_sql import set_database_tenant
from tenancy.resolution import resolve_cooperative_access


TENANT_A = uuid.UUID("11111111-1111-1111-1111-111111111111")
TENANT_B = uuid.UUID("22222222-2222-2222-2222-222222222222")


class RuntimeConnectionMixin:
    def runtime_connection(self):
        return psycopg.connect(
            dbname=connection.settings_dict["NAME"],
            user=os.environ["PGRUNTIME_USER"],
            password=os.environ["PGRUNTIME_PASSWORD"],
            host=os.environ.get("PGHOST", "127.0.0.1"),
            port=os.environ.get("PGPORT", "55432"),
        )

    def set_tenant(self, cursor, cooperative_id):
        cursor.execute(
            "SELECT set_config('app.current_cooperative_id', %s, true)",
            [str(cooperative_id)],
        )


class Phase2PostgresTests(RuntimeConnectionMixin, TransactionTestCase):
    reset_sequences = True

    def make_cooperative(self, cooperative_id, name):
        cooperative = Cooperative.objects.create(
            id=cooperative_id,
            name=name,
            registration_number=f"REG-{cooperative_id}",
            status=Cooperative.Status.PENDING,
        )
        return CooperativeLifecycleService.transition(
            cooperative,
            Cooperative.Status.ACTIVE,
            reason="Test activation",
        )

    def make_member(self, cooperative, number):
        profile = MembershipService.create_profile(
            cooperative=cooperative,
            member_number=number,
            first_name="Test",
            last_name="Member",
        )
        MembershipService.activate_membership(
            cooperative=cooperative,
            profile=profile,
            starts_on=date.today(),
        )
        return profile

    def make_user(self, username):
        return AuthenticationService.create_user(
            username=username,
            email=f"{username}@example.test",
            password="Strong-Phase2-Password!",
        )

    def test_user_creation_authentication_activation_and_password_change(self):
        user = self.make_user("phase2-user")
        authenticated = AuthenticationService.authenticate(
            username="phase2-user",
            password="Strong-Phase2-Password!",
        )
        self.assertEqual(authenticated, user)

        updated = AuthenticationService.change_password(
            user,
            old_password="Strong-Phase2-Password!",
            new_password="New-Strong-Phase2-Password!",
        )
        self.assertTrue(updated.check_password("New-Strong-Phase2-Password!"))

        reset_token = AuthenticationService.issue_password_reset_token(updated)
        reset = AuthenticationService.reset_password(
            updated,
            token=reset_token,
            new_password="Reset-Strong-Phase2-Password!",
        )
        self.assertTrue(reset.check_password("Reset-Strong-Phase2-Password!"))

        AuthenticationService.deactivate(user)
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertIsNone(
            AuthenticationService.authenticate(
                username="phase2-user",
                password="Reset-Strong-Phase2-Password!",
            )
        )

    def test_global_user_can_have_two_independent_cooperative_memberships(self):
        cooperative_a = self.make_cooperative(TENANT_A, "Tenant A")
        cooperative_b = self.make_cooperative(TENANT_B, "Tenant B")
        user = self.make_user("multi-tenant-user")

        profile_a = self.make_member(cooperative_a, "A-001")
        profile_b = self.make_member(cooperative_b, "B-001")
        MembershipService.link_identity(
            cooperative=cooperative_a,
            profile=profile_a,
            user=user,
        )
        MembershipService.link_identity(
            cooperative=cooperative_b,
            profile=profile_b,
            user=user,
        )

        permission_a = Permission.objects.create(
            codename="membership.view",
            name="View membership",
        )
        role_a = CooperativeAuthorizationService.create_role(
            cooperative_id=cooperative_a.id,
            code="MEMBER_A",
            name="Member A",
        )
        CooperativeAuthorizationService.grant_permission(
            cooperative_id=cooperative_a.id,
            role=role_a,
            permission=permission_a,
        )
        CooperativeAuthorizationService.assign_role(
            cooperative_id=cooperative_a.id,
            role=role_a,
            user=user,
        )

        context_a = resolve_cooperative_access(
            cooperative_id=cooperative_a.id,
            actor_user_id=user.id,
            request_id="phase2-a",
            required_permission="membership.view",
        )
        self.assertEqual(context_a.cooperative_id, cooperative_a.id)
        self.assertEqual(context_a.access_scope, "cooperative")

        context_b = resolve_cooperative_access(
            cooperative_id=cooperative_b.id,
            actor_user_id=user.id,
            request_id="phase2-b",
        )
        self.assertEqual(context_b.cooperative_id, cooperative_b.id)

        with self.assertRaises(PermissionDenied):
            resolve_cooperative_access(
                cooperative_id=cooperative_b.id,
                actor_user_id=user.id,
                request_id="phase2-b-denied",
                required_permission="membership.view",
            )

    def test_termination_rejoin_and_duplicate_active_episode_rules(self):
        cooperative = self.make_cooperative(TENANT_A, "Tenant A")
        user = self.make_user("rejoin-user")
        profile = MembershipService.create_profile(
            cooperative=cooperative,
            member_number="REJOIN-001",
            first_name="Rejoin",
            last_name="Member",
        )
        first_episode = MembershipService.activate_membership(
            cooperative=cooperative,
            profile=profile,
            starts_on=date.today(),
        )
        MembershipService.link_identity(
            cooperative=cooperative,
            profile=profile,
            user=user,
        )

        with self.assertRaises(ValidationError):
            MembershipService.activate_membership(
                cooperative=cooperative,
                profile=profile,
                starts_on=date.today(),
            )

        MembershipService.terminate_membership(
            cooperative=cooperative,
            profile=profile,
            reason="Test termination",
            ends_on=date.today(),
        )
        with transaction.atomic():
            set_database_tenant(cooperative.id)
            profile.refresh_from_db()
            first_episode.refresh_from_db()
        self.assertEqual(profile.status, MemberProfile.Status.TERMINATED)
        self.assertEqual(first_episode.status, CooperativeMembership.Status.TERMINATED)
        self.assertFalse(
            MemberIdentityLink.objects.filter(
                cooperative=cooperative,
                member_profile=profile,
                status=MemberIdentityLink.Status.ACTIVE,
            ).exists()
        )

        rejoined_episode = MembershipService.activate_membership(
            cooperative=cooperative,
            profile=profile,
            starts_on=date.today(),
        )
        self.assertNotEqual(rejoined_episode.id, first_episode.id)
        MembershipService.link_identity(
            cooperative=cooperative,
            profile=profile,
            user=user,
        )

    def test_suspended_membership_cannot_resolve_cooperative_access(self):
        cooperative = self.make_cooperative(TENANT_A, "Tenant A")
        user = self.make_user("suspended-user")
        profile = self.make_member(cooperative, "SUSP-001")
        MembershipService.link_identity(
            cooperative=cooperative,
            profile=profile,
            user=user,
        )
        MembershipService.suspend_membership(
            cooperative=cooperative,
            profile=profile,
            reason="Test suspension",
        )

        with self.assertRaises(PermissionDenied):
            resolve_cooperative_access(
                cooperative_id=cooperative.id,
                actor_user_id=user.id,
                request_id="suspended-request",
            )

    def test_platform_support_requires_permission_reason_scope_and_expiry(self):
        cooperative = self.make_cooperative(TENANT_A, "Tenant A")
        user = self.make_user("support-user")
        permission = PlatformPermission.objects.create(
            codename="platform.support.member.read",
            name="Read member records for support",
        )
        role = PlatformRole.objects.create(
            code="SUPPORT",
            name="Platform Support",
        )
        PlatformRolePermission.objects.create(role=role, permission=permission)
        PlatformRoleAssignment.objects.create(user=user, role=role, is_active=True)
        with transaction.atomic():
            set_database_tenant(cooperative.id)
            PlatformSupportGrant.objects.create(
                cooperative=cooperative,
                user=user,
                reason="Investigate a reported tenant isolation incident",
                scope="member.read",
                status=PlatformSupportGrant.Status.ACTIVE,
                expires_at=timezone.now() + timedelta(hours=1),
            )

        context = resolve_cooperative_access(
            cooperative_id=cooperative.id,
            actor_user_id=user.id,
            request_id="support-request",
            platform_support_permission="platform.support.member.read",
        )
        self.assertEqual(context.access_scope, "platform")

        with self.assertRaises(PermissionDenied):
            resolve_cooperative_access(
                cooperative_id=cooperative.id,
                actor_user_id=user.id,
                request_id="unsupported-request",
                required_permission="membership.view",
            )

    def test_runtime_role_rls_and_composite_membership_fk(self):
        cooperative_a = self.make_cooperative(TENANT_A, "Tenant A")
        cooperative_b = self.make_cooperative(TENANT_B, "Tenant B")
        profile_a = self.make_member(cooperative_a, "A-RLS-001")

        with self.runtime_connection() as conn:
            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_A)
                    cursor.execute(
                        "SELECT id FROM membership_member_profiles "
                        "WHERE member_number = %s",
                        ["A-RLS-001"],
                    )
                    self.assertEqual(cursor.fetchone()[0], profile_a.id)

            with conn.transaction():
                with conn.cursor() as cursor:
                    self.set_tenant(cursor, TENANT_B)
                    cursor.execute(
                        "SELECT id FROM membership_member_profiles "
                        "WHERE id = %s",
                        [profile_a.id],
                    )
                    self.assertIsNone(cursor.fetchone())

        with transaction.atomic():
            set_database_tenant(cooperative_b.id)
            profile_b = MemberProfile.objects.create(
                cooperative=cooperative_b,
                member_number="B-CROSS-001",
                first_name="Cross",
                last_name="Tenant",
            )
        with self.assertRaises(Exception):
            with transaction.atomic():
                set_database_tenant(cooperative_a.id)
                CooperativeMembership.objects.create(
                    cooperative=cooperative_a,
                    member_profile=profile_b,
                    status=CooperativeMembership.Status.ACTIVE,
                    starts_on=date.today(),
                )
