# R7H.2 evidence index

**Run:** `R7H2-20261108-01`

**Tested application/operational implementation:**
`3104e947dc8a97dc493da1cf99791b2eacf6e8b9`

**Browser/evidence harness and final tested source:**
`ca19d1fa7d3308f67470bf9cc81d8b523015e6a2`

**Schema:** unchanged sole/current `20261108_0077`

The ignored evidence directory is `artifacts/renovation-2026/R7H2-20261108-01/`; the separately
verified archive is `artifacts/renovation-2026/R7H2-20261108-01-evidence.zip`.

| Evidence                                         | Purpose                                                          |
| ------------------------------------------------ | ---------------------------------------------------------------- |
| `logs/red-four-head-tests.log`                   | exact-base four-failure operational-head reproduction            |
| `logs/green-head-contract.log`                   | strengthened explicit head/current regressions                   |
| `logs/operational-deploy-unit-green.log`         | complete affected unit selection                                 |
| `logs/p7_6-postgres-smoke-green.log`             | real fresh/0076→0077/backup/restore/restart smoke                |
| `logs/p7_13-backup-restore-smoke-green.log`      | encrypted PostgreSQL/Garage backup/restore/corruption drill      |
| `migration/*.log`                                | fresh, current/head/drift and data-bearing migration evidence    |
| `logs/pilot-integrity-carry-over.log`            | three packet-mode safety paths on real PostgreSQL/Garage         |
| `logs/focused-r7h2.log`                          | focused R7H/R7H.1/R7H.2 tests                                    |
| `logs/cumulative-r7b-r7h2.log`                   | cumulative R7 selection                                          |
| `logs/authority-recovery-retention.log`          | authority/recovery/retention selection                           |
| `logs/manual-public-quick-batch-campaign.log`    | publication compatibility selection                              |
| `logs/backend-full-final.log`                    | final full backend suite                                         |
| `browser/results.json`, `browser/playwright.log` | real three-engine UI result                                      |
| `browser/fixture-post-verify.log`                | exact existing-publication continuity                            |
| `browser/screenshots/`                           | six inspected original viewport captures                         |
| `browser/storage-cleanup.log`                    | exact 24-object browser cleanup                                  |
| `cleanup/*.log`                                  | final package DB/storage inventory, stack removal and free ports |
| `matrices/gates.md`                              | executed/inherited/not-tested ledger                             |
| `matrices/no-live-no-publication.md`             | provider/product-effect boundary proof                           |
| `git/state.txt`                                  | exact lineage, remote equality and final tree state              |
| `SHA256SUMS`                                     | payload hashes excluding itself and external ZIP checksum        |

The archive excludes raw credentials, the unsanitized browser fixture manifest, unrelated machine
state and noisy registry/credential-helper timeout attempts. P1–P8 `8/8` and frontend application
gates are explicitly inherited from the named accepted/frozen sources rather than represented as
new execution.
