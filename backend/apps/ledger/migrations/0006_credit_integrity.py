from django.db import migrations

SQL = """
ALTER TABLE ledger_creditcustomer ADD CONSTRAINT credit_customer_tenant UNIQUE (business_id,id);
ALTER TABLE ledger_creditobligation ADD CONSTRAINT credit_obligation_tenant UNIQUE (business_id,id);
ALTER TABLE ledger_creditrepayment ADD CONSTRAINT credit_repayment_tenant UNIQUE (business_id,id);
ALTER TABLE ledger_creditcustomer ADD CONSTRAINT credit_customer_actor FOREIGN KEY (business_id,actor_id)
    REFERENCES accounts_membership (business_id,id);
ALTER TABLE ledger_creditobligation ADD CONSTRAINT credit_obligation_actor FOREIGN KEY (business_id,actor_id)
    REFERENCES accounts_membership (business_id,id);
ALTER TABLE ledger_creditrepayment ADD CONSTRAINT credit_repayment_actor FOREIGN KEY (business_id,actor_id)
    REFERENCES accounts_membership (business_id,id);
ALTER TABLE ledger_creditobligation ADD CONSTRAINT credit_source_customer FOREIGN KEY (business_id,customer_id)
    REFERENCES ledger_creditcustomer (business_id,id);
ALTER TABLE ledger_creditobligation ADD CONSTRAINT credit_source_sale FOREIGN KEY (business_id,sale_id)
    REFERENCES ledger_sale (business_id,id);
ALTER TABLE ledger_creditrepayment ADD CONSTRAINT credit_repayment_obligation FOREIGN KEY (business_id,obligation_id)
    REFERENCES ledger_creditobligation (business_id,id);
ALTER TABLE ledger_reportedpayment ADD CONSTRAINT credit_payment_repayment FOREIGN KEY (business_id,repayment_id)
    REFERENCES ledger_creditrepayment (business_id,id);
CREATE TRIGGER ol_immutable_row BEFORE UPDATE OR DELETE ON ledger_creditcustomer
    FOR EACH ROW EXECUTE FUNCTION ol_immutable();
CREATE TRIGGER ol_immutable_row BEFORE UPDATE OR DELETE ON ledger_creditobligation
    FOR EACH ROW EXECUTE FUNCTION ol_immutable();
CREATE TRIGGER ol_immutable_row BEFORE UPDATE OR DELETE ON ledger_creditrepayment
    FOR EACH ROW EXECUTE FUNCTION ol_immutable();
"""


class Migration(migrations.Migration):
    dependencies = [("ledger", "0005_alter_reportedpayment_sale_creditcustomer_and_more")]
    operations = [migrations.RunSQL(SQL)]
