# R7E evidence index

**Package:** R7E rights, provenance and QA validation

**Base:** `1bd739a89d6f394cb4c27fb413f983ebd9174e03`

**RED:** `8664269dce354fe3e3c21df5378bef521fb346ed`

**Tested implementation:** `967f80e` (full SHA in archive metadata)

**Final documentation SHA:** recorded outside the commit in archive metadata and the final handoff

**Alembic:** `20261103_0074`

The sanitized package archive is stored under
`artifacts/renovation-2026/R7E-20261103-01/`. It contains:

- raw RED, focused, inventory, static-analysis, migration and cleanup logs with exit statuses;
- a command ledger and complete 128-file integration inventory;
- exact Git lineage, changed-file inventory and base-to-tested/final patches;
- package, report, ADR and updated controlled-recovery contract snapshots;
- payload SHA-256 manifest and externally stored ZIP SHA-256.

The archive contains no provider credential, production secret, raw third-party evidence, raster,
private media or database/storage payload. Production was not accessed or tested.
