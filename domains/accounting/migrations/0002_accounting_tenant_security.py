import os

from django.db import migrations

from data.migrations.tenant import install_composite_foreign_key, install_tenant_rls, quote_identifier


TENANT_TABLES = (
    "accounting_chart_accounts",
    "accounting_cooperative_currencies",
    "accounting_periods",
    "accounting_posting_rule_versions",
    "accounting_journal_entries",
    "accounting_journal_lines",
    "accounting_idempotency",
    "accounting_audit_events",
)


def apply_security(apps, schema_editor):
    for table in TENANT_TABLES:
        install_tenant_rls(table=table, policy=f"{table}_cooperative_policy")

    composite_foreign_keys = (
        (
            "account_parent_same_tenant_fk",
            "accounting_chart_accounts",
            "accounting_chart_accounts",
            ("cooperative_id", "parent_id"),
            ("cooperative_id", "id"),
        ),
        (
            "journal_period_same_tenant_fk",
            "accounting_journal_entries",
            "accounting_periods",
            ("cooperative_id", "period_id"),
            ("cooperative_id", "id"),
        ),
        (
            "journal_posting_rule_same_tenant_fk",
            "accounting_journal_entries",
            "accounting_posting_rule_versions",
            ("cooperative_id", "posting_rule_version_id"),
            ("cooperative_id", "id"),
        ),
        (
            "journal_reversal_same_tenant_fk",
            "accounting_journal_entries",
            "accounting_journal_entries",
            ("cooperative_id", "reverse_of_id"),
            ("cooperative_id", "id"),
        ),
        (
            "journal_line_entry_same_tenant_fk",
            "accounting_journal_lines",
            "accounting_journal_entries",
            ("cooperative_id", "journal_entry_id"),
            ("cooperative_id", "id"),
        ),
        (
            "journal_line_account_same_tenant_fk",
            "accounting_journal_lines",
            "accounting_chart_accounts",
            ("cooperative_id", "account_id"),
            ("cooperative_id", "id"),
        ),
        (
            "idempotency_journal_same_tenant_fk",
            "accounting_idempotency",
            "accounting_journal_entries",
            ("cooperative_id", "journal_entry_id"),
            ("cooperative_id", "id"),
        ),
        (
            "audit_journal_same_tenant_fk",
            "accounting_audit_events",
            "accounting_journal_entries",
            ("cooperative_id", "journal_entry_id"),
            ("cooperative_id", "id"),
        ),
    )
    for (
        constraint_name,
        child_table,
        parent_table,
        foreign_columns,
        parent_columns,
    ) in composite_foreign_keys:
        install_composite_foreign_key(
            constraint_name=constraint_name,
            child_table=child_table,
            parent_table=parent_table,
            foreign_columns=foreign_columns,
            parent_columns=parent_columns,
        )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION accounting_validate_posted_journal()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            DECLARE
                entry_id uuid;
                entry_status text;
                entry_cooperative uuid;
                debit_total numeric;
                credit_total numeric;
                line_count integer;
                period_status text;
                period_start date;
                period_end date;
                transaction_date date;
                currency_code text;
                currency_active boolean;
                currency_places integer;
                posted_actor_id uuid;
                reversal_of_id uuid;
                required_permission text;
            BEGIN
                entry_id := CASE
                    WHEN TG_OP = 'DELETE' THEN OLD.id
                    ELSE NEW.id
                END;
                IF TG_TABLE_NAME = 'accounting_journal_lines' THEN
                    entry_id := CASE
                        WHEN TG_OP = 'DELETE' THEN OLD.journal_entry_id
                        ELSE NEW.journal_entry_id
                    END;
                END IF;

                SELECT e.status, e.cooperative_id, e.currency,
                       e.transaction_date, p.status, p.start_date, p.end_date,
                       COALESCE(e.posted_by_id, e.created_by_id), e.reverse_of_id
                INTO entry_status, entry_cooperative, currency_code,
                     transaction_date, period_status, period_start, period_end,
                     posted_actor_id, reversal_of_id
                FROM accounting_journal_entries e
                JOIN accounting_periods p
                  ON p.cooperative_id = e.cooperative_id
                 AND p.id = e.period_id
                WHERE e.id = entry_id;

                IF entry_status IS NULL THEN
                    RETURN NULL;
                END IF;
                IF entry_status <> 'POSTED' THEN
                    RETURN NULL;
                END IF;

                required_permission := CASE
                    WHEN reversal_of_id IS NOT NULL THEN 'accounting.reverse'
                    ELSE 'accounting.post'
                END;
                IF NOT EXISTS (
                    SELECT 1
                    FROM access_role_assignments a
                    JOIN access_roles r
                      ON r.cooperative_id = a.cooperative_id
                     AND r.id = a.role_id
                    JOIN access_role_permissions rp
                      ON rp.cooperative_id = r.cooperative_id
                     AND rp.role_id = r.id
                    JOIN access_permissions p
                      ON p.id = rp.permission_id
                    WHERE a.cooperative_id = entry_cooperative
                      AND a.user_id = posted_actor_id
                      AND a.status = 'ACTIVE'
                      AND r.is_active
                      AND p.codename = required_permission
                ) THEN
                    RAISE EXCEPTION 'Unauthorized accounting posting';
                END IF;

                IF period_status IS DISTINCT FROM 'OPEN' THEN
                    RAISE EXCEPTION 'Accounting period is not open';
                END IF;
                IF transaction_date < period_start OR transaction_date >= period_end THEN
                    RAISE EXCEPTION 'Transaction date is outside the accounting period';
                END IF;

                SELECT EXISTS (
                    SELECT 1
                    FROM accounting_cooperative_currencies c
                    WHERE c.cooperative_id = entry_cooperative
                      AND c.code = currency_code
                      AND c.is_active
                ),
                COALESCE((
                    SELECT c.decimal_places
                    FROM accounting_cooperative_currencies c
                    WHERE c.cooperative_id = entry_cooperative
                      AND c.code = currency_code
                      AND c.is_active
                ), -1)
                INTO currency_active, currency_places;
                IF NOT currency_active THEN
                    RAISE EXCEPTION 'Currency is not active for cooperative';
                END IF;

                SELECT COUNT(*), COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0)
                INTO line_count, debit_total, credit_total
                FROM accounting_journal_lines
                WHERE journal_entry_id = entry_id
                  AND cooperative_id = entry_cooperative;

                IF line_count < 2 THEN
                    RAISE EXCEPTION 'Posted journal must contain at least two lines';
                END IF;
                IF debit_total <> credit_total THEN
                    RAISE EXCEPTION 'Posted journal is unbalanced: debit %s, credit %s',
                        debit_total, credit_total;
                END IF;

                IF EXISTS (
                    SELECT 1
                    FROM accounting_journal_lines l
                    WHERE l.journal_entry_id = entry_id
                      AND l.cooperative_id = entry_cooperative
                      AND (
                        l.debit < 0 OR l.credit < 0
                        OR NOT ((l.debit > 0 AND l.credit = 0)
                                OR (l.credit > 0 AND l.debit = 0))
                        OR l.debit <> trunc(l.debit, currency_places)
                        OR l.credit <> trunc(l.credit, currency_places)
                      )
                ) THEN
                    RAISE EXCEPTION 'Journal line has an invalid debit or credit value';
                END IF;
                RETURN NULL;
            END;
            $$;

            CREATE CONSTRAINT TRIGGER accounting_validate_posted_entry
            AFTER INSERT OR UPDATE OR DELETE ON accounting_journal_entries
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION accounting_validate_posted_journal();

            CREATE CONSTRAINT TRIGGER accounting_validate_posted_lines
            AFTER INSERT OR UPDATE OR DELETE ON accounting_journal_lines
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION accounting_validate_posted_journal();
            """
        )

        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION accounting_block_posted_financial_update()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF TG_OP = 'UPDATE' OR TG_OP = 'DELETE' THEN
                    IF TG_TABLE_NAME = 'accounting_journal_entries'
                       AND OLD.status IN ('POSTED', 'REVERSED') THEN
                        IF NOT (
                            OLD.status = 'POSTED'
                            AND NEW.status = 'REVERSED'
                            AND NULLIF(current_setting('app.accounting_reversal', true), '') = 'true'
                        ) THEN
                            RAISE EXCEPTION 'Posted or reversed journal entries are immutable';
                        END IF;
                    END IF;
                    IF TG_TABLE_NAME = 'accounting_journal_lines' THEN
                        IF EXISTS (
                            SELECT 1
                            FROM accounting_journal_entries e
                            WHERE e.id = OLD.journal_entry_id
                              AND e.cooperative_id = OLD.cooperative_id
                              AND e.status IN ('POSTED', 'REVERSED')
                        ) THEN
                            RAISE EXCEPTION 'Lines of posted or reversed journals are immutable';
                        END IF;
                    END IF;
                    IF TG_TABLE_NAME = 'accounting_audit_events' THEN
                        RAISE EXCEPTION 'Accounting audit events are append-only';
                    END IF;
                END IF;
                RETURN COALESCE(NEW, OLD);
            END;
            $$;

            CREATE TRIGGER accounting_block_posted_journal_update
            BEFORE UPDATE OR DELETE ON accounting_journal_entries
            FOR EACH ROW EXECUTE FUNCTION accounting_block_posted_financial_update();

            CREATE TRIGGER accounting_block_posted_line_update
            BEFORE UPDATE OR DELETE ON accounting_journal_lines
            FOR EACH ROW EXECUTE FUNCTION accounting_block_posted_financial_update();

            CREATE TRIGGER accounting_block_audit_update
            BEFORE UPDATE OR DELETE ON accounting_audit_events
            FOR EACH ROW EXECUTE FUNCTION accounting_block_posted_financial_update();
            """
        )

        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION accounting_validate_account_hierarchy()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF NEW.parent_id IS NOT NULL THEN
                    IF NEW.parent_id = NEW.id THEN
                        RAISE EXCEPTION 'An account cannot be its own parent';
                    END IF;
                    IF EXISTS (
                        WITH RECURSIVE ancestors(id, parent_id) AS (
                            SELECT a.id, a.parent_id
                            FROM accounting_chart_accounts a
                            WHERE a.cooperative_id = NEW.cooperative_id
                              AND a.id = NEW.parent_id
                            UNION ALL
                            SELECT a.id, a.parent_id
                            FROM accounting_chart_accounts a
                            JOIN ancestors x ON a.id = x.parent_id
                            WHERE a.cooperative_id = NEW.cooperative_id
                        )
                        SELECT 1 FROM ancestors WHERE id = NEW.id
                    ) THEN
                        RAISE EXCEPTION 'Account hierarchy cannot contain cycles';
                    END IF;
                END IF;
                RETURN NEW;
            END;
            $$;

            CREATE TRIGGER accounting_validate_account_hierarchy_trigger
            BEFORE INSERT OR UPDATE ON accounting_chart_accounts
            FOR EACH ROW EXECUTE FUNCTION accounting_validate_account_hierarchy();
            """
        )

        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION accounting_validate_period_overlap()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF NEW.start_date >= NEW.end_date THEN
                    RAISE EXCEPTION 'Accounting period start date must precede end date';
                END IF;
                IF EXISTS (
                    SELECT 1
                    FROM accounting_periods p
                    WHERE p.cooperative_id = NEW.cooperative_id
                      AND p.id <> NEW.id
                      AND NEW.start_date < p.end_date
                      AND NEW.end_date > p.start_date
                ) THEN
                    RAISE EXCEPTION 'Accounting periods cannot overlap';
                END IF;
                RETURN NEW;
            END;
            $$;

            CREATE TRIGGER accounting_validate_period_overlap_trigger
            BEFORE INSERT OR UPDATE ON accounting_periods
            FOR EACH ROW EXECUTE FUNCTION accounting_validate_period_overlap();
            """
        )

        cursor.execute(
            """
            CREATE OR REPLACE FUNCTION accounting_mark_reversal(
                p_original_id uuid,
                p_cooperative_id uuid,
                p_reversal_id uuid,
                p_actor_id uuid
            )
            RETURNS void
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = public
            AS $$
            BEGIN
                IF NULLIF(current_setting('app.current_cooperative_id', true), '') IS NULL
                   OR NULLIF(current_setting('app.current_cooperative_id', true), '')::uuid <> p_cooperative_id THEN
                    RAISE EXCEPTION 'Missing or mismatched tenant context';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                    FROM access_role_assignments a
                    JOIN access_roles r ON r.cooperative_id = a.cooperative_id AND r.id = a.role_id
                    JOIN access_role_permissions rp ON rp.cooperative_id = r.cooperative_id AND rp.role_id = r.id
                    JOIN access_permissions p ON p.id = rp.permission_id
                    WHERE a.cooperative_id = p_cooperative_id
                      AND a.user_id = p_actor_id
                      AND a.status = 'ACTIVE'
                      AND r.is_active
                      AND p.codename = 'accounting.reverse'
                ) THEN
                    RAISE EXCEPTION 'Unauthorized accounting reversal';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                    FROM accounting_journal_entries reversal
                    WHERE reversal.id = p_reversal_id
                      AND reversal.cooperative_id = p_cooperative_id
                      AND reversal.reverse_of_id = p_original_id
                ) THEN
                    RAISE EXCEPTION 'Reversal journal reference is missing';
                END IF;
                PERFORM set_config('app.accounting_reversal', 'true', true);
                UPDATE accounting_journal_entries
                   SET status = 'REVERSED'
                 WHERE cooperative_id = p_cooperative_id
                   AND id = p_original_id
                   AND status = 'POSTED';
                IF NOT FOUND THEN
                    RAISE EXCEPTION 'Original journal is not posted';
                END IF;
            END;
            $$;

            CREATE OR REPLACE FUNCTION accounting_close_period(
                p_period_id uuid,
                p_cooperative_id uuid,
                p_actor_id uuid,
                p_reason text
            )
            RETURNS void
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = public
            AS $$
            BEGIN
                IF NULLIF(current_setting('app.current_cooperative_id', true), '') IS NULL
                   OR NULLIF(current_setting('app.current_cooperative_id', true), '')::uuid <> p_cooperative_id THEN
                    RAISE EXCEPTION 'Missing or mismatched tenant context';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                    FROM access_role_assignments a
                    JOIN access_roles r ON r.cooperative_id = a.cooperative_id AND r.id = a.role_id
                    JOIN access_role_permissions rp ON rp.cooperative_id = r.cooperative_id AND rp.role_id = r.id
                    JOIN access_permissions p ON p.id = rp.permission_id
                    WHERE a.cooperative_id = p_cooperative_id
                      AND a.user_id = p_actor_id
                      AND a.status = 'ACTIVE'
                      AND r.is_active
                      AND p.codename = 'accounting.period.close'
                ) THEN
                    RAISE EXCEPTION 'Unauthorized accounting period close';
                END IF;
                UPDATE accounting_periods
                   SET status = 'CLOSING',
                       closed_at = NULL,
                       closed_by_id = NULL
                 WHERE cooperative_id = p_cooperative_id
                   AND id = p_period_id
                   AND status = 'OPEN';
                IF NOT FOUND THEN
                    RAISE EXCEPTION 'Period is not open';
                END IF;
                IF EXISTS (
                    SELECT 1
                    FROM accounting_journal_entries e
                    JOIN accounting_periods p
                      ON p.cooperative_id = e.cooperative_id
                     AND p.id = e.period_id
                    WHERE e.cooperative_id = p_cooperative_id
                      AND e.period_id = p_period_id
                      AND e.status = 'DRAFT'
                ) THEN
                    RAISE EXCEPTION 'Draft journals remain in period';
                END IF;
                UPDATE accounting_periods
                   SET status = 'CLOSED',
                       closed_at = clock_timestamp(),
                       closed_by_id = p_actor_id
                 WHERE cooperative_id = p_cooperative_id
                   AND id = p_period_id;
                INSERT INTO accounting_audit_events (
                    id, cooperative_id, journal_entry_id, action, actor_id, metadata, created_at
                )
                VALUES (
                    gen_random_uuid(), p_cooperative_id, NULL, 'PERIOD_CLOSED',
                    p_actor_id,
                    jsonb_build_object('period_id', p_period_id, 'reason', p_reason),
                    clock_timestamp()
                );
            END;
            $$;

            CREATE OR REPLACE FUNCTION accounting_reopen_period(
                p_period_id uuid,
                p_cooperative_id uuid,
                p_actor_id uuid,
                p_reason text
            )
            RETURNS void
            LANGUAGE plpgsql
            SECURITY DEFINER
            SET search_path = public
            AS $$
            BEGIN
                IF NULLIF(current_setting('app.current_cooperative_id', true), '') IS NULL
                   OR NULLIF(current_setting('app.current_cooperative_id', true), '')::uuid <> p_cooperative_id THEN
                    RAISE EXCEPTION 'Missing or mismatched tenant context';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                    FROM access_role_assignments a
                    JOIN access_roles r ON r.cooperative_id = a.cooperative_id AND r.id = a.role_id
                    JOIN access_role_permissions rp ON rp.cooperative_id = r.cooperative_id AND rp.role_id = r.id
                    JOIN access_permissions p ON p.id = rp.permission_id
                    WHERE a.cooperative_id = p_cooperative_id
                      AND a.user_id = p_actor_id
                      AND a.status = 'ACTIVE'
                      AND r.is_active
                      AND p.codename = 'accounting.period.reopen'
                ) THEN
                    RAISE EXCEPTION 'Unauthorized accounting period reopen';
                END IF;
                UPDATE accounting_periods
                   SET status = 'OPEN',
                       closed_at = NULL,
                       closed_by_id = NULL
                 WHERE cooperative_id = p_cooperative_id
                   AND id = p_period_id
                   AND status = 'CLOSED';
                IF NOT FOUND THEN
                    RAISE EXCEPTION 'Period is not closed';
                END IF;
                INSERT INTO accounting_audit_events (
                    id, cooperative_id, journal_entry_id, action, actor_id, metadata, created_at
                )
                VALUES (
                    gen_random_uuid(), p_cooperative_id, NULL, 'PERIOD_REOPENED',
                    p_actor_id,
                    jsonb_build_object('period_id', p_period_id, 'reason', p_reason),
                    clock_timestamp()
                );
            END;
            $$;
            """
        )

        runtime_role = os.environ.get("PGRUNTIME_USER", "coopguard_runtime")
        quoted_role = quote_identifier(runtime_role)
        cursor.execute(f"GRANT USAGE ON SCHEMA public TO {quoted_role}")
        cursor.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted_role}")
        for table in TENANT_TABLES:
            cursor.execute(f"REVOKE ALL ON {quote_identifier(table)} FROM {quoted_role}")
        cursor.execute(
            f"GRANT SELECT, INSERT, UPDATE ON accounting_chart_accounts TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT ON accounting_cooperative_currencies TO {quoted_role}"
        )
        cursor.execute(f"GRANT SELECT ON accounting_periods TO {quoted_role}")
        cursor.execute(
            f"GRANT SELECT ON accounting_posting_rule_versions TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT ON accounting_journal_entries TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT ON accounting_journal_lines TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT, UPDATE ON accounting_idempotency TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT SELECT, INSERT ON accounting_audit_events TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT EXECUTE ON FUNCTION accounting_close_period(uuid, uuid, uuid, text) TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT EXECUTE ON FUNCTION accounting_reopen_period(uuid, uuid, uuid, text) TO {quoted_role}"
        )
        cursor.execute(
            f"GRANT EXECUTE ON FUNCTION accounting_mark_reversal(uuid, uuid, uuid, uuid) TO {quoted_role}"
        )


