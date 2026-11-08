# R7G.4 evidence index

**Run:** `R7G4-20261108-01`

**Exact R7G.3 documentation base:**
`a61b785fd8eda1e7a32d0d32383706a31401686c`

**Inherited R7G.3 tested application/source:**
`5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Committed RED:** `e4ff8f3b72516606654819ad89f447024df5542a`

**Implementation / final tested application and tests:**
`02851417cfbd2a34393a369293bdb16b5320b8f7`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7G.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7G4-20261108-01/`;
- ZIP: `artifacts/renovation-2026/R7G4-20261108-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7G4-20261108-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The ZIP checksum stays outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                                             | Meaning                                                                 |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `commands.tsv`                                                   | sanitized command/exit/gate ledger, including nonfinal harness findings |
| `logs/red-r7g4-retention.log`                                    | committed real-PostgreSQL RED and rollback trace                        |
| `logs/green-r7g4-retention.log`                                  | combined final direct prune/delete/startup contract                     |
| `logs/green-direct-prune.log`                                    | ordinary deletion, R7 retention, replay and repeat-prune evidence       |
| `logs/green-worker-startup.log`                                  | actual bounded `Worker.run_forever()` startup/poll/stop trace           |
| `logs/green-direct-delete.log`                                   | unchanged trigger/FK direct-delete rejection                            |
| `logs/worker-maintenance-final.log`                              | affected worker queue/maintenance suite                                 |
| `logs/r7g-through-r7g4-focused-final.log`                        | focused corrected R7G-series suite                                      |
| `logs/r7-cumulative-final-ordered.log`                           | cumulative R7B–R7G.4 suite                                              |
| `logs/manual-public-quick-campaign-final.log`                    | affected media/publication compatibility                                |
| `logs/backend-full-final.log`                                    | complete backend suite                                                  |
| `logs/backend-ruff-final.log`, `logs/backend-mypy-final.log`     | static backend gates                                                    |
| `logs/alembic-head-current-drift.log`                            | unchanged sole/current `0076` and no drift                              |
| `logs/docs-links-final.log`, `logs/docs-prettier-final.log`      | final documentation link and format checks                              |
| `logs/secret-hygiene-final.log`, `logs/git-diff-check-final.log` | tracked-tree hygiene and whitespace checks                              |
| `logs/scope-schema-frontend-inheritance.log`                     | empty frontend/migration/dependency diff and migration hash parity      |
| `logs/database-residual-check.log`                               | package database inventory before exact isolated teardown               |
| `logs/stack-cleanup.log`, `logs/resource-verification.log`       | isolated resource removal and free-port proof                           |
| `matrices/finding-correction-regression.md`                      | independent finding → correction → regression map                       |
| `matrices/retention-policy.md`                                   | ordinary versus R7 durable retention boundary                           |
| `matrices/gates.md`                                              | final executed/inherited gate ledger                                    |
| `matrices/not-tested.md`                                         | explicit stop and untested boundaries                                   |
| `patches/*.patch`                                                | exact RED, implementation and documentation patches                     |
| `documentation/*.md`                                             | final package/report/contract/status snapshots                          |
| `git-state.txt`                                                  | exact lineage, remote equality, divergence and clean tracked worktree   |
| `cleanup.txt`                                                    | exact isolated fixture/stack teardown result                            |
| `manifest.sha256`                                                | SHA-256 for every ZIP payload except the manifest itself                |

No screenshots exist because R7G.4 changes no frontend behavior or rendered output. The archive
contains no credentials, production/private data, real storage keys, signed URLs, protected
evidence payloads or session tokens. Production remains unchanged and
`NOT TESTED / NOT DEPLOYED`. R7H has not started.
