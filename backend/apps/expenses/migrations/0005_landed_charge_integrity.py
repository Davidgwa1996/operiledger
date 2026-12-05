from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("expenses", "0004_landedcharge")]
    operations = [migrations.RunSQL("""
        ALTER TABLE expenses_landedcharge ADD FOREIGN KEY (business_id, receipt_id)
            REFERENCES ledger_stockreceipt (business_id, id);
        CREATE TRIGGER immutable_charge BEFORE UPDATE OR DELETE ON expenses_landedcharge
            FOR EACH ROW EXECUTE FUNCTION ol_immutable();
    """)]
