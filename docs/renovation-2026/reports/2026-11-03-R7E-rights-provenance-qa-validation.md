# R7E rights, provenance and QA validation — run report

**Run date:** 2026-11-03

**Verdict:** **R7E LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7e`

**Accepted base:** `1bd739a89d6f394cb4c27fb413f983ebd9174e03`

**RED commit:** `8664269dce354fe3e3c21df5378bef521fb346ed`

**Implementation/tested commit:** `967f80e` (full SHA in external evidence metadata)

**Alembic:** sole/current `20261103_0074`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

> **Historical acceptance note (2026-11-03):** this run report preserves R7E's original local
> `PASS`. Independent review later assigned `NEEDS FIX` for public-attribution propagation,
> factual-rubric completeness, application attempt/result lineage and source-checksum scope. The
> bounded R7E.1 package records the correction and does not erase these local results.

## 1. Implemented

- Canonical versioned source references with credential-safe URL normalization, retained-asset
  permission binding, immutable checksum and one linear successor.
- Canonical Owner-recorded rights versions under `r7-rights-policy-v1`.
- Fail-closed PD/CC0/complete CC BY allowlist and durable ambiguous-case blockers.
- Immutable protected legal-review queue with no qualified resolver or mutation path.
- Shared exact R7D export/R7C registration eligibility.
- Exact sealed-packet media constraints at ingress and QA.
- Bounded technical raster QA and protected factual/visual evidence.
- Exact attempt-completion gate and current-QA requirement.
- Versioned domain-separated R7 receipt signing.
- Additive migration `20261103_0074`, direct-SQL transition parity and updated operator-smoke head.

No participant route/frontend, provider/research/model call, legal resolution, Reviewer
recommendation, Owner product decision, automatic registration or publication was added.

## 2. RED and corrective evidence

The committed RED contract at `8664269...` demonstrated the missing module and that a legacy
`allowed` string could still reach R7D dispatch. Raw RED logs and nonzero exits are retained.

During final inventory:

- a root-working-directory unit attempt loaded conflicting local secret sources
  (`1322 passed, 101 failed`); the correct backend working directory reduced this to migration
  head updates and an explicit test DB setting;
- the first integration inventory found one old `0073` head expectation
  (`91 passed, 1 failed`); all equivalent expectations were updated;
- repeating that same chunk without resetting the package DB accumulated synthetic registration
  rate events and returned 429. The explicitly isolated `smc_r7e_test` database was recreated,
  freshly upgraded, and the complete inventory then passed once without overlap.

These attempts remain non-passing evidence and are not counted as gates.

## 3. Final verification

| Check                                     | Result                                                                     |
| ----------------------------------------- | -------------------------------------------------------------------------- |
| focused R7 unit                           | `76 passed`                                                                |
| focused R7B integration                   | `91 passed in 60.03s`                                                      |
| R7 migration regression                   | `2 passed in 12.36s`                                                       |
| R7C/R7D/R7E with PostgreSQL + real Garage | `56 passed in 61.52s`                                                      |
| manual upload parity                      | `1 passed in 1.69s`                                                        |
| full unit inventory                       | `1423 passed in 7.21s`                                                     |
| full integration inventory                | `693 passed, 2 skipped` across all 128 files                               |
| complete backend                          | `2116 passed, 2 skipped`                                                   |
| Ruff format/check                         | `514 files already formatted`; all checks passed                           |
| mypy                                      | no issues in `187` source files                                            |
| Alembic                                   | fresh chain, `0073→0074`, downgrade/re-upgrade, one head/current, no drift |

The two declared skips are mail-provider tests guarded by `SMC_RUN_MAIL_TESTS=1`. S3 tests were
enabled against package-owned Garage. No live provider or external research/generation endpoint was
called.

## 4. Security and authority proof

Tests deny wrong Owner, disabled Owner, Reviewer and bounded-service evidence writes; ordinary
users cannot read the legal queue. Database triggers reject wrong actor-family QA, incomplete
legacy rights dispatch and QA completion bypass. The fixed worker can record only exact QA evidence;
it cannot approve/select/decide suitability/publish. R7C remains product-effect free.

Protected legal projections contain only opaque case identity, state, policy and bounded issue
codes. Provider bundles/public DTOs receive no raw evidence, credential-bearing URL, private media
ID, storage key, token, legal detail or receipt key.

## 5. Migration and compatibility

The migration preserves all existing rows, adds no permissive backfill and leaves historical
incomplete rows ineligible. Fresh upgrade and round-trip preserve the accepted chain. Schema drift
check reports no new operations; its two existing SQLAlchemy introspection warnings about
`dialect_options` and `not_valid` are retained honestly.

Manual CatalogueMedia entry remains available without factory/R7 and retains ordinary
Owner-controlled downstream gates. Public Catalogue DTOs and frontend are unchanged.

## 6. Cleanup and residuals

Final exact database counts are zero for R7 jobs/results/legal cases/QA, background jobs and
CatalogueMedia. Garage reports `0 objects`. The isolated stack is stopped and volumes removed in
closeout; port/resource proof is retained in the archive.

Unresolved qualified questions:

- legal acceptance of licences/transformations beyond the v1 engineering allowlist;
- approved qualified-legal identity, assignment, immutable resolution and retention;
- provider terms and evidence retention;
- live factual/model evidence and controlled pilot subjects.

Those questions block only affected operations. They do not turn engineering validation into legal
advice and do not authorize R7F or later work.

## 7. Stop

Independent R7E acceptance is pending. R7F, live-provider work, pilot, R7G–R7I, R8, accumulated
candidate, release and deployment have not started.

**R7E LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**
