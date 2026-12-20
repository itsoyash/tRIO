# Browser API

[Architecture](../ARCHITECTURE.md) · [Route definitions](../outputs/pilot.py)

This is the internal same-origin API of the PostgreSQL pilot. `/` opens the shop or sign-in page. `/account`, `/manage` and `/reset` serve account and management screens.

## Request lifecycle

1. The browser sends JSON to `POST /api/auth` with a mode of `login`, `claim`, `register`, `recover`, `google` or `google_owner`. The server sets a session cookie after successful authentication. Google onboarding can require a second step.
2. Fetch `GET /api/session?bootstrap=1` for account and workspace state, or `GET /api/session` for identity alone. Include the session cookie and current `X-Shop-Session` context on protected API requests. Writes require the correct Origin and `application/json`.
3. Use `GET /api/workspace?since=42` with the actual revision. An unchanged revision returns 204. Store switches rotate the context. Refresh session state before further requests.

## Routes

All paths below start with `/api/`. Account privileges and active store still apply.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `session`, `google/config`, `status` | Account details, sign-in options, Pico configuration status |
| POST | `auth`, `logout`, `google/link`, `recovery`, `password`, `profile` | Authentication, linking, recovery code issuance, password and display name |
| GET, POST | `team`, `access` | Staff roster and access administration |
| GET, POST | `stores` | List or summarize stores, create a branch or switch the active store |
| POST | `move`, `configure` | Stock movements, price or discount-rate settings |
| GET, PUT | `workspace` | Read state or submit owner edits with `revision` and `payload` |
| POST | `register` | Transactional sale or void. Preserve the request ID on retry. |
| GET | `product/{item}`, `report` | Active product by numeric ID, owner report by days and scope |
| POST | `racks/scan` | JPEG data URL and current revision for rack recognition |
| GET upgrade | `live` | Pico WebSocket with `context` query parameter |

## Live protocol

The client sends JSON preferences within ten seconds, including `share`, `replyLanguage`, `productDrafts` and `limitMinutes`. Binary client frames start with byte 1 for 16 kHz PCM or byte 2 for JPEG. The server returns binary audio and JSON events. `matchId` correlates a visual lookup. `readPrice` carries an item ID. `shopAnswer` carries the server's answer. `draftState` synchronizes edits. See [Pico](PICO.md) and [the bridge](../outputs/pico.py). Redact WebSocket URLs from logs.

## Handling failures

| Status | Response |
| --- | --- |
| 401 | Refresh account context or sign in again. |
| 403 | Check origin, content type, role, branch and permissions. |
| 404 | Check the item still exists in the selected shop. |
| 409 | Reload and review the latest version or check for duplicates. |
| 413 / 422 | Reduce payload size or correct invalid fields. |
| 429 / 503 | Back off and check service availability. Verify bill history before another sale. |

A successful HTTP response may still carry a feature-specific error, such as a missing Gemini key. Check the JSON body. Never retry a sale with a fresh ID until the first outcome is known.

Owners can GET /api/notes and POST a JSON object containing subject and information or subject and forget=true. The server selects the owner and branch from the session.
