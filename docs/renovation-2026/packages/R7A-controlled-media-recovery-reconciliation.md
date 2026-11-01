# R7A — Controlled Media Recovery Reconciliation

**Date:** 2026-11-01  
**Package type:** documentation/read-only  
**Branch:** `codex/renovation-r7a`  
**Exact base:** `64e208acbaf1091ae143f901251096dc058ca6cd`  
**Unchanged application:** `38f0cf375333045a8d97cb54d44546ca22a42671`  
**Starting Alembic head:** `20261031_0071`  
**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## Decision and outcome

The Owner decision is binding:

**R7 is included in the next accumulated release.**

R7A does not reconsider inclusion. It reconciles current source/schema/tests/history, defines the
provider-neutral target contract and turns discovered gaps into bounded implementation gates.
Manual upload remains an equal, complete fallback but is not a substitute for R7.

Package disposition:

**PROCEED TO BOUNDED R7 IMPLEMENTATION**

**RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION**

This disposition is a documentation-contract recommendation pending independent acceptance. It is
not implementation, pilot, release-candidate assembly, R8, release or deployment authorization.

## Authorized work

- read repository source, tests, migrations, tracked manifests and historical evidence;
- reconcile authority and classify capabilities;
- define provider, rights, privacy, authority, state, retry, cleanup and rollback contracts;
- update current programme/source-of-truth documentation;
- validate a documentation-only diff and push this branch.

## Explicitly excluded

- generation, image editing, provider calls, reference downloads or factory execution;
- candidate registration/import/upload, database/storage mutation or pilot;
- application/backend/frontend/schema/migration/dependency/lockfile changes;
- approve/reject/select/suitable/publish/unpublish actions;
- production access, accumulated-candidate assembly, R8, merge, release or deployment.

## Source-to-capability checklist

| Area                  | Sources inspected                                                                                                  | Reconciled result                                                                                                              |
| --------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| Product/programme     | `PRODUCT.md`, Renovation ROADMAP/STATUS/BACKLOG/DECISIONS/README, PRD-15                                           | Owner inclusion is now current authority; old “optional R7” sequencing is superseded.                                          |
| Domain                | `DOMAIN_MODEL.md`, ADR-R1-001, ADR-R2-001/002/003/004                                                              | Manual/factory parity and layered Owner publication are retained.                                                              |
| Architecture/security | `ARCHITECTURE.md`, `SECURITY.md`, Owner/illustration workspace docs                                                | Backend provider independence and private-media exclusion are retained; old reviewer campaign mutation is superseded.          |
| Factory source        | `catalogue_illustration_factory*.py`, research/backfill/revision/POC/R4/reaudit/resolution/visual-standard modules | Useful planner, rights, QA and candidate-import foundations exist; the current operation boundary is incomplete.               |
| Media source          | CatalogueMedia APIs/services, review, audit, Quick Publish and batch publication                                   | Current manual, technical-processing, selection, suitability and publication boundaries are authoritative and reusable.        |
| Jobs                  | `jobs.py`, `worker.py`, `worker_ops.py`, `catalogue_jobs.py`                                                       | Lease/retry/fencing is reusable; R7 service identity/capability/cancellation is missing.                                       |
| Schema                | models plus migrations 0020, 0021, 0022, 0041, 0062, 0063, 0064, 0067 and head 0071                                | Existing graph is partial; R7A creates no migration.                                                                           |
| Tests                 | factory/research/visual-standard/media/Quick Publish/batch/worker unit and integration tests                       | Existing no-auto-approval/manual parity/worker guarantees are documented; new R7 negative/pilot/cleanup tests remain required. |
| Manifests/history     | five tracked reference JSONs, ignored local artifacts by inventory, P3.6B historical report                        | Historical identity/QA evidence is retained but is not current production truth or current authority.                          |

## Finding → contract → implementation gate

| Finding                                                                                         | Contract correction                                                                                    | Required gate                                                                                           |
| ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| `record-candidate` exists but combines attempt, storage, QA, media registration and enqueueing. | Separate durable provider-neutral registration with exact lineage, idempotency and compensation.       | Registration integration tests with injected DB/storage interruption and zero duplicate rows/objects.   |
| Backend has no generator call, while old CLIs contain network research.                         | Render stays external/interactive; research and provider handoffs are explicit, sanitized and bounded. | No provider SDK/runtime dependency in production backend; stub CI and real controlled handoff evidence. |
| Historical Reviewer campaign can approve/reject media.                                          | Reviewer is read/recommend only; Owner alone has product-effect media authority.                       | Fence/remove legacy Reviewer writes; direct API/service/CLI negative matrix.                            |
| Illustration jobs use a historical `published` state.                                           | Factory state never proves public media; only current layered publication projector does.              | DTO/UI/tests distinguish factory completion, technical approval and actual publication.                 |
| Existing reference/attempt evidence is useful but incomplete.                                   | Versioned subject/reference/rights/packet/handoff/result/QA/correction/recommendation chain.           | Schema/API checksums, immutability/versioning and privacy tests.                                        |
| Worker identity is operational, not an application capability.                                  | Non-user bounded service identity plus deny-by-default exact operation allowlist.                      | Service cannot call Owner mutations or access private media; audit every allowed operation.             |
| Preview/apply is inconsistent and no global dry-run proof exists.                               | One deterministic no-write dry-run over the same bounded manifest.                                     | Assert zero DB rows, objects and provider/network calls.                                                |
| Storage and DB do not share a transaction.                                                      | Durable prepare/commit/compensate registration plus exact-key orphan cleanup.                          | Restart/partial failure/cancel/cleanup tests and zero residual pilot evidence.                          |

