# R7B.3 — Exact Owner binding, parent-phase serialization and compound replay closeout

> **R7B.4 correction notice (2026-11-02):** independent review retained this package's useful
> corrections but found that current-role/create-replay reads could remain cached, generic replay
> could disclose scope, packet membership remained mutable, rights authority was ambiguous and raw
> direct SQL could deadlock despite the broad lock-order claim. R7B.4 supersedes only those claims;
> this R7B.3 document remains historical evidence.

**Date:** 2026-11-02

**Status:** `R7B.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b3`

**Exact base:** `3dca538dd105d4f31959a59c035ef7cb298f1f66`

**Inherited tested implementation:** `55946db978be6eca815edcfdb64c3ac7d0af485d`

**RED commit:** `69996c886d5c0644ad0f3bbefef9a45595d6210f`

**Tested implementation:** `10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`

**Alembic:** sole/current head `20261101_0072`; corrected in place because the migration remains
unreleased, independently unaccepted and without a shared/non-ephemeral consumer

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

**Release scope:** R7 is included in the next accumulated release by Owner decision.

## 1. Disposition and boundary

Independent review marked R7B, R7B.1 and R7B.2 `NEEDS FIX`. Their successful local evidence remains
historical. R7B.3 preserves the database-owned transition receipt, ordinary historical replay,
mandatory typed outcomes, structural actor pairs, correction ceilings/locking, lineage and all 18
ordinary-delete fences, then closes the remaining foundation gaps.

This package adds no endpoint, UI, provider call, render, raster or object-storage ingress,
CatalogueMedia candidate executor, Reviewer workflow, pilot or production action. Manual upload is
unchanged. R7C has not started.

## 2. Finding → correction → regression map

| Independent finding                                                   | Corrected boundary                                                                                                       | Regression evidence                                                                                                |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ |
| another structurally valid Owner actor could author work for a job    | every Owner operation is bound to the active current Owner role and `job.authorized_owner_user_id` through exact lineage | actor creation/use matrix; job, cancellation, correction, cleanup/rollback and evidence negatives                  |
| an actor snapshot could outlive revoked Owner/Reviewer authority      | PostgreSQL revalidates current user status and role on every new transition/evidence operation                           | revoked Owner evidence/transition and revoked Reviewer recommendation negatives                                    |
| `draft`, `ready` and `paused` admitted forward child work             | one fail-closed parent-phase allowlist is shared by Python meaning and PostgreSQL enforcement                            | complete phase helper matrix plus direct INSERT/UPDATE cases                                                       |
| child mutation could commit after a winning parent transition         | all child create/advance paths acquire the parent row lock before phase evaluation and mutation                          | independent-session traces for attempt, handoff, result, QA, registration and correction consume in both orderings |
| exact retry of correction consumption failed after later parent state | immutable compound receipt/successor identity is resolved and authorized before current execution gates                  | replay after pause/cancel/terminal state; no new attempt/audit; changed-field conflict matrix                      |
| job-create replay omitted actor and correlation facts                 | exact identity includes actor, Owner, item, manifest, grant/fingerprint, ceiling, request and audit correlation          | deterministic conflicts for each changed command fact                                                              |

The expanded regression file was executed unchanged against the exact base before implementation:
`27 failed, 6 passed`. A focused compound-identity extension recorded `3 failed, 3 passed`. The
same complete contract passes at the tested implementation.

## 3. Exact Owner and current-role contract

For an existing job, an Owner-authored operation requires all of the following at use time:

- user actor with `owner` authority and the exact Owner operation family;
- current `users.status = active` and `users.is_owner_admin = true`;
- `actor.user_id = job.authorized_owner_user_id`;
- exact job lineage and authorization reference.

Rights dispositions resolve the job through source reference and subject identity. Subject, source,
rights, packet, job authorization/cancellation, correction decisions and Owner compensation paths
use this same rule. An active ordinary user, disabled Owner, Reviewer-only user or Owner of another
job fails closed in PostgreSQL and repository validation.

Owner and Reviewer actor rows can be created only for a current active matching role. Current role
is checked again when the actor is used. Revocation does not erase immutable historical evidence,
but it prevents new actions. Reviewer remains recommendation-only. Service, worker and recovery
operation allowlists are unchanged and deny Owner-equivalent effects.

