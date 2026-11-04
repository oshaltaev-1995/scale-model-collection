# R7G.2 evidence index

**Run:** `R7G2-20261104-01`

**Exact correction base:** `2a7e73b5bb44f085cad9c50c8779e8b4e61f084c`

**Committed RED:** `9ad5bbc81bac9b4e729399b3879cdbb7a744dd2f`

**Implementation:** `942d1698273a5d32b3d6b5643d47b79a4fdba453`

**Final tested application/schema:** `dec5f842427d5f50a53c3591a269d9690006ee4e`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7G.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7G2-20261104-01/`;
- ZIP: `artifacts/renovation-2026/R7G2-20261104-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7G2-20261104-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The ZIP checksum remains outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                                                                             | Meaning                                                         |
| ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------- |
| `commands.tsv`                                                                                   | sanitized command/exit/gate ledger                              |
| `logs/expanded-red-r7g2.log`                                                                     | exact committed RED: `34 failed`                                |
| `logs/garage-post-copy-red.log`                                                                  | real old Garage copy/delete race RED                            |
| `logs/r7g-r7g1-r7g2-focused-final.log`                                                           | final focused `72 passed`, one explicit S3 opt-in skip          |
| `logs/garage-effect-fence-final.log`                                                             | real Garage plus deterministic post-copy safety `2 passed`      |
| `logs/r7-cumulative-final.log`                                                                   | cumulative R7B–R7G.2 `355 passed`                               |
| `logs/manual-public-quick-campaign-final.log`                                                    | affected media/publication `86 passed`                          |
| `logs/backend-full-final.log`                                                                    | full backend `2246 passed, 2 skipped`                           |
| `logs/backend-ruff-*-final.log`, `logs/backend-mypy-final.log`                                   | backend static gates                                            |
| `logs/alembic-*-final.log`                                                                       | fresh/predecessor/round-trip/drift and data-bearing refusal     |
| `logs/frontend-test-final.log`                                                                   | full Angular `786/786`                                          |
| `logs/frontend-lint-final.log`, `logs/frontend-format-final.log`, `logs/frontend-i18n-final.log` | lint, actual Prettier and RU/EN parity                          |
| `logs/frontend-build-web-final.log`, `logs/frontend-build-native-final.log`                      | optimized localized builds                                      |
| `logs/storage-cleanup-exact-final.log`                                                           | isolated bucket exact-key-hash inventory and zero result        |
| `logs/documentation-final.log`, `logs/cumulative-diff-final.log`                                 | documentation/security/diff gates                               |
| `matrices/findings.md`                                                                           | independent finding → correction → regression map               |
| `matrices/authority-effects.md`                                                                  | Owner/grant/worker/product-effect boundary                      |
| `matrices/time-storage.md`                                                                       | PostgreSQL time and provider effect contract                    |
| `matrices/migration.md`                                                                          | `0076` policy and migration gates                               |
| `matrices/gates.md`                                                                              | executed gate summary                                           |
| `matrices/not-tested.md`                                                                         | explicit stop and untested boundaries                           |
| `patches/*.patch`                                                                                | exact base/test/implementation/final documentation patches      |
| `documentation/*.md`                                                                             | final tracked package/report/contract/status snapshots          |
| `git-state.txt`                                                                                  | lineage, remote equality, divergence and clean tracked worktree |
| `cleanup.txt`                                                                                    | zero DB/storage residual and isolated-stack teardown proof      |
| `manifest.sha256`                                                                                | SHA-256 for every ZIP payload file except itself                |

No screenshots exist because R7G.2 changes no frontend behavior or rendered output. The mechanical
frontend commit only makes the three inherited files pass the existing formatter.

The archive contains no credential, raw object key, signed URL, private data, protected evidence,
raw provider/worker payload or session token. Production remains unchanged and
`NOT TESTED / NOT DEPLOYED`. R7H has not started.
