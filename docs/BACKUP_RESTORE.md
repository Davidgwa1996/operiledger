# Backup and restoration

Use separate custody for the backup encryption key, Django signing secret, encrypted-field key and archive. A database-only restore cannot decrypt MFA secrets without the matching field key. Set a 24-hour recovery point and four-hour recovery time target. Measure both in drills.

## Local synthetic drill

For an automated acceptance run, build the verification image and run `py scripts/recovery_drill.py`. It creates a fresh `drill_<uuid>` database and synthetic tenant on `test-db`, authenticates an encrypted archive before restore into `restore_<uuid>`, and verifies source totals and the original fixture checks. It removes both generated databases after success. Failed databases are retained temporarily for diagnosis. Browser schemas are never included in this drill. The 4 December run took 105.5 seconds including fixture preparation and checks. Both credit notes, the invoice discount, the original and replacement receipt allocations, evidence and encrypted MFA passed. Production off-platform custody and recovery-point measurement still need a deployed exercise.

In the repository's VS Code terminal, run the following after creating local environment variables, building the tool image and migrating the isolated test service. Choose a private directory for the key. The tool refuses to overwrite an existing key or archive.

```powershell
docker compose build tools
docker compose run --rm tools python manage.py migrate
py scripts/local_recovery.py keygen --key C:\private\operiledger-backup.key
py scripts/local_recovery.py backup --source test --key C:\private\operiledger-backup.key --archive C:\private-archives\drill.olb
py scripts/local_recovery.py restore-test --key C:\private\operiledger-backup.key --archive C:\private-archives\drill.olb
```

The custom-format dump runs inside the matching PostgreSQL container. The encryption helper has networking disabled. It uses AES-256-GCM with a fresh nonce and authenticates the whole dump before passing plaintext to pg_restore. The restore command always creates a fresh database on the isolated test service. For a large archive, allow enough private temporary memory or disk for authentication before restore. The local tool excludes production connections by design. The test-only server uses `max_locks_per_transaction=512`; the persistent local business service is unchanged. Browser fixtures are cleaned on graceful shutdown. A forcibly killed browser may leave a temporary schema; this cannot enter the isolated recovery drill. Recreating only `test-db` clears its tmpfs synthetic contents; do this only with no other tests or recovery running. The manual `backup --source test` still archives the whole named test database; it is not the synthetic drill.

Compare counts and balances for each tenant, sales, sale items, stock movements, journal lines, claims, payment verification, membership grants, messages and private evidence. Confirm independent records match the restored ledger, evidence hashes match and the restored field key verifies encrypted data. Record the archive timestamp, elapsed recovery time and discrepancies. Keep the failed target available for investigation.

## Production and outage responsibility

The owner assigns an authorised backup operator and alternate custodian. After deployment approval, configure Railway volume backups and verify retention and restore permissions. Run compatible pg_dump privately, encrypt the archive before it leaves private infrastructure, and transfer it to the owner-approved off-platform repository using an authenticated encrypted channel. Keep keys outside the backup destination. Production scheduling, off-platform transfer and measured restoration require validation in the selected infrastructure.

During an outage issue sequentially numbered manual receipts. Record cashier, timestamp, stock, quantity, expected payment and payment reference. At recovery a supervisor checks the last committed transactions, assigns each outstanding receipt a stable identifier, performs controlled entry, reconciles stock and independent collections, and retains the manual evidence. Escalate discrepancies to the owner. For suspected compromise suspend affected accounts, preserve audit evidence and involve the designated incident lead before resuming use.
