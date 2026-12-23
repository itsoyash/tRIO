# Dokane architecture

[Project guide](README.md) · [API](docs/API.md) · [Pico](docs/PICO.md) · [Database](db/README.md)

## Deployed system

```mermaid
flowchart LR
    A["Phone or desktop browser"] -->|HTTPS and WSS| B["Cloudflare Tunnel"]
    B -->|loopback port 8080| C["EC2 · pilot.py · aiohttp"]
    C --> D["accounts.py · identity and branch access"]
    C --> E["workspace.py · register.py · stores.py"]
    D --> F[("PostgreSQL on EC2")]
    E --> F
    C <-->|live session| G["pico.py"]
    G <-->|audio, frames and tools| H["Gemini Live"]
    G -->|authenticated capabilities| L["pico_tools.py"]
    L -->|scoped inventory and saved notes| E
    L -->|owner reports| D
    G -->|camera price by ID| E
    C -. optional Google auth .-> I["Supabase Auth or Google"]
    C -->|rack image and catalog| J["Gemini rack scan"]
    C --> K[("SQLite · scan counter only")]
```

The hosted pilot runs one Python service on Ubuntu under systemd. Cloudflare forwards browser traffic. PostgreSQL runs on the instance. Supabase is an optional identity provider. The Azure scripts provision a separate installation. See [EC2](deploy/EC2.md) for the observed versions and configuration.

## What runs where

| Component | Technology and source | Responsibility |
| --- | --- | --- |
| Main shop | [Dokane.html](outputs/Dokane.html), HTML, CSS, plain JavaScript | Overview, POS, inventory, bills, analytics, demand, settings and Pico. Browser storage uses IndexedDB and localStorage. |
| Identity and management | [account.html](outputs/account.html), [manage.html](outputs/manage.html), [main.jsx](management/main.jsx) | Account entry and React 19 management screens. React DOM renders JSX compiled by esbuild. Node is a build and test dependency. |
| Text and visuals | Embedded Rubik, Nunito Sans and Noto Devanagari fonts, CSS and browser graphics | Latin and Nepali text, responsive layouts and controls. Preserve Unicode in labels, product names and exports. |
| Media and spreadsheets | Web Audio, AudioWorklet, camera streams, canvas, ZXing, TensorFlow.js with MobileNet, SheetJS | Capture, barcode decoding, visual similarity and spreadsheet handling. The server separates embedded vision and sheet scripts for on-demand loading. |
| Web runtime | [pilot.py](outputs/pilot.py), Python asyncio and aiohttp | Serves pages and JSON, checks origins and sessions, routes shop operations. Blocking database work runs in worker threads via `asyncio.to_thread`. |
| Identity | [accounts.py](outputs/accounts.py), argon2-cffi, optional Google token verification | Credentials, single-use recovery, membership, staff rights, reports and Google onboarding. |
| Business logic | [workspace.py](outputs/workspace.py), [register.py](outputs/register.py), [stores.py](outputs/stores.py) | Scoped reads and writes, checkout calculations, stock movements and store summaries. |
| Persistence | PostgreSQL, psycopg 3, SQL migrations | Versioned JSONB workspace, searchable product rows and relational accounts. |
| AI | [pico.py](outputs/pico.py), [pico_tools.py](outputs/pico_tools.py), Google Gen AI Python SDK | Live audio, vision, text, tool calls and product drafts. Rack scans use a separate request in pilot.py. |

## From a sale to a report

1. Login creates an in-memory session. Python checks the account version, selected branch and request context. Switching stores changes the context. A stale tab must refresh.
2. The browser loads a workspace revision. Cashiers receive a filtered view. Idle clients poll for newer revisions. A cart can delay automatic refresh.
3. Checkout sends a request ID and revision to `POST /api/register`. The server locks the workspace, checks quantities, prices and discount permissions, computes money in paisa and commits stock and receipt together. A void restores quantities once.
4. The next read sees the committed revision. Reports summarize recorded sales, discounts, units, best sellers and stock. Gross profit depends on recorded costs. Check `units_missing_cost` before treating it as complete. Gross profit excludes operating expenses.
5. A Pico report request uses the signed-in owner's scope. Gemini receives the tool result and replies in the chosen language. It has no SQL connection.

## Operational boundaries

- A server restart loses sessions and live conversations. Committed inventory persists in PostgreSQL. Multiple app workers would need shared session state or coordinated routing.
- A general workspace save submits a full snapshot and rebuilds active product rows. The pilot request limit is 16 MiB. Large photos and long histories increase transfer and write costs.
- Receipts remain inside workspace JSON. Before scaling, measure snapshot sizes, checkout contention and latency. Separate media storage and incremental writes are possible future changes.
- Browser-only inventory is tied to its origin and browser profile. Spreadsheet transfer covers inventory. See [catalog transfer](outputs/README.md#bring-over-a-catalog) for exclusions.
