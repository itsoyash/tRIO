# Pasal Sathi on EC2

The shop runs as the unprivileged trio user. PostgreSQL and the Python web server listen on loopback. Cloudflared forwards HTTPS and WebSocket traffic to 127.0.0.1:8080.

## Hosting

The systemd service trio.service runs /opt/trio/venv/bin/python -B pilot.py inside /opt/trio/outputs. Its root-only EnvironmentFile is /etc/trio.env. Keep PASAL_WORKSPACE, PASAL_INVITE and any Gemini credentials out of Git and logs. The app uses PASAL_BIND=127.0.0.1, PORT=8080 and WEBSITE_HOSTNAME without an https prefix.

The initial temporary tunnel runs as trio-tunnel.service. On reboot trio-quick.service starts a new tunnel. Its ExecStartPost script /usr/local/sbin/trio-quick-host updates WEBSITE_HOSTNAME and restarts the app, ending active sessions. Read the current hostname with

    sudo grep '^WEBSITE_HOSTNAME=' /etc/trio.env

A Quick Tunnel is for testing. When its hostname changes, remove the previous redirect from Supabase and add the new exact HTTPS /account URL. Avoid wildcards. For a lasting deployment, use a stable domain, disable the temporary tunnel, and configure the same hostname on both sides.

## Google sign-in through Supabase

Use a project with Google as its only enabled social provider. Configure a Google web OAuth client with the redirect URI shown by Supabase under Authentication → Sign In / Providers → Google. Keep the Google client secret in Supabase. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY on EC2. The application does not need a personal token or service role key.

Once Google is enabled, restart trio.service. Check /api/google/config for the expected project URL. Register a shop using its private invitation, then open My account, continue with Google and confirm your shop password to link. Sign in with Google again. Existing store roles still apply. A Google account alone cannot register a store or grant cashier access.

The local installation and hosted database are separate. Back up the hosted database before importing real inventory.
