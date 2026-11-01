# R7B.1 evidence index

**Package:** R7B.1 FSM lifecycle, provenance and lineage corrective closeout

**Date:** 2026-11-01

**Branch:** `codex/renovation-r7b1`

**Base:** `b02ba5dc6d87997771d1a1563dab14123179a7f0`

**RED commit:** `ef6348ee0ad87eb6a23bd6ecf0564512a020d31b`

**Tested application/tests:** `82d462900e6ca07334cfacd769bfd4e6f95309dc`

**Production:** `NOT TESTED`, `NOT DEPLOYED`

The ignored evidence payload is stored at
`artifacts/renovation-2026/R7B1-20261101-01/` and archived as
`artifacts/renovation-2026/R7B1-20261101-01.zip`.

## Evidence map

| Claim                                                        | Authoritative source                                              | Evidence payload                          |
| ------------------------------------------------------------ | ----------------------------------------------------------------- | ----------------------------------------- |
| Six original foundation defects reproduced                   | RED tests at commit `ef6348e…`                                    | `logs/003-initial-red-contract.log`       |
| All eight FSMs share the same Python/PostgreSQL edge matrix  | `r7_media_recovery.py`; migration `0072`; `test_r7_foundation.py` | final focused/full logs; lifecycle matrix |
| Initial and edge-specific outcomes fail closed in direct SQL | migration functions/triggers; integration tests                   | RED/final contract logs; schema snapshot  |
| Accepted correction creates exactly one successor attempt    | repository atomic command; deferred DB constraints                | focused test log; lifecycle matrix        |
| URL identity is structural and case-sensitive                | canonicalizer and unit contract                                   | final focused log; URL contract excerpt   |
| Cross-lineage data is rejected                               | `r7_validate_lineage()` and negative integration tests            | final focused/full logs; lineage matrix   |
| Reviewer remains read/recommend only                         | legacy authority tests and factory integration                    | final focused/full logs; authority matrix |
| Migration is sole/current and drift-free                     | Alembic migration/integration tests                               | migration logs and schema snapshot        |
| No wider backend regression                                  | complete backend suite                                            | `logs/036-full-backend-final.log`         |
| Isolated resources removed                                   | exact database/bucket/Docker/port checks                          | final cleanup log                         |

## Archive integrity

`FILE_INVENTORY.tsv` records relative paths and byte sizes. `SHA256SUMS` hashes payload files while
excluding itself and the detached archive checksum, avoiding circular hashes. The ZIP checksum is
recorded in `artifacts/renovation-2026/R7B1-20261101-01.zip.sha256` and the final handoff; it is
intentionally not embedded here, avoiding circular archive identity.

The detached checksum file and extraction verification log sit beside the archive. No production
credential, private media, generated raster or provider response is included.

## Scope exclusions

No frontend, public/internal API, provider call, generation, raster import, object-storage candidate
write, pilot or production check occurred. R7C and all later stages remain unstarted.

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
