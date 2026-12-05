# Permission policy

A protected request resolves its actor from the authenticated session and business from the active approved membership. The server verifies the membership status on every request, including list, detail, command, report, notification link, file download and retry lookup. Reject client-supplied identity, cost, profit, permission and tenant authority fields. Apply object and date restrictions in the queryset before serialising explicitly allowed fields.

| Capability | Original owner | Approved manager | Approved employee |
| --- | --- | --- | --- |
| Login, read authorised workspace | MFA | MFA for privileged managers | Approved membership and session |
| View active products, price, availability, today's additions | Yes | Scoped | Yes, sale-facing fields |
| Post sale and report payment | Yes | Assigned operational access | Yes |
| Read clerk sales and receipts | Business scope | Granted management or own-day scope | Own current business day |
| Configure products/prices, receive stock, view cost | Yes | Explicit inventory grant | Deny |
| Submit physical observation | Yes | Assigned | Only when enabled |
| Operate shift | Yes | Assigned | Assigned own shift |
| Sign off shift, verify independent receipts, reconcile/transfer | Yes, separation of duties | Explicit reconciliation or account grant, separation of duties | Deny |
| Submit and read own claim | Yes | Yes | Own claim including unresolved prior days |
| Review claims, post expense, pay reimbursement | Yes | Separate explicit financial grants | Deny |
| Open cases, assign, resolve or reopen | Yes | Explicit investigations grant | Deny |
| View assigned case, reply, submit supporting evidence | Yes | Granted/assigned | Assigned case only, including unresolved prior days |
| Manage employee approvals | Yes | Explicit employee-management grant within policy | Deny |
| Approve managers, grant/revoke sensitive rights | Original owner, recent authentication | Deny self-elevation and owner modification | Deny |
| Authorise financial correction, discount, override or refund | Yes with appropriate confirmation | Explicit correction/override grant with appropriate confirmation | Deny |
| Close/reopen financial periods, manage cycles | Yes, reopen with reason and audit | Explicit applicable grant | Deny |
| View business financial reports and audit | Yes | Explicit report/audit grants | Deny |
| Confidential export | Yes, recent authentication | Express export authority and recent authentication | Deny |
| Transfer/remove original ownership through ordinary API | Deny | Deny | Deny |

Sensitive manager grants default to disabled. Privilege elevation must be authorised by the original owner. Suspension, revocation or expired membership takes effect on existing sessions. High-risk operations require recent independent proof. Sessions and caches are cleared on account/role changes, logout and day changes where applicable.

## Field and time boundaries

- A product response for an employee contains identity, selling price, unit, sale availability and permitted daily additions. An employee sale receipt contains authorised product details, quantity, price, reported payment and total.
- Purchase cost, carrying value, gross/operating profit, supplier obligations, staff-private claims, unrelated historical activity and management aggregates require their own permissions. Review nested serializers, exported columns and browser hydration against this rule.
- An employee can access the question and evidence attached to an assigned unresolved historical investigation. Access uses a projection for that case and cannot expand to a historical sales endpoint. Claim access similarly scopes by claimant and business.
- Return a uniform out-of-scope response for foreign-object IDs. Pair application checks with tenant-consistent database relationships. Use explicit allowlists on both request and response schemas; prevent client-written ownership, costs and role fields.
- Require verified receipt evidence and an authorised verifier independent of the clerk’s report. Reading a reported method or external reference does not prove money arrived.

## Verification

An owner or a manager with `discounts` can discount a sales line. A customer return needs `corrections` and, for a credit sale, `credit`. Paying its approved cash refund also needs `reconcile`. A supplier stock return requires both `inventory` and `reconcile`. Recording a verified supplier refund requires `reconcile`. The source identities and requested amounts are validated on the server.

Exercise a synthetic owner, a manager with no sensitive grant, managers with individual grants, two employees and a second business. Check list/detail, direct command, nested relation, export, attachment, idempotency replay and cached browser state. Advance across a business-day boundary and revoke an already logged-in membership. Link each executed check to Q/R, K/L or the §41 security rows in the [matrix](REQUIREMENTS_MATRIX.md).
