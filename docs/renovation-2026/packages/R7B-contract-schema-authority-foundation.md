# R7B — Contract, Schema and Authority Foundation

**Date:** 2026-11-01

**Status:** `LOCAL PASS`; candidate for independent acceptance

**Branch:** `codex/renovation-r7b`

**Exact base:** `4ce9b725dfaf8be7cfd553c61ee88466189d3344`

**Tested application/test SHA:** `ac7b32aa4ee40b6da60a7dd56d38a9a88a467227`

**Migration:** `20261101_0072`, sole successor of `20261031_0071`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

**Release scope:** R7 is included in the next accumulated release by Owner decision.

## 1. Bounded outcome

R7B implements only the durable, provider-neutral state and authority foundation required by the
accepted R7A contract. It adds no HTTP endpoint, frontend, provider adapter, render execution,
raster read/import, object-storage candidate write, processing enqueue, candidate-registration
command or pilot.

The implementation deliberately complements rather than rewrites the retained illustration
factory. Historical `catalogue_illustration_*` rows remain unchanged. Existing CatalogueMedia
moderation audit, selection, suitability and publication rows remain authoritative downstream
boundaries.

The implementation ADR is
[ADR-R7-001](../adr/ADR-R7-001-controlled-media-recovery-foundation.md).

## 2. Contract-concept reconciliation

R7A's report text referred to “17 entities/equivalents”. Its actual contract matrix contains 19
rows. R7B records this as an erratum without rewriting the historical report:

- 15 new orchestration/evidence concepts;
- 4 existing downstream concepts that must not be duplicated.

| Contract concept                 | R7B representation                                     | Result                                         |
| -------------------------------- | ------------------------------------------------------ | ---------------------------------------------- |
| Job                              | `r7_media_recovery_jobs`                               | typed mutable orchestration row                |
| Subject identity version         | `r7_subject_identity_versions`                         | immutable versioned evidence                   |
| Source reference version         | `r7_source_reference_versions`                         | immutable metadata/rights binding              |
| Rights disposition               | `r7_rights_dispositions`                               | immutable versioned disposition                |
| Generation packet                | `r7_generation_packets` + bounded typed reference join | immutable packet/checksum graph                |
| Render handoff                   | `r7_render_handoffs`                                   | typed mutable state; execution deferred        |
| Attempt                          | `r7_render_attempts`                                   | typed ordinal/ceiling state                    |
| External result receipt          | `r7_external_result_receipts`                          | typed checksum/shape receipt; no bytes written |
| Technical QA result              | `r7_technical_qa_results`                              | immutable versioned evidence                   |
| Factual/visual QA result         | `r7_factual_visual_qa_results`                         | immutable versioned evidence                   |
| Correction request               | `r7_correction_requests`                               | typed mutable decision boundary                |
| Candidate-registration operation | `r7_candidate_registration_operations`                 | typed state/result references; no executor     |
| Reviewer recommendation          | `r7_reviewer_recommendations`                          | immutable advisory evidence only               |
| Cleanup event                    | `r7_cleanup_events`                                    | typed exact-manifest compensation state        |
| Rollback event                   | `r7_rollback_events`                                   | typed exact-manifest compensation state        |
| Owner moderation decision        | existing `audit_events`/CatalogueMedia moderation      | not duplicated; restrictive optional result FK |
| Selection                        | existing `catalogue_item_media_selections`             | not duplicated; restrictive optional result FK |
| Suitability                      | existing `catalogue_item_media_decisions`              | not duplicated; restrictive optional result FK |
| Publication event                | existing `catalogue_media_item_publications`           | not duplicated; restrictive optional result FK |

Three supporting structures do not add domain concepts: `r7_operation_actors` stores typed actor
snapshots, `r7_state_transition_audits` stores immutable transition evidence, and
`r7_generation_packet_references` preserves typed packet/reference/rights relationships.

## 3. State and immutability contract

Eight exact finite-state matrices are implemented in `r7_media_recovery.py` and mirrored by
database checks/triggers in migration `0072`:

- job;
- handoff;
- attempt;
- external result;
- correction;
- candidate registration;
- cleanup;
- rollback.

Every mutable row uses an exact expected state and positive `lock_version`. A successful transition
increments the version once, stores actor, authorization reference, audit correlation,
idempotency key, request fingerprint, previous state and transition time, and appends an immutable
typed transition-audit row. The repository recognizes only an identical replay; the same key with
different facts is a bounded conflict. Authorization is checked before replay recognition.

