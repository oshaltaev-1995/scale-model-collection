# R7H.4 evidence index

**Package:** R7H.4 local INFRA-2B restore isolation

**Date:** 2026-11-08

**Branch:** `codex/renovation-r7h4`

**Exact base:** `3f40f55f29095e5923a1815a23659260c417fced`

**Tested source:** `13e10ea27d3d4db77469bab6282ce311f0afc91e`

**Archive:** `artifacts/renovation-2026/R7H4-20261108-01-evidence.zip`

The archive is generated after the documentation commit so that it can include final Git state.
Its external SHA-256 and verified payload count are recorded in the sidecar and final handoff.

## Included evidence

- `logs/red-local-isolation.log` — committed exact-base RED, nine expected failures;
- `logs/affected-tests.log` — authoritative final affected selection, 48 passing;
- `logs/static-changed.log` — Ruff format/check and Python compilation;
- `logs/infra2b-local-restore-drill.log` — actual isolated current/historical restore;
- `logs/migration-boundary.log` — unchanged sole head and migration hash;
- `matrices/isolation-contract.md` — accepted/rejected destination and zero-effect matrix;
- `matrices/gates.md` — executed versus inherited gates;
- `cleanup/local-drill-cleanup.log` — exact package-resource cleanup;
- `git/` — lineage, changed files and final local/upstream/remote state;
- package, report, evidence index and changed contract/status snapshots;
- `file-inventory.txt` and `SHA256SUMS` — payload inventory and content hashes.

## Deliberate exclusions

The archive excludes credentials, full DSNs, full rendered Compose configuration, production data,
real storage keys and unrelated environment material. It also excludes two explicitly
non-authoritative exploratory/harness logs: the first failed to install the RED process stub, and
the second inherited root `.env` values. Neither is used as application evidence.

No raster/media artifact or screenshot was created by this nonvisual correction.
