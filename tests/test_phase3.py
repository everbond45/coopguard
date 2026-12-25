import os
import threading
import uuid
from datetime import date, timedelta

import psycopg
from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections, transaction
from django.test import TransactionTestCase

from access.models import Permission
from access.services import CooperativeAuthorizationService
from coopguard_platform.models import Cooperative
from coopguard_platform.services import CooperativeLifecycleService
from data.database.tenant_sql import set_database_tenant
from domains.accounting.models import (
    AccountingIdempotency,
    AccountingPeriod,
    ChartAccount,
    JournalEntry,
)
from domains.accounting.services import (
    AccountingChartService,
    AccountingPeriodService,
    ControlledJournalPostingService,
    CurrencyPolicyService,
    JournalLineRequest,
    JournalPostingRequest,
    JournalReversalService,
    PostingRuleService,
    ReversalRequest,
)
from identity.services import AuthenticationService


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


class Phase3AccountingPostgresTests(RuntimeConnectionMixin, TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.cooperative_a = Cooperative.objects.create(
            id=TENANT_A,
            name="Tenant A",
            registration_number="REG-PHASE3-A",
            status=Cooperative.Status.PENDING,
        )
        self.cooperative_a = CooperativeLifecycleService.transition(
            self.cooperative_a,
            Cooperative.Status.ACTIVE,
            reason="Phase 3 test activation",
        )
        self.cooperative_b = Cooperative.objects.create(
            id=TENANT_B,
            name="Tenant B",
            registration_number="REG-PHASE3-B",
            status=Cooperative.Status.PENDING,
        )
        self.cooperative_b = CooperativeLifecycleService.transition(
            self.cooperative_b,
            Cooperative.Status.ACTIVE,
            reason="Phase 3 test activation",
        )
        self.actor = AuthenticationService.create_user(
            username="phase3-accountant",
            email="phase3-accountant@example.test",
            password="Strong-Phase3-Password!",
        )
        permissions = (
            "accounting.manage_chart",
            "accounting.manage_currency",
            "accounting.manage_posting_rules",
            "accounting.manage_periods",
            "accounting.period.close",
            "accounting.period.reopen",
            "accounting.post",
            "accounting.reverse",
        )
        role = CooperativeAuthorizationService.create_role(
            cooperative_id=TENANT_A,
            code="ACCOUNTANT",
            name="Accountant",
        )
        for codename in permissions:
            permission = Permission.objects.create(
                codename=codename,
                name=codename,
            )
            CooperativeAuthorizationService.grant_permission(
                cooperative_id=TENANT_A,
                role=role,
                permission=permission,
            )
        CooperativeAuthorizationService.assign_role(
            cooperative_id=TENANT_A,
            role=role,
            user=self.actor,
        )

        self.currency = CurrencyPolicyService.create(
            cooperative_id=TENANT_A,
            actor=self.actor,
            code="RWF",
            decimal_places=0,
            rounding_mode="HALF_UP",
        )
        self.debit_account = AccountingChartService.create_account(
            cooperative_id=TENANT_A,
            actor=self.actor,
            code="1000",
            name="Cash",
            classification="ASSET",
            normal_balance="DEBIT",
        )
        self.credit_account = AccountingChartService.create_account(
            cooperative_id=TENANT_A,
            actor=self.actor,
            code="4000",
            name="Revenue",
            classification="REVENUE",
            normal_balance="CREDIT",
        )
        self.rule = PostingRuleService.create(
            cooperative_id=TENANT_A,
            actor=self.actor,
            code="SAVINGS_DEPOSIT",
            version=1,
            description="Savings deposit integration contract",
            payload={"balanced": True},
        )
        today = date.today()
        self.period = AccountingPeriodService.create_period(
            cooperative_id=TENANT_A,
            actor=self.actor,
            financial_year=today.year,
            start_date=date(today.year, 1, 1),
            end_date=date(today.year + 1, 1, 1),
        )

    def posting_request(self, operation_key, source_id=None, amount="100"):
        return JournalPostingRequest(
            cooperative_id=TENANT_A,
            actor_user_id=self.actor.id,
            operation_key=operation_key,
            source_transaction_type="SAVINGS_DEPOSIT",
            source_transaction_id=source_id or uuid.uuid4(),
            posting_rule_code=self.rule.code,
            posting_rule_version=self.rule.version,
            period_id=self.period.id,
            currency="RWF",
            transaction_date=date.today(),
            lines=(
                JournalLineRequest(
                    account_id=self.debit_account.id,
                    debit=amount,
                    credit="0",
                ),
                JournalLineRequest(
                    account_id=self.credit_account.id,
                    debit="0",
                    credit=amount,
                ),
            ),
        )

    def test_chart_duplicate_and_parent_validation(self):
        with self.assertRaises(Exception):
            AccountingChartService.create_account(
                cooperative_id=TENANT_A,
                actor=self.actor,
                code="1000",
                name="Duplicate",
                classification="ASSET",
                normal_balance="DEBIT",
            )
        with self.assertRaises(ValidationError):
            AccountingChartService.create_account(
                cooperative_id=TENANT_A,
                actor=self.actor,
                code="1001",
                name="Invalid parent",
                classification="ASSET",
                normal_balance="DEBIT",
                parent_id=self.debit_account.id,
            )

    def test_period_boundary_closed_rejection_and_reopening(self):
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            edge_period = AccountingPeriod.objects.create(
                cooperative_id=TENANT_A,
                financial_year=2099,
                start_date=date(2099, 1, 1),
                end_date=date(2099, 2, 1),
                status=AccountingPeriod.Status.OPEN,
            )
        request = self.posting_request("boundary-operation")
        request = JournalPostingRequest(
            **{
                **request.__dict__,
                "period_id": edge_period.id,
                "transaction_date": date(2099, 2, 1),
            }
        )
        with self.assertRaises(ValidationError):
            ControlledJournalPostingService.post(request)

        AccountingPeriodService.close_period(
            cooperative_id=TENANT_A,
            actor=self.actor,
            period_id=self.period.id,
            reason="Test closure",
        )
        with self.assertRaises(ValidationError):
            ControlledJournalPostingService.post(
                self.posting_request("closed-operation")
            )
        AccountingPeriodService.reopen_period(
            cooperative_id=TENANT_A,
            actor=self.actor,
            period_id=self.period.id,
            reason="Authorized test reopening",
        )
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            edge_period.refresh_from_db()
            self.period.refresh_from_db()
            self.assertEqual(self.period.status, AccountingPeriod.Status.OPEN)

    def test_balanced_posting_reversal_and_traceability(self):
        journal = ControlledJournalPostingService.post(
            self.posting_request("deposit-operation")
        )
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            journal.refresh_from_db()
            self.assertEqual(journal.status, JournalEntry.Status.POSTED)
            self.assertEqual(journal.lines.count(), 2)
            debit_total = sum((line.debit for line in journal.lines.all()), 0)
            credit_total = sum((line.credit for line in journal.lines.all()), 0)
            self.assertEqual(debit_total, credit_total)

        reversal = JournalReversalService.reverse(
            ReversalRequest(
                cooperative_id=TENANT_A,
                actor_user_id=self.actor.id,
                original_journal_id=journal.id,
                operation_key="deposit-reversal",
                reason="Duplicate deposit correction",
            )
        )
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            journal.refresh_from_db()
            self.assertEqual(journal.status, JournalEntry.Status.REVERSED)
        self.assertEqual(reversal.reverse_of_id, journal.id)
        self.assertEqual(reversal.status, JournalEntry.Status.POSTED)

    def test_application_rejects_unbalanced_and_cross_tenant_accounts(self):
        with self.assertRaises(ValidationError):
            ControlledJournalPostingService.post(
                JournalPostingRequest(
                    cooperative_id=TENANT_A,
                    actor_user_id=self.actor.id,
                    operation_key="unbalanced-operation",
                    source_transaction_type="TEST",
                    source_transaction_id=uuid.uuid4(),
                    posting_rule_code=self.rule.code,
                    posting_rule_version=self.rule.version,
                    period_id=self.period.id,
                    currency="RWF",
                    transaction_date=date.today(),
                    lines=(
                        JournalLineRequest(
                            account_id=self.debit_account.id,
                            debit="100",
                            credit="0",
                        ),
                        JournalLineRequest(
                            account_id=self.credit_account.id,
                            debit="0",
                            credit="90",
                        ),
                    ),
                )
            )

        with transaction.atomic():
            set_database_tenant(TENANT_B)
            b_debit = ChartAccount.objects.create(
                cooperative_id=TENANT_B,
                code="B1000",
                name="Tenant B Cash",
                classification="ASSET",
                normal_balance="DEBIT",
                is_postable=True,
                is_active=True,
            )
        with self.assertRaises(ChartAccount.DoesNotExist):
            ControlledJournalPostingService.post(
                JournalPostingRequest(
                    cooperative_id=TENANT_A,
                    actor_user_id=self.actor.id,
                    operation_key="cross-tenant-operation",
                    source_transaction_type="TEST",
                    source_transaction_id=uuid.uuid4(),
                    posting_rule_code=self.rule.code,
                    posting_rule_version=self.rule.version,
                    period_id=self.period.id,
                    currency="RWF",
                    transaction_date=date.today(),
                    lines=(
                        JournalLineRequest(
                            account_id=b_debit.id,
                            debit="100",
                            credit="0",
                        ),
                        JournalLineRequest(
                            account_id=self.credit_account.id,
                            debit="0",
                            credit="100",
                        ),
                    ),
                )
            )

    def test_idempotency_and_different_request_hash(self):
        source_id = uuid.uuid4()
        first = ControlledJournalPostingService.post(
            self.posting_request("idempotent-operation", source_id=source_id)
        )
        retry = ControlledJournalPostingService.post(
            self.posting_request("idempotent-operation", source_id=source_id)
        )
        self.assertEqual(first.id, retry.id)
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            self.assertEqual(
                JournalEntry.objects.filter(
                    cooperative_id=TENANT_A,
                    operation_key="idempotent-operation",
                ).count(),
                1,
            )
        with self.assertRaises(ValidationError):
            ControlledJournalPostingService.post(
                self.posting_request(
                    "idempotent-operation",
                    source_id=source_id,
                    amount="101",
                )
            )

    def test_atomic_rollback_and_concurrent_duplicate(self):
        try:
            with transaction.atomic():
                ControlledJournalPostingService.post(
                    self.posting_request("rollback-operation")
                )
                raise RuntimeError("simulate source transaction failure")
        except RuntimeError:
            pass
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            self.assertFalse(
                JournalEntry.objects.filter(
                    cooperative_id=TENANT_A,
                    operation_key="rollback-operation",
                ).exists()
            )

        barrier = threading.Barrier(2)
        results = []
        errors = []

        def post_duplicate():
            close_old_connections()
            barrier.wait()
            try:
                results.append(
                    ControlledJournalPostingService.post(
                        self.posting_request("concurrent-operation")
                    ).id
                )
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()
                connections.close_all()

        threads = [threading.Thread(target=post_duplicate) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        with transaction.atomic():
            set_database_tenant(TENANT_A)
            self.assertEqual(
                JournalEntry.objects.filter(
                    cooperative_id=TENANT_A,
                    operation_key="concurrent-operation",
                ).count(),
                1,
            )
        self.assertGreaterEqual(len(results), 1)

    def test_runtime_role_cannot_update_delete_or_post_unbalanced(self):
        journal = ControlledJournalPostingService.post(
            self.posting_request("runtime-mutation-operation")
        )
        with self.runtime_connection() as conn:
            conn.autocommit = True
            with conn.cursor() as cursor:
                self.set_tenant(cursor, TENANT_A)
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute(
                        "UPDATE accounting_journal_entries "
                        "SET journal_number = 'tampered' "
                        "WHERE id = %s",
                        [journal.id],
                    )
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute(
                        "DELETE FROM accounting_journal_entries WHERE id = %s",
                        [journal.id],
                    )

        with self.runtime_connection() as conn:
            with conn.cursor() as cursor:
                self.set_tenant(cursor, TENANT_A)
                cursor.execute(
                    """
                    INSERT INTO accounting_journal_entries (
                        id, cooperative_id, journal_number, period_id, currency,
                        transaction_date, posting_date, status,
                        source_transaction_type, source_transaction_id,
                        posting_rule_version_id, operation_key,
                        created_by_id, posted_by_id, reversal_reason,
                        created_at, updated_at
                    ) VALUES (
                        gen_random_uuid(), %s, 'UNBALANCED-DIRECT', %s, 'RWF',
                        %s, clock_timestamp(), 'POSTED',
                        'DIRECT_TEST', gen_random_uuid(),
                        %s, 'direct-unbalanced', %s, %s, '',
                        clock_timestamp(), clock_timestamp()
                    )
                    RETURNING id
                    """,
                    [
                        TENANT_A,
                        self.period.id,
                        date.today(),
                        self.rule.id,
                        self.actor.id,
                        self.actor.id,
                    ],
                )
                entry_id = cursor.fetchone()[0]
                cursor.execute(
                    """
                    INSERT INTO accounting_journal_lines (
                        id, cooperative_id, journal_entry_id, line_number,
                        account_id, debit, credit, description
                    ) VALUES (
                        gen_random_uuid(), %s, %s, 1, %s, 100, 0, 'Debit'
                    )
                    """,
                    [TENANT_A, entry_id, self.debit_account.id],
                )
                cursor.execute(
                    """
                    INSERT INTO accounting_journal_lines (
                        id, cooperative_id, journal_entry_id, line_number,
                        account_id, debit, credit, description
                    ) VALUES (
                        gen_random_uuid(), %s, %s, 2, %s, 0, 90, 'Credit'
                    )
                    """,
                    [TENANT_A, entry_id, self.credit_account.id],
                )
                with self.assertRaises(
                    psycopg.errors.RaiseException
                ):
                    conn.commit()

    def test_missing_tenant_context_and_cross_tenant_rls(self):
        with self.runtime_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT count(*) FROM accounting_journal_entries"
                )
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute(
                    "SELECT set_config('app.current_cooperative_id', %s, true)",
                    [str(TENANT_A)],
                )
                cursor.execute(
                    "SELECT count(*) FROM accounting_journal_entries "
                    "WHERE cooperative_id = %s",
                    [TENANT_B],
                )
                self.assertEqual(cursor.fetchone()[0], 0)
