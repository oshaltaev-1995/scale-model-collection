# R7G evidence index

**Run:** `R7G-20261103-01`

**Exact base:** `d0f1a6ddc99753b1821c27969070bc7735a5372b`

**Committed RED:** `d057f092d1c98fd00a866cfcf9b5e7c87d759274`

**Implementation:** `5ddae7f028b9cb33390b64aa8243caf4ad30a835`

**Final tested source:** `0f34f39376152ddb05af53086ed29c793d78a36a`

**Final documentation SHA:** recorded externally in `git-state.txt` and the final handoff.

**Status:** `R7G LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

> **Later independent verdict:** `NEEDS FIX`. This index remains the immutable local-evidence map;
> accepted correction evidence is separate in [`R7G1-evidence-index.md`](R7G1-evidence-index.md).

## Local artifacts

- evidence root: `artifacts/renovation-2026/R7G-20261103-01/`;
- ZIP: `artifacts/renovation-2026/R7G-20261103-01-evidence.zip`;
- external checksum: `artifacts/renovation-2026/R7G-20261103-01-evidence.zip.sha256`;
- payload manifest inside the directory/ZIP: `manifest.sha256`.

The ZIP checksum is intentionally outside the ZIP to avoid a circular hash.

## Evidence inventory

| Path                                                                      | Meaning                                                      |
| ------------------------------------------------------------------------- | ------------------------------------------------------------ |
| `commands.tsv`                                                            | sanitized command/exit/gate ledger                           |
| `logs/red-d057f09-r7g-contract.log`                                       | exact committed RED: `7 failed`                              |
| `logs/backend-focused-r7g-tested-sha.log`                                 | final focused `20 passed`                                    |
| `logs/backend-r7b-r7g-final.log`                                          | cumulative `295 passed`                                      |
| `logs/backend-regressions.log`                                            | manual/public/Quick Publish/campaign `67 passed`             |
| `logs/backend-full.log`                                                   | honest first full failure: stale smoke-head constants        |
| `logs/backend-full-final.log`                                             | final full backend `2186 passed, 2 skipped`                  |
| `logs/backend-ruff-final.log`, `logs/backend-mypy.log`                    | backend static gates                                         |
| `logs/alembic-fresh-upgrade.log`                                          | fresh complete migration chain through `0076`                |
| `logs/alembic-head-current-roundtrip-drift.log`                           | sole/current head, empty round-trip and no drift             |
| `logs/frontend-test-full.log`                                             | unchanged frontend full `786/786`                            |
| `logs/frontend-lint.log`, `logs/frontend-i18n.log`                        | lint and RU/EN parity                                        |
| `logs/frontend-format.log`                                                | inherited three-file Prettier limitation                     |
| `logs/frontend-build-web.log`, `logs/frontend-build-native.log`           | optimized localized builds                                   |
| `examples/manifest.sanitized.json`                                        | strict canonical manifest example with synthetic IDs/digests |
| `examples/dry-run-plan-a.sanitized.json`, `dry-run-plan-b.sanitized.json` | byte-identical deterministic plan copies                     |
| `matrices/zero-effect-ledger.md`                                          | DB/storage/provider dry-run effects                          |
| `matrices/failure-injection.md`                                           | retry/crash/cancel/attempt/lease matrix                      |
| `matrices/cleanup-rollback-residuals.md`                                  | exact target outcomes and residual policy                    |
| `matrices/authority.md`                                                   | actor/operation/product-effect boundary                      |
| `matrices/processor-compatibility.md`                                     | explicit fail-closed compatibility boundary                  |
| `matrices/schema-rollback.md`                                             | empty and data-bearing rollback policy                       |
| `matrices/gates.md`                                                       | executed/inherited gate summary                              |
| `matrices/not-tested.md`                                                  | explicit stop and untested boundaries                        |
| `patches/*.patch`                                                         | exact base/RED/implementation/tested/docs diffs              |
| `documentation/*.md`                                                      | final tracked package/report/contract/status snapshots       |
| `git-state.txt`                                                           | lineage, remote equality, divergence and clean worktree      |
| `cleanup.txt`                                                             | exact isolated project/database teardown and free-port proof |

There are no screenshots: R7G changed no frontend file and added no UI. Browser/accessibility
evidence is therefore not manufactured for an internal operator/worker package.

The evidence archive excludes test credentials, raw protected object references, signed URLs,
private data, raw prompts/evidence and provider receipts. Hashed/synthetic identifiers are used in
the examples and matrices.

Production remains unchanged and `NOT TESTED / NOT DEPLOYED`. R7H has not started.
