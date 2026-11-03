# R7G.1 evidence index

**Run:** `R7G1-20261103-01`

**Exact correction base:** `de0ed8835afecfd93effc9f69ee229dc131b5a1c`

**Committed RED:** `e033ace3915337f27ec1008edd13418664bfcfd1`

**Final application/schema revision:** `bae5a99588f164b7a96770a74b8db44e96decd69`

**Final tested source:** `c2520df1d95274cc4b3f330c32312183caf6d7a8`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7G.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7G1-20261103-01/`;
- ZIP: `artifacts/renovation-2026/R7G1-20261103-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7G1-20261103-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The ZIP checksum remains outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                                            | Meaning                                                    |
| --------------------------------------------------------------- | ---------------------------------------------------------- |
| `commands.tsv`                                                  | sanitized command/exit/gate ledger                         |
| `logs/red-final-e033ace.log`                                    | exact committed RED: `22 failed, 1 passed`                 |
| `logs/green-r7g-r7g1-combined-final.log`                        | final focused `36 passed`                                  |
| `logs/backend-r7b-r7g1-cumulative.log`                          | honest initial cumulative failure: `6 failed, 312 passed`  |
| `logs/green-cumulative-six-corrections.log`                     | exact six compatibility corrections pass                   |
| `logs/backend-r7b-r7g1-cumulative-final.log`                    | cumulative `318 passed`                                    |
| `logs/backend-media-public-quick-campaign-regressions.log`      | affected media/publication `67 passed`                     |
| `logs/backend-full.log`                                         | full backend `2209 passed, 2 skipped`                      |
| `logs/backend-ruff-final.log`, `logs/backend-mypy-final.log`    | backend static gates                                       |
| `logs/green-r7g1-real-garage-version-fence-final.log`           | real Garage conditional-byte fence                         |
| `logs/migration-final-matrix.log`                               | migration matrix `8 passed`                                |
| `logs/migration-data-bearing-shapes-final.log`                  | active/terminal/resumed downgrade refusal `3 passed`       |
| `logs/migration-schema-parity-correction.log`                   | sole/current/no-drift proof                                |
| `logs/frontend-test-full.log`                                   | unchanged frontend full `786/786`                          |
| `logs/frontend-lint-i18n.log`, `logs/frontend-format.log`       | lint, RU/EN parity and Prettier                            |
| `logs/frontend-build-web.log`, `logs/frontend-build-native.log` | optimized localized builds                                 |
| `matrices/findings.md`                                          | finding → correction → regression map                      |
| `matrices/authority-effects.md`                                 | actor and product-effect boundary                          |
| `matrices/storage-fence.md`                                     | Garage capability and exact effect boundary                |
| `matrices/migration-downgrade.md`                               | intrinsic migration versus operational preflight           |
| `matrices/gates.md`                                             | executed gate summary                                      |
| `matrices/not-tested.md`                                        | explicit stop and untested boundaries                      |
| `patches/*.patch`                                               | exact base/RED/tested/documentation diffs                  |
| `documentation/*.md`                                            | final tracked package/report/contract/status snapshots     |
| `git-state.txt`                                                 | lineage, remote equality, divergence and clean worktree    |
| `cleanup.txt`                                                   | exact synthetic residual and isolated-stack teardown proof |

No screenshots exist because R7G.1 has an empty frontend diff and no UI. The evidence archive
contains no test credential, raw protected object reference, signed URL, private data, raw
prompt/evidence or provider receipt.

Production remains unchanged and `NOT TESTED / NOT DEPLOYED`. R7H has not started.
