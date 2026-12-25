from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class JournalLineRequest:
    account_id: UUID
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")
    description: str = ""


@dataclass(frozen=True)
class JournalPostingRequest:
    cooperative_id: UUID
    actor_user_id: UUID
    operation_key: str
    source_transaction_type: str
    source_transaction_id: UUID
    posting_rule_code: str
    posting_rule_version: int
    period_id: UUID
    currency: str
    transaction_date: date
    lines: tuple[JournalLineRequest, ...]
    reverse_of_id: UUID | None = None
    reversal_reason: str = ""


@dataclass(frozen=True)
class ReversalRequest:
    cooperative_id: UUID
    actor_user_id: UUID
    original_journal_id: UUID
    operation_key: str
    reason: str
