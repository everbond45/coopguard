import hashlib
import json
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from access.services import CooperativeAuthorizationService
from data.database.tenant_sql import set_database_tenant
from domains.accounting.models import (
    AccountingAuditEvent,
    AccountingIdempotency,
    AccountingPeriod,
    ChartAccount,
    CooperativeCurrency,
    JournalEntry,
    JournalLine,
    PostingRuleVersion,
)
from domains.accounting.services.contracts import (
    JournalLineRequest,
    JournalPostingRequest,
    ReversalRequest,
)
from identity.models import User


class ControlledJournalPostingService:
    @staticmethod
    def _request_hash(
        cooperative_id,
        request: JournalPostingRequest,
    ) -> str:
        payload = {
            "cooperative_id": str(cooperative_id),
            "operation_key": request.operation_key,
            "source_transaction_type": request.source_transaction_type,
            "source_transaction_id": str(request.source_transaction_id),
            "posting_rule_code": request.posting_rule_code,
            "posting_rule_version": request.posting_rule_version,
            "period_id": str(request.period_id),
            "currency": request.currency,
            "transaction_date": request.transaction_date.isoformat(),
            "reverse_of_id": (
                str(request.reverse_of_id) if request.reverse_of_id is not None else None
            ),
            "reversal_reason": request.reversal_reason,
            "lines": [
                {
                    "account_id": str(line.account_id),
                    "debit": str(line.debit),
                    "credit": str(line.credit),
                    "description": line.description,
                }
                for line in request.lines
            ],
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _round_amount(amount: Decimal, places: int, rounding_mode: str) -> Decimal:
        amount = Decimal(str(amount))
        if amount.is_nan() or amount.is_infinite():
            raise ValidationError("Financial amounts must be finite")
        quantum = Decimal(1).scaleb(-places)
        mapping = {
            CooperativeCurrency.RoundingMode.HALF_UP: ROUND_HALF_UP,
            CooperativeCurrency.RoundingMode.HALF_EVEN: ROUND_HALF_EVEN,
            CooperativeCurrency.RoundingMode.DOWN: ROUND_DOWN,
        }
        rounded = amount.quantize(quantum, rounding=mapping[rounding_mode])
        if rounded != amount:
            raise ValidationError(
                f"Amount {amount} cannot be represented with {places} decimal places "
                f"using the configured currency rounding mode"
            )
        return rounded

    @staticmethod
    @transaction.atomic
    def post(request: JournalPostingRequest) -> JournalEntry:
        set_database_tenant(request.cooperative_id)
        actor = User.objects.select_for_update().get(id=request.actor_user_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=request.cooperative_id,
            user=actor,
            permission="accounting.post",
        )
        if not request.operation_key.strip():
            raise ValidationError("An operation key is required")
        if not request.source_transaction_type.strip():
            raise ValidationError("A source transaction type is required")
        if len(request.lines) < 2:
            raise ValidationError("A journal requires at least two lines")

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                [f"{request.cooperative_id}:{request.operation_key}"],
            )

        request_hash = ControlledJournalPostingService._request_hash(
            request.cooperative_id,
            request,
        )
        idempotency, created = AccountingIdempotency.objects.get_or_create(
            cooperative_id=request.cooperative_id,
            operation_key=request.operation_key,
            defaults={
                "request_hash": request_hash,
                "status": AccountingIdempotency.Status.PROCESSING,
                "actor": actor,
            },
        )
        if not created:
            if idempotency.request_hash != request_hash:
                raise ValidationError(
                    "The operation key was already used with a different request"
                )
            if idempotency.status == AccountingIdempotency.Status.SUCCEEDED:
                if idempotency.journal_entry_id is None:
                    raise ValidationError("Idempotency record has no successful journal")
                return JournalEntry.objects.select_related(
                    "period",
                    "posting_rule_version",
                ).get(
                    cooperative_id=request.cooperative_id,
                    id=idempotency.journal_entry_id,
                )
            if idempotency.status == AccountingIdempotency.Status.PROCESSING:
                raise ValidationError("The accounting operation is already processing")
            idempotency.status = AccountingIdempotency.Status.PROCESSING
            idempotency.error_message = ""
            idempotency.save(update_fields=["status", "error_message", "updated_at"])

        period = AccountingPeriod.objects.select_for_update().get(
            cooperative_id=request.cooperative_id,
            id=request.period_id,
        )
        if period.status != AccountingPeriod.Status.OPEN:
            raise ValidationError("Accounting period is closed")
        if not (period.start_date <= request.transaction_date < period.end_date):
            raise ValidationError("Transaction date is outside the accounting period")

        currency = CooperativeCurrency.objects.select_for_update().get(
            cooperative_id=request.cooperative_id,
            code=request.currency.upper(),
            is_active=True,
        )
        rule = PostingRuleVersion.objects.select_for_update().get(
            cooperative_id=request.cooperative_id,
            code=request.posting_rule_code,
            version=request.posting_rule_version,
            is_active=True,
        )

        debit_total = Decimal("0")
        credit_total = Decimal("0")
        normalized_lines = []
        for line_number, line in enumerate(request.lines, start=1):
            debit = ControlledJournalPostingService._round_amount(
                line.debit,
                currency.decimal_places,
                currency.rounding_mode,
            )
            credit = ControlledJournalPostingService._round_amount(
                line.credit,
                currency.decimal_places,
                currency.rounding_mode,
            )
            if debit < 0 or credit < 0:
                raise ValidationError("Debit and credit values cannot be negative")
            if not ((debit > 0 and credit == 0) or (credit > 0 and debit == 0)):
                raise ValidationError(
                    "Each journal line must have exactly one positive debit or credit side"
                )
            account = ChartAccount.objects.select_for_update().get(
                cooperative_id=request.cooperative_id,
                id=line.account_id,
            )
            if not account.is_active or not account.is_postable:
                raise ValidationError(
                    f"Account {account.code} is inactive or not eligible for posting"
                )
            debit_total += debit
            credit_total += credit
            normalized_lines.append(
                (line_number, account, debit, credit, line.description)
            )

        if debit_total != credit_total:
            raise ValidationError(
                f"Journal is unbalanced: debit {debit_total}, credit {credit_total}"
            )

        entry = JournalEntry.objects.create(
            cooperative_id=request.cooperative_id,
            journal_number=f"CG-{uuid4().hex[:24].upper()}",
            period=period,
            currency=currency.code,
            transaction_date=request.transaction_date,
            posting_date=timezone.now(),
            status=JournalEntry.Status.POSTED,
            source_transaction_type=request.source_transaction_type,
            source_transaction_id=request.source_transaction_id,
            posting_rule_version=rule,
            operation_key=request.operation_key,
            created_by=actor,
            posted_by=actor,
            reverse_of_id=request.reverse_of_id,
            reversal_reason=request.reversal_reason,
        )
        for line_number, account, debit, credit, description in normalized_lines:
            JournalLine.objects.create(
                cooperative_id=request.cooperative_id,
                journal_entry=entry,
                line_number=line_number,
                account=account,
                debit=debit,
                credit=credit,
                description=description,
            )

        AccountingAuditEvent.objects.create(
            cooperative_id=request.cooperative_id,
            journal_entry=entry,
            action="JOURNAL_POSTED",
            actor=actor,
            metadata={
                "operation_key": request.operation_key,
                "source_transaction_type": request.source_transaction_type,
                "source_transaction_id": str(request.source_transaction_id),
                "posting_rule_version": str(rule.id),
            },
        )
        idempotency.status = AccountingIdempotency.Status.SUCCEEDED
        idempotency.journal_entry = entry
        idempotency.error_message = ""
        idempotency.save(
            update_fields=[
                "status",
                "journal_entry",
                "error_message",
                "updated_at",
            ]
        )
        return entry


