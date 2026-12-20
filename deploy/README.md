# Optional Azure pilot

For the existing deployment use [EC2](EC2.md).

This deploys a new, separate store installation. It does not upload the contents of the local PostgreSQL cluster, browser profiles, private ZIPs or Gemini configuration.

## Prerequisites

Use a private workstation with Python 3.12+, the packages in outputs/requirements.txt and Azure CLI. Sign in using `az login --use-device-code` and check the selected subscription using `az account show`. Only deploy with permission to incur charges. The program provisions actual resources. Select the subscription explicitly if several are available. Keep the deployment state at ~/.pasal-sathi/azure.json private, backed up and outside Git. It contains the random administrative password, runtime connection configuration, registration invitation and resource names.

## First deployment

From the repository root run `python deploy/azure.py --sku F1`. The script uses PASAL_AZ if set, otherwise the CLI on PATH. The F1 web plan is free where available. PostgreSQL may be billable even with F1. A B1 web plan costs extra and can be selected for the initial deployment with `--sku B1`. If a tier is unavailable, check for allocated resources in the named resource group before changing plans. The script rejects accidental changes of subscription or tier.

- The target is Central India, Linux App Service, Python 3.12 and one PostgreSQL Flexible Server B1ms with 32 GiB storage. No high availability or geo-redundancy is included.
- HTTPS is required. The server uses the Azure-assigned hostname. It runs a single Python process with in-memory sessions, so app restarts sign everyone out. Avoid horizontal scaling until sessions are shared.
- The installer uses api.ipify.org to obtain the workstation IPv4 address. It temporarily permits this address for schema creation, then removes that firewall rule. Database access for the app uses its listed outbound addresses. Recheck those addresses after changing plans.
- The ZIP contains only runtime files. The deployment uses Azure build automation to install Python dependencies. The app receives the least-privileged shop connection rather than the PostgreSQL administrator login.
- Open the verified URL, choose Register a new shop, and use the invite from the private deployment state. Anyone with that invite can register a shop. Keep it private. The public deployment starts with no Gemini key. Configure a separate service key and billing limits before enabling paid model calls.

## Backups and recovery

The PostgreSQL template requests seven days of locally redundant automatic backups. The deployer checks configured retention. Check the Azure portal's backup list for the first successful backup before relying on it. These backups cover the Azure database only. They do not cover the local shop, app settings or deployment state.

For a restore drill, get approval for the additional billable server first. Restore to a new server at a selected time. Confirm network rules, the application login, recent bills and stock counts there. Pause writes before cutover. Update the application connection hostname only after verification and keep rollback details. Azure reference [Flexible Server backups](https://learn.microsoft.com/en-us/azure/postgresql/backup-restore/concepts-backup-restore).

## Costs and interruptions

Azure pricing varies by region and subscription. A budget alert is not a spending cap. A failed deployment can leave billable resources. Check the deployment's dedicated group in the Azure portal. Resume with the same state and SKU after correcting the error. Do not remove a live database or its resource group without explicit approval and a verified backup. The installer bootstraps a new database. Later schema updates must be applied separately before rolling out app versions that require them.
