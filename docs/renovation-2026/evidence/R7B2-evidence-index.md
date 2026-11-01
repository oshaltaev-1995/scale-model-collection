# R7B.2 evidence index

**Package:** R7B.2 durable audit, replay, grant and transition-parity closeout

**Date:** 2026-11-01

**Branch:** `codex/renovation-r7b2`

**Base:** `88900daf5a98659bb92046bb6e2a6d8a68f01c54`

**RED commit:** `ae3617d`

**Tested implementation:** `55946db978be6eca815edcfdb64c3ac7d0af485d`

**Production:** `NOT TESTED`, `NOT DEPLOYED`

The ignored evidence payload is stored at
`artifacts/renovation-2026/R7B2-20261101-01/` and archived as
`artifacts/renovation-2026/R7B2-20261101-01.zip`.

## Evidence map

| Claim                                                                 | Authoritative source                                                  | Evidence payload                                                                                |
| --------------------------------------------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| original replay/audit/delete/authority defects reproduced             | committed RED at `ae3617d…`; expanded tests on exact base `88900daf…` | `logs/001-red-unit.log`, `logs/002-red-integration.log`, `logs/003-expanded-exact-base-red.log` |
| historical replay is exact and authorization precedes lookup          | repository transition service and R7B.2 integration tests             | focused/full logs; replay matrix                                                                |
| PostgreSQL creates one exact immutable audit with transition rollback | migration triggers/constraints and direct-SQL tests                   | schema snapshot; audit matrix; focused log                                                      |
| all mandatory typed outcomes fail closed in direct SQL                | transition trigger and outcome tests                                  | direct-SQL matrix; focused/full logs                                                            |
| Python/PostgreSQL actor/authority meanings are exact                  | policy, actor constraints, exhaustive unit and DB negatives           | actor-edge matrix; focused log                                                                  |
| child grants and parent job lifecycle fail closed                     | lineage trigger and integration tests                                 | parent-state matrix; focused log                                                                |
| correction/cancellation races serialize without partial state         | repository lock order and two-session tests                           | concurrency matrix; focused log                                                                 |
| all 18 durable tables reject ordinary DELETE                          | migration delete triggers and table-wide integration test             | trigger inventory; focused log                                                                  |
| corrected migration is sole/current and drift-free                    | Alembic and migration tests                                           | migration logs; schema snapshot                                                                 |
| no wider backend regression                                           | complete backend suite                                                | `logs/011-full-backend.log`                                                                     |
| isolated rows/resources removed                                       | exact SQL/Docker/network/port checks                                  | final cleanup log                                                                               |

## Archive integrity

`FILE_INVENTORY.tsv` records every payload path and byte size. It is itself included in
`SHA256SUMS`. Only `SHA256SUMS` is excluded from that payload manifest to avoid self-reference. The
archive checksum is detached at `artifacts/renovation-2026/R7B2-20261101-01.zip.sha256`; independent
verification extracts the ZIP and validates every listed file.

No production credential, private media, raster, storage object, provider response or generated
image is included.

## Scope exclusions

No API/frontend, provider call, generation, raster/media ingress, candidate registration, storage
mutation, pilot or production check occurred. R7C and every later stage remain unstarted.

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
