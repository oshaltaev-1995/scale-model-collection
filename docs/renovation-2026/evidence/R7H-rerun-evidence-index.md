# R7H rerun evidence index

**Run:** `R7H-RERUN-20261108-01`

**Tested source:** `95886331ab1d408ef11c1193f1c3821b120cd0c7`

**Schema:** sole/current `20261108_0077`

The ignored evidence directory is `artifacts/renovation-2026/R7H-RERUN-20261108-01/` and its
separate archive is `artifacts/renovation-2026/R7H-RERUN-20261108-01-evidence.zip`.

| Evidence                                      | Purpose                                                                        |
| --------------------------------------------- | ------------------------------------------------------------------------------ |
| `logs/pilot-p1-p8-final.log`                  | eight-subject real PostgreSQL/Garage/worker pilot and machine ledger rows      |
| `logs/focused-r7h-rerun.log`                  | historical R7H, R7H.1 and rerun focused gates                                  |
| `logs/cumulative-r7b-r7h.log`                 | cumulative R7B–R7H regression suite                                            |
| `logs/authority-recovery-retention.log`       | protected review roles plus R7G–R7G.4 recovery/retention                       |
| `logs/manual-public-quick-batch-campaign.log` | manual/public/Quick Publish/batch/campaign compatibility                       |
| `logs/backend-full-final.log`                 | single final full backend suite on frozen source                               |
| `logs/failure-diagnosis.log`                  | exact four-test reproduction of the `0076`/`0077` operational-tooling mismatch |
| `logs/static.log`                             | Ruff formatting/check and mypy                                                 |
| `logs/alembic-cleanup.log`                    | sole/current head, drift and pre-teardown inventories                          |
| `matrices/pilot-ledger.jsonl`                 | exact sanitized per-subject identities/checksums                               |
| `matrices/gates.md`                           | executed/inherited/not-tested gate ledger                                      |
| `matrices/no-live-no-publication.md`          | provider/research/publication and privacy assertions                           |
| `cleanup.txt`                                 | exact isolated resource teardown and free-port checks                          |
| `manifest.sha256`                             | payload hashes, excluding itself and the external ZIP checksum                 |

The historical `R7H-20261108-01` archive and R7H.1 correction archive remain separate. No raw
credentials, real data, external-provider payload or disallowed reference content belongs in this
archive.

The rerun stopped `NEEDS FIX` after the mandatory full backend gate found the operational
Alembic-head mismatch. Consequently there is no browser log, browser JSON or screenshot set for
this rerun, and the evidence index makes no such claim.