An actor row is an immutable audit snapshot, not authentication by itself. This package still does
not claim a distinct least-privilege runtime database role; schema-owner and `TRUNCATE` resistance
remain outside the ordinary-delete fence.

## 4. Parent-phase and mutation contract

| Parent job phase                                       | Owner preparation / human decision                         | Service/worker forward work                         | Cleanup/rollback                                  |
| ------------------------------------------------------ | ---------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------- |
| `draft`                                                | narrow immutable Owner evidence only                       | denied                                              | denied                                            |
| `ready`                                                | authorization-complete preparation only                    | denied until `ready→running`                        | denied                                            |
| `running`                                              | exact Owner evidence/decisions allowed                     | allowed only by each child's FSM, grant and lineage | denied                                            |
| `paused`                                               | correction accept/reject/cancel and job resume/cancel only | denied, including correction consume                | denied                                            |
| `cancel_requested`, `cancelled`, `completed`, `failed` | no forward work                                            | denied                                              | explicit compensation only; never revives the job |

Mutable forward aggregates—handoff, attempt, result, correction consumption, technical/factual QA
and candidate registration—require `running`. Cleanup and rollback require a cancellation or
terminal phase. There is no permissive default and no special in-flight ingress exception in this
foundation package.

Repository and database paths serialize on the parent job before child mutation. The repository
locks parent, rechecks phase/grant/authority, then locks child and other lineage rows. PostgreSQL
triggers acquire the same conflicting parent row lock for direct child INSERT/UPDATE. If a parent
transition wins first, the child fails; if the child wins and commits first, the parent observes
it. Mutation, typed outcome and audit receipt roll back together.

## 5. Compound correction replay

`consume_correction_and_create_attempt` authorizes both exact actors and operation/resource scope
before disclosing history. It resolves the immutable consumed-transition receipt and exact
successor before applying current execution-phase gates. Current phase/locks apply only to a new
mutation.

An exact historical retry after later pause, cancellation, completion or successor advancement
returns `replayed=true`, the immutable correction receipt and current successor row. It creates no
attempt or audit and changes no current state. Replay identity includes both actors; job,
correction, packet and failed-attempt IDs; exact grant; audit correlation; request and transition
fingerprints; expected version; ordinal; packet checksum; job/correction ceilings; and successor
idempotency/request facts. Any difference is `idempotency_conflict`.

## 6. Exact job-create replay

Job creation treats actor, authorized Owner, Catalogue item, manifest/version/checksum, exact
authorization reference/fingerprint, attempt ceiling, request fingerprint and audit correlation as
command identity. An exact retry returns the same job; any changed fact conflicts without a second
job. Actor and audit correlation are not trace-only exceptions.

## 7. Preserved boundaries and migration

R7B.3 re-proves one database-created immutable receipt per command/resource version, forged-audit
denial, ordinary transition replay, mandatory typed outcomes, exact structural actor pairs, child
grant equality, structural URL canonicalization, full lineage, successor cardinality/ceilings,
Reviewer fencing, no automatic publication and every ordinary DELETE fence.

Read-only inspection again found no accepted, deployed, shared or non-ephemeral consumer of the
older `0072` form. The same unreleased migration is therefore corrected in a new commit; there is
no `0073` and no history rewrite. Fresh, `0071→0072`, downgrade/re-upgrade, sole head/current and
no-drift gates pass.

## 8. Verification

- expanded exact-base RED: `27 failed, 6 passed`;
- post-RED compound identity reproduction: `3 failed, 3 passed`;
- final R7B.3 contract: `54 passed`;
- final focused R7/Reviewer/factory/migration gate: `118 passed`;
- complete backend: `1995 passed, 16 skipped, 2 inherited warnings`;
- Ruff format/check: pass; mypy: `182 source files`, no issues;
- migration fresh and round-trip/no-drift gates: pass.

The 16 skips are the separately enabled Mailpit/S3/destructive-safety cases. Garage was not started
because this package performs no storage operation; zero storage objects holds by construction.
Frontend, browser, localized builds, provider/generation and production are `NOT TESTED` because no
corresponding contract or file changed.

## 9. Verdict

`R7B.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
