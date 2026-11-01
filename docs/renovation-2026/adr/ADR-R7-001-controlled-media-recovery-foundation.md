# ADR-R7-001 — Controlled media recovery foundation

Status: **ACCEPTED FOR R7B IMPLEMENTATION**
Date: 2026-11-01
Decision owner: OMA VERSTAS Owner
Implementation package: R7B
Base: `4ce9b725dfaf8be7cfd553c61ee88466189d3344`

## Context

R7 must be included in the next accumulated release. R7A established that the retained
`catalogue_illustration_*` graph is useful historical evidence but is not a safe orchestration
contract: it has no complete versioned rights/handoff/result/cleanup graph, uses the historical
factory state `published`, and contains a legacy Reviewer product-effect campaign path. The current
CatalogueMedia review and publication system is already authoritative and must not be duplicated.

R7B is limited to the additive state/authority foundation. It performs no provider request, render,
raster read/import, object-storage write, candidate registration, processing enqueue or publication.

## Decision

### Existing tables retained

- `catalogue_illustration_jobs`, item plans, references and attempts remain historical compatibility
  records. They are not rewritten, backfilled or treated as R7 authorization.
- `catalogue_media` and its derivative, moderation-audit, selection, suitability and item/cohort
  publication rows remain the only downstream media/publication boundaries.
- `background_jobs` remains a generic queue primitive. R7B does not enqueue a new worker kind.
- Existing Quick Publish and batch-publication authorization rows are not reused as R7 authority:
  their grants are deliberately bound to different Owner commands.

### Complementary typed graph

R7B adds one actor table and 15 explicit R7 concept tables: job, subject identity version, source
reference version, rights disposition, generation packet, render handoff, attempt, external result
receipt, technical QA result, factual/visual QA result, correction request, candidate-registration
operation, Reviewer recommendation, cleanup event and rollback event. A bounded packet-reference
join preserves a many-reference packet without hiding referential integrity in JSON.

The four downstream concepts — Owner moderation decision, selection, suitability and publication —
are not recreated. Candidate-registration operations can retain restrictive references to the
existing media/audit/selection/decision/publication rows when later stages legitimately produce
them. R7B never populates those result references.

Critical identity, state, checksum, idempotency and authority fields are typed columns with foreign
keys and checks. JSON is limited to versioned bounded findings/instructions/diagnostics.

### Actor identity and authority

`r7_operation_actors` distinguishes `user`, `service`, `worker` and `system_recovery`.

- A user actor has an existing `users.id` and no non-user identity.
- A non-user actor has no user ID and has a nonblank allowlisted identity.
- Provider/model metadata is never an application actor.
- Every R7 write has an audit-correlation UUID and an operation kind.
- The internal policy is deny-by-default. It binds actor kind/identity, operation kind, exact job,
  exact resource, expected state/version, request fingerprint, authorization/manifest reference and
  audit correlation. It does not issue Owner credentials or expose participant/private-media APIs.

R7B permits only foundation operations in isolated tests. Owner product-effect operations remain in
existing Owner-only services. Service, worker and Reviewer capabilities never include moderation,
selection, suitability, publication or revocation.

The legacy `record_campaign_review(..., apply=True)` path is fenced before replay lookup or any
lock/mutation: only an active Owner Admin may apply. An active Catalogue Reviewer may still request
the existing read-only preview (`apply=False`). R7F will add recommendation-only workflow.

## State machines

All mutable rows use a positive `lock_version`. A transition requires exact current state,
`lock_version`, request fingerprint and authorization/manifest reference. Same idempotency key plus
the same canonical request is a replay; the same key with different facts is a conflict. Terminal
states never reopen.

