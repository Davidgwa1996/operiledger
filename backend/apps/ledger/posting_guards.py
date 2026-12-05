"""Database invariants also apply to writes outside the ORM."""
from django.db import migrations

IMMUTABLE = (
    "account", "pricechange", "stockreceipt", "sale", "saleitem", "reportedpayment",
    "movement", "journal_line", "postingrequest", "postingaudit",
)

RELATIONS = {
    "journal": {"actor": "accounts_membership", "reversal_of": "ledger_journal"},
    "journalline": {"journal": "ledger_journal", "account": "ledger_account"},
    "pricechange": {"actor": "accounts_membership", "product": "ledger_product"},
    "stockreceipt": {"actor": "accounts_membership", "product": "ledger_product"},
    "sale": {"actor": "accounts_membership"},
    "saleitem": {"sale": "ledger_sale", "product": "ledger_product"},
    "reportedpayment": {"sale": "ledger_sale"},
    "movement": {"actor": "accounts_membership", "product": "ledger_product",
                 "sale_item": "ledger_saleitem", "receipt": "ledger_stockreceipt"},
    "postingrequest": {"actor": "accounts_membership"},
    "postingaudit": {"actor": "accounts_membership"},
    "outboxevent": {"actor": "accounts_membership"},
}

GUARDS = """
CREATE FUNCTION ol_immutable() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    RAISE EXCEPTION 'Posted records are immutable' USING ERRCODE = '23514';
END
$body$;

CREATE FUNCTION ol_seal_only() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    IF TG_OP = 'DELETE' OR OLD.sealed OR NOT NEW.sealed
       OR (to_jsonb(OLD) - 'sealed') IS DISTINCT FROM (to_jsonb(NEW) - 'sealed') THEN
        RAISE EXCEPTION 'A journal may only transition from open to sealed' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$body$;
CREATE TRIGGER ol_journal_seal BEFORE UPDATE OR DELETE ON ledger_journal
    FOR EACH ROW EXECUTE FUNCTION ol_seal_only();

CREATE FUNCTION ol_line_insert() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    IF (SELECT sealed FROM ledger_journal WHERE id = NEW.journal_id FOR UPDATE) IS DISTINCT FROM FALSE THEN
        RAISE EXCEPTION 'Journal must be open to add lines' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$body$;
CREATE TRIGGER ol_check_line BEFORE INSERT ON ledger_journalline
    FOR EACH ROW EXECUTE FUNCTION ol_line_insert();

CREATE FUNCTION ol_balance() RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE
    line_count bigint;
    delta numeric;
BEGIN
    SELECT count(*), sum(debit - credit) INTO line_count, delta
    FROM ledger_journalline WHERE journal_id = NEW.id;
    IF line_count < 2 OR delta IS DISTINCT FROM 0::numeric
       OR (SELECT sealed FROM ledger_journal WHERE id = NEW.id) IS DISTINCT FROM TRUE THEN
        RAISE EXCEPTION 'A committed journal must be sealed and balanced' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$body$;
CREATE CONSTRAINT TRIGGER ol_check_balance AFTER INSERT ON ledger_journal
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ol_balance();

CREATE FUNCTION ol_sale_child_insert() RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
    IF EXISTS (SELECT 1 FROM ledger_journal WHERE source='sale' AND source_id=NEW.sale_id AND sealed) THEN
        RAISE EXCEPTION 'Posted sale allocations are immutable' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$body$;
CREATE TRIGGER ol_item_insert BEFORE INSERT ON ledger_saleitem FOR EACH ROW EXECUTE FUNCTION ol_sale_child_insert();
CREATE TRIGGER ol_payment_insert BEFORE INSERT ON ledger_reportedpayment FOR EACH ROW EXECUTE FUNCTION ol_sale_child_insert();

ALTER TABLE ledger_saleitem ADD CONSTRAINT ol_item_product UNIQUE (id, product_id);
ALTER TABLE ledger_stockreceipt ADD CONSTRAINT ol_receipt_product UNIQUE (id, product_id);
ALTER TABLE ledger_movement ADD CONSTRAINT ol_move_item_product FOREIGN KEY (sale_item_id, product_id)
    REFERENCES ledger_saleitem(id, product_id);
ALTER TABLE ledger_movement ADD CONSTRAINT ol_move_receipt_product FOREIGN KEY (receipt_id, product_id)
    REFERENCES ledger_stockreceipt(id, product_id);
"""


def install(apps, schema_editor):
    schema_editor.execute(GUARDS)
    for suffix in IMMUTABLE:
        table = "ledger_" + suffix.replace("journal_line", "journalline")
        schema_editor.execute(f"CREATE TRIGGER ol_immutable_row BEFORE UPDATE OR DELETE ON {table} "
                              "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    targets = sorted({target for links in RELATIONS.values() for target in links.values()})
    for target in targets:
        if target.startswith("ledger_"):
            schema_editor.execute(f"ALTER TABLE {target} ADD CONSTRAINT {target}_tenant_pair UNIQUE (business_id,id)")
    for source, links in RELATIONS.items():
        for field, target in links.items():
            schema_editor.execute(f"ALTER TABLE ledger_{source} ADD CONSTRAINT ol_{source}_{field}_tenant "
                                  f"FOREIGN KEY (business_id,{field}_id) REFERENCES {target}(business_id,id)")


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial")]
    operations = [migrations.RunPython(install)]
