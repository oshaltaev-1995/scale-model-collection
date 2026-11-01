# R7B.2 durable audit, replay, grant and transition-parity closeout — run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Local verdict:** `R7B.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b2`

**Base:** `88900daf5a98659bb92046bb6e2a6d8a68f01c54`

**Inherited application/tests:** `82d462900e6ca07334cfacd769bfd4e6f95309dc`

**RED commit:** `ae3617d`

**Tested implementation:** `55946db978be6eca815edcfdb64c3ac7d0af485d`

**Final documentation SHA:** reported in the handoff because this report cannot contain the commit
that first contains itself

**Alembic:** sole/current `20261101_0072`; no drift

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Starting state and independent disposition

Preflight verified the exact R7B.1 final SHA, clean tracked worktree, ancestry and local/upstream/
remote equality before branching. Independent review's controlling dispositions are `R7B NEEDS
FIX` and `R7B.1 NEEDS FIX`; their successful local evidence remains historical and is not promoted
to acceptance.

Read-only environment inspection found no shared/non-ephemeral consumer of old unreleased migration
`0072`. Production was not read. Only package-owned disposable PostgreSQL received the corrected
schema; Garage, provider and image tooling were never started.

## 2. Implementation result

Implementation commit `55946db…` makes the database the owner of accepted transition receipts,
adds durable historical replay, exact actor/authority parity, child/job grant and parent-state
enforcement, fixed correction/cancellation locking and an ordinary-delete fence across the complete
R7 graph.

Repository replay is authorized before receipt lookup. A matching historical request returns the
unchanged current resource plus the immutable old receipt and `replayed=true`; changed command
facts conflict. A new transition flushes once and reads the trigger-created receipt. Direct SQL is
subject to the same edge, outcome, audit, grant, parent-state and deletion guarantees.

No R7C executor, endpoint/UI, provider/generation, raster/media/storage action, publication change,
dependency or lockfile change is present.

## 3. RED and final regression evidence

The committed RED baseline is intentionally preserved:

- unit actor/authority contract: `5 failed`;
- PostgreSQL/repository replay/audit/delete contract: `3 failed`.

These failures demonstrate mixed actor meaning, lack of a typed historical result, missing
DB-created audit and deletable durable job rows. The post-fix test set expands the same contract to
all required outcomes, grants, parent states, audit forgery/rollback, every durable table and both
concurrency orderings. To preserve complete pre-fix evidence, those final expanded regression files
were executed unchanged against exact base `88900daf…` in a detached disposable worktree with a
separate old-`0072` database: `17 failed, 3 passed in 8.24s`. The exact temporary database and
worktree were then removed.

Final focused gate: `64 passed in 27.33s`. It includes R7B.2 regressions, R7B.1 invariants, R7
foundation, migration round-trip and legacy Reviewer fence. The complete backend gate at the exact
tested implementation records `1941 passed, 16 skipped, 2 warnings in 757.02s`.

## 4. Audit/replay and concurrency results

- exact replay after a later transition retains current `running` state/version and returns the
  original `draft→ready` receipt without an additional audit;
- changed fingerprint, outcome, resource/job, edge, version, grant or correlation conflicts;
- inactive/wrong/unauthorized actors are denied before replay disclosure;
- a direct SQL transition creates one exact audit; forged or duplicate audit identity fails;
- a forced audit-key collision rolls back the resource transition;
- missing/short/wrong-edge/replaced/cleared terminal outcomes fail in SQL;
- all Python edges are exercised against every actor kind, with PostgreSQL mixed-pair negatives;
- child grant mismatch and forward work on cancel-requested/terminal parents fail;
- correction ceiling cannot exceed the job; packet/attempt lineage is rechecked under locks;
- concurrent duplicate consume creates one successor plus one replay;
- cancellation-first creates no successor; consume-first commits atomically before cancellation;
- each of 18 durable R7 tables has a delete trigger and rejects direct ordinary DELETE.

## 5. Migration evidence

The package keeps the sole Alembic revision `20261101_0072`. It is corrected in place because it is
unreleased, independently unaccepted, not deployed and has no shared/non-ephemeral consumer. No
`0073` exists. Evidence covers fresh application, `0071→0072`, downgrade to `0071`, re-upgrade,
`heads/current` and autogenerate drift. Final output is `20261101_0072 (head)` and `No new upgrade
operations detected.`

## 6. Gate ledger

| Gate                                | Result                                   | Evidence                               |
| ----------------------------------- | ---------------------------------------- | -------------------------------------- |
| committed RED unit                  | expected fail: `5 failed`                | `logs/001-red-unit.log`                |
| committed RED integration           | expected fail: `3 failed`                | `logs/002-red-integration.log`         |
| expanded exact-base RED             | expected fail: `17 failed, 3 passed`     | `logs/003-expanded-exact-base-red.log` |
| final focused R7/Reviewer/migration | `64 passed`                              | `logs/010-focused-final.log`           |
| full backend                        | `1941 passed, 16 skipped, 2 warnings`    | `logs/011-full-backend.log`            |
| Ruff format/lint                    | `398 files already formatted`; lint pass | `logs/012-static-schema-final.log`     |
| mypy                                | `182 source files`, no issues            | `logs/012-static-schema-final.log`     |
| head/current/drift                  | sole/current `0072`; no drift            | `logs/012-static-schema-final.log`     |
| Markdown links / Prettier / diff    | pass                                     | final documentation logs               |

The 16 skips require optional Mailpit or S3/destructive-safety switches. The two warnings are
inherited FastAPI/Starlette HTTP 422 deprecations. An earlier focused invocation retained in the
working log diagnosed an obsolete test cleanup expectation after the new durable-delete fence; the
test was corrected to assert the fence and the final gate passed. A later command with the database
switch omitted skipped PostgreSQL cases and is not counted as evidence.

## 7. Isolation, cleanup and evidence

The package uses Docker project `scale-model-collection-r7b2`, database `smc_r7b2_test`, PostgreSQL
port `55439`, its own volume/network and no Garage container/bucket. Before teardown, SQL proves
zero rows in every R7 table. Storage object count is zero by construction. Cleanup removes only the
exact package container, volume and network and verifies port `55439` is free. The unrelated exited
`kenneloperations` project is not touched.

Evidence directory:
`artifacts/renovation-2026/R7B2-20261101-01/`

Archive:
`artifacts/renovation-2026/R7B2-20261101-01.zip`

The detached archive checksum is recorded beside the ZIP and in the final handoff. `SHA256SUMS`
includes `FILE_INVENTORY.tsv` and excludes only itself; the detached archive checksum remains
outside the ZIP. Extraction verification checks every payload hash independently.

## 8. Remaining boundaries

- independent R7B.2 acceptance is pending;
- PostgreSQL delete triggers do not claim protection from schema-owner trigger removal or
  `TRUNCATE`; a distinct least-privilege runtime DB role is not yet proven;
- live provider, generation, raster/media/storage ingestion and candidate registration are not
  implemented or tested;
- frontend/browser/device, production configuration/data/migration and deployment are not tested;
- R7C, later R7 stages, pilot, accumulated candidate, R8, release and deployment remain unstarted.

## 9. Final disposition

`R7B.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
