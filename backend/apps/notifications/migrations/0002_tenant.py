from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]
    operations = [migrations.RunSQL("""
        ALTER TABLE ledger_outboxevent ADD UNIQUE (business_id,id);
        ALTER TABLE notifications_notice ADD UNIQUE (business_id,id);
        ALTER TABLE notifications_notice ADD FOREIGN KEY (business_id,recipient_id)
            REFERENCES accounts_membership(business_id,id);
        ALTER TABLE notifications_notice ADD FOREIGN KEY (business_id,event_id)
            REFERENCES ledger_outboxevent(business_id,id);
        ALTER TABLE notifications_delivery ADD FOREIGN KEY (business_id,notice_id)
            REFERENCES notifications_notice(business_id,id);
        ALTER TABLE notifications_delivery ADD CHECK (attempts <= 3);
    """)]
