from django.db import migrations


def install(apps, schema_editor):
    links = {
        "supplier":{"actor":"accounts_membership"},
        "supplierinvoice":{"actor":"accounts_membership","supplier":"reconciliation_supplier",
                           "stock_receipt":"ledger_stockreceipt","expense":"expenses_expense"},
        "supplierpayment":{"actor":"accounts_membership","invoice":"reconciliation_supplierinvoice",
                           "account":"reconciliation_moneyaccount"},
    }
    for name in ("supplier", "supplierinvoice"):
        schema_editor.execute(f"ALTER TABLE reconciliation_{name} ADD UNIQUE (business_id,id)")
    for source, fields in links.items():
        for field, target in fields.items():
            schema_editor.execute(f"ALTER TABLE reconciliation_{source} ADD CONSTRAINT tr_{source}_{field} "
                                  f"FOREIGN KEY (business_id,{field}_id) REFERENCES {target}(business_id,id)")
        schema_editor.execute(f"CREATE TRIGGER supplier_immutable BEFORE UPDATE OR DELETE ON reconciliation_{source} "
                              "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    schema_editor.execute("""
        CREATE FUNCTION treasury_invoice_limit() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE available numeric;
        BEGIN
            IF NEW.stock_receipt_id IS NOT NULL THEN
                SELECT purchase_cost+landed_cost INTO STRICT available FROM ledger_stockreceipt
                  WHERE id=NEW.stock_receipt_id AND kind='purchase' FOR UPDATE;
                available := available-COALESCE((SELECT SUM(principal) FROM reconciliation_supplierinvoice
                    WHERE stock_receipt_id=NEW.stock_receipt_id),0);
            ELSE
                SELECT amount INTO STRICT available FROM expenses_expense WHERE id=NEW.expense_id AND funding='payable' FOR UPDATE;
                available := available-COALESCE((SELECT SUM(principal) FROM reconciliation_supplierinvoice
                    WHERE expense_id=NEW.expense_id),0);
            END IF;
            IF NEW.principal>available THEN RAISE EXCEPTION 'Invoice exceeds existing payable'; END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER treasury_invoice_limit BEFORE INSERT ON reconciliation_supplierinvoice
        FOR EACH ROW EXECUTE FUNCTION treasury_invoice_limit();
        CREATE FUNCTION treasury_supplier_payment_limit() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE principal_amt numeric;
        BEGIN
            SELECT principal INTO STRICT principal_amt FROM reconciliation_supplierinvoice WHERE id=NEW.invoice_id FOR UPDATE;
            IF NEW.amount+COALESCE((SELECT SUM(amount) FROM reconciliation_supplierpayment WHERE invoice_id=NEW.invoice_id),0)>principal_amt THEN
                RAISE EXCEPTION 'Payment exceeds outstanding invoice';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER treasury_supplier_payment_limit BEFORE INSERT ON reconciliation_supplierpayment
        FOR EACH ROW EXECUTE FUNCTION treasury_supplier_payment_limit();
    """)


class Migration(migrations.Migration):
    dependencies = [("reconciliation","0006_supplier_supplierinvoice_supplierpayment_and_more")]
    operations = [migrations.RunPython(install)]
