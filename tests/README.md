# Local checks

From the repository root with Node 22 or newer, run

    npm install --prefix tests --no-save --package-lock=false playwright@1.66.1 @electric-sql/pglite@0.6.3
    npx --prefix tests playwright install chromium
    node --test tests/shop.test.cjs tests/catalog.test.cjs

Set CHROME_PATH to an existing Chromium executable to skip the browser download.
Tests use a fresh browser profile and in-memory PostgreSQL via PGlite. They do not call Gemini.

## Database pilot

The SQL file creates an empty catalog. The HTML application still uses browser storage.
The test provisions a separate, read-only database role. A future trusted API must derive
the principal from verified sign-in, use a non-owner role without BYPASSRLS, and set
pasal.principal and pasal.store inside each transaction as shown in catalog.test.cjs.
Keep SQL access on the server. Pico should only receive the lookup results.
No shop data is migrated by these tests.
