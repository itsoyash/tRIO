# Pasal Sathi with Pico Live

## Run on Windows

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
- Enable catalog sharing in **Pico & API** to share a snapshot of product names, codes, prices, units, quantities, shelves and best-before dates at the beginning of a session. Start a new session after changing inventory. The automatic snapshot excludes profile information, bills, customer data and product photos. Very large catalogs may exceed the service limit.
- **End** stops media capture and closes the session. Closing Pico or hiding the page also ends the session. Sessions are limited to 15 minutes, and the provider may end them sooner. Reconnect as needed. The app clears live transcript text when a session ends. Gemini’s own data policies apply to information sent to the service.
- Confirm detected items, prices and quantities before billing. Live responses cannot modify stock or complete sales.

## Bring over a catalog

The original file and the local app have separate browser storage. In the original file, open **Inventory → Excel**. In the local app, choose **Inventory → Import**, select the spreadsheet and review the updates before confirming. Importing an existing name replaces its price and quantity. The import reads the inventory sheet only. Previous bills, demand history, photos and preferences stay with the original browser storage. Keep the original file and its data.