def remove_security(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            DROP TRIGGER IF EXISTS accounting_validate_account_hierarchy_trigger ON accounting_chart_accounts;
            DROP FUNCTION IF EXISTS accounting_validate_account_hierarchy();
            DROP TRIGGER IF EXISTS accounting_validate_period_overlap_trigger ON accounting_periods;
            DROP FUNCTION IF EXISTS accounting_validate_period_overlap();
            DROP TRIGGER IF EXISTS accounting_block_posted_journal_update ON accounting_journal_entries;
            DROP TRIGGER IF EXISTS accounting_block_posted_line_update ON accounting_journal_lines;
            DROP TRIGGER IF EXISTS accounting_block_audit_update ON accounting_audit_events;
            DROP FUNCTION IF EXISTS accounting_block_posted_financial_update();
            DROP TRIGGER IF EXISTS accounting_validate_posted_entry ON accounting_journal_entries;
            DROP TRIGGER IF EXISTS accounting_validate_posted_lines ON accounting_journal_lines;
            DROP FUNCTION IF EXISTS accounting_validate_posted_journal();
            DROP FUNCTION IF EXISTS accounting_mark_reversal(uuid, uuid, uuid, uuid);
            DROP FUNCTION IF EXISTS accounting_close_period(uuid, uuid, uuid, text);
            DROP FUNCTION IF EXISTS accounting_reopen_period(uuid, uuid, uuid, text);
            """
        )
        for table in TENANT_TABLES:
            cursor.execute(f"DROP POLICY IF EXISTS {table}_cooperative_policy ON {table}")
            cursor.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
            cursor.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        constraints = (
            "account_parent_same_tenant_fk",
            "journal_period_same_tenant_fk",
            "journal_posting_rule_same_tenant_fk",
            "journal_reversal_same_tenant_fk",
            "journal_line_entry_same_tenant_fk",
            "journal_line_account_same_tenant_fk",
            "idempotency_journal_same_tenant_fk",
            "audit_journal_same_tenant_fk",
        )
        for constraint in constraints:
            table = (
                "accounting_chart_accounts" if constraint == "account_parent_same_tenant_fk"
                else "accounting_journal_entries" if constraint.startswith("journal_") and "line_" not in constraint
                else "accounting_journal_lines" if constraint.startswith("journal_line")
                else "accounting_idempotency" if constraint.startswith("idempotency")
                else "accounting_audit_events"
            )
            cursor.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {constraint}")


class Migration(migrations.Migration):
    dependencies = [
        ("accounting", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(apply_security, remove_security),
    ]
