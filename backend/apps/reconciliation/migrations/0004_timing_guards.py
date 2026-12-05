from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("reconciliation", "0003_settlementtiming")]
    operations = [
        migrations.RunSQL("""
            ALTER TABLE reconciliation_settlementtiming ADD CONSTRAINT tr_timing_actor
            FOREIGN KEY (business_id,actor_id) REFERENCES accounts_membership(business_id,id);
            ALTER TABLE reconciliation_settlementtiming ADD CONSTRAINT tr_timing_payment
            FOREIGN KEY (business_id,payment_id) REFERENCES ledger_reportedpayment(business_id,id);
            CREATE TRIGGER timing_immutable BEFORE UPDATE OR DELETE ON reconciliation_settlementtiming
            FOR EACH ROW EXECUTE FUNCTION ol_immutable();
        """)
    ]
