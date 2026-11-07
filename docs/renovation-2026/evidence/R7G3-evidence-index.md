# R7G.3 evidence index

**Run:** `R7G3-20261107-01`

**Exact correction base:** `56d1e7127103a7b335d399868e41dbb3a7e2e41f`

**Committed RED:** `2c8b57b4c8cd96fc2f58de355af169a21cbcd0f4`

**Implementation:** `403be669ab28fd23127a6153ae248608aec4ec38`

**Final tested application/schema/tests:** `5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7G.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7G3-20261107-01/`;
- ZIP: `artifacts/renovation-2026/R7G3-20261107-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7G3-20261107-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The ZIP checksum remains outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                                             | Meaning                                                               |
| ---------------------------------------------------------------- | --------------------------------------------------------------------- |
| `commands.tsv`                                                   | sanitized command/exit/gate ledger, including nonfinal failures       |
| `logs/red-r7g3-closeout-final.log`                               | committed RED: `22 failed, 10 passed`                                 |
| `logs/r7g-through-r7g3-focused-final.log`                        | focused `119 passed`, one explicit S3 opt-in skip                     |
| `logs/postgresql-two-session-trace-final.log`                    | deterministic A-first/B-first/expiry ordering markers                 |
| `logs/garage-fail-closed-final.log`                              | real Garage fail-closed behavior                                      |
| `logs/s3-version-contract-final.log`                             | Enabled/Suspended/Disabled/null/old/new/concurrent contract           |
| `logs/r7-cumulative-final.log`                                   | cumulative R7B–R7G.3 `398 passed`, four opt-in skips                  |
| `logs/manual-public-quick-campaign-final.log`                    | affected publication/manual compatibility `86 passed`                 |
| `logs/backend-full-final.log`                                    | full backend `2275 passed, 20 skipped`                                |
| `logs/backend-ruff-*-final.log`, `logs/backend-mypy-final.log`   | backend static gates                                                  |
| `logs/alembic-*-final.log`                                       | fresh/predecessor/round-trip/current/head/drift/data-bearing evidence |
| `logs/frontend-*-final.log`                                      | Angular, lint, Prettier, i18n and optimized web/native builds         |
| `logs/storage-cleanup-exact-final.log`                           | isolated exact-key-hash inventory and zero result                     |
| `logs/documentation-final.log`, `logs/cumulative-diff-final.log` | documentation/security/diff gates                                     |
| `matrices/findings.md`                                           | independent finding → correction → regression map                     |
| `matrices/authority-lock-order.md`                               | lock order and linearization outcomes                                 |
| `matrices/original-manifest.md`                                  | full-manifest versus selected-effect contract                         |
| `matrices/result-set.md`                                         | exact deferred linkage and forgery coverage                           |
| `matrices/storage.md`                                            | provider/versioning/postcondition outcomes                            |
| `matrices/migration.md`                                          | amended-0076 decision and gates                                       |
| `matrices/gates.md`                                              | final executed gate summary                                           |
| `matrices/not-tested.md`                                         | explicit stop and untested boundaries                                 |
| `patches/*.patch`                                                | exact RED, implementation, compatibility and documentation patches    |
| `documentation/*.md`                                             | final package/report/contract/status snapshots                        |
| `git-state.txt`                                                  | lineage, remote equality, divergence and clean tracked worktree       |
| `cleanup.txt`                                                    | zero DB/storage residual and isolated-stack teardown proof            |
| `manifest.sha256`                                                | SHA-256 for every ZIP payload file except itself                      |

No screenshots exist because R7G.3 changes no frontend behavior or rendered output. The archive
contains no credential, raw object key, signed URL, private data, protected evidence, raw provider
payload or session token. Production remains unchanged and `NOT TESTED / NOT DEPLOYED`. R7H has
not started.
