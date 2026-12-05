from django.db import migrations


def install(apps, schema_editor):
    for parent in ("reports_closedperiod", "reports_stockcycle"):
        schema_editor.execute(f"ALTER TABLE {parent} ADD UNIQUE (business_id,id)")
    links = {"closedperiod": {}, "reopenedperiod": {"period": "reports_closedperiod"},
             "stockcycle": {"product": "ledger_product"}, "cycleclose": {"cycle": "reports_stockcycle"},
             "allocation": {"expense": "expenses_expense", "cycle": "reports_stockcycle"}}
    for model, relations in links.items():
        table = f"reports_{model}"
        for column, parent in {**relations, "actor": "accounts_membership"}.items():
            schema_editor.execute(f"ALTER TABLE {table} ADD FOREIGN KEY (business_id, {column}_id) "
                                  f"REFERENCES {parent} (business_id, id)")
        if model != "stockcycle":
            schema_editor.execute(f"CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON {table} "
                                  "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    schema_editor.execute("""
        CREATE FUNCTION ol_open_period_only() RETURNS trigger LANGUAGE plpgsql AS $guard$
        DECLARE effective_date date;
        BEGIN
            effective_date := (to_jsonb(NEW) ->> TG_ARGV[0])::date;
            PERFORM 1 FROM business_business WHERE id = NEW.business_id FOR UPDATE;
            IF EXISTS(SELECT 1 FROM reports_closedperiod p WHERE p.business_id=NEW.business_id
                AND effective_date BETWEEN p.start AND p."end"
                AND NOT EXISTS (SELECT 1 FROM reports_reopenedperiod r WHERE r.period_id=p.id)) THEN
                RAISE EXCEPTION 'Financial period is closed' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END
        $guard$;
        CREATE TRIGGER require_open_date BEFORE INSERT ON ledger_journal
            FOR EACH ROW EXECUTE FUNCTION ol_open_period_only('business_date');
        CREATE TRIGGER require_open_date BEFORE INSERT ON expenses_expense
            FOR EACH ROW EXECUTE FUNCTION ol_open_period_only('incurred');
        CREATE TRIGGER require_open_date BEFORE INSERT ON reconciliation_verifiedreceipt
            FOR EACH ROW EXECUTE FUNCTION ol_open_period_only('observed_date');
        CREATE FUNCTION ol_close_cycle_only() RETURNS trigger LANGUAGE plpgsql AS $guard$
        BEGIN
            IF TG_OP='DELETE' OR NOT OLD.active OR NEW.active
                OR (to_jsonb(OLD)-'active') IS DISTINCT FROM (to_jsonb(NEW)-'active')
                OR NOT EXISTS (SELECT 1 FROM reports_cycleclose WHERE cycle_id=OLD.id) THEN
                RAISE EXCEPTION 'A stock cycle requires an immutable closing snapshot' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END
        $guard$;
        CREATE TRIGGER retain_cycle BEFORE UPDATE OR DELETE ON reports_stockcycle
            FOR EACH ROW EXECUTE FUNCTION ol_close_cycle_only();
    """)


class Migration(migrations.Migration):
    dependencies = [("reports", "0001_initial"), ("reconciliation", "0002_treasury_guards"),
                    ("expenses", "0002_posted_expense_guards")]
    operations = [migrations.RunPython(install)]
