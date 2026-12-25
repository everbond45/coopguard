from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from access.services import CooperativeAuthorizationService
from coopguard_platform.models import Cooperative
from data.database.tenant_sql import set_database_tenant
from domains.accounting.models import (
    ChartAccount,
    CooperativeCurrency,
    PostingRuleVersion,
)
from identity.models import User


class AccountingChartService:
    @staticmethod
    @transaction.atomic
    def create_account(
        *,
        cooperative_id: UUID,
        actor: User,
        code: str,
        name: str,
        description: str = "",
        classification: str,
        normal_balance: str,
        parent_id: UUID | None = None,
        is_postable: bool = True,
    ) -> ChartAccount:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.manage_chart",
        )
        cooperative = Cooperative.objects.select_for_update().get(id=cooperative_id)
        if cooperative.status != Cooperative.Status.ACTIVE:
            raise ValidationError("The cooperative is not active")

        parent = None
        if parent_id is not None:
            parent = ChartAccount.objects.select_for_update().get(
                cooperative_id=cooperative_id,
                id=parent_id,
            )
            if parent.is_postable:
                raise ValidationError("A parent account must not be postable")
        expected_normal = (
            "DEBIT" if classification in ("ASSET", "EXPENSE") else "CREDIT"
        )
        if normal_balance != expected_normal:
            raise ValidationError(
                f"{classification} accounts must use normal balance {expected_normal}"
            )
        return ChartAccount.objects.create(
            cooperative_id=cooperative_id,
            code=code,
            name=name,
            description=description,
            classification=classification,
            normal_balance=normal_balance,
            parent=parent,
            is_active=True,
            is_postable=is_postable,
        )


class CurrencyPolicyService:
    @staticmethod
    @transaction.atomic
    def create(
        *,
        cooperative_id: UUID,
        actor: User,
        code: str,
        decimal_places: int,
        rounding_mode: str = CooperativeCurrency.RoundingMode.HALF_UP,
    ) -> CooperativeCurrency:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.manage_currency",
        )
        if len(code) != 3 or not code.isalpha():
            raise ValidationError("Currency code must contain exactly three letters")
        if decimal_places < 0 or decimal_places > 8:
            raise ValidationError("Decimal places must be between 0 and 8")
        return CooperativeCurrency.objects.create(
            cooperative_id=cooperative_id,
            code=code.upper(),
            decimal_places=decimal_places,
            rounding_mode=rounding_mode,
            is_active=True,
        )


class PostingRuleService:
    @staticmethod
    @transaction.atomic
    def create(
        *,
        cooperative_id: UUID,
        actor: User,
        code: str,
        version: int,
        description: str,
        payload: dict,
    ) -> PostingRuleVersion:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.manage_posting_rules",
        )
        if version < 1:
            raise ValidationError("Posting-rule versions start at 1")
        return PostingRuleVersion.objects.create(
            cooperative_id=cooperative_id,
            code=code,
            version=version,
            description=description,
            payload=payload,
            is_active=True,
        )
