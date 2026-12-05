from django.db import migrations

from apps.ledger.posting_guards import install


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial"), ("accounts", "0002_initial")]
    operations = [migrations.RunPython(install)]
