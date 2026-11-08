# R7H controlled non-production pilot evidence index

**Run:** `R7H-20261108-01`

**Accepted base:** `b394073ba05f4eabc859e1169877312066467607`

**Inherited accepted application/tests:** `02851417cfbd2a34393a369293bdb16b5320b8f7`

**Committed pilot harness/reproduction:** `b690720cc5e9c4bd0679b56809847778f0ce7ad9`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7H NEEDS FIX`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7H-20261108-01/`;
- ZIP: `artifacts/renovation-2026/R7H-20261108-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7H-20261108-01-evidence.zip.sha256`;
- payload manifest: `manifest.sha256` inside the directory/ZIP.

The external ZIP checksum stays outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                           | Meaning                                                       |
| ---------------------------------------------- | ------------------------------------------------------------- |
| `ledger/pilot-ledger.json`                     | exact sanitized per-instance pilot ledger                     |
| `logs/p2-required-success-red.log`             | committed normal-service P2 required-success RED              |
| `logs/p2-blocker-final.log`                    | independent fail-closed service/DB/postcondition proof        |
| `logs/p2-harness-setup-nonfinal.log`           | retained nonfinal harness-only ordering defect                |
| `logs/harness-ruff.log`                        | test harness format/lint gate                                 |
| `logs/alembic-upgrade.log`                     | isolated fresh migration to `0076`                            |
| `logs/alembic-current-head-drift.log`          | sole/current head and no-drift proof                          |
| `logs/database-residual-before-cleanup.log`    | zero package rows after exact fixture teardown                |
| `logs/storage-inventory-before-cleanup.log`    | zero Garage objects/bytes                                     |
| `logs/stack-start.log`, `logs/stack-state.log` | isolated namespace and health                                 |
| `matrices/contract-conflict.md`                | domain/pilot contract versus Python/PostgreSQL blocker        |
| `matrices/case-disposition.md`                 | P1–P8 executed/stopped accounting                             |
| `matrices/gates.md`                            | executed, inherited and not-run gates                         |
| `matrices/not-tested.md`                       | explicit residual boundaries                                  |
| `commands.tsv`                                 | sanitized command/exit ledger                                 |
| `patches/*.patch`                              | exact test and documentation diffs                            |
| `documentation/*.md`                           | final package/report/ledger/status snapshots                  |
| `git-state.txt`                                | exact lineage, remote equality, divergence and worktree state |
| `cleanup.txt`                                  | exact isolated resource teardown and free-port proof          |
| `manifest.sha256`                              | SHA-256 for every ZIP payload except the manifest itself      |

No screenshot exists: the mandatory P2 blocker occurs before handoff, candidate registration and
any Owner/Reviewer UI state. No frontend or rendered output changed, and a fabricated screenshot
would not establish the missing backend/schema capability.

The archive excludes credentials, production/private data, real storage keys, signed URLs,
disallowed reference content and live provider/research material. Production remains unchanged
and `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
