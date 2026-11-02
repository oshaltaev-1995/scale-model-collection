# R7B.4 evidence index

**Package:** packet sealing, fresh authorization and non-disclosing replay closeout

**Base:** `888522b8808464a940ea678cd018dba4c45ebae5`

**RED:** `24638a1eec58a9cad106cfa6609e6804efb4c087`

**Functional implementation:** `261368b07e629c71e581c7c37105239dc36f2af9`

**Final formatted/tested application:** `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`

**Evidence root:** `artifacts/renovation-2026/R7B4-20261102-01/` (ignored)

## Required evidence groups

| Group                | Evidence                                                                                                                                                                     |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| preflight            | exact base/branch/upstream/remote/divergence, application ancestry, tracked worktree and unreleased-`0072` consumer audit                                                    |
| committed RED        | exact-base command, `10 failed / 1 passed`, RED patch and commit                                                                                                             |
| authorization/replay | two-session Owner revocation orderings, Reviewer freshness, missing/foreign parent and child, known receipt key, fresh create-job replay                                     |
| packet aggregate     | schema snapshot, canonical Python/PostgreSQL fingerprint match, attribution, seal lifecycle, late mutation and unsealed-consumer negatives                                   |
| rights/identity      | exact Owner decision authority matrix, unmodelled authority fail-closed cases and zero UUID DB/Python matrix                                                                 |
| concurrency          | repository parent-first traces plus raw child UPDATE `40P01` characterization and transaction-retry statement                                                                |
| migration            | fresh upgrade, `0071→0072`, downgrade/re-upgrade, sole head/current, autogenerate no drift and model/schema parity                                                           |
| gates                | focused `16`, cumulative `91`, focused R7/Reviewer/factory/migration `149`, full backend `2011 passed / 16 skipped`, Ruff, mypy and documentation checks with raw exit codes |
| scope proof          | changed-file inventory proving no frontend/API/dependency/lockfile/raster/media artifact changes and no provider/storage call                                                |
| cleanup              | exact zero-row/media/background-job check, no storage service/objects, package Compose teardown and free port                                                                |

The generated payload manifest hashes every included evidence file, including the inventory. The
archive checksum is detached to avoid a circular hash and is verified after extraction.

The invalid repository-root full-suite traceback is excluded because it repeated local `.env`
values; a sanitized command-context summary preserves that operator error. The controlling raw
full-suite log is the successful `backend/` invocation at the final application SHA.

Production is unchanged and `NOT TESTED` / `NOT DEPLOYED`. R7C has not started.
