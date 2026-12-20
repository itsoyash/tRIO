# Contributing

1. Read the [architecture](ARCHITECTURE.md) and [security guidance](SECURITY.md). Work on a focused branch and use a disposable shop.
2. Follow [local setup](README.md#run-a-demo). For API work, use a separate [PostgreSQL installation](db/README.md).
3. Edit the source for the affected screen. The main shop is self-contained in `outputs/Dokane.html`. Preserve its embedded fonts, model weights, sheet library and lazy-loading markers. The management and barcode bundles are generated from `management/`.
4. From the repository root, rebuild only when the bundle sources or dependencies change. Use Node 22+ and npm.

```sh
npm ci --prefix management
npm run build --prefix management
```

Review `outputs/management.js` and `outputs/barcode.js` alongside their sources. Keep the lockfile with dependency changes. Python serves the built assets without a Node server.

## Before submitting

- Run [relevant tests](tests/README.md) and `git diff --check`. Include reproduction steps and regression coverage for fixes.
- Verify owner and restricted staff behavior, persistence after reload and isolation between branches when touching data.
- Check desktop and mobile navigation, keyboard focus, long names and all three interface languages for UI changes.
- For Pico, cover known, ambiguous and missing products. Verify saved prices, cancellation and draft review. Separate simulated tests from real provider checks.
- Describe migrations, configuration changes, rollback steps and any untested paths. Review the staged diff for private information.
