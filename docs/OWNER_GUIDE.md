# Original owner

Open the local project in VS Code. After local startup, run `docker compose exec app python manage.py bootstrap_owner` in a private terminal. Enter email, business name, ISO currency, IANA timezone and a strong password. Complete the authenticator challenge and store the single-use recovery codes in a separate secure location.

Sign in with email, password and the authenticator code. In Team invite an employee, deliver the single-use token privately, then review the pending account after registration. Grant each manager the permissions they need. Suspension or revocation takes effect on protected requests.

In Inventory create a product with its SKU, unit, selling price and quantity precision. Select stock tracking for goods. Receive opening stock or purchases with a quantity and total purchase cost. Finalise landed costs before making the stock available. Review posted transactions in Sales and Journal. Revenue, inventory valuation and gross profit on Overview are derived from server records. Employee-reported money is held in collections clearing pending independent verification.

Store credentials privately. Use only synthetic data until the release checklist and owner/accountant acceptance are complete. Open gaps and the current working feature set are listed in BUILD_STATE.md and REQUIREMENTS_MATRIX.md.

## Receipt and expense review

In **Cash & shifts → Allocations**, open the receipt entry and record the reason for a mistaken match. After reversal, use **Collections** to apply the receipt to the correct reported payment and amount. The original allocation and its reversal remain visible. Purchase paperwork belongs under **Inventory → Receipt history**. Documents for posted operating costs appear under **Expenses → Ledger**.

## Discounts, returns and credit balances

Enter the gross purchase amount and any invoice discount in **Inventory → Receive stock**. Record freight and handling separately. In **Record sale**, an owner or manager with the discounts grant can enter a fixed discount against each sale line and confirm the resulting receipt total.

For a supplier credit note, open **Cash & shifts → Payables**. Link the supplier invoice to its original stock receipt, then open **Return purchased stock**. Enter the actual quantity in base units, agreed credit, credit note reference and reason. The return reduces the unpaid invoice. If a refund remains outstanding, open the return entry and record the reference and receiving account once payment arrives.

For a customer return, open the original sale in **Sales**. Enter the quantity, condition and reason. A credit sale first reduces the customer's outstanding debt. Open **Review returns, refunds and corrections** to see that credit and the independently funded cash refund still payable. A wrong-product sale that was never delivered can be replaced in the original sale's details. Both sale references remain visible.
