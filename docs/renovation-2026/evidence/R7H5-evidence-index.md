# R7H.5 evidence index

**Package:** R7H.5 local restore database and builder isolation

**Date:** 2026-11-08

**Branch:** `codex/renovation-r7h5`

**Exact base:** `d1e04ae1fd15c70a8996485c4ef1bee741f551bc`

**Tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Archive:** `artifacts/renovation-2026/R7H5-20261108-01-evidence.zip`

The archive is generated after the documentation commit so it includes final Git state. Its
external SHA-256 and verified payload count are recorded in the sidecar and final handoff.

## Included evidence

- committed RED and final directed/isolation/affected GREEN logs;
- first safe pre-stack Compose-builder rejection and final successful drill logs;
- changed-file Ruff/compile and unchanged migration evidence;
- database/builder override and gate matrices;
- exact package cleanup;
- Git lineage, changed files and final local/upstream/remote state;
- package/report/contract/status snapshots;
- file inventory and `SHA256SUMS`.

## Sanitization and exclusions

The archive contains no credential, full DSN, rendered Compose document, production data, real
storage key or unrelated environment material. Synthetic credentials in pytest failure rendering
are redacted. No raster, media or screenshot was produced by this nonvisual package.
