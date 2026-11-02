# R7C — Provider-neutral candidate registration and CatalogueMedia convergence

**Date:** 2026-11-02

**Status:** local `PASS`; candidate for independent acceptance

**Branch:** `codex/renovation-r7c`

**Exact accepted base:** `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`

**Inherited tested application:** `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`

**Inherited Alembic head:** `20261101_0072`

**R7C Alembic head:** `20261102_0073`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Pre-implementation reconciliation

| R7C requirement                                                   | Base classification | Reconciliation                                                                                                       |
| ----------------------------------------------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------- |
| typed job/subject/reference/rights/packet/attempt/result/QA graph | `COMPLETE`          | accepted R7B.4 schema and fail-closed lineage triggers are authoritative                                             |
| sealed packet and fresh exact Owner authorization                 | `COMPLETE`          | accepted R7B.4 repository/database contract; must be rechecked at registration                                       |
| candidate-registration FSM and durable transition audit           | `PARTIAL`           | `prepared → registering → registered/failed/cleanup_required` exists, but no executor or storage outcome             |
| provider-neutral registration application service                 | `MISSING`           | no command/service currently validates an eligible R7 result or creates normal media                                 |
| exact temporary receipt and intended storage/media/job identities | `MISSING`           | `0072` has only a locator fingerprint and resulting media FK; exact R7C recovery facts are absent                    |
| normal CatalogueMedia quarantine and worker convergence           | `PARTIAL`           | the manual pipeline is complete, while historical `record-candidate` bypasses a durable R7 operation                 |
| replay/concurrency/restart across PostgreSQL and object storage   | `MISSING`           | foundation replay exists only for one state transition, not the cross-system registration sequence                   |
| duplicate-output contract                                         | `CONFLICT`          | normal processing retains deliberate duplicate rows, while R7C retries must not create additional media/jobs/objects |
| Owner-only product effects and Reviewer read-only boundary        | `COMPLETE`          | existing media/publication services and R7B.4 policy already deny service/worker/Reviewer product effects            |
| provider/generator/result-ingress execution                       | `OUT OF SCOPE`      | explicitly deferred to R7D and later packages                                                                        |

No inclusion blocker was found. The duplicate conflict is resolved narrowly: an exact replay returns
the original registration; a changed request conflicts; a second R7 registration for the same
CatalogueItem and output checksum is rejected before copy/media creation. Its distinct source/result/
QA provenance remains in the immutable R7 evidence graph. Existing manual duplicate handling is not
rewritten.

## 2. Internal transport ADR

R7C uses one internal operator CLI over one application service. It adds no HTTP route and no
participant authentication surface. The CLI supplies only typed resource identities, expected
fingerprints and an ephemeral receipt token. The service resolves the fixed `r7-orchestrator`
identity, exact job grant, authorized Owner and deterministic storage keys server-side. No caller can
supply actor kind, authority, grant, bucket, object key or service identity.

This is the smallest transport compatible with the modular monolith and the accepted deployment
boundary. An internal HTTP endpoint would add credentials, routing and disclosure behavior without a
current consumer.

## 3. Schema decision

Accepted migration `20261101_0072` remains immutable. R7C needs one additive successor,
`20261102_0073`, because restart-safe registration must durably bind subject/packet/attempt,
operation version, byte/type/receipt facts, deterministic media/processing-job identities, exact
temporary/final keys and exact storage-stage evidence. Historical `0072` foundation rows remain
distinguishable and valid; only `r7c-registration-v1` rows must satisfy the stronger shape.

## 4. Storage atomicity contract

The application cannot claim a distributed PostgreSQL/S3 transaction. The bounded sequence is:

1. validate exact result receipt, bytes and all immutable lineage;
2. persist deterministic prepared intent and exact keys/IDs;
3. transition to registering and copy only the recorded object;
4. verify the destination bytes;
5. atomically create the normal `CatalogueMedia` and `process_catalogue_media` job;
6. transition the operation to registered with both exact IDs;
7. delete only the recorded temporary key and append immutable stage evidence.

Replay inspects only those recorded IDs/keys. A missing or mismatched destination never broadens
cleanup. General orphan discovery remains R7G scope.

## 5. Stop boundary

R7C does not call a provider, ingest a general external result, export a packet, expose frontend/API
workflow, recommend/moderate/select/decide suitability/publish, run a pilot, assemble a release or
touch production. R7D–R7I remain unstarted.

## 6. Exact-base RED evidence

