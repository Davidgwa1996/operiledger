PRESETS = {
    ("fixed", "operating_expense"): ["Salaries", "Rent", "Internet", "Insurance", "Licences", "Security"],
    ("variable", "operating_expense"): ["Wages", "Allowances", "Fuel", "Maintenance", "Cleaning", "Office supplies"],
    ("mixed", "operating_expense"): ["Electricity", "Water", "Telephone", "Professional fees"],
    ("one_off", "operating_expense"): ["Repairs and servicing", "Miscellaneous"],
    ("variable", "selling_expense"): ["Outbound transport", "Advertising", "Marketing", "Transaction fees"],
    ("variable", "finance_expense"): ["Finance costs"],
    ("one_off", "tax_expense"): ["Recorded tax expense"],
    ("variable", "inventory_acquisition"): ["Inbound transport", "Loading", "Unloading", "Handling"],
}


def create_defaults(category_model, business_id, alias):
    category_model.objects.using(alias).bulk_create([
        category_model(business_id=business_id, name=name, behaviour=behaviour, treatment=treatment)
        for (behaviour, treatment), names in PRESETS.items() for name in names
    ], ignore_conflicts=True)
