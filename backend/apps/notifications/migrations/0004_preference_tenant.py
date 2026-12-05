from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("notifications", "0003_noticepreference")]
    operations = [migrations.RunSQL("""
        ALTER TABLE notifications_noticepreference ADD FOREIGN KEY (business_id,member_id)
            REFERENCES accounts_membership(business_id,id)
    """)]
