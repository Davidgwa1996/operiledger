from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("expenses", "0006_claimdecision_category_claimreply_and_more")]

    operations = [migrations.RunSQL("""
        CREATE FUNCTION ol_check_new_landed_charge() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE receipt ledger_stockreceipt;
        BEGIN
            SELECT * INTO STRICT receipt FROM ledger_stockreceipt WHERE id=NEW.receipt_id FOR UPDATE;
            IF EXISTS (SELECT 1 FROM ledger_journal WHERE business_id=receipt.business_id
                    AND source=receipt.kind AND source_id=receipt.id AND sealed)
                OR NEW.amount + coalesce((SELECT sum(amount) FROM expenses_landedcharge WHERE receipt_id=receipt.id),0)
                    > receipt.landed_cost THEN
                RAISE EXCEPTION 'Acquisition costs must be finalised with the receipt' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER sealed_receipt_charges BEFORE INSERT ON expenses_landedcharge
            FOR EACH ROW EXECUTE FUNCTION ol_check_new_landed_charge();
    """, reverse_sql="""
        DROP TRIGGER sealed_receipt_charges ON expenses_landedcharge;
        DROP FUNCTION ol_check_new_landed_charge();
    """)]
