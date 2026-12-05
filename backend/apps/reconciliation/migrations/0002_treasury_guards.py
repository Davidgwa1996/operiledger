from django.db import migrations

LINKS = {
    "moneyaccount": {"actor":"accounts_membership", "ledger_account":"ledger_account"},
    "cashcount": {"actor":"accounts_membership", "account":"reconciliation_moneyaccount"},
    "moneytransfer": {"actor":"accounts_membership", "source":"reconciliation_moneyaccount", "destination":"reconciliation_moneyaccount"},
    "verifiedreceipt": {"actor":"accounts_membership", "account":"reconciliation_moneyaccount", "statement_row":"reconciliation_statementrow"},
    "receiptmatch": {"actor":"accounts_membership", "receipt":"reconciliation_verifiedreceipt", "payment":"ledger_reportedpayment"},
    "statementimport": {"actor":"accounts_membership", "account":"reconciliation_moneyaccount"},
    "statementconfirmation": {"actor":"accounts_membership", "batch":"reconciliation_statementimport"},
    "statementrow": {"account":"reconciliation_moneyaccount", "batch":"reconciliation_statementimport"},
    "shift": {"actor":"accounts_membership", "account":"reconciliation_moneyaccount"},
    "shiftclose": {"actor":"accounts_membership", "shift":"reconciliation_shift"},
    "shiftsignoff": {"actor":"accounts_membership", "shift":"reconciliation_shift"},
}


def install(apps, schema_editor):
    targets = {target for links in LINKS.values() for target in links.values()}
    for target in sorted(targets):
        if target.startswith("reconciliation_") or target == "ledger_reportedpayment":
            schema_editor.execute(f"CREATE UNIQUE INDEX tr_pair_{target} ON {target} (business_id,id)")
    for source, links in LINKS.items():
        table = "reconciliation_" + source
        for field, target in links.items():
            schema_editor.execute(f"ALTER TABLE {table} ADD CONSTRAINT tr_{source}_{field} "
                                  f"FOREIGN KEY (business_id,{field}_id) REFERENCES {target}(business_id,id)")
        if source != "shift":
            schema_editor.execute(f"CREATE TRIGGER treasury_immutable BEFORE UPDATE OR DELETE ON {table} "
                                  "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    schema_editor.execute("""
        CREATE FUNCTION treasury_shift_close_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' OR NOT OLD.is_open OR NEW.is_open OR
               (to_jsonb(OLD)-'is_open') IS DISTINCT FROM (to_jsonb(NEW)-'is_open') OR
               NOT EXISTS (SELECT 1 FROM reconciliation_shiftclose WHERE shift_id=OLD.id) THEN
                RAISE EXCEPTION 'Shift can only close against its recorded physical count';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER treasury_shift_guard BEFORE UPDATE OR DELETE ON reconciliation_shift
        FOR EACH ROW EXECUTE FUNCTION treasury_shift_close_only();
        CREATE FUNCTION treasury_check_match() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE available numeric;
        BEGIN
            SELECT gross INTO available FROM reconciliation_verifiedreceipt WHERE id=NEW.receipt_id FOR UPDATE;
            IF available < NEW.amount + COALESCE((SELECT sum(amount) FROM reconciliation_receiptmatch WHERE receipt_id=NEW.receipt_id),0) THEN
                RAISE EXCEPTION 'Receipt allocation exceeds observed value';
            END IF;
            SELECT amount INTO available FROM ledger_reportedpayment WHERE id=NEW.payment_id FOR UPDATE;
            available := available - COALESCE((SELECT sum(revenue_reduction) FROM ledger_quantitycorrection WHERE payment_id=NEW.payment_id),0);
            IF available < NEW.amount + COALESCE((SELECT sum(amount) FROM reconciliation_receiptmatch WHERE payment_id=NEW.payment_id),0) THEN
                RAISE EXCEPTION 'Allocation exceeds corrected payment amount';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER treasury_match_guard BEFORE INSERT ON reconciliation_receiptmatch
        FOR EACH ROW EXECUTE FUNCTION treasury_check_match();
    """)


class Migration(migrations.Migration):
    dependencies = [("reconciliation", "0001_initial")]
    operations = [migrations.RunPython(install)]
