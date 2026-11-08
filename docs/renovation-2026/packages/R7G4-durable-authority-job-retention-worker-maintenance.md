# R7G.4 — Durable authority-job retention and worker-maintenance closeout

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7g4`

**Exact R7G.3 documentation base:**
`a61b785fd8eda1e7a32d0d32383706a31401686c`

**Inherited R7G.3 tested application/source:**
`5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Committed R7G.4 RED:**
`e4ff8f3b72516606654819ad89f447024df5542a`

**Implementation and final tested application/tests:**
`02851417cfbd2a34393a369293bdb16b5320b8f7`

**Schema:** unchanged sole/current head `20261103_0076`

**Status:** `R7G.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## 1. Independent finding and bounded correction

R7G.3 recorded a historical local `PASS`, but independent review assigned `NEEDS FIX` after
source inspection found a delayed worker-maintenance collision. Its exact R7 cleanup/rollback
jobs deliberately retain a non-null `r7_authority_payload` and belong to the durable
grant/authorization/event/target/result graph. Migration `0076` correctly rejects deletion of
those rows through both an immutable-history trigger and a restrictive compensation-authorization
foreign key.

Generic `prune_operational_history()` nevertheless selected every old terminal job. When the
first R7 job crossed the ordinary 30-day `SUCCEEDED` or 90-day `DEAD` boundary, PostgreSQL rejected
the delete and rolled back the whole maintenance transaction. Because `Worker.run_forever()`
performs that prune before worker registration, startup stopped before polling. The heartbeat path
logged and continued but its complete maintenance transaction still rolled back.

R7G.4 changes only the two generic terminal-job predicates. Both now require
`BackgroundJob.r7_authority_payload IS NULL`. Ordinary retention remains unchanged; R7 durable
authority jobs are retained until a separately designed whole-graph archival/deletion policy
exists. The correction does not catch or ignore the database exception, suppress startup
maintenance, maintain a brittle job-kind list, weaken the trigger or weaken the foreign key.

## 2. RED-first and final PostgreSQL contract

The test-only RED commit builds complete sealed cleanup/rollback authority graphs through the
normal service path and terminalizes their exact background jobs through the ordinary queue
functions. It also creates old ordinary `SUCCEEDED`/`DEAD` controls and a recent terminal control.

On the unchanged R7G.3 application, direct pruning fails with
`R7 background authority history cannot be deleted`; the transaction rollback leaves both old
ordinary rows present. Actual `Worker.run_forever()` fails at startup before its explicit polling
boundary. A separate direct-delete test passes in RED because the existing immutable-history
protection is already correct.

With the correction:

- old ordinary `SUCCEEDED` and `DEAD` jobs are deleted under their unchanged retention periods;
- recent ordinary terminal work remains;
- old R7 `SUCCEEDED` and `DEAD` authority jobs remain byte-for-byte linked to their authority
  payload, grant, authorization, event, target and result identity;
- exact replay/inspection of the consumed operation remains valid;
- a second maintenance pass is healthy and idempotent;
- direct deletion of an R7 authority job remains rejected; and
- actual worker startup prunes ordinary history, registers, reaches polling and stops cleanly.

The package does not claim that these durable rows can never be archived. It establishes that the
generic operational-history policy does not own that lifecycle. Any future deletion requires one
separate audited policy for the complete authority/evidence graph.

## 3. Compatibility and schema boundary

The package makes no model, migration, dependency, API, frontend, translation or storage-adapter
change. Migration `20261103_0076`, its durable-delete trigger and compensation-authorization
foreign key remain unchanged. The application still preserves grant/session/Owner lock ordering,
commit-time authority, full-original-manifest validation, exact result/background identity,
attempt and cancellation boundaries, current product-effect fencing and exact-version storage
rules.

Manual Catalogue media, public projection, Quick Publish and campaign behavior retain their
independent paths. Reviewer remains read/recommend-only. R7 recovery continues to create no
automatic approval, selection, suitability or publication effect.

Frontend files are unchanged. The accepted R7G.3 Angular `786/786`, RU/EN `3849/3849`, lint,
genuine Prettier and optimized web/native build evidence is inherited from exact tested source
`5effca2...`; no screenshot would demonstrate this backend maintenance correction.

## 4. Acceptance boundary

Evidence is indexed in
[`R7G4-evidence-index.md`](../evidence/R7G4-evidence-index.md) and the run report. It includes the
committed RED, direct-prune/worker-startup/direct-delete traces, focused and cumulative R7 gates,
full backend, static checks, unchanged migration proof and exact isolated-stack cleanup.

Independent R7G.4 acceptance remains pending. Production is unchanged and
`NOT TESTED / NOT DEPLOYED`. R7H, R7I and R8 have not started. R7H still requires independent
acceptance of this exact checkpoint, separate authorization and its previously recorded qualified
pilot preflight.

**R7G.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**
