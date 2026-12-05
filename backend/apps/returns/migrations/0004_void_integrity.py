from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reconciliation", "0005_independent_match"),
        ("returns", "0003_salevoid_tenderchange_voidrestock"),
    ]
    operations = [migrations.RunSQL("""
        ALTER TABLE ledger_stockadjustment DROP CONSTRAINT ol_adjustment_direction;
        ALTER TABLE ledger_stockadjustment ADD CONSTRAINT ol_adjustment_direction CHECK (
            (kind='gain' AND quantity_delta>0 AND value_delta>0)
            OR (kind IN ('customer_return', 'sale_void') AND quantity_delta>0 AND value_delta>=0)
            OR (kind IN ('loss','damage','leakage','expiry') AND quantity_delta<0 AND value_delta<=0));

        ALTER TABLE returns_salevoid ADD UNIQUE(business_id, id);
        ALTER TABLE returns_salevoid ADD FOREIGN KEY (business_id, sale_id) REFERENCES ledger_sale(business_id, id);
        ALTER TABLE returns_salevoid ADD FOREIGN KEY (business_id, replacement_id) REFERENCES ledger_sale(business_id, id);
        ALTER TABLE returns_salevoid ADD FOREIGN KEY (business_id, actor_id) REFERENCES accounts_membership(business_id, id);
        ALTER TABLE returns_salevoid ADD CHECK (
            (kind='duplicate' AND replacement_id IS NULL) OR (kind='wrong_product' AND replacement_id IS NOT NULL));

        ALTER TABLE returns_tenderchange ADD FOREIGN KEY (business_id, payment_id) REFERENCES ledger_reportedpayment(business_id, id);
        ALTER TABLE returns_tenderchange ADD FOREIGN KEY (business_id, actor_id) REFERENCES accounts_membership(business_id, id);
        ALTER TABLE returns_tenderchange ADD CHECK (method IN ('cash', 'bank', 'mobile_money', 'card'));

        ALTER TABLE returns_voidrestock ADD FOREIGN KEY (business_id, void_id) REFERENCES returns_salevoid(business_id, id);
        ALTER TABLE returns_voidrestock ADD FOREIGN KEY (business_id, item_id) REFERENCES ledger_saleitem(business_id, id);
        ALTER TABLE returns_voidrestock ADD FOREIGN KEY (business_id, adjustment_id) REFERENCES ledger_stockadjustment(business_id, id);
        ALTER TABLE returns_voidrestock ADD FOREIGN KEY (business_id, actor_id) REFERENCES accounts_membership(business_id, id);

        CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON returns_salevoid FOR EACH ROW EXECUTE FUNCTION ol_immutable();
        CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON returns_tenderchange FOR EACH ROW EXECUTE FUNCTION ol_immutable();
        CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON returns_voidrestock FOR EACH ROW EXECUTE FUNCTION ol_immutable();

        CREATE OR REPLACE FUNCTION treasury_independent_match() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE reporter bigint; observer bigint; reported_method text; verified_method text; is_voided boolean;
        BEGIN
            SELECT coalesce(s.actor_id, cr.actor_id), coalesce(tc.method, p.method), (v.id IS NOT NULL)
            INTO STRICT reporter, reported_method, is_voided
            FROM ledger_reportedpayment p
            LEFT JOIN ledger_sale s ON s.id=p.sale_id
            LEFT JOIN ledger_creditrepayment cr ON cr.id=p.repayment_id
            LEFT JOIN returns_tenderchange tc ON tc.payment_id=p.id
            LEFT JOIN returns_salevoid v ON v.sale_id=p.sale_id
            WHERE p.id=NEW.payment_id;
            IF is_voided THEN
                RAISE EXCEPTION 'A voided sale cannot be matched to a receipt';
            END IF;
            SELECT r.actor_id, a.method INTO STRICT observer, verified_method FROM reconciliation_verifiedreceipt r
            JOIN reconciliation_moneyaccount a ON a.id=r.account_id WHERE r.id=NEW.receipt_id;
            IF reporter IN (observer,NEW.actor_id) OR reported_method <> verified_method THEN
                RAISE EXCEPTION 'Receipt matching requires independent verification and a matching payment method';
            END IF;
            RETURN NEW;
        END;
        $$;
    """)]
