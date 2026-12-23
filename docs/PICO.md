# Pico voice and camera

## Quick quotes

Outside a live call, type “price for 2 rice”, “२ चामलको कति पर्छ?” or “2 chamal kati parcha” using a saved name. For a unique match, Pico shows the quantity and total before discounts. You can also look up a single item and edit the quantity. Select Add to bill to transfer the line to POS. The hosted shop checks the workspace again before handoff. Stock changes only at checkout. These typed quotes use no Gemini tokens.

## Shopping list

Open Shopping list in Pico or Restock recommendations, or type “के किन्ने?” outside a call. The target is the larger of the product minimum and seven days of projected demand. Demand includes completed sales and unmet requests over the selected 7 or 30 days. Subtract stock on hand from the rounded-up target. Archived items and uncounted stock are excluded.

Change quantities for this download only. Zero skips a row. The estimate uses saved unit costs, with missing costs flagged and left blank in Excel. Closing the list discards edits. The download does not place an order or update inventory.

## Camera quotes without a call

Open the camera beside Pico's question field. Choose a photo, take one or scan a barcode. Image matching runs on the device. Select a candidate to see the product, price and quantity controls. Hosted shops refresh their inventory before displaying the quote. Even from POS, this path requires Add to bill. Scanning directly from POS keeps its existing one-step behavior.

Remember this view optionally saves the selected image as an extra product photo. Verify the match before choosing it. The shop keeps the two most recent extra views per product.

[Setup](../outputs/README.md#configure-gemini) · [Live protocol](API.md#live-protocol) · [Python bridge](../outputs/pico.py)

## Try it

Sign in as the shop owner, choose the correct branch and enable inventory sharing for the call. Use HTTPS or loopback. Allow microphone access and turn on the camera when needed. Choose Nepali or English for speech. Start a new call after changing preferences.

| Request | Expected behavior |
| --- | --- |
| Show a saved product and ask “यो कति हो?” | Look up the active store's product and read its saved name and price. |
| “चिया कहाँ छ?” | Read the stored shelf when available. |
| “आज सबै पसलको बिक्री र नाफा कति भयो?” | Request an authorized report. Missing costs can make gross profit incomplete. |
| “यो सामान खातामा थपिदेऊ।” | Start a draft. Supply missing name, selling price and quantity across turns. Review the photo and tap Save to inventory. |

## Remember something across calls

As owner, enable both lookup and **Use saved notes with Gemini** before starting a call. Say “मङ्गलबार चिया आउँछ, यो कुरा सम्झेर राख।” Check **Saved notes** after the call. Ask about the delivery in a new call with both options enabled. Choose **Forget** to remove a topic. Reconnect after changing notes. The sharing preference is local to this browser, owner and branch.

Pico sends up to 20 saved notes for that owner and branch to Gemini when enabled. A topic can be 60 characters and its note 240 characters. Reusing a topic replaces it. Avoid storing credentials or personal information. Notes live in PostgreSQL outside the shared inventory payload. Full transcripts are not archived. Older unsaved calls cannot be reconstructed. Inventory changes still require the product review flow.

## Products without labels

Save a clear photo of the entire object in Inventory. Show it from a similar angle. Pico compares the photo and can use the object's shape and design even without printed text. A weaker but distinct visual match prompts a question with the candidate's database price. Tap the correct suggestion to verify it. Check the preview, then tap **Remember this view** to keep the two most recent extra angles alongside the main photo. These views belong to shop inventory and are included in workspace exports. Similar-looking variants may need another angle. Suggested buttons use the loaded catalog while a selection checks the current database.

## Connection and trust

The browser opens a WebSocket to Python. Python opens a Gemini Live session with the server key. Audio, typed messages, enabled camera frames and relevant tool results may reach Google. Model defaults are `models/gemini-live-1` and voice `Sulafat`. These are configurable defaults. MOON_VOICE_NAME overrides the server voice. Restart the service and reconnect after a change. Nepali product replies spell out rupees, paisa and stock counts for speech while keeping digits on screen. For example, a price of Rs 140 is read as “एक सय चालीस रुपैयाँ पर्छ।” Product codes keep their original spelling.

- `lookup_product` asks Python for shop facts. A confident browser photo or barcode match can use `readPrice` directly. The server resolves the ID against the active workspace and returns the database answer for display and speech. Visual identification can be wrong even when the returned price is correct for that ID.
- `shop_report` supports current, named or all authorized stores and periods of 1, 7 or 30 days. Recent item IDs come from the client. Live lookup and reports require sharing in the PostgreSQL pilot.
- `propose_product` merges partial details into one call-scoped draft. Manual corrections update the draft. A spoken suggestion alone does not commit inventory. After saving, reload and verify the item in the same shop. For existing products, edit Inventory.
- Browser-only mode can share a catalog snapshot. Restart the call to pick up changes. There is no PostgreSQL connection in this mode.

## Limits and cost

The server permits two simultaneous voice sessions per process. Choose 1, 3, 5, 10 or 15 minutes. End the call when finished. Test connection also opens a provider session. Use [simulated tests](../tests/README.md) during development.

Rack scanning is separate from Live. The server sends a JPEG and a catalog of up to 200 active items to the configured rack model (default `gemini-3.1-flash-lite`). SQLite tracks up to ten reservations per UTC day per quota file across shops. A failed provider call can consume a reservation. This limit does not cap voice spending. Check suggested locations before relying on them.

## Repeat camera checks

Pico checks the current store price on each scan. During a call it may replay up to six recent price readings when the transcript matched the verified answer and the newly checked answer is unchanged. Audio stays in memory for that call only. A changed price, an uncertain match or a different session needs fresh speech. Network speed and the voice provider still affect latency.

## Interrupting a reply

With the microphone on, speak over Pico or tap the interruption button. During playback the browser listens locally for three consecutive loud 32 ms frames and forwards up to 192 ms of buffered audio when triggered. Loud background noise can trigger this too. Muting clears that buffer. The server can discard interrupted product and report lookups while keeping draft review and note saving ordered. Camera tool requests send a match ID directly for server verification.

If Gemini rejects the default model during setup with a model error, the server tries `models/gemini-3.1-flash-live-preview` once. Quota and authentication errors end setup. There is no automatic replay after a call starts. Set `GEMINI_MODEL` to the previous model and restart to roll back the model choice.

Playback uses the device audio rate with a gentle high-frequency reduction and extra headroom for sharp consonants. The microphone worklet still sends 16 kHz audio. Reload the shop after a browser update.

## Tool execution and audit

The gateway passes only enabled services to [Pico handlers](../outputs/pico_tools.py). The first four distinct reads at the start of a tool batch can run concurrently. Identical calls in that group share a result, with a separate response ID for each request. No price or report result carries over to a later batch. Draft changes and saved notes run in order. Product creation still requires review in Dokane.

The hosted service writes one `pico_tool` JSON event per executed operation to the service log, including camera price checks. Fields are store and actor IDs, random call ID, tool, outcome and elapsed milliseconds. An accepted draft is not a completed sale or stock update. Logs exclude arguments, replies, notes, audio and images. Restrict access to operators. Retention follows the host journal. There is no transcript archive.

Deploy both Python files together and restart the service. To roll back, restore the previous gateway and its matching handlers if present. No schema or provider change is required.
