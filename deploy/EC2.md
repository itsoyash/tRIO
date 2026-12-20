# Dokane on EC2

The shop runs as the unprivileged trio user. PostgreSQL and the Python web server listen on loopback. Cloudflared forwards HTTPS and WebSocket traffic to 127.0.0.1:8080.

## Runtime snapshot

The inspected Ubuntu 26.04.1 LTS host ran Python 3.14.4, aiohttp 3.14.5, psycopg 3.3.10, PostgreSQL 18.7, google-genai 2.34.0, argon2-cffi 25.1.0 and google-auth 2.63.7. These are observed versions. Install constraints live in [requirements.txt](../outputs/requirements.txt). See [operations](../docs/OPERATIONS.md) for configuration and rollback.

## Hosting

The systemd service trio.service runs /opt/trio/venv/bin/python -B pilot.py inside /opt/trio/outputs. Its root-only EnvironmentFile is /etc/trio.env. Keep PASAL_WORKSPACE, PASAL_INVITE and any Gemini credentials out of Git and logs. The app uses PASAL_BIND=127.0.0.1, PORT=8080 and WEBSITE_HOSTNAME without an https prefix.

The initial temporary tunnel runs as trio-tunnel.service. On reboot trio-quick.service starts a new tunnel. Its ExecStartPost script /usr/local/sbin/trio-quick-host updates WEBSITE_HOSTNAME and restarts the app, ending active sessions. Read the current hostname with

    sudo grep '^WEBSITE_HOSTNAME=' /etc/trio.env

A Quick Tunnel is for testing. When its hostname changes, remove the previous redirect from Supabase and add the new exact HTTPS /account URL. Avoid wildcards. For a lasting deployment, use a stable domain, disable the temporary tunnel, and configure the same hostname on both sides.

## Google sign-in through Supabase

Use a project with Google as its only enabled social provider. Configure a Google web OAuth client with the redirect URI shown by Supabase under Authentication → Sign In / Providers → Google. Keep the Google client secret in Supabase. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY on EC2. The application does not need a personal token or service role key.

Once Google is enabled, restart trio.service during a quiet period. Check /api/google/config. Existing users can link Google with their password. A verified new Supabase identity can also complete onboarding within ten minutes and create an independent owner account and shop. This flow does not require the password registration invitation. Check that this matches the intended registration policy before enabling it.

The local installation and hosted database are separate. Back up the hosted database before importing real inventory.
