# Local checks

From the repository root with Node 22 or newer, run

    npm install --prefix tests --no-save --package-lock=false playwright@1.66.1 @electric-sql/pglite@0.6.3
    npx --prefix tests playwright install chromium
    node --test tests/shop.test.cjs tests/catalog.test.cjs tests/mobile.test.cjs

Set CHROME_PATH to an existing Chromium executable to skip the browser download.
Tests use a fresh browser profile and in-memory PostgreSQL via PGlite. They do not call Gemini.

## PostgreSQL pilot

Install outputs/backup-requirements.txt, which includes the app dependencies. Set PASAL_TEST_DSN to a disposable empty database with role creation privileges. Run these in order with ports 8766 and 8767 free.

    python tests/workspace_test.py
    python tests/accounts_test.py
    python tests/branches.py
    python tests/backup_test.py
    python tests/hosted_test.py
    python tests/sharing_test.py
    python tests/google_test.py
    python tests/live_lookup.py
    python tests/draft_browser.py
    python tests/pilot_browser.py

The first command runs the migrations. Use a disposable cluster because the tests provision PostgreSQL roles. The browser uses a fresh profile. The live test simulates model requests with the SDK and does not connect to Gemini.
