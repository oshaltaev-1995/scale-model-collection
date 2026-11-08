# R7H.3 evidence index

**Run:** `R7H3-20261108-01`

**Exact base:** `8f3f8491aa2f31b6cbc4734ddb078e2484524473`

**RED:** `b8b44b5f64dba0efcf5902770d05825aff279a5b`

**Operational/restore implementation:** `bf83d6b89f5fa187835b903e50a5f101495839e8`

**Tested source:** `659ccc7b9ea7a52b72f629493999616f48c0578d`

**Schema:** unchanged sole/current `20261108_0077`

The ignored raw evidence directory is
`artifacts/renovation-2026/R7H3-20261108-01/`. The sanitized archive path and external checksum are
recorded in the run report after final packaging.

| Evidence                                                      | Purpose                                                                |
| ------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `logs/red-strict-schema-checks.log`                           | committed exact-base RED for the two former false passes               |
| `logs/green-schema-and-restore-contracts.log`                 | strict revision and shared restore-contract unit checks                |
| `logs/infra2b-local-restore-drill.log`                        | actual current/historical local INFRA-2B restore and R7 behavior proof |
| `logs/p7_6-postgres-smoke.log`                                | repeated fresh/predecessor/restore/restart operational smoke           |
| `logs/p7_13-backup-restore-smoke.log`                         | repeated encrypted PostgreSQL/Garage/restic restore drill              |
| `logs/alembic-current-head-drift.log`                         | actual fresh upgrade, sole/current `0077` and no drift                 |
| `logs/alembic-data-bearing-0076-0077.log`                     | exact data-preserving upgrade and nonvisual downgrade denial           |
| `logs/affected-operational-deploy.log`                        | affected operational/deploy unit selection                             |
| `logs/focused-r7-candidate-review-evidence.log`               | real candidate/review/packet-evidence integration selection            |
| `logs/backend-full-final.log`                                 | final backend: 2337 passed, 2 expected skips, exit 0                   |
| `logs/ruff-*.log`, `logs/backend-mypy.log`                    | changed Python formatting/lint and source typing                       |
| `logs/frontend-*.log`                                         | changed E2E formatting and inherited-application lint safety check     |
| `browser/a-before-b-ledger.json`                              | sanitized chronological exact-identity A-before-B ledger               |
| `browser/results.json`, `browser/playwright.log`              | actual role/public DTO/review browser results                          |
| `browser/fixture-post-review-verify.log`                      | exact post-review rows and zero B product effects                      |
| `browser/storage-cleanup.log`                                 | exact-key object cleanup                                               |
| `browser/stack-cleanup.log`, `browser/post-cleanup-state.log` | browser-stack teardown and free ports                                  |
| `cleanup/backend-full-pre-cleanup-state.log`                  | final database/head and Garage state before exact teardown             |
| `cleanup/backend-full-stack-cleanup.log`                      | final package containers/volumes/network removal and free ports        |
| `matrices/gates.md`                                           | executed, inherited and explicitly not-tested gates                    |
| `matrices/commands-and-results.md`                            | command/result/exit-status ledger                                      |
| `git/lineage.txt`, `git/final-state.txt`                      | checkpoint ancestry, remote equality and final tree state              |
| `SHA256SUMS`, `file-inventory.txt`                            | archive payload hashes and separate inventory                          |

The archive excludes the deleted unsanitized fixture manifest, disposable credentials, synthetic
passwords, raw storage keys, screenshots not needed to prove chronology, unrelated host state and
all production material. P1–P8 and unchanged frontend application/build gates are explicitly
inherited rather than represented as newly executed.