On the accepted base, the new behavior-level PostgreSQL suite completed collection and failed
`32/32` cases because `scale_model_collection.r7_candidate_registration` did not exist. The failure
is the intended baseline: the accepted foundation has durable types and transitions, but no
candidate-registration executor. The RED suite covers success/replay, changed-command conflict,
cross-lineage substitution, every non-allowed rights state, failed/incomplete QA, exact byte/size/
type/receipt checks, stale item/Owner authority, each storage/database restart boundary, duplicate
output handling and the absence of caller-supplied authority/storage fields.

The RED contract was committed separately at
`a83cc4bd66dcc6102b4165b2f8dec3e780eb1c08` before implementation.

## 7. Implemented boundary

Implementation commit `96b31e7ccc9d65ff30cb626fff2afde28b9738e6` adds one internal
application service and the `smc-r7-register-candidate` operator CLI. The command accepts only
typed R7 resource identities, expected immutable fingerprints, content metadata and an ephemeral
receipt token read from the environment. It requires both `--apply` and the literal confirmation
`REGISTER EXACT R7 CANDIDATE`. It exposes no HTTP route, frontend surface, caller-supplied actor,
grant, bucket or object key.

The implementation performs, in order:

1. fresh resolution of the exact current Owner and fixed `r7-orchestrator` service actor;
2. exact job/subject/sealed-packet/attempt/handoff/result/QA graph validation;
3. fail-closed current rights and QA validation with superseder checks;
4. receipt-bound checksum, length, media type and decoded-image verification;
5. deterministic registration/media/job identity and server-derived temporary/quarantine keys;
6. exact copy into ordinary CatalogueMedia quarantine;
7. one database transaction that creates the normal CatalogueMedia row, queues the normal
   `process_catalogue_media` job and records the registered R7 transition;
8. exact temporary-object cleanup with append-only stage evidence.

The registered media deliberately has no participant submitter. It records the fixed service
storage namespace and then enters the same normal decoder/derivative worker used by manual upload.
It remains a candidate in the ordinary pending-review state. R7C creates no approval, rejection,
selection, suitability, publication, revocation, recommendation or Owner product decision.

The bounded executable content kind is `prototype_illustration`. The additive schema can represent
the retained CatalogueMedia content vocabulary, but broad photograph registration is not an R7C
capability and requires a separately reviewed later contract.

## 8. Replay, concurrency and compensation

- Registration/media/job identities and storage keys are deterministic from the exact accepted
  lineage. Exact replay returns the existing result; a changed command conflicts.
- A partial unique constraint prevents a second R7C registration for the same CatalogueItem and
  output checksum. Pre-existing manual media with that exact item/checksum also blocks R7C without
  rewriting the manual duplicate policy.
- Parent-first repository locks serialize ordinary paths. A direct database deadlock (`40P01`)
  retries the complete transaction at most three times; no partial transaction is reused.
- Fresh mutable item, Owner, rights, packet, result and QA facts are rechecked before each external
  mutation and again inside the decisive transaction. Stale authorization never expands itself to
  new facts.
- Failures before the decisive commit compensate only the exact recorded quarantine object and
  retain durable failure/cleanup evidence. A crash before `registered` rolls back media and job
  creation together. A temporary-delete failure after success leaves the valid candidate intact,
  records `cleanup_required` stage evidence and is repeat-safe on exact replay.
- General orphan discovery, broad cancellation/resume and provider-result ingress remain later R7
  work. R7C never scans or deletes a bucket prefix.

## 9. Migration and compatibility

Additive migration `20261102_0073` extends the existing registration operation with exact R7C
execution facts, adds the append-only stage-event table and database constraints/triggers for
lineage, fixed service identity, immutability and deletion fencing. It does not rewrite historical
R7 or CatalogueMedia rows. The normal manual upload contract remains compatible and continues to
use the participant storage namespace; the R7 service namespace is accepted only by the shared
processing payload validator.

The historical illustration-factory `record-candidate --apply` boundary is now explicitly fenced.
Its dry-run inspection remains available, but it can no longer bypass the durable R7 registration
service to create a CatalogueMedia candidate.

## 10. Deferred work and stop boundary

R7D must begin, if separately authorized, from an independently accepted R7C checkpoint. It may
address bounded packet export, external/interactive handoff and receipt ingestion without changing
the R7C registration authority. R7E–R7I, provider calls, generation, batch execution, pilot,
accumulated-candidate assembly, R8, release and deployment remain unstarted and unauthorized.

Production remains unchanged and was neither tested nor deployed.
