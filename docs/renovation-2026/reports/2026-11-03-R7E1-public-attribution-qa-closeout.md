# R7E.1 public attribution projection and QA completeness — run report

**Run date:** 2026-11-03

**Verdict:** **R7E.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7e1`

**Exact base:** `11c2efc3d01ce8821eed4c6687d6d82eec2cf6c6`

**RED commit:** `05b9ce511e413cfb7e8c45da0f1809ea770610ad`

**Tested application commit:** `ccfd22aff52ae807f1b9388087706b600ce947f9`

**Alembic:** sole/current `20261103_0075`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Preflight and historical correction

The package was branched from the exact requested R7E documentation SHA with a clean tracked
worktree and local/upstream/remote equality. The accepted R7D ancestry and tested R7E implementation
were retained linearly. Published migrations `0072`–`0074` were not modified.

Historical R7E local `PASS` remains recorded. Independent review subsequently assigned `NEEDS FIX`
because required CC BY credit was dropped at R7C registration, a partial factual rubric could pass,
application completion relied on the SQL trigger for exact attempt/result binding, and the source
checksum was documented more broadly than implemented. R7E.1 is the separate bounded correction.

## 2. RED evidence

Commit `05b9ce5...` captures behavior-level failures on the exact base:

- CC BY and mixed rights packets register media with lost public attribution;
- one `identity_consistent/pass` finding incorrectly yields an aggregate pass;
- application completion can reach validation with a result from another attempt;
- source checksum does not change across the missing lineage fields.

The retained raw runs ended with `3 failed` unit and `2 failed` integration tests. Both exits were
nonzero for the expected contract reasons.

## 3. Implemented correction

Implementation `ccfd22a...` adds:

- one exact, normalized `r7-public-attribution-v1` projection over current eligible rights rows;
- `r7c-registration-v2` durable projection evidence and exact CatalogueMedia propagation;
- preflight plus locked-commit currentness validation, exact replay and committed-resource checks;
- `r7-factual-visual-qa-v2` with four mandatory passing findings and two explicit blockers;
- application-level locked exact attempt/result binding and result identity in transition replay;
- `r7-source-reference-checksum-v2`, binding job/subject/key/version and original/canonical source
  identity as well as the prior source/policy/retention fields;
- additive migration `20261103_0075` with v2 operation constraints and SQL rubric/transition parity.

No frontend, participant API, provider call, legal resolver, R7F workflow or automatic product
effect was introduced. Manual CatalogueMedia entry remains independent.

## 4. Attribution and registration proof

Integration coverage proves:

- one CC BY reference becomes exact `true + public credit`;
- multiple credits preserve packet order and exact deduplication with the
  U+0020/U+00B7/U+0020 delimiter sequence;
- mixed PD/CC0/CC BY exposes only CC BY credit;
- PD-only and CC0-only remain `false/null`;
- empty/control-bearing/overlong, stale, superseded and tampered projection fails closed;
- restart checkpoints, replay and concurrent identical commands converge;
- locked supersession creates no CatalogueMedia or residual object;
- the ordinary worker preserves attribution;
- public projection exposes only approved credit and no raw source evidence/storage key;
- existing publication-rights checks still reject required credit when the exact credit is absent;
- the R7 candidate remains inactive and manual upload behavior is unchanged.

## 5. QA, lineage and database proof

Coverage rejects missing, duplicate and negative mandatory findings, unknown codes and blocking
findings reported as pass. A complete four-finding rubric passes; blockers derive fail or
needs-review. The deterministic stub remains test-only, and role tests retain denial for unsupported
actors.

`complete_attempt()` now rejects a result whose attempt differs even inside the same job/packet,
before transition. Technical and factual evidence must bind the same result and packet. Direct SQL
cannot insert a v2 incomplete rubric or complete an attempt from it.

The source checksum tests cover cross-job, cross-subject, cross-key and original-versus-canonical
identity. Historical schema-v1 source evidence and registration-v1 operations remain preserved but
fail closed for new actions. The database enforces structural and transition invariants; Python is
the canonical cryptographic recomputation boundary.

## 6. Final gates and honest non-passing attempt

| Command group                    | Result                                                              |
| -------------------------------- | ------------------------------------------------------------------- |
| focused R7E.1 unit               | `35 passed`                                                         |
| exact new R7C attribution matrix | `6 passed`                                                          |
| isolated R7E integration rerun   | `8 passed in 7.30s`                                                 |
| full unit inventory              | `1433 passed in 6.77s`                                              |
| full integration inventory       | `700 passed, 2 skipped in 961.57s`                                  |
| full backend total               | `2133 passed, 2 skipped`                                            |
| R7 migration regression          | `2 passed in 12.40s`                                                |
| Ruff check/format                | passed; `516 files already formatted`                               |
| mypy                             | passed; `187` source files                                          |
| migration                        | fresh full chain, round-trip, sole head/current and no drift passed |

Before the final inventories, a cumulative R7B–R7E.1 run produced `239 passed, 3 failed in
134.27s`: three late R7E worker-claim assertions returned false. This result is retained in the
archive and not counted as a pass. The affected file then passed `8/8`, followed by one complete
integration inventory of every integration file with `700 passed, 2 skipped`. No failure was
deleted or relabelled.

The two declared skips are the existing mail opt-in cases guarded by `SMC_RUN_MAIL_TESTS=1`. Two
existing `HTTP_422` deprecation warnings are retained. Alembic no-drift retains its two existing
SQLAlchemy introspection warnings for `dialect_options`/`not_valid`.

Frontend/browser evidence is not applicable because the package changes no frontend, public route
or UI. No screenshot set was manufactured.

## 7. Cleanup and evidence

The evidence directory is
`artifacts/renovation-2026/R7E1-20261103-01/`. It retains RED/final JUnit, command ledger,
migration/static-analysis results, Git patches, changed-file inventory, exact cleanup proof and a
payload SHA-256 manifest. The ZIP is created only after the final documentation commit; its
external SHA-256 is recorded in the final handoff.

Before teardown, exact counts showed zero rows in all 20 R7 tables plus
`catalogue_media`, `catalogue_media_derivatives` and `background_jobs`; Garage reported `0 B / 0
objects`. Exact Compose project `smc-r7e1` then removed its two containers, network and two volumes.
Ports `55440` and `13910` are free, and the post-teardown exact resource filters return no package
containers, volumes or network. No unrelated Docker resource was stopped or removed.

## 8. Residual limits and stop

- engineering rights validation is not qualified legal advice;
- qualified legal resolution and broader licence/provider terms remain blocked questions;
- no live research/provider/model call or controlled pilot occurred;
- no production fact, credential, database, storage object or migration was tested;
- R7F recommendation/Owner workflow, R7G recovery, R7H pilot, R7I cumulative acceptance and R8
  remain unstarted and unauthorized.

Independent R7E.1 acceptance is pending.

**R7E.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
