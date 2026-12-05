from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

CHECKS = {
    "journal balance": """
        SELECT COUNT(*) FROM (
            SELECT j.id FROM ledger_journal j LEFT JOIN ledger_journalline l ON l.journal_id=j.id
            GROUP BY j.id HAVING NOT j.sealed OR COUNT(l.id)<2 OR SUM(l.debit)<>SUM(l.credit)
        ) bad""",
    "inventory movements": """
        SELECT COUNT(*) FROM (
            SELECT p.id FROM ledger_product p LEFT JOIN ledger_movement m ON m.product_id=p.id
            GROUP BY p.id HAVING p.available<>COALESCE(SUM(m.quantity_delta),0)
            OR p.carrying_value<>COALESCE(SUM(m.value_delta),0)
        ) bad""",
    "inventory control": """
        WITH control AS (
            SELECT l.business_id, SUM(l.debit-l.credit) AS amount FROM ledger_journalline l
            JOIN ledger_account a ON l.account_id=a.id WHERE a.code='inventory' GROUP BY l.business_id
        ), stock AS (
            SELECT business_id, SUM(carrying_value) AS amount FROM ledger_product GROUP BY business_id
        )
        SELECT COUNT(*) FROM control FULL JOIN stock USING (business_id)
        WHERE COALESCE(control.amount,0)<>COALESCE(stock.amount,0)""",
    "sale subledger": """
        SELECT COUNT(*) FROM ledger_sale s WHERE
        s.total IS DISTINCT FROM (SELECT SUM(total) FROM ledger_saleitem WHERE sale_id=s.id)
        OR s.cogs IS DISTINCT FROM (SELECT SUM(cogs) FROM ledger_saleitem WHERE sale_id=s.id)
        OR s.total <> COALESCE((SELECT SUM(amount) FROM ledger_reportedpayment WHERE sale_id=s.id),0)
                    + COALESCE((SELECT principal FROM ledger_creditobligation WHERE sale_id=s.id),0)
        OR NOT EXISTS (SELECT 1 FROM ledger_journal WHERE business_id=s.business_id AND source='sale' AND source_id=s.id)
        """,
    "receipt journal": """
        SELECT COUNT(*) FROM ledger_stockreceipt r WHERE NOT EXISTS (
            SELECT 1 FROM ledger_journal WHERE business_id=r.business_id AND source=r.kind AND source_id=r.id)
        """,
    "receivables control": """
        WITH control AS (
            SELECT l.business_id, SUM(l.debit-l.credit) amount FROM ledger_journalline l
            JOIN ledger_account a ON a.id=l.account_id WHERE a.code='receivable' GROUP BY l.business_id
        ), subledger AS (
            SELECT business_id, SUM(delta) amount FROM (
                SELECT business_id, principal delta FROM ledger_creditobligation UNION ALL
                SELECT business_id, -amount delta FROM ledger_creditrepayment
                UNION ALL SELECT business_id, -credit_offset delta FROM returns_salereturn
            ) entries GROUP BY business_id
        ) SELECT COUNT(*) FROM control FULL JOIN subledger USING(business_id)
          WHERE COALESCE(control.amount,0)<>COALESCE(subledger.amount,0)
        """,
    "reported repayments": """
        SELECT COUNT(*) FROM ledger_creditrepayment r LEFT JOIN ledger_reportedpayment p ON p.repayment_id=r.id
         WHERE r.amount IS DISTINCT FROM p.amount
        """,
    "collections, supplier and reimbursement controls": """
        WITH expected_entries(business_id,code,change) AS (
            SELECT business_id,'clearing',amount FROM ledger_reportedpayment
            UNION ALL SELECT v.business_id,'clearing',-s.total FROM returns_salevoid v JOIN ledger_sale s ON s.id=v.sale_id
            UNION ALL SELECT business_id,'clearing',-revenue_reduction FROM ledger_quantitycorrection
            UNION ALL SELECT business_id,'clearing',-amount FROM reconciliation_receiptmatch
            UNION ALL SELECT r.business_id,'clearing',m.amount FROM reconciliation_matchreversal r JOIN reconciliation_receiptmatch m ON m.id=r.match_id
            UNION ALL SELECT business_id,'unapplied_receipts',-gross FROM reconciliation_verifiedreceipt
            UNION ALL SELECT business_id,'unapplied_receipts',amount FROM reconciliation_receiptmatch
            UNION ALL SELECT r.business_id,'unapplied_receipts',-m.amount FROM reconciliation_matchreversal r JOIN reconciliation_receiptmatch m ON m.id=r.match_id
            UNION ALL SELECT business_id,'payable',-(purchase_cost+landed_cost) FROM ledger_stockreceipt WHERE kind='purchase'
            UNION ALL SELECT business_id,'payable',-amount FROM expenses_expense WHERE funding='payable'
            UNION ALL SELECT business_id,'payable',amount FROM reconciliation_supplierpayment
            UNION ALL SELECT business_id,'payable',r."offset" FROM reconciliation_supplierreturn r
            UNION ALL SELECT business_id,'supplier_receivable',credit-r."offset" FROM reconciliation_supplierreturn r
            UNION ALL SELECT business_id,'supplier_receivable',-amount FROM reconciliation_supplierrefund
            UNION ALL SELECT l.business_id,'payable',e.amount FROM expenses_existingexpenselink l JOIN expenses_expense e ON l.expense_id=e.id WHERE l.employee_liability
            UNION ALL SELECT l.business_id,'reimbursement',-e.amount FROM expenses_existingexpenselink l JOIN expenses_expense e ON l.expense_id=e.id WHERE l.employee_liability
            UNION ALL SELECT business_id,'reimbursement',-amount FROM expenses_expense WHERE funding='reimbursement'
            UNION ALL SELECT business_id,'reimbursement',amount FROM expenses_reimbursement
            UNION ALL SELECT business_id,'refund_payable',credit_offset-amount FROM returns_salereturn
            UNION ALL SELECT business_id,'refund_payable',amount FROM returns_refund
        ), expected AS (
            SELECT business_id,code,SUM(change) AS amount FROM expected_entries GROUP BY business_id,code
        ), posted AS (
            SELECT l.business_id,a.code,SUM(l.debit-l.credit) AS amount FROM ledger_journalline l
            JOIN ledger_account a ON a.id=l.account_id
            WHERE a.code IN ('clearing','unapplied_receipts','payable','reimbursement','refund_payable','supplier_receivable') GROUP BY l.business_id,a.code
        )
        SELECT COUNT(*) FROM expected FULL JOIN posted USING (business_id,code)
        WHERE COALESCE(expected.amount,0)<>COALESCE(posted.amount,0)
        """,
    "financial source journals": """
        WITH sources(business_id,kind,id) AS (
            SELECT business_id,'expense',id FROM expenses_expense
            UNION ALL SELECT business_id,'reimbursement',id FROM expenses_reimbursement
            UNION ALL SELECT business_id,'employee_liability',id FROM expenses_existingexpenselink WHERE employee_liability
            UNION ALL SELECT r.business_id,'expense_reclass',r.id FROM expenses_expensereclassification r
               JOIN expenses_category p ON p.id=r.previous_category_id JOIN expenses_category c ON c.id=r.category_id
               WHERE p.treatment<>c.treatment
            UNION ALL SELECT business_id,'money_opening',id FROM reconciliation_moneyaccount WHERE opening_balance>0
            UNION ALL SELECT business_id,'money_transfer',id FROM reconciliation_moneytransfer
            UNION ALL SELECT business_id,'verified_receipt',id FROM reconciliation_verifiedreceipt
            UNION ALL SELECT business_id,'receipt_match',id FROM reconciliation_receiptmatch
            UNION ALL SELECT business_id,'match_reversal',id FROM reconciliation_matchreversal
            UNION ALL SELECT business_id,'supplier_payment',id FROM reconciliation_supplierpayment
            UNION ALL SELECT business_id,'supplier_return',id FROM reconciliation_supplierreturn
            UNION ALL SELECT business_id,'supplier_refund',id FROM reconciliation_supplierrefund
            UNION ALL SELECT business_id,'credit_repayment',id FROM ledger_creditrepayment
            UNION ALL SELECT business_id,'quantity_correction',id FROM ledger_quantitycorrection
            UNION ALL SELECT business_id,'stock_adjustment',id FROM ledger_stockadjustment
                WHERE value_delta<>0 AND kind NOT IN ('customer_return','sale_void','supplier_return')
            UNION ALL SELECT business_id,'sale_void',id FROM returns_salevoid
            UNION ALL SELECT business_id,'sale_return',id FROM returns_salereturn
            UNION ALL SELECT business_id,'refund',id FROM returns_refund
        )
        SELECT COUNT(*) FROM sources s WHERE NOT EXISTS (SELECT 1 FROM ledger_journal j
        WHERE j.business_id=s.business_id AND j.source=s.kind AND j.source_id=s.id AND j.sealed)
        """,
}


class Command(BaseCommand):
    help = "Check posted journals, sale allocations, inventory movements and their control account."

    @transaction.atomic
    def handle(self, **options):
        failures = []
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            for name, sql in CHECKS.items():
                cursor.execute(sql)
                count, = cursor.fetchone()
                self.stdout.write(f"{name}: {count} discrepancies")
                if count:
                    failures.append(name)
        if failures:
            raise CommandError("Discrepancies in " + ", ".join(failures))
