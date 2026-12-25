from datetime import date
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from access.services import CooperativeAuthorizationService
from data.database.tenant_sql import set_database_tenant
from domains.accounting.models import AccountingPeriod
from identity.models import User


class AccountingPeriodService:
    @staticmethod
    @transaction.atomic
    def create_period(
        *,
        cooperative_id: UUID,
        actor: User,
        financial_year: int,
        start_date: date,
        end_date: date,
    ) -> AccountingPeriod:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.manage_periods",
        )
        if start_date >= end_date:
            raise ValidationError("Period start date must precede end date")
        if AccountingPeriod.objects.filter(
            cooperative_id=cooperative_id,
            start_date__lt=end_date,
            end_date__gt=start_date,
        ).exists():
            raise ValidationError("Accounting periods cannot overlap")
        return AccountingPeriod.objects.create(
            cooperative_id=cooperative_id,
            financial_year=financial_year,
            start_date=start_date,
            end_date=end_date,
            status=AccountingPeriod.Status.OPEN,
        )

    @staticmethod
    @transaction.atomic
    def close_period(
        *,
        cooperative_id: UUID,
        actor: User,
        period_id: UUID,
        reason: str,
    ) -> AccountingPeriod:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.period.close",
        )
        if not reason.strip():
            raise ValidationError("A period close reason is required")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT accounting_close_period(%s, %s, %s, %s)",
                [period_id, cooperative_id, actor.id, reason],
            )
        return AccountingPeriod.objects.select_for_update().get(
            cooperative_id=cooperative_id,
            id=period_id,
        )

    @staticmethod
    @transaction.atomic
    def reopen_period(
        *,
        cooperative_id: UUID,
        actor: User,
        period_id: UUID,
        reason: str,
    ) -> AccountingPeriod:
        set_database_tenant(cooperative_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=cooperative_id,
            user=actor,
            permission="accounting.period.reopen",
        )
        if not reason.strip():
            raise ValidationError("A period reopen reason is required")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT accounting_reopen_period(%s, %s, %s, %s)",
                [period_id, cooperative_id, actor.id, reason],
            )
        return AccountingPeriod.objects.select_for_update().get(
            cooperative_id=cooperative_id,
            id=period_id,
        )
