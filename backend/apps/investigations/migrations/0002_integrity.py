from django.db import migrations


def install(apps, schema_editor):
    schema_editor.execute("ALTER TABLE investigations_investigation ADD UNIQUE (business_id,id)")
    relations = {
        "investigation": {"assignee": "accounts_membership", "actor": "accounts_membership", "sale": "ledger_sale",
                          "expense": "expenses_expense", "payment": "ledger_reportedpayment"},
        "message": {"actor": "accounts_membership", "investigation": "investigations_investigation"},
        "evidence": {"actor": "accounts_membership", "investigation": "investigations_investigation",
                     "claim": "expenses_claim"},
    }
    for model, links in relations.items():
        for field, target in links.items():
            schema_editor.execute(f"ALTER TABLE investigations_{model} ADD FOREIGN KEY (business_id,{field}_id) "
                                  f"REFERENCES {target}(business_id,id)")
    for table in ("investigations_message", "investigations_evidence"):
        schema_editor.execute(f"CREATE TRIGGER immutable_record BEFORE UPDATE OR DELETE ON {table} "
                              "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    schema_editor.execute("""
        CREATE FUNCTION ol_case_status_only() RETURNS trigger LANGUAGE plpgsql AS $body$
        BEGIN
            IF TG_OP='DELETE' OR (to_jsonb(OLD)-'status') IS DISTINCT FROM (to_jsonb(NEW)-'status') THEN
                RAISE EXCEPTION 'Original investigation is immutable' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END
        $body$;
        CREATE TRIGGER ol_case_guard BEFORE UPDATE OR DELETE ON investigations_investigation
          FOR EACH ROW EXECUTE FUNCTION ol_case_status_only();
        ALTER TABLE investigations_evidence ADD CHECK (stored_bytes = octet_length(ciphertext));
    """)


class Migration(migrations.Migration):
    dependencies = [("investigations", "0001_initial")]
    operations = [migrations.RunPython(install)]
