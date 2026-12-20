# Dokane with Pico

## PostgreSQL pilot on Windows

For local backup, preview and restore, see [Encrypted shop backups](../LOCAL-HANDOFF.md#encrypted-postgresql-shop-backups).

Open **Start PostgreSQL.cmd** and leave its terminal open. Use http://127.0.0.1:8766 for the multi-user pilot. The original HTML and port 8765 still use independent browser storage and have no account system.

### Temporary phone access

First create your login on this computer. With PostgreSQL running, use **Start Sharing.cmd**. This requires cloudflared on PATH or the local copy in work. Optional QR support uses the Python qrcode package. The launcher prints a new temporary HTTPS link and stores it in the current Windows user's .pasal-sathi/sharing/url.txt. If available, the QR is phone.png in the same directory. Keep the link private and use an existing shop username and password. Other devices do not need to be on the same Wi-Fi.

Anyone with the URL can see the login page. Registration and initial setup are disabled over this link. Google sign-in is unavailable on the temporary domain. Use individual cashier logins for staff. The shared process uses its own sessions and connects to the same local database. Do not expose the database port.

Use **Stop Sharing.cmd** when finished. The local shop keeps running. The link also expires if the tunnel stops. This is a development preview with no uptime guarantee. See [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

### First sign-in

- **Set up my existing shop** links the first owner login to the shop already configured on this computer. Enter the setup code from the current launcher window and choose a name, username and password. This preserves existing PostgreSQL stock and receipts. A second claim is rejected.
- **Register a new shop** starts a different empty workspace with its own owner. Use the inventory transfer below if bringing a catalog over from browser storage. Historical browser records stay in that browser.
- **Sign in** opens the shop associated with your username. Usernames are unique across this installation. Use 3–64 English letters, numbers or the symbols shown in the form. Passwords must be 12–256 characters. Keep a private copy in your password manager. Generate your recovery code after signing in.

### Optional Google sign-in

The welcome page also works without Google. The Google button stays disabled until the server has a web client ID. For existing installations through migration 006, apply db/007_google.sql once and install the updated requirements.

1. Create a Google Identity Services **Web application** client. Add the exact origin of the shop under Authorized JavaScript origins, including the local port where applicable. See [Google's setup guide](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid).
2. Set GOOGLE_CLIENT_ID in the server environment or in the private outputs/.env file. Use the web client ID ending in .apps.googleusercontent.com. No client secret or Gemini key is needed. Restart the app.
3. Sign in normally first. In My account, enter the shop password and choose the Google account to link. The app signs you out after linking. Use Continue with Google on the welcome page to sign back in.
4. To disconnect, confirm your shop password in My account and choose Disconnect Google. Password recovery also disconnects Google.

Each Google identity can link to one enabled login per installation. Google cannot register a new shop, bypass a registration invitation, or change a staff role. The server verifies the Google ID token, audience and browser nonce and stores only the Google subject ID for linking.

### Staff on a shared register

Owners open **Account & staff** in the sidebar or mobile menu to create a cashier username and password. Use **Disable** to block a cashier on the next server request. Disabling keeps the original sales and reserves the username. Sign out before the next person uses the register. Use separate browser profiles for simultaneous sessions. Sessions last up to eight hours and end when the server restarts.

| Action | Owner | Cashier |
| --- | --- | --- |
| Search active stock and scan products | Yes | Yes |
| Complete sales and print the new receipt | Yes | Yes |
| Change inventory, prices or shop settings | Yes | No |
| View past bills, reports and customer history | Yes | No |
| Void a sale or manage staff | Yes | No |
| Use Gemini Live | Yes | No |

The server records the signed-in operator on new sales. If a payment response is uncertain, ask the owner to check bill history before repeating a sale.

Local Pico questions refresh the workspace. In **Pico & API**, opt into catalog sharing to let Gemini Live request up to five matching products at a time. Only product names, SKU, price, unit, stock, shelf and best-before fields are returned. Changes to sharing take effect on a new call.

### Password recovery

While signed in, open **Account & staff** or **My account**, expand **Password recovery** and confirm your current password. Save the generated single-use code somewhere private. Generating a new code replaces the previous one. To recover access choose **Reset password** on the sign-in screen, enter the saved code, username and new password, and generate a fresh code after signing in. Previous sessions lose access on their next request. There is no email or SMS recovery service.

### Shared shop updates

Signed-in screens poll for a new revision every ten seconds when visible and idle. They refresh when the device reconnects or returns to the tab. Finish the current cart or close dialogs and clear search to resume automatic refresh. A conflicting save still requires reviewing the latest stock. A server connection is required to complete sales. For remote devices use the [Azure deployment guide](../deploy/README.md).

### Checkout and upgrades

For existing Phase 3 installations, apply **db/006_recovery.sql** once before starting the new code. For installations upgrading from Phase 2, install the updated requirements and apply **db/005_accounts.sql** and **db/006_recovery.sql** in order as the database administrator. Earlier pilots also need **db/004_register.sql** first. Restart the launcher after upgrades. Keep .env.pg and the local work/postgres directory private and backed up.

Checkout and voids use POST /api/register. The server locks the shop workspace, checks its revision, validates quantities and prices, and calculates totals in paisa. It saves the receipt and changed product stock in the same transaction. A void restores the original quantities once. Generic workspace saves cannot replace receipts.

If the response is lost, the browser automatically retries once using the same request ID. If confirmation still fails, check bill history before starting a fresh checkout. A new checkout has a new ID. If another register changed the shop, reload and review the new stock before rebuilding the cart. QR and card selections record the payment method only. Confirm payment with the provider before completing the sale.

### Provision another pilot

1. Install Python dependencies with `python -m pip install -r requirements.txt`. Prepare an empty, dedicated PostgreSQL database. Run the numbered SQL files in ../db in ascending order as an administrator.
2. Supply the admin connection string through the temporary PASAL_ADMIN_DSN environment variable in a private shell. Run `python create_store.py` once, then clear that variable. Provisioning needs permission to create a login. Keep the generated .env.pg private. The runtime uses the newly created role.
3. Start the pilot. Keep the server on loopback. Registration is available to anyone with local browser access. For catalog and profile edits the browser still submits the complete workspace, limited to 16 MiB, and the transaction rebuilds its active products projection. Receipts remain in the versioned workspace JSON. Do not write to that projection separately. Shared hosting still needs HTTPS, shared session storage, a separate sales ledger, incremental catalog writes and separate media storage.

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

Pico replies in spoken Nepali by default, even when the interface or question is in English. Set **Shop settings → Pico & API → Pico reply language** to change the reply language for new sessions. Choose **Talk to Pico** for a Gemini conversation. Two simultaneous calls are supported independently of rack scans.

- **My profile** saves your display name, optional email, photo, cashier preference and interface language in this browser. It is a local profile without account login.
- **Pico → Start Nepali voice** asks for microphone access. The live session sends microphone audio and typed messages to Gemini. Usage may incur charges. Mute pauses the microphone. The camera is separate and off by default. Enabling it shares periodic frames. Avoid pointing it at private information.
- In browser storage mode, enable catalog sharing in **Pico & API** to share a snapshot of product names, codes, prices, units, quantities, shelves and best-before dates at the beginning of a session. Start a new session after changing inventory. The automatic snapshot excludes profile information, bills, customer data and product photos. Very large catalogs may exceed the service limit.
- **End** stops media capture and closes the session. Closing Pico or hiding the page also ends the session. Sessions are limited to 15 minutes, and the provider may end them sooner. Reconnect as needed. The app clears live transcript text when a session ends. Gemini’s own data policies apply to information sent to the service.
- During **Talk to Pico**, ask to list a new inventory item in your own words. Use the camera or name it, then give the price in rupees. For example, “यो चिया पसलमा राखिदिनु, मूल्य १४० रुपैयाँ” or “Database mein isko daal do, price 140.” Review the product and tap **Save to inventory**. Pico asks for a missing name, selling price or quantity one at a time. Follow-up answers update the same draft and keep the photo. Enter zero for an empty shelf. Save before ending the call.
- The PostgreSQL pilot requires an owner login. On port 8765 the confirmation saves only in the current browser. Catalog sharing is optional for drafting. Existing product names and SKUs are checked before saving. Use Inventory for changes to an existing item. Pico cannot take payment or complete sales.

## Bring over a catalog

The original file and the local app have separate browser storage. In the original file, open **Inventory → Excel**. In the local app, choose **Inventory → Import**, select the spreadsheet and review the updates before confirming. Importing an existing name replaces its price and quantity. The import reads the inventory sheet only. Previous bills, demand history, photos and preferences stay with the original browser storage. Keep the original file and its data.