## Contract deliverables

1. [R7 controlled-media-recovery contract](../design/R7-controlled-media-recovery-contract.md):
   workflow, entity states, transitions, authority, rights, registration, dry-run, release scope,
   decomposition, acceptance and R8 handoff.
2. [R7A source/capability inventory](../design/R7A-source-capability-inventory.md): exact paths,
   entry points, authority, mutations, dependencies, coverage, deployment relevance and classified
   gaps.
3. This package specification.
4. The dated R7A reconciliation report.
5. The R7A evidence index.
6. Reconciled current STATUS, ROADMAP, BACKLOG, DECISIONS and maintained Renovation README.
7. Targeted amendments to PRODUCT, DOMAIN_MODEL, ARCHITECTURE, SECURITY and Owner workspace docs.

## Provider-neutral minimum

R7 implementation must add or formalize:

- exact R7 job and subject version;
- source references plus explicit rights disposition;
- immutable generation packet and instruction checksums;
- external/interactive render handoff and result receipt;
- attempt, QA, correction and cancellation state;
- provider-neutral candidate registration into normal CatalogueMedia quarantine;
- Reviewer recommendation and Owner decision separation;
- exact cleanup/rollback events and operator status.

Provider/model values are evidence metadata. Provider outage must leave manual upload, current media
processing and existing public projections operational.

## Authority summary

- Anonymous/Ordinary: no R7 administrative access.
- Reviewer: protected read and append-only recommendation; no product-effect writes.
- Owner: job authorization, rights/Owner decisions and every approve/reject/select/suitability/
  publication action.
- Bounded service/worker: exact allowlisted operation on an authorized job only; no user
  impersonation or general Owner credential.
- External provider: receives only a sanitized packet and returns bytes/receipt through the bounded
  handoff; no database/storage/API authority.

## Manual parity

Manual and R7-produced candidates converge at ordinary CatalogueMedia quarantine/processing and use
the same byte validation, Owner moderation, selection, suitability and ADR-R2-002 publication.
Current tests already establish that manual generated media can reach review and publication without
a factory. R7 must add the converse proof that factory lineage does not bypass any gate.

## Minimal release scope

The next accumulated release requires the complete bounded R7 foundation, registration,
service/worker authority, rights/provenance chain, recommendation/Owner workflow, dry-run, recovery/
cleanup and a controlled non-production pilot. It may initially use one interactive adapter, a hard
batch limit of 25 and three attempts per packet version. It may not include autonomous publication,
private media, broad service credentials or an unattended bulk generator.

The controlled pilot is limited to at most 10 isolated subjects and must exercise licensed-input,
text-only, correction/retry, cancellation/resume and provider-outage/manual-fallback cases. It is a
separate authorization and cannot touch production or real Catalogue data.

## Implementation sequence

The proposed bounded stages are:

1. R7B — contract/schema/authority implementation;
2. R7C — provider-neutral candidate registration and state machine;
3. R7D — bounded worker and external/interactive handoff;
4. R7E — rights/provenance validation;
5. R7F — Reviewer recommendation and Owner workflow;
6. R7G — dry-run, retry, idempotency, cleanup and rollback;
7. R7H — controlled non-production pilot;
8. R7I — cumulative R7 acceptance.

Stage names are planning labels, not pre-authorizations. Each stage starts from the exact
independently accepted predecessor SHA, uses a separate branch, stops for independent review and
has no deployment relevance. The first stage must start from the exact final R7A documentation SHA
reported in the handoff.

## Release blockers

R7 cannot enter the accumulated candidate if any of these remains:

- Reviewer/service/worker can perform Owner-only media or publication actions;
- production backend depends on provider availability or carries provider secrets in app payloads;
- private media/personal data can enter research/generation;
- incomplete/unknown/forbidden rights can become a candidate;
- stale/conflicting replay widens authorization or duplicates events/media;
- cancellation/restart/partial failure leaves unknown objects or false success;
- manual media or existing public projections regress;
- controlled pilot cleanup is incomplete;
- cumulative R7 lacks independent acceptance.

## R8 handoff boundary

R8 receives the exact accepted R7 SHA, migration head, pilot/evidence archive, role/privacy tests,
provider/operation allowlists, secret locations, backup/rollback plan and documented residuals. R8
owns accumulated release-candidate, production configuration and post-deploy acceptance. It does not
replace missing R7 implementation or pilot evidence.

## Legal and technical questions retained

- first provider terms, retention and data-processing conditions;
- licence/transformation policy beyond the current PD/CC0/attribution-complete CC BY allowlist;
- prompt/instruction retention versus protected checksum-only evidence;
- exact additive schema shape;
- internal API versus operator CLI transport for the first release;
- failed-result/temp-object/provider-receipt retention;
- exact licensed non-production pilot subjects.

Legal ambiguity blocks the affected item, not the Owner decision to include R7. Engineering must not
silently convert ambiguity into an allowed rights state.

## Validation and stop

R7A validates only documentation consistency, links, formatting, Git lineage and a docs-only diff.
Application tests and production facts are inherited/not tested, not claimed as executed.

Stop after documentation commit/push and independent-review handoff. Do not start R7B, a provider
call, pilot, accumulated candidate, R8, merge, release or deployment automatically.