class JournalReversalService:
    @staticmethod
    @transaction.atomic
    def reverse(request: ReversalRequest) -> JournalEntry:
        set_database_tenant(request.cooperative_id)
        actor = User.objects.select_for_update().get(id=request.actor_user_id)
        if not actor.is_active:
            raise ValidationError("The actor is inactive")
        CooperativeAuthorizationService.require_permission(
            cooperative_id=request.cooperative_id,
            user=actor,
            permission="accounting.reverse",
        )
        if not request.reason.strip():
            raise ValidationError("A reversal reason is required")

        original = (
            JournalEntry.objects.select_for_update()
            .select_related("period", "posting_rule_version")
            .get(
                cooperative_id=request.cooperative_id,
                id=request.original_journal_id,
            )
        )
        if original.status not in (
            JournalEntry.Status.POSTED,
            JournalEntry.Status.REVERSED,
        ):
            raise ValidationError("Only posted journals can be reversed")
        if original.status == JournalEntry.Status.REVERSED:
            existing = original.reversal_entries.filter(
                operation_key=request.operation_key
            ).first()
            if existing is not None:
                return existing

        reversal_lines = tuple(
            JournalLineRequest(
                account_id=line.account_id,
                debit=line.credit,
                credit=line.debit,
                description=f"Reversal: {request.reason}",
            )
            for line in JournalLine.objects.filter(
                cooperative_id=request.cooperative_id,
                journal_entry=original,
            ).order_by("line_number")
        )
        reversal_request = JournalPostingRequest(
            cooperative_id=request.cooperative_id,
            actor_user_id=actor.id,
            operation_key=request.operation_key,
            source_transaction_type=f"REVERSAL:{original.source_transaction_type}",
            source_transaction_id=original.source_transaction_id,
            posting_rule_code=original.posting_rule_version.code,
            posting_rule_version=original.posting_rule_version.version,
            period_id=original.period_id,
            currency=original.currency,
            transaction_date=original.transaction_date,
            lines=reversal_lines,
            reverse_of_id=original.id,
            reversal_reason=request.reason,
        )
        reversal = ControlledJournalPostingService.post(reversal_request)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT accounting_mark_reversal(%s, %s, %s, %s)",
                [original.id, request.cooperative_id, reversal.id, actor.id],
            )
        AccountingAuditEvent.objects.create(
            cooperative_id=request.cooperative_id,
            journal_entry=reversal,
            action="JOURNAL_REVERSED",
            actor=actor,
            metadata={
                "original_journal_id": str(original.id),
                "reason": request.reason,
            },
        )
        return reversal