| Aggregate | Allowed transitions | Terminal states | Capability family |
| --- | --- | --- | --- |
| Job | `draft→ready`; `ready→running/cancel_requested/failed`; `running→paused/cancel_requested/completed/failed`; `paused→running/cancel_requested/failed`; `cancel_requested→cancelled/failed` | `cancelled`, `completed`, `failed` | Owner creates/authorizes/cancels; bounded service advances only authorized execution states; recovery may fail/cancel exact jobs |
| Handoff | `prepared→dispatched/cancelled/failed`; `dispatched→acknowledged/result_received/cancelled/timed_out/failed`; `acknowledged→result_received/cancelled/timed_out/failed` | `result_received`, `cancelled`, `timed_out`, `failed` | bounded service dispatch metadata; worker records exact receipt/failure; no provider actor |
| Attempt | `prepared→handoff_pending/cancelled/failed`; `handoff_pending→rendering/cancelled/failed`; `rendering→result_received/cancelled/failed`; `result_received→qa_pending/rejected/failed`; `qa_pending→correction_required/completed/rejected/failed`; `correction_required→completed/rejected/cancelled/failed` | `completed`, `rejected`, `cancelled`, `failed` | bounded service/worker only within job grant; Owner authorizes another attempt, not reopening one |
| External result | `received→quarantined/rejected/failed`; `quarantined→accepted_for_qa/rejected/failed` | `accepted_for_qa`, `rejected`, `failed` | worker validates exact receipt only; no moderation/publication |
| Correction | `open→accepted/rejected/cancelled`; `accepted→consumed/cancelled` | `rejected`, `consumed`, `cancelled` | Reviewer may later recommend; Owner accepts/rejects product direction; service only consumes an accepted exact request |
| Candidate registration | `prepared→registering/cancelled/failed`; `registering→registered/failed/cleanup_required`; `cleanup_required→failed` | `registered`, `cancelled`, `failed` | R7C bounded service only; R7B defines but does not execute it |
| Cleanup | `planned→executing/cancelled`; `executing→completed/partial/failed` | `cancelled`, `completed`, `partial`, `failed` | recovery/worker exact allowlist and exact target manifest only |
| Rollback | `planned→executing/cancelled`; `executing→completed/partial/failed` | `cancelled`, `completed`, `partial`, `failed` | system-recovery/Owner-authorized exact compensation only |

Cancellation is explicit. A cancelled job/operation is not resumable; a new authorization and new
ID/idempotency key are required. Retries create or advance the exact attempt allowed by the ceiling
and never repeat an Owner moderation/selection/suitability/publication decision.

Each successful transition records the last actor, audit correlation and sanitized outcome/failure
code. Invalid or stale transitions leave the transaction unchanged and return a bounded conflict.

## Checksums and versioning

- `reference_record_checksum` is mandatory and binds canonical URL/local identifier, source
  type/role, author/publisher, access date, rights metadata, restrictions and version.
- `retained_asset_checksum` is optional and exists only when bytes may lawfully be retained. It does
  not establish lawful use.
- packet, instruction, external-result, technical-QA evidence, factual/visual-QA evidence and
  request/conflict fingerprints are separate SHA-256 values.
- subject, reference, rights and evidence corrections create successor versions linked with
  restrictive foreign keys; used evidence is not edited in place.

Canonical checksums use UTF-8 JSON with sorted keys, stable separators, Unicode preserved, explicit
nulls where the contract requires them, and SHA-256 over those bytes.

## Migration and downgrade

One migration, `20261101_0072`, succeeds `20261031_0071`. It creates only the R7 foundation tables,
constraints and indexes. No historical row is backfilled. Downgrade drops only those new tables in
reverse dependency order and cannot alter R6/R7A data. PostgreSQL upgrade, downgrade and re-upgrade,
one-head/current and autogenerate-drift checks are release gates.

## Publication terminology

Historical `CatalogueIllustrationJob.status='published'` means only a retained factory-era state.
New R7 states use `completed`, `registered` and `processed`; none means public. Current public
availability continues to require the existing exact media selection, current suitability and valid
item/cohort publication projector.

## Deferred to separately authorized packages

- R7C: candidate-registration command/transport and CatalogueMedia convergence.
- R7D: bounded worker and external/interactive handoff execution.
- R7E: rights/provenance validation and QA execution.
- R7F: Reviewer recommendation API/UI and Owner workflow integration.
- R7G: dry-run, cleanup and rollback execution.
- R7H: controlled non-production pilot.
- R7I: cumulative acceptance.

No provider adapter, public/internal HTTP endpoint, raster operation or pilot is part of R7B.

## Consequences

The schema is intentionally explicit and larger than the historical four-table factory graph. This
cost preserves independent evidence versioning, restrictive deletion, auditable non-user identity,
bounded retries and clean separation from publication. Manual CatalogueMedia remains a fully
functional fallback and has no dependency on R7 availability.
