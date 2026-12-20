# PostgreSQL setup and upgrades

[Home](../README.md) · [Backup guide](../LOCAL-HANDOFF.md#encrypted-postgresql-shop-backups)

## New local installation

Install PostgreSQL with `psql`, create an empty dedicated database and use a provisioning login with schema and role creation privileges. Use a private shell with `PASAL_ADMIN_DSN` set to that database's connection string. Check the host and database before proceeding. Never use a production DSN for development. Install [Python requirements](../outputs/requirements.txt) in an activated environment first.

From the repository root in PowerShell, run the following **once on the empty database**. The SQL files contain their own transaction boundaries. The script passes the DSN to psycopg without placing it on the command line.

```powershell
try {
    python -c "import os,pathlib,psycopg; db=psycopg.connect(os.environ['PASAL_ADMIN_DSN'],autocommit=True); [db.execute(p.read_text(encoding='utf-8-sig')) for p in sorted(pathlib.Path('db').glob('*.sql'))]; db.close()"
    if ($LASTEXITCODE) { throw 'Migration failed. Check the last applied file before retrying.' }
    python outputs/create_store.py
    if ($LASTEXITCODE) { throw 'Provisioning failed.' }
} finally {
    Remove-Item Env:PASAL_ADMIN_DSN -ErrorAction SilentlyContinue
}
python outputs/pilot.py
```

Provisioning creates a restricted PostgreSQL login, store, membership and blank workspace. Protect `outputs/.env.pg`. It contains JSON fields `dsn`, `store` and `principal`. Use **Set up my existing shop** with the terminal's setup code to claim that initial store. Registering a new shop creates another store. See [first sign-in](../outputs/README.md#first-sign-in).

## Data ownership

| Relation | Contents |
| --- | --- |
| `stores` and `memberships` | Shop IDs and installation principal membership |
| `shop_accounts` | Application users, password and recovery hashes, linked Google subject, branch grants and staff permissions |
| `workspaces` | One revision and JSONB payload per shop, including inventory, photos, bills and shop settings |
| `products` | Active inventory projection for scoped lookup, including price in paisa, stock, shelf and best-before |

`Workspace.connection` sets transaction-local `pasal.store` and `pasal.principal` for row policies. Application access checks also enforce each user's branches. Use the restricted role at runtime. Updating the projection alone leaves the workspace inconsistent. Write through the [API](../docs/API.md).

## Existing installations

Back up the database, roles and private configuration. Restore to a separate test instance and verify the current schema against the release history. There is no automatic migration ledger. Record applied filenames per installation. Apply only missing scripts in order, stopping on failure. Do not rerun the fresh-install block.

- 001–004 establish the catalog, workspace, membership and register.
- 005–007 add accounts, recovery and Google identity.
- 008–010 cover branches, permissions and profile grants.

Check existing owner login, staff restrictions, branch switching, a sample lookup and checkout on the restored copy. Deploy matching application files. For rollback after a schema change, restore a compatible snapshot and reconcile any later sales before reopening.

Migration 011 adds workspaces.pico_notes for owner-scoped notes. Full database backups include it. Workspace exports omit it.
