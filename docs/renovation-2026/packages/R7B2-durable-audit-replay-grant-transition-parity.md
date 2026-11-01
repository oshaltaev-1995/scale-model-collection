# R7B.2 — Durable audit, replay, grant and transition-parity closeout

**Date:** 2026-11-01

**Status:** `R7B.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b2`

**Exact base:** `88900daf5a98659bb92046bb6e2a6d8a68f01c54`

**RED commit:** `ae3617d`

**Tested application/tests SHA:** `55946db978be6eca815edcfdb64c3ac7d0af485d`

**Alembic:** sole/current head `20261101_0072`; corrected in place because the migration remains
unreleased and has no shared/non-ephemeral consumer

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

**Release scope:** R7 is included in the next accumulated release by Owner decision.

## 1. Disposition and bounded scope

Independent review marked both original R7B and R7B.1 `NEEDS FIX`. R7B.2 preserves the R7B.1
initial-state, typed-outcome, URL, lineage, correction-successor, Reviewer and publication fences,
then closes the remaining durable-transition defects. Earlier package reports remain historical
evidence and are not rewritten as accepted.

This package does not add an endpoint, UI, provider adapter/call, image generation, raster/media
ingress, object-storage candidate write, candidate-registration executor, Reviewer workflow, pilot
or production action. Manual CatalogueMedia upload remains an independent first-class fallback.
R7C has not started.

## 2. Finding → correction → regression map

| Remaining defect                                                                                     | Corrected boundary                                                                                                         | Regression evidence                                                                                |
| ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| an old exact idempotency key became stale after a later transition                                   | authorization and resource scope are checked first; immutable audit history is then checked before current-state staleness | `draft→ready`, `ready→running`, replay of the first command, receipt stability and conflict matrix |
| direct SQL could change an FSM row without a durable receipt                                         | PostgreSQL `AFTER UPDATE` creates the exact receipt in the same transaction                                                | repository and direct-SQL positive paths, forged audit denial and forced audit-conflict rollback   |
| audit identity was not globally unique per command/resource version                                  | unique idempotency key plus `(resource_kind, resource_id, to_version)`                                                     | duplicate-key/version negatives and two sequential transitions in one transaction                  |
| SQL three-valued logic admitted missing edge outcomes                                                | explicit `IS NULL`, size, edge, one-time-write and terminal-shape checks                                                   | handoff/result plus attempt, registration and compensation direct-SQL matrix                       |
| Python and PostgreSQL accepted mixed actor/authority meanings                                        | exact actor-kind/authority pairing precedes operation and edge checks in both layers                                       | complete Python actor × every edge matrix and PostgreSQL mixed-pair negatives                      |
| a child could carry a different grant or continue forward work after job cancellation/terminal state | every mutable child matches the parent job grant; forward lineage is blocked for cancelled/terminal jobs                   | child INSERT/UPDATE and parent-state direct-SQL negatives                                          |
| correction consumption raced cancellation and lineage changes                                        | fixed lock/recheck order starts with the job and ends with the existing successor                                          | duplicate-consume, cancellation-wins and consume-wins two-session tests                            |
| durable mutable aggregates could be hard-deleted                                                     | all 18 R7 tables receive a database delete fence                                                                           | trigger inventory and direct DELETE negatives for every durable table                              |

The committed initial RED evidence records five authority failures and three PostgreSQL/repository
failures. For complete pre-fix coverage, the final expanded regression files were also executed
unchanged against exact base `88900daf…` in a disposable worktree/database: `17 failed, 3 passed`.
The temporary database/worktree were removed. The same expanded contract, including concurrency
boundaries, passes at the tested SHA.

## 3. DB-owned exact transition audit

For all eight mutable FSM aggregates, `r7_validate_state_transition()` validates the edge, exact
version increment, actor, grant, typed outcome and failure shape. The `AFTER UPDATE` trigger then
inserts one `r7_state_transition_audits` row from `OLD` and `NEW`. Its ID is the transition
idempotency UUID, making the immutable command receipt directly addressable.

An audit row records the exact job/resource/operation/actor, states, versions, effective request
fingerprint, authorization reference, audit correlation and outcome. Its insert trigger accepts
only the nested transition-trigger path and requires the row to match the just-written current
transition cache. Direct/forged inserts fail. Audit updates and deletes fail. Any audit insertion or
uniqueness failure aborts the containing state transition.

Repository code no longer writes a second audit. It flushes the resource update and reads the
database-created receipt. `R7TransitionResult` separates the current resource, immutable receipt
and replay flag; two-value unpacking remains compatible with the existing internal callers.

## 4. Historical replay contract

The repository resolves and locks the requested resource, verifies job/resource scope, constructs
the current actor principal and authorizes the exact operation before looking up the idempotency
key. An unauthorized, inactive or wrong Owner cannot use a key as an information oracle.

If an immutable receipt exists, replay succeeds only when job, resource kind/ID, operation, actor,
from/to state and versions, effective request fingerprint (including typed outcome), grant and audit
correlation all match. The current resource can already be in any later valid state. An exact replay
does not mutate it, reduce its version, rewrite `last_transition_*` or create another audit row.
Any changed fact returns deterministic `idempotency_conflict`.

## 5. Authority and mutation matrix

