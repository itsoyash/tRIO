# Pasal Sathi local handoff

Copy this prompt into the coding assistant on the second laptop.

> Set up https://github.com/itsoyash/tRIO for local development and testing only. Use the latest main branch, preserve existing edits and read outputs/README.md and tests/README.md. Use a separate Python environment and isolated local PostgreSQL test cluster. Install outputs/backup-requirements.txt and the browser test dependencies. Never point tests at a live shop. Run the account, checkout, sync, recovery, backup and offline UI tests. Use sample data to verify that a sale on one register updates a second idle register and that a restored shop retains its stock, receipts and photos. Keep services on loopback. Do not use paid APIs or cloud resources, copy real credentials, or print secrets. Leave my existing data untouched. Report the commit tested, results, any failures and how to open the local app.

## Encrypted PostgreSQL shop backups

This manual utility is for a local installation with an existing private outputs/.env.pg. It does not back up accounts, passwords, recovery codes, browser-only data, API keys or the PostgreSQL server configuration. It includes the shop workspace, which can contain private profile information, customer details and photographs. Protect it accordingly.

From the repository root, use the following commands in PowerShell. Pick a new filename for each backup.

```powershell
python -m pip install -r outputs/backup-requirements.txt
python outputs/shop_backup.py export "$HOME/shop-copy.pasal"
python outputs/shop_backup.py inspect "$HOME/shop-copy.pasal"
```

Enter the owner credentials when prompted. Use a unique backup passphrase of at least 16 characters and keep it in a password manager. Losing it makes the file unrecoverable. Keep the file outside the repository. Inspect verifies the file without opening a database connection.

For a local restore, register a new shop and leave it untouched. Only use a trusted backup you created yourself. Provide the **destination** owner's credentials when prompted. Check the source name and counts and the destination name before confirming.

```powershell
python outputs/shop_backup.py restore "$HOME/shop-copy.pasal"
```

Reload the destination and compare stock, bills, voids, demand and photos. Existing owner and cashier logins stay with their original installation. Create staff accounts separately. Keep the original shop until you have verified the copy. Changes after export do not carry over.
