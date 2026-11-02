# R7C — Provider-neutral candidate registration and CatalogueMedia convergence

**Date:** 2026-11-02

**Status:** implementation authorized; exact-base RED captured

**Branch:** `codex/renovation-r7c`

**Exact accepted base:** `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`

**Inherited tested application:** `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`

**Accepted Alembic head:** `20261101_0072`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Pre-implementation reconciliation

| R7C requirement | Base classification | Reconciliation |
| --- | --- | --- |
| typed job/subject/reference/rights/packet/attempt/result/QA graph | `COMPLETE` | accepted R7B.4 schema and fail-closed lineage triggers are authoritative |
| sealed packet and fresh exact Owner authorization | `COMPLETE` | accepted R7B.4 repository/database contract; must be rechecked at registration |
| candidate-registration FSM and durable transition audit | `PARTIAL` | `prepared → registering → registered/failed/cleanup_required` exists, but no executor or storage outcome |
| provider-neutral registration application service | `MISSING` | no command/service currently validates an eligible R7 result or creates normal media |
| exact temporary receipt and intended storage/media/job identities | `MISSING` | `0072` has only a locator fingerprint and resulting media FK; exact R7C recovery facts are absent |
| normal CatalogueMedia quarantine and worker convergence | `PARTIAL` | the manual pipeline is complete, while historical `record-candidate` bypasses a durable R7 operation |
| replay/concurrency/restart across PostgreSQL and object storage | `MISSING` | foundation replay exists only for one state transition, not the cross-system registration sequence |
| duplicate-output contract | `CONFLICT` | normal processing retains deliberate duplicate rows, while R7C retries must not create additional media/jobs/objects |
| Owner-only product effects and Reviewer read-only boundary | `COMPLETE` | existing media/publication services and R7B.4 policy already deny service/worker/Reviewer product effects |
| provider/generator/result-ingress execution | `OUT OF SCOPE` | explicitly deferred to R7D and later packages |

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
