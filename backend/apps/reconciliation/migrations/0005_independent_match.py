from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("reconciliation", "0004_timing_guards")]
    operations = [migrations.RunSQL("""
            CREATE FUNCTION treasury_independent_match() RETURNS trigger LANGUAGE plpgsql AS $$
            DECLARE reporter bigint; observer bigint; reported_method text; verified_method text;
            BEGIN
                SELECT coalesce(s.actor_id, cr.actor_id), p.method INTO STRICT reporter, reported_method
                FROM ledger_reportedpayment p LEFT JOIN ledger_sale s ON s.id=p.sale_id
                LEFT JOIN ledger_creditrepayment cr ON cr.id=p.repayment_id WHERE p.id=NEW.payment_id;
                SELECT r.actor_id, a.method INTO STRICT observer, verified_method FROM reconciliation_verifiedreceipt r
                JOIN reconciliation_moneyaccount a ON a.id=r.account_id WHERE r.id=NEW.receipt_id;
                IF reporter IN (observer,NEW.actor_id) OR reported_method <> verified_method THEN
                    RAISE EXCEPTION 'Receipt matching requires independent verification and a matching payment method';
                END IF;
                RETURN NEW;
            END;
            $$;
            CREATE TRIGGER treasury_independent_match BEFORE INSERT ON reconciliation_receiptmatch
            FOR EACH ROW EXECUTE FUNCTION treasury_independent_match();
    """)]
