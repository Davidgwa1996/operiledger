-- Run as schema owner after migration, connected to the intended database via psql.
-- Supply runtime_role via psql -v runtime_role=... . Provision login credentials privately.
GRANT USAGE ON SCHEMA public TO :"runtime_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"runtime_role";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"runtime_role";
REVOKE ALL ON django_migrations FROM :"runtime_role";
GRANT SELECT ON django_migrations TO :"runtime_role";
-- UPDATE privilege supports SELECT FOR UPDATE. Immutable event triggers reject row edits.
REVOKE DELETE ON ledger_journalline, ledger_movement, ledger_sale,
    ledger_saleitem, ledger_reportedpayment, ledger_postingaudit, expenses_expense,
    expenses_claim, expenses_reimbursement, returns_salereturn, returns_refund,
    returns_salevoid, returns_tenderchange, returns_voidrestock,
    reconciliation_matchreversal, reconciliation_receiptmatch, reconciliation_supplierreturn,
    reconciliation_supplierrefund FROM :"runtime_role";
-- Posted history triggers enforce DML restrictions for all ordinary roles.
-- The runtime role must have no membership of the schema owner or database owner role.
