import uuid

from django.db import models
from django.utils import timezone

from coopguard_platform.models import Cooperative
from identity.models import User


class ChartAccount(models.Model):
    class Classification(models.TextChoices):
        ASSET = "ASSET", "Asset"
        LIABILITY = "LIABILITY", "Liability"
        EQUITY = "EQUITY", "Equity"
        REVENUE = "REVENUE", "Revenue"
        EXPENSE = "EXPENSE", "Expense"

    class NormalBalance(models.TextChoices):
        DEBIT = "DEBIT", "Debit"
        CREDIT = "CREDIT", "Credit"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    code = models.CharField(max_length=50)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    classification = models.CharField(max_length=20, choices=Classification.choices)
    normal_balance = models.CharField(max_length=10, choices=NormalBalance.choices)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )
    is_active = models.BooleanField(default=True)
    is_postable = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounting_chart_accounts"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="account_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "code"),
                name="account_cooperative_code_uk",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(classification="ASSET", normal_balance="DEBIT")
                    | models.Q(classification="EXPENSE", normal_balance="DEBIT")
                    | models.Q(classification="LIABILITY", normal_balance="CREDIT")
                    | models.Q(classification="EQUITY", normal_balance="CREDIT")
                    | models.Q(classification="REVENUE", normal_balance="CREDIT")
                ),
                name="account_normal_balance_valid_ck",
            ),
        ]


class CooperativeCurrency(models.Model):
    class RoundingMode(models.TextChoices):
        HALF_UP = "HALF_UP", "Round half up"
        HALF_EVEN = "HALF_EVEN", "Round half even"
        DOWN = "DOWN", "Round toward zero"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    code = models.CharField(max_length=3)
    decimal_places = models.PositiveSmallIntegerField()
    rounding_mode = models.CharField(
        max_length=20,
        choices=RoundingMode.choices,
        default=RoundingMode.HALF_UP,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "accounting_cooperative_currencies"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="currency_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "code"),
                name="currency_cooperative_code_uk",
            ),
            models.CheckConstraint(
                condition=models.Q(decimal_places__lte=8),
                name="currency_decimal_places_lte_8_ck",
            ),
        ]


class AccountingPeriod(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSING = "CLOSING", "Closing"
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    financial_year = models.PositiveIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )

    class Meta:
        db_table = "accounting_periods"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="period_cooperative_id_id_uk",
            ),
            models.CheckConstraint(
                condition=models.Q(start_date__lt=models.F("end_date")),
                name="period_start_before_end_ck",
            ),
        ]


class PostingRuleVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    code = models.CharField(max_length=100)
    version = models.PositiveIntegerField()
    description = models.CharField(max_length=255, blank=True)
    payload = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "accounting_posting_rule_versions"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="posting_rule_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "code", "version"),
                name="posting_rule_cooperative_code_version_uk",
            ),
        ]


class JournalEntry(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted"
        REVERSED = "REVERSED", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    journal_number = models.CharField(max_length=100)
    period = models.ForeignKey(AccountingPeriod, on_delete=models.PROTECT)
    currency = models.CharField(max_length=3)
    transaction_date = models.DateField()
    posting_date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    source_transaction_type = models.CharField(max_length=100)
    source_transaction_id = models.UUIDField()
    posting_rule_version = models.ForeignKey(PostingRuleVersion, on_delete=models.PROTECT)
    operation_key = models.CharField(max_length=255, null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    posted_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    reverse_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reversal_entries",
    )
    reversal_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounting_journal_entries"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "id"),
                name="journal_cooperative_id_id_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "journal_number"),
                name="journal_cooperative_number_uk",
            ),
            models.UniqueConstraint(
                fields=("cooperative_id", "operation_key"),
                name="journal_cooperative_operation_key_uk",
            ),
            models.UniqueConstraint(
                fields=(
                    "cooperative_id",
                    "source_transaction_type",
                    "source_transaction_id",
                    "posting_rule_version",
                ),
                name="journal_cooperative_source_rule_uk",
            ),
        ]


class JournalLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    journal_entry = models.ForeignKey(
        JournalEntry,
        on_delete=models.PROTECT,
        related_name="lines",
    )
    line_number = models.PositiveIntegerField()
    account = models.ForeignKey(ChartAccount, on_delete=models.PROTECT)
    debit = models.DecimalField(max_digits=36, decimal_places=12, default=0)
    credit = models.DecimalField(max_digits=36, decimal_places=12, default=0)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "accounting_journal_lines"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "journal_entry", "line_number"),
                name="journal_line_cooperative_entry_number_uk",
            ),
            models.CheckConstraint(
                condition=models.Q(debit__gte=0, credit__gte=0),
                name="journal_line_nonnegative_ck",
            ),
            models.CheckConstraint(
                condition=(
                    (models.Q(debit__gt=0) & models.Q(credit=0))
                    | (models.Q(credit__gt=0) & models.Q(debit=0))
                ),
                name="journal_line_one_side_positive_ck",
            ),
        ]


class AccountingIdempotency(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "PROCESSING", "Processing"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    operation_key = models.CharField(max_length=255)
    request_hash = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROCESSING)
    journal_entry = models.ForeignKey(
        JournalEntry,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="idempotency_records",
    )
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounting_idempotency"
        constraints = [
            models.UniqueConstraint(
                fields=("cooperative_id", "operation_key"),
                name="idempotency_cooperative_operation_uk",
            ),
        ]


class AccountingAuditEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cooperative = models.ForeignKey(Cooperative, on_delete=models.PROTECT)
    journal_entry = models.ForeignKey(
        JournalEntry,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    action = models.CharField(max_length=100)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "accounting_audit_events"