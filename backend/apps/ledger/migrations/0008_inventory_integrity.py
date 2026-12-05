from django.db import migrations

DEFAULT_UNITS = (
    ("litres", "l", "volume"), ("millilitres", "ml", "volume"), ("kilograms", "kg", "mass"),
    ("grams", "g", "mass"), ("tonnes", "t", "mass"), ("pieces", "pcs", "count"), ("units", "unit", "count"),
    ("boxes", "box", "packaging"), ("cartons", "ctn", "packaging"), ("bags", "bag", "packaging"),
    ("metres", "m", "length"), ("hours", "h", "time"), ("sessions", "session", "sessions"),
)


def install(apps, schema_editor):
    for parent in ["unit", "stockadjustment", "observation", "purchasebatch"]:
        schema_editor.execute(f"ALTER TABLE ledger_{parent} ADD UNIQUE (business_id,id)")
    links = {
        "product": {"unit_definition": "ledger_unit"},
        "unitconversion": {"source": "ledger_unit", "destination": "ledger_unit"},
        "observation": {"actor": "accounts_membership", "product": "ledger_product"},
        "stockadjustment": {"actor": "accounts_membership", "product": "ledger_product", "observation": "ledger_observation"},
        "movement": {"adjustment": "ledger_stockadjustment"},
        "stockreceipt": {"batch": "ledger_purchasebatch"},
        "purchasebatch": {"actor": "accounts_membership"},
    }
    for table, relations in links.items():
        for field, target in relations.items():
            schema_editor.execute(f"ALTER TABLE ledger_{table} ADD FOREIGN KEY (business_id,{field}_id) REFERENCES {target}(business_id,id)")
    for table in ["unit", "unitconversion", "stockadjustment", "observation", "purchasebatch"]:
        schema_editor.execute(f"CREATE TRIGGER immutable_row BEFORE UPDATE OR DELETE ON ledger_{table} "
                              "FOR EACH ROW EXECUTE FUNCTION ol_immutable()")
    schema_editor.execute("""
        ALTER TABLE ledger_observation ADD CHECK(counted>=0 AND book_quantity>=0);
        ALTER TABLE ledger_stockadjustment ADD CHECK (
            (kind='gain' AND quantity_delta>0 AND value_delta>0) OR
            (kind IN ('loss','damage','leakage','expiry') AND quantity_delta<0 AND value_delta<=0));
        ALTER TABLE ledger_stockadjustment ADD UNIQUE(id,product_id,quantity_delta,value_delta);
        ALTER TABLE ledger_movement ADD FOREIGN KEY (adjustment_id,product_id,quantity_delta,value_delta)
            REFERENCES ledger_stockadjustment(id,product_id,quantity_delta,value_delta);
        ALTER TABLE ledger_observation ADD UNIQUE(id,product_id);
        ALTER TABLE ledger_stockadjustment ADD FOREIGN KEY (observation_id,product_id)
            REFERENCES ledger_observation(id,product_id);
    """)
    Unit = apps.get_model("ledger", "Unit")
    Conversion = apps.get_model("ledger", "UnitConversion")
    Product = apps.get_model("ledger", "Product")
    for business in apps.get_model("business", "Business").objects.iterator():
        by_name = {}
        for name, symbol, dimension in DEFAULT_UNITS:
            row = Unit.objects.create(business=business, name=name, symbol=symbol, dimension=dimension)
            by_name[name] = row
            by_name[symbol] = row
        for src, dst, factor in [("litres", "millilitres", 1000), ("kilograms", "grams", 1000), ("tonnes", "kilograms", 1000)]:
            Conversion.objects.create(business=business, source=by_name[src], destination=by_name[dst], factor=factor)
        for product in Product.objects.filter(business=business).iterator():
            name = product.unit.casefold()
            unit = by_name.get(name)
            if unit is None:
                from uuid import uuid4
                unit = Unit.objects.create(business=business, name=name, symbol=uuid4().hex[:20], dimension="custom")
                by_name[name] = unit
            Product.objects.filter(pk=product.pk).update(unit_definition=unit)


class Migration(migrations.Migration):
    dependencies = [("ledger", "0007_observation_purchasebatch_stockadjustment_unit_and_more")]
    operations = [migrations.RunPython(install)]
