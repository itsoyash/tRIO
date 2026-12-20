# Working on Dokane

Read [README.md](README.md) and [ARCHITECTURE.md](ARCHITECTURE.md) first. Follow the user's requested scope and preserve unrelated changes.

- Check `git status --short`. Never stage `work/`, credentials, shop exports, PostgreSQL data, photos, logs or session URLs. Use isolated fixtures. Keep production accounts and paid providers out of routine tests.
- Edit shop behavior in `outputs/Dokane.html`. Preserve embedded assets and lazy script markers. Edit management JSX and barcode sources in `management/`, then rebuild as described in [CONTRIBUTING.md](CONTRIBUTING.md).
- Keep authorization and price verification in Python. Check store context, version conflicts and cashier restrictions. Keep stock and receipts transactional. Preserve draft review before saving.
- Add a numbered migration for schema changes. Document rollout and recovery. Avoid changing applied migrations.
- Run the relevant [checks](tests/README.md). For UI changes check narrow and wide layouts and Nepali text. State when media or a device was simulated.
- Update docs with changed behavior, defaults, permissions and endpoints. Report what was tested, skipped and deployed. Keep releases separate from local checks.