The actor-kind/authority-kind pairs are exact:

| Actor kind                    | Required authority | Allowed foundation work in this package                                                                    | Explicitly forbidden                                                                   |
| ----------------------------- | ------------------ | ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| active Owner user             | `owner`            | job creation/authorization/cancel request; evidence records; correction decision; bounded cleanup/rollback | service execution, Reviewer recommendation, automatic publication                      |
| active Reviewer user          | `reviewer`         | immutable recommendation only                                                                              | approve/reject with product effect, select, suitable, publish/unpublish, FSM execution |
| `r7-orchestrator` service     | `bounded_service`  | job execution; handoff/attempt; accepted correction consume; registration transition                       | Owner decision, result/QA, publication                                                 |
| `r7-ingress-worker` worker    | `bounded_worker`   | result, technical/factual QA and allowed cleanup                                                           | job/handoff/attempt execution, Owner decision, publication                             |
| `r7-recovery` system identity | `system_recovery`  | cleanup and rollback only                                                                                  | hidden job recovery, handoff/result/registration, publication                          |
| external provider             | none               | no application operation                                                                                   | every database/storage/product transition                                              |

`USER↔OWNER/REVIEWER`, `SERVICE↔BOUNDED_SERVICE`, `WORKER↔BOUNDED_WORKER` and
`SYSTEM_RECOVERY↔SYSTEM_RECOVERY` are the only structural pairs. The complete executable test
iterates every Python FSM edge against all actor kinds; PostgreSQL separately rejects representative
mixed pairs and mismatched operation families.

## 6. Parent-job and grant matrix

Every mutable child row stores the exact parent `authorization_reference`. PostgreSQL checks that
value on insert and update and prevents moving the row across jobs.

| Child work                                                                   | `draft` / `ready` / `running` / `paused`                                               | `cancel_requested` / `cancelled` / `completed` / `failed`          |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| handoff, attempt, external result, correction, QA and candidate registration | allowed only through the child's own exact FSM/authority/lineage contract              | forward creation and advancement denied                            |
| cleanup                                                                      | allowed only through its explicit compensation FSM and Owner/worker/recovery allowlist | allowed as explicit compensation; cannot alter or revive job state |
| rollback                                                                     | allowed only through its explicit compensation FSM and Owner/recovery allowlist        | allowed as explicit compensation; cannot alter or revive job state |

The foundation intentionally does not infer a new recovery transition for jobs. Cleanup and rollback
are separate compensation aggregates; they never grant moderation, selection, suitability,
publication or terminal-job revival.

## 7. Correction/cancellation serialization

Correction consumption first resolves immutable identity, then locks and rechecks in this order:
parent job, failed attempt, correction, generation packet and existing successor. It validates the
exact job grant, active parent state, packet/job/attempt lineage, terminal old attempt, accepted
correction, ordinal `+1`, packet checksum and both correction/attempt ceilings against the job.

Two independent sessions prove both orderings. If cancellation owns the job lock first, consume is
rejected with no successor or partial audit. If consume commits first, correction and its one
successor commit atomically and cancellation subsequently observes that state. Two concurrent
consume calls yield one new successor and one exact replay; never two successors or a consumed
correction without one.

## 8. Durable graph and deletion boundary

All 18 R7 tables — actors, job, immutable evidence, packet membership, mutable FSM aggregates,
recommendations and transition audits — reject ordinary `DELETE`. Updates to immutable evidence and
audits remain rejected. Retention/purge is deliberately not implemented.

This is a runtime data-integrity fence, not protection from a PostgreSQL schema owner. A schema
owner can disable/drop triggers or use `TRUNCATE`; the application does not yet use a separately
proven least-privilege runtime database role. Any future purge requires a separately authorized
manifested/audited package. Package fixtures are removed by destroying the isolated database volume,
not by adding a runtime deletion bypass.

## 9. Preserved R7B.1 behavior

R7B.2 re-proves exact initial state/version/empty transition fields, all eight Python/PostgreSQL
FSMs, edge-specific typed outcomes, structural URL normalization, fail-closed job/subject/packet/
result/QA/media lineage, terminal `correction_required`, exactly one correction successor,
Reviewer read/recommend-only authority and the fact that historical factory `published` status
cannot create Catalogue publication. Manual upload and the established media publication boundary
are unchanged.

## 10. Verification and stop boundary

The tested implementation SHA passes:

- required committed RED: `5 failed` unit and `3 failed` integration;
- expanded exact-base RED: `17 failed, 3 passed` in a disposable worktree/database;
- final focused R7/migration/Reviewer/factory-foundation gate: `64 passed`;
- full backend: `1941 passed, 16 skipped, 2 inherited warnings`;
- Ruff format: `398 files already formatted`; Ruff lint: pass;
- mypy: `182 source files`, no issues;
- fresh/upgrade/downgrade/re-upgrade migration regressions, sole/current `0072` and no drift;
- documentation links, Prettier and `git diff --check` in the final documentation gate.

The skips are separately enabled Mailpit/S3/destructive-safety cases. Garage was deliberately not
started because R7B.2 performs no storage operation; zero package storage objects therefore holds by
construction. Frontend/browser/build gates are out of scope because no endpoint, DTO, localization
or frontend file changed.

## 11. Verdict

`R7B.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
