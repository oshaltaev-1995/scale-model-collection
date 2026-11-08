# R8A evidence index

**Evidence root:** `artifacts/renovation-2026/R8A-20261108-01/`  
**Tested candidate:** `081f41ea33e1694366652384b61279c0e219fff6`

## Contents

| Path | Meaning |
| --- | --- |
| `raw/rc1-critical-seams.xml` | Exact RC1 pytest JUnit: 36/36. |
| `raw/rc1-focused-angular.xml` | Exact RC1 Vitest/Angular JUnit: 255/255. |
| `raw/phase-a-command-results.md` | Commands, exit results, migration/lock/Git and cleanup summary. |
| `derived/obligation-id-reconciliation.txt` | 152 expected/observed IDs, no missing/extra/duplicate. |
| `derived/route-surface-inventory.txt` | Current Angular route and backend router inventory used for Phase B handoff. |
| `snapshots/` | Package, registry, authority matrix, Phase B handoff and run-report snapshots. |
| `FILE-INVENTORY.txt` | Sorted archive payload inventory. |
| `SHA256SUMS` | Payload hashes, excluding itself and the archive. |

The ZIP and external checksum file live beside the evidence directory. The external ZIP SHA-256 is
`a8a41d1e32368fe8bbbd63c82144a72f4b37f83764d4d01656ea7f98e859fdcf`. It is not embedded in
the ZIP, avoiding a circular hash. All 14 payload hashes were verified after extracting the final
archive into a new temporary directory; the temporary directory was then moved to Trash.

## Executed versus inherited

Executed on exact RC1: Git/lock/schema checks, fresh migration, the 36 focused backend integration
tests, the 255 focused Angular tests and documentation validation. Historical full suites,
browser/visual matrices, R7 pilot/restore campaigns and physical-device/AT work were not rerun.
Their applicability and limits are recorded per row in the obligation registry.

No credentials, production data, real storage keys or unrelated environment material are included.
