# Pasal Sathi with Pico Live

## PostgreSQL pilot on Windows

Open **Start PostgreSQL.cmd**, keep the terminal open and enter its sign-in code in the browser at http://127.0.0.1:8766. The tab title includes PostgreSQL. The launcher on the configured pilot computer starts the private local cluster if necessary. This mode requires the ignored local configuration. Keep the work/postgres directory backed up and private.

The pilot starts with a separate empty shop. Use the Excel catalog transfer below to copy inventory after checking the preview. Existing sales, requests, photos and settings stay in the original browser. New saves in the pilot store the workspace in PostgreSQL. Every save uses a revision check. After a conflict or uncertain network result, verify the bill list before retrying a sale.

Local Pico questions refresh the workspace. In **Pico & API**, opt into catalog sharing to let Gemini Live request up to five matching products at a time. Only product names, SKU, price, unit, stock, shelf and best-before fields are returned. Changes to sharing take effect on a new call.

### Checkout and upgrades

Existing pilot databases created with migrations 001 through 003 need **db/004_register.sql** applied once by the database administrator. Restart the pilot and reload every open register tab before selling. This migration grants the provisioned owner roles permission to update product stock. It leaves existing receipts and quantities intact.

Checkout and voids use POST /api/register. The server locks the shop workspace, checks its revision, validates quantities and prices, and calculates totals in paisa. It saves the receipt and changed product stock in the same transaction. A void restores the original quantities once. Generic workspace saves cannot replace receipts.

If the response is lost, the browser automatically retries once using the same request ID. If confirmation still fails, check bill history before starting a fresh checkout. A new checkout has a new ID. If another register changed the shop, reload and review the new stock before rebuilding the cart. QR and card selections record the payment method only. Confirm payment with the provider before completing the sale.

### Provision another pilot

1. Install Python dependencies with `python -m pip install -r requirements.txt`. Prepare an empty, dedicated PostgreSQL database. Run the numbered SQL files in ../db in ascending order as an administrator.
2. Supply the admin connection string through the temporary PASAL_ADMIN_DSN environment variable in a private shell. Run `python create_store.py` once, then clear that variable. Provisioning needs permission to create a login. Keep the generated .env.pg private. The runtime uses the newly created role.
3. Start the pilot. Only the configured owner is supported. Keep the server on loopback. For catalog and profile edits the browser still submits the complete workspace, limited to 16 MiB, and the transaction rebuilds its active products projection. Receipts remain in the versioned workspace JSON. Do not write to that projection separately. Shared hosting needs authenticated staff accounts, a separate sales ledger, incremental catalog writes and separate media storage.

## Browser storage mode on Windows

Use Python 3.11 or newer. On a new computer, open PowerShell in this folder and run `python -m pip install -r requirements.txt`. Double-click **Start Pico.cmd** and open [the local app](http://127.0.0.1:8765). The launcher reopens an existing service if one is already running. Otherwise, leave the launcher window open while you work. Press Ctrl+C in the server window to stop it.

The local app listens on this computer only. Opening the HTML file directly still supports local inventory and billing. Live Gemini sessions require the Python service. Other devices and hosted static pages cannot use this computer’s API key.

## Configure Gemini

This installation reads an existing private configuration using an ignored file named `.trio-config`. Its single line points to an existing environment file. You can instead set `TRIO_ENV_FILE` to the path of that file. For a separate configuration, create a private `.env` beside `pico.py` with these fields.

```dotenv
GEMINI_API_KEY=
GEMINI_MODEL=models/gemini-3.1-flash-live-preview
MOON_VOICE_NAME=Zephyr
```

Fill in the key locally. Process environment variables override the local file, which overrides the linked configuration. Keep keys and personal paths out of source control.

In **Shop settings → Pico & API**, choose **Test connection**. This opens a Gemini session without microphone, camera or inventory data. The setup check only indicates whether a key is present until you test it.

## Use Pico

Pico replies in spoken Nepali by default, even when the interface or question is in English. Set **Shop settings → Pico & API → Pico reply language** to change the reply language for new sessions. The microphone beside the search field is a quick lookup using browser speech support. Use the live voice button for Gemini conversations.

- **My profile** saves your display name, optional email, photo, cashier preference and interface language in this browser. It is a local profile without account login.
- **Pico → Start Nepali voice** asks for microphone access. The live session sends microphone audio and typed messages to Gemini. Usage may incur charges. Mute pauses the microphone. The camera is separate and off by default. Enabling it shares periodic frames. Avoid pointing it at private information.
- In browser storage mode, enable catalog sharing in **Pico & API** to share a snapshot of product names, codes, prices, units, quantities, shelves and best-before dates at the beginning of a session. Start a new session after changing inventory. The automatic snapshot excludes profile information, bills, customer data and product photos. Very large catalogs may exceed the service limit.
- **End** stops media capture and closes the session. Closing Pico or hiding the page also ends the session. Sessions are limited to 15 minutes, and the provider may end them sooner. Reconnect as needed. The app clears live transcript text when a session ends. Gemini’s own data policies apply to information sent to the service.
- Confirm detected items, prices and quantities before billing. Live responses cannot modify stock or complete sales.

## Bring over a catalog

The original file and the local app have separate browser storage. In the original file, open **Inventory → Excel**. In the local app, choose **Inventory → Import**, select the spreadsheet and review the updates before confirming. Importing an existing name replaces its price and quantity. The import reads the inventory sheet only. Previous bills, demand history, photos and preferences stay with the original browser storage. Keep the original file and its data.
