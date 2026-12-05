from django.db import migrations

SQL = """
ALTER TABLE ledger_quantitycorrection ADD CONSTRAINT correction_actor_tenant
    FOREIGN KEY (business_id,actor_id) REFERENCES accounts_membership (business_id,id);
ALTER TABLE ledger_quantitycorrection ADD CONSTRAINT correction_item_tenant
    FOREIGN KEY (business_id,item_id) REFERENCES ledger_saleitem (business_id,id);
ALTER TABLE ledger_reportedpayment ADD CONSTRAINT ledger_reportedpayment_tenant_pair UNIQUE (business_id,id);
ALTER TABLE ledger_quantitycorrection ADD CONSTRAINT correction_payment_tenant
    FOREIGN KEY (business_id,payment_id) REFERENCES ledger_reportedpayment (business_id,id);
ALTER TABLE ledger_quantitycorrection ADD CONSTRAINT correction_tenant_pair UNIQUE (business_id,id);
ALTER TABLE ledger_movement ADD CONSTRAINT correction_movement_tenant
    FOREIGN KEY (business_id,correction_id) REFERENCES ledger_quantitycorrection (business_id,id);
CREATE TRIGGER ol_immutable_row BEFORE UPDATE OR DELETE ON ledger_quantitycorrection
    FOR EACH ROW EXECUTE FUNCTION ol_immutable();

CREATE FUNCTION ol_validate_correction() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM ledger_saleitem i JOIN ledger_reportedpayment p ON p.sale_id=i.sale_id
        WHERE i.id=NEW.item_id AND p.id=NEW.payment_id
          AND NEW.corrected_quantity+NEW.quantity_restored=i.quantity
          AND NEW.revenue_reduction<=i.total AND NEW.cost_restored<=i.cogs
    ) THEN
        RAISE EXCEPTION 'Correction must match the original sale line and payment' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END
$body$;
CREATE TRIGGER ol_correction_source BEFORE INSERT ON ledger_quantitycorrection
    FOR EACH ROW EXECUTE FUNCTION ol_validate_correction();
CREATE FUNCTION ol_validate_correction_movement() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    IF NEW.correction_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM ledger_quantitycorrection c JOIN ledger_saleitem i ON i.id=c.item_id
        WHERE c.id=NEW.correction_id AND i.product_id=NEW.product_id
        AND NEW.quantity_delta=c.quantity_restored AND NEW.value_delta=c.cost_restored
    ) THEN
        RAISE EXCEPTION 'Correction movement must match the authorised adjustment' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END
$body$;
CREATE TRIGGER ol_correction_movement BEFORE INSERT ON ledger_movement
    FOR EACH ROW EXECUTE FUNCTION ol_validate_correction_movement();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0003_quantitycorrection_and_more")]
    operations = [migrations.RunSQL(SQL)]
