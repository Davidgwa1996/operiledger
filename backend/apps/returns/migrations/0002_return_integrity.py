from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("returns", "0001_initial")]
    operations = [migrations.RunSQL("""
        DO $alter$
        DECLARE constraint_name text;
        BEGIN
            SELECT conname INTO STRICT constraint_name FROM pg_constraint
            WHERE conrelid='ledger_stockadjustment'::regclass AND contype='c'
              AND pg_get_constraintdef(oid) LIKE '%leakage%';
            EXECUTE format('ALTER TABLE ledger_stockadjustment DROP CONSTRAINT %I',constraint_name);
        END $alter$;
        ALTER TABLE ledger_stockadjustment ADD CONSTRAINT ol_adjustment_direction CHECK (
          (kind='gain' AND quantity_delta>0 AND value_delta>0)
          OR (kind='customer_return' AND quantity_delta>0 AND value_delta>=0)
          OR (kind IN ('loss','damage','leakage','expiry') AND quantity_delta<0 AND value_delta<=0));
        ALTER TABLE returns_salereturn ADD UNIQUE(business_id,id);
        ALTER TABLE returns_salereturn ADD FOREIGN KEY (business_id,item_id) REFERENCES ledger_saleitem(business_id,id);
        ALTER TABLE returns_salereturn ADD FOREIGN KEY (business_id,actor_id) REFERENCES accounts_membership(business_id,id);
        ALTER TABLE returns_salereturn ADD FOREIGN KEY (business_id,restock_id) REFERENCES ledger_stockadjustment(business_id,id);
        ALTER TABLE returns_salereturn ADD CHECK ((disposition='sellable' AND restock_id IS NOT NULL)
            OR (disposition IN ('damaged','service') AND restock_id IS NULL));
        ALTER TABLE returns_refund ADD FOREIGN KEY (business_id,returned_id) REFERENCES returns_salereturn(business_id,id);
        ALTER TABLE returns_refund ADD FOREIGN KEY (business_id,actor_id) REFERENCES accounts_membership(business_id,id);
        ALTER TABLE returns_refund ADD FOREIGN KEY (business_id,account_id) REFERENCES reconciliation_moneyaccount(business_id,id);
        CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON returns_refund FOR EACH ROW EXECUTE FUNCTION ol_immutable();
        CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON returns_salereturn FOR EACH ROW EXECUTE FUNCTION ol_immutable();
    """)]
