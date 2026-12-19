# Pasal Sathi architecture review

Baseline 1874887. The Azure design is a proposal. The current app runs locally.

## Current system

```mermaid
flowchart LR
  X[Excel] <--> B[Browser inventory and POS]
  B <--> L[(localStorage per browser origin)]
  B --> S[Sales and demand reports]
  B <--> F[Local photo comparison]
  B <--> P[Pico local lookup and stock confirmation]
  B <-->|Audio, optional camera and initial catalog| R[Python loopback relay]
  R <--> G[Gemini Live]
```

The browser keeps items, photos, bills, requests and settings together. Each save rewrites the shop JSON. The stale-tab check detects some conflicts but cannot coordinate registers. Excel is a report and inventory import format. It does not restore the full shop. Demand counts sales plus recorded unmet quantities. Searches are a separate signal.

## Recommended Azure pilot

```mermaid
flowchart TD
  U[Owner and cashier devices] -->|HTTPS and WSS| A[Azure App Service Linux - Python API and Pico]
  A --> M[Sign-in and store membership check]
  M --> D[(Azure PostgreSQL Flexible Server)]
  A <-->|Voice and optional vision| G[Gemini Live]
  A --> B[Private Azure Blob Storage]
  A --> Q[Queue for invoice and photo jobs]
  Q --> W[Background worker]
  B --> W
  W --> H[Draft lines and candidate matches]
  H --> V[Staff review and unmatched inbox]
  V -->|Confirm through API| A
  D --> E[Store reports and Excel through API]
```

Start with a single Python deployment and PostgreSQL. Add the worker and queue when document processing starts. Keep Gemini behind the server with credentials in Key Vault. Use read-only store queries for live price, shelf and availability. Require explicit confirmation for any stock command via the normal inventory API. Check store membership for each operation, including file access, exports, jobs and Pico tool calls.

### Migration sequence and acceptance checks

1. **Protect existing shops.** Export versioned JSON from each source browser and origin, including images, bills, voids, requests and settings. Retain an untouched copy. Stage a dry run mapping local IDs to persistent IDs. Reconcile stock per unit, bill totals in paisa and request counts. Pause writes for cutover. Reimporting the same batch must create zero duplicates.
2. **Build the transactional core.** Define stores, memberships, products, stock movements, sales, sale lines and unmet requests. Scope keys and foreign keys by store. Use row-level policies as a second check. Snapshot unit and price per sale line. Keep quantities in a defined base unit. Record checkout, conditional stock decrement and movements in one transaction with a unique per-store request ID. Reverse once on void. Test two registers competing for one unit, a retry after a lost response, a restore and two shops with the same SKU. Use Asia/Kathmandu for shop reporting.
3. **Move Pico.** Replace the loopback-only endpoint and process-wide lock with authenticated sessions, bounded per-store usage and reconnect handling. Query current stock on demand. Test two simultaneous shops, a sale during a call, a missing device voice, and a dropped connection. Keep draft carts available during outages and clearly mark pending work. Require server confirmation before issuing a final bill for the pilot.
4. **Add the proposed intake workflow.** Keep purchase invoices separate from customer sales. Preserve original documents and printed totals. Check quantity, rate, discounts, tax and rounding. Hold discrepancies for staff review before posting stock. Benchmark Nepali and mixed-script invoices on actual samples. Store images in blobs and references in item_images. Compute embeddings once per model version. Queue uncertain matches for review. Generate a photo price list, master inventory and bill exports from approved records.

## Regression cases

Reproduced against functions extracted from outputs/Pasal Sathi.html with sample data and simulated UI and spreadsheet rows. No microphone or external model was used.

| Case | Observed | Expected |
|---|---|---|
| Only Rice has SKU A. Ask Pico locally for “dudh ko bhau kati ho?” | Rice returned because A matches inside a word | Ask for clarification or report no milk match. Require a complete SKU token. |
| Compare “चामल दुई थप” with “चामल २ थप” | Only digits trigger stock confirmation | Both propose adding two and await confirmation. |
| Sell 2 kg of Rice, then import Rice with unit packet | Statistics report 2 packets. Void is blocked. | Reject incompatible unit changes before import. Keep old sales and returns in their original unit. |

Code review also found that local spoken answers depend on a matching device voice and that the relay accepts one call per process, limits initial preferences to 160,000 characters and ends sessions after 900 seconds. These limits have not been load tested.

## Azure references

- [App Service Linux WebSockets](https://learn.microsoft.com/en-us/azure/app-service/faq-app-service-linux)
- [Multitenant storage design](https://learn.microsoft.com/azure/architecture/guide/multitenant/approaches/storage-data)
- [PostgreSQL vector support](https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-use-pgvector)
- [Document Intelligence language matrix](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/language-support/prebuilt?view=doc-intel-4.0.0)
