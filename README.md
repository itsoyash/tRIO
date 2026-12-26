# Dokane

Dokane is a shop register and inventory manager with a Nepali voice and camera assistant called Pico. Owners can run multiple stores, assign staff, track stock and bills, review sales and export spreadsheets. The interface supports English, नेपाली and Global Nepali. Pico's spoken language is a separate setting.

**Which version should I open?**

| Mode | Start from the repository root | Where changes go |
| --- | --- | --- |
| Hosted shop | Open your installation's current HTTPS address | Its PostgreSQL database on EC2 |
| Local multi-user | `python outputs/pilot.py` after [database setup](db/README.md) | Local PostgreSQL at the configured DSN. Open http://127.0.0.1:8766 |
| Local demo with Pico | `python outputs/pico.py` | Browser storage at http://127.0.0.1:8765 |
| Offline demo | Open `outputs/Dokane.html` | This browser only. No live voice or server accounts |

Changing the URL, browser profile or active store can change which inventory you see. A local demo does not sync into a hosted shop. Use a test shop for experiments.

## Run a demo

### Host a local shop on Windows Wi-Fi

With an existing local PostgreSQL shop and password account, run [Start Dokane WiFi.cmd](<outputs/Start Dokane WiFi.cmd>) on the laptop. It starts the bundled database if configured and serves HTTPS on the Wi-Fi IPv4 address, port 8443. Keep the laptop awake and use the printed URL on the same trusted subnet. Stop the web host with Ctrl+C. If the laptop address changes, restart the launcher and use the new URL.

The certificate is self-signed. Only use a client that can verify the printed SHA-256 fingerprint or trust that specific public certificate from the laptop. Never share the private host.pem file or ignore certificate warnings. Guest network isolation and Windows Firewall can prevent access. The launcher leaves firewall rules and system trust settings unchanged.

Existing shop accounts share one PostgreSQL inventory. Registration, Google sign-in, Gemini calls and cloud rack scans are disabled on this listener. Pico supports typed questions, on-device image matching and price quotes. Run `python tests/lan_test.py` to check the network restrictions.

### Single-device demo

From a fresh clone in Windows PowerShell with Python 3.12+ installed, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r outputs/requirements.txt
.\.venv\Scripts\python.exe outputs/pico.py
```

On macOS or Linux use `python3 -m venv .venv` and `.venv/bin/python`. Use that environment for the remaining Python commands. No Node build, PostgreSQL server or AI key is needed to try the browser register. To use live voice, [configure Gemini](outputs/README.md#configure-gemini) and restart. Provider calls can cost money.

For a shared shop, [provision PostgreSQL](db/README.md), start the pilot and [claim the initial shop](outputs/README.md#first-sign-in). Add a sample product with a price, stock and photo. Reload to check persistence. Sell one unit and compare the receipt and remaining stock on a second signed-in device.

## How it works

The browser runs HTML, CSS and JavaScript. React powers management and reset screens. A single Python process serves pages, HTTP APIs and Pico's WebSocket using aiohttp. PostgreSQL holds shared inventory and transactions. Gemini Live handles conversation and vision through the server. Database access stays in Python.

## Documentation

| I want to… | Read |
| --- | --- |
| Use checkout, staff, recovery or spreadsheets | [Shop guide](outputs/README.md) |
| Understand the runtime, UI, architecture and data flows | [Architecture](ARCHITECTURE.md) |
| Understand voice, camera, billing questions and drafts | [Pico](docs/PICO.md) |
| Integrate with the browser API | [HTTP and WebSocket guide](docs/API.md) |
| Set up or upgrade the database | [PostgreSQL guide](db/README.md) |
| Run, diagnose or roll back the service | [Operations](docs/OPERATIONS.md) · [EC2](deploy/EC2.md) · [Optional Azure deployment](deploy/README.md) |
| Protect customer data or report a problem | [Security](SECURITY.md) |
| Move a shop or set up another computer | [Handoff and encrypted exports](LOCAL-HANDOFF.md) |
| Change code or run checks | [Contributing](CONTRIBUTING.md) · [Tests](tests/README.md) · [Agent instructions](AGENTS.md) |
| Present the project | [One-minute video](Presentation/Dokane-60s.mp4) · [Slides](Presentation/Dokane-Shop.pptx) · [English subtitles](Presentation/Dokane-60s.en.srt) · [नेपाली](Presentation/Dokane-60s.ne.srt) · [ChatCut source](Presentation/Dokane-ChatCut-source.zip) |

Dokane is a pilot. A temporary tunnel can change address, restarting signs users out, and selecting QR or card records a payment method without verifying settlement.