Terminal states have no outgoing edge. Cancellation is explicit; a cancelled operation cannot be
reopened. PostgreSQL rejects invalid transitions even through direct SQL. The transition trigger
also rejects changes to immutable orchestration facts during an otherwise valid state change.

Immutable identity/reference/rights/packet/QA/recommendation/audit rows reject UPDATE and DELETE.
Foreign keys use `RESTRICT`; no broad evidence cascade was added. Supersession links are unique so
one evidence version cannot silently branch into multiple claimed successors.

## 4. Actor and authority boundary

`r7_operation_actors` distinguishes:

- real `user` actors with an existing `users.id` and no non-user identity;
- `service` identity `r7-orchestrator`;
- `worker` identity `r7-ingress-worker`;
- `system_recovery` identity `r7-recovery`.

Database constraints enforce the user/non-user XOR, authority-kind compatibility, exact identity
allowlist and exact operation family. The Python policy repeats the deny-by-default check and binds
the operation to an exact job, resource, expected state/version, request fingerprint,
authorization/manifest reference and audit correlation.

No R7 operation represents an external provider as an application actor. No service or worker
operation grants Owner session/token/impersonation, private `Media`/`CollectionItem` read,
moderation, selection, suitability, publication or revocation.

## 5. Reviewer authority correction

The historical `record_campaign_review` path is retained for compatibility but corrected at its
authority boundary:

- an active Owner may use `apply=True`;
- an active Reviewer may request only non-mutating preview;
- Reviewer `apply=True` is denied before audit replay lookup, row lock or mutation;
- a Reviewer cannot replay a historical Owner result as apparent success;
- `approved`, `rejected`, `retry` and `deep-research-required` are all covered;
- historical rows are preserved.

Integration evidence asserts zero changes to CatalogueMedia, illustration job/plan/attempt,
BackgroundJob and AuditEvent, and the unit boundary proves no flush, commit or add on denial.
R7F still owns a future append-only Reviewer recommendation API/UI.

## 6. Checksum and publication semantics

R7B stores separate SHA-256 values for:

- canonical reference metadata;
- optional lawfully retained reference bytes;
- subject facts and identity;
- generation packet and instructions;
- external result bytes;
- technical and factual/visual QA evidence;
- request/conflict and manifest/authorization facts.

Canonical reference checksums normalize the source identifier and bind source type/role,
author/publisher, access date, rights metadata, restrictions and version. A retained-asset checksum
is optional and cannot by itself prove lawful usage.

No new R7 state uses `published`. `completed`, `processed` or `registered` describe only factory/
orchestration work. A regression proves that a historical illustration job whose status is
`published` produces no public projection without the existing exact selection, suitability and
publication checkpoint.

## 7. Additive migration and operational head contracts

Migration `20261101_0072` creates only the 18 R7-prefixed supporting/domain tables, indexes,
constraints and scoped PostgreSQL trigger functions. It backfills or updates no historical row.
Downgrade removes only that additive scope and returns to `20261031_0071`.

Repository backup/restore smoke constants and old “upgrade to current head” tests were synchronized
to `0072`; this is required so operational checks do not certify obsolete head `0065`. No production
migration was run.

## 8. Verification boundary

Executed on isolated PostgreSQL `smc_r7b_test`, Garage bucket
`smc-r7b-private-media-test` and package-specific ports:

- R7 unit/focused PostgreSQL/migration regressions;
- legacy factory, CatalogueMedia publication and worker reliability regressions;
- fresh upgrade, `0071→0072`, downgrade, re-upgrade, sole head/current and no-drift checks;
- full backend formatting, Ruff and mypy;
- full backend test suite: `1915 passed`, `2 skipped`, `2 inherited warnings`.

The two skips are separately enabled Mailpit integration cases. The two warnings are the existing
FastAPI `HTTP_422_UNPROCESSABLE_ENTITY` deprecation. Frontend tests/builds are a scoped exclusion:
no frontend, API presentation or user-facing string changed.

## 9. Explicit deferrals and stop boundary

Not implemented:

- R7C candidate-registration execution/transport;
- provider/research calls or provider SDK;
- external/interactive render handoff execution;
- result/raster/object-storage ingress;
- media processing enqueue;
- Reviewer recommendation API/UI;
- dry-run execution, orphan scanner or compensation executor;
- pilot, production migration/access, accumulated candidate, R8, release or deployment.

Manual CatalogueMedia remains fully usable and independent of every R7 table. R7C may begin only
after independent acceptance of the exact final R7B checkpoint and a separate authorization.

## 10. Package verdict

`R7B LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
