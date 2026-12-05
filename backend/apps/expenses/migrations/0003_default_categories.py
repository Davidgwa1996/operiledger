from django.db import migrations

from apps.expenses.defaults import create_defaults


def defaults(apps, schema_editor):
    alias = schema_editor.connection.alias
    for pk in apps.get_model("business", "Business").objects.using(alias).values_list("pk", flat=True).iterator():
        create_defaults(apps.get_model("expenses", "Category"), pk, alias)


class Migration(migrations.Migration):
    dependencies = [("expenses", "0002_posted_expense_guards")]
    operations = [migrations.RunPython(defaults, migrations.RunPython.noop)]
