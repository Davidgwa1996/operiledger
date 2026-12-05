from django.db import migrations


def install(apps, schema_editor):
    relations = {
        "claim": {"category": "expenses_category", "actor": "accounts_membership"},
        "claimdecision": {"claim": "expenses_claim", "actor": "accounts_membership"},
        "expense": {"actor": "accounts_membership", "category": "expenses_category", "claim": "expenses_claim"},
        "reimbursement": {"actor": "accounts_membership", "expense": "expenses_expense"},
        "budget": {"category": "expenses_category"},
        "budgetrevision": {"actor": "accounts_membership", "budget": "expenses_budget"},
        "recurringtemplate": {"category": "expenses_category", "actor": "accounts_membership"},
        "expensedraft": {"template": "expenses_recurringtemplate"},
    }
    parents = {parent for links in relations.values() for parent in links.values() if parent.startswith("expenses_")}
    for parent in sorted(parents):
        schema_editor.execute(f"ALTER TABLE {parent} ADD UNIQUE (business_id, id)")
    for model, links in relations.items():
        table = f"expenses_{model}"
        for field, parent in links.items():
            schema_editor.execute(f"ALTER TABLE {table} ADD FOREIGN KEY (business_id, {field}_id) "
                                  f"REFERENCES {parent} (business_id, id)")
        if model != "budget":
            schema_editor.execute(f"CREATE TRIGGER immutable_history BEFORE UPDATE OR DELETE ON {table} "
                                  "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")


class Migration(migrations.Migration):
    dependencies = [("expenses", "0001_initial"), ("ledger", "0002_ledger_guards")]
    operations = [migrations.RunPython(install)]
