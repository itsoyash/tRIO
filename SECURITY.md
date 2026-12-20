# Security and private data

Report suspected security issues privately to the repository owner. Include the affected commit, impact and reproduction steps using synthetic data. Keep account details, customer records, screenshots with real inventory, keys and live URLs out of public issues.

## Protect an installation

- Keep database DSNs, Gemini keys, invitations, SSH keys, backup passphrases and recovery codes outside Git. Restrict access to configuration, logs and exports. Redact cookies and WebSocket query parameters.
- Use a separate restricted runtime database role. Keep PostgreSQL on a private interface and expose only the web service through HTTPS. Configure the exact host and OAuth redirects.
- Give each staff member an individual login and only the branches and operations needed. Review price, discount, rate and void permissions separately. Verify access on the server.
- Hosted password registration checks an invitation. The Supabase Google onboarding path can create a new independent shop without that invitation. Review the provider configuration before exposing registration. Linking a login does not grant access to another shop.
- Explain camera, microphone and catalog sharing to staff. Avoid recording customers or sensitive documents. Review [Pico data flows](docs/PICO.md) before enabling it.

## If access is exposed

Revoke the affected credential at its issuer, replace it in the private configuration and reload the consuming service. Disable affected logins and review relevant branch access, stock movements and receipts. Preserve redacted evidence. A restart ends in-memory sessions. Deleting a key from a file does not invalidate it. See [operations](docs/OPERATIONS.md) for recovery.
