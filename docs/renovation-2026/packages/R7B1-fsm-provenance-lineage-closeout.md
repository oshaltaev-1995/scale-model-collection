# R7B.1 — FSM lifecycle, provenance and lineage corrective closeout

**Date:** 2026-11-01

**Status:** `R7B.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

**Branch:** `codex/renovation-r7b1`

**Exact base:** `b02ba5dc6d87997771d1a1563dab14123179a7f0`

**RED regression commit:** `ef6348ee0ad87eb6a23bd6ecf0564512a020d31b`

**Tested application/tests SHA:** `82d462900e6ca07334cfacd769bfd4e6f95309dc`

**Alembic:** sole/current head `20261101_0072`; corrected in place because it is unreleased

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

**Release scope:** R7 is included in the next accumulated release by Owner decision.

## 1. Disposition and bounded scope

Independent review marked original R7B `NEEDS FIX`. This package preserves its useful additive
foundation and closes only the six demonstrated contract gaps: insert state, atomic edge outcomes,
correction continuation, URL identity, PostgreSQL lineage and the forbidden attempt edge. The R7B
package/report remain historical and are not rewritten as accepted.

No provider adapter/call, image generation, raster read/import, storage ingestion, CatalogueMedia
registration execution, API/UI, pilot, R8, production access or deployment is part of R7B.1. Manual
CatalogueMedia upload remains unchanged and independent. R7C has not started.

Migration `20261101_0072` had not been accepted, released or deployed. Read-only inspection found no
shared/non-ephemeral environment depending on its old form. Every package-owned PostgreSQL/Garage
volume that received the old form was destroyed and recreated. The corrective constraints and
functions are therefore committed in `0072`; no misleading compensating `0073` exists.

## 2. RED finding → correction → regression map

| Independent finding                                     | Corrected contract                                                                                       | Regression evidence                                                                                              |
| ------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Direct terminal insert was accepted                     | all eight mutable tables require their exact initial state in PostgreSQL                                 | eight negative direct-SQL inserts plus complete lifecycle integration                                            |
| Legal edge could not persist result fields              | typed per-resource outcome objects and edge-specific one-time PostgreSQL writes                          | handoff, result, attempt, registration, cleanup and rollback positive/negative/replay tests                      |
| `accepted→consumed` had no authorized actor             | exact `r7-orchestrator/CORRECTION_TRANSITION` allowlist and atomic consume/create-next-attempt operation | actor matrix, exact replay/conflict, ordinal/ceiling and deferred cardinality assertions                         |
| `/Model` and `/model` hashed identically                | structural URL canonicalizer preserves path/query case                                                   | host/scheme/default-port/IDNA/percent/local-ID and malformed URL tests                                           |
| cross-job/cross-subject/cross-result graph was accepted | fail-closed lineage trigger validates the complete graph on insert/update                                | cross-job, subject, packet/reference/rights, attempt/handoff/result, QA, registration and compensation negatives |
| `correction_required→completed` was allowed             | `correction_required` is terminal; accepted correction produces a new attempt                            | exhaustive Python/PostgreSQL state-pair parity and atomic successor lifecycle                                    |

The initial regression log records `6 failed, 1 passed` before implementation. The same bounded
contract later passes, and the full focused R7/Reviewer/factory selection passes `50/50`.

## 3. Executable state contract

### 3.1 Initial and terminal states

| Aggregate              | Required insert state | Terminal states                                                       |
| ---------------------- | --------------------- | --------------------------------------------------------------------- |
| Job                    | `draft`               | `cancelled`, `completed`, `failed`                                    |
| Handoff                | `prepared`            | `result_received`, `cancelled`, `timed_out`, `failed`                 |
| Attempt                | `prepared`            | `correction_required`, `completed`, `rejected`, `cancelled`, `failed` |
| External result        | `received`            | `accepted_for_qa`, `rejected`, `failed`                               |
| Correction             | `open`                | `rejected`, `consumed`, `cancelled`                                   |
| Candidate registration | `prepared`            | `registered`, `cancelled`, `failed`                                   |
| Cleanup                | `planned`             | `cancelled`, `completed`, `partial`, `failed`                         |
| Rollback               | `planned`             | `cancelled`, `completed`, `partial`, `failed`                         |

`r7_state_transition_allowed(table, from, to)` is the PostgreSQL edge source consumed by the update
trigger. Integration tests compare it with every pair in all eight Python FSMs, so permitted and
forbidden edges cannot silently drift. Initial-state, transition evidence, version increment,
failure shape and terminal immutability are database-enforced even for direct SQL.

### 3.2 Typed edge outcomes

| Exact edge                                            | Required typed outcome              | Atomic one-time fields                 |
| ----------------------------------------------------- | ----------------------------------- | -------------------------------------- |
| handoff `prepared→dispatched`                         | `R7HandoffDispatchOutcome`          | `provider_receipt_fingerprint`         |
| external result `received→quarantined`                | `R7ExternalResultQuarantineOutcome` | `quarantine_locator_fingerprint`       |
| attempt `qa_pending→correction_required`              | `R7AttemptCorrectionOutcome`        | `correction_request_id`                |
| registration `registering→registered`                 | `R7CandidateRegistrationOutcome`    | `catalogue_media_id`                   |
| cleanup/rollback `executing→completed/partial/failed` | `R7CompensationOutcome`             | `result_fingerprint`, `residual_count` |

Arbitrary column dictionaries are not accepted. Outcome facts participate in the effective request
fingerprint: identical idempotency-key/payload/outcome replays return the recorded result; a changed
outcome is a deterministic conflict. A completed compensation requires zero residuals; partial
requires a positive count; failure codes exist only on defined failure edges.

## 4. Correction continuation

The old attempt ends at `correction_required` and never becomes completed. Owner owns
accept/reject/cancel product decisions. The bounded service may only consume an exact accepted
request. `consume_correction_and_create_attempt` locks the correction, old attempt, packet and job,
revalidates lineage/ceiling, transitions the correction to `consumed`, and inserts exactly one new
`prepared` attempt at old ordinal `+1` in the same transaction.

The successor carries the exact job, packet and correction IDs. The previous attempt and evidence
remain unchanged. Deferred PostgreSQL constraints require an old failed/correction-required attempt
to point to its correction, a non-consumed correction to have no successor, and a consumed
correction to have exactly one successor. Exact replay is safe; changed command facts conflict.

## 5. URL checksum policy

Only structurally valid HTTP(S) identifiers receive URL normalization:

- scheme and hostname are lowercase; Python built-in IDNA is the declared hostname policy;
- default port 80/443 is removed; a non-default numeric port is retained;
- path and query bytes remain case-sensitive;
- valid percent escapes retain meaning with uppercase hexadecimal digits and are not decoded;
- fragments, userinfo, controls, spaces, backslashes, malformed escapes and invalid hosts fail;
- local identifiers are only trimmed and otherwise remain byte-for-byte meaningful.

This policy is versioned in the checksum contract. R7B.1 performs no backfill and rewrites no stored
reference checksum.

## 6. PostgreSQL lineage and authority

`r7_validate_lineage()` validates current authoritative relationships for subject, reference,
rights, packet membership, attempts, handoffs, external results, both QA records, corrections,
registration, recommendation, cleanup/rollback and supersession. Job, Catalogue item, subject,
packet, attempt, result and exact media must agree. Unknown or unverifiable combinations fail
closed; the repository check is defense in depth.

The non-user mutation matrix remains deny-by-default:

| Actor                            | Foundation writes allowed in this slice                       | Product-effect operations                                              |
| -------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Anonymous / ordinary participant | none                                                          | none                                                                   |
| Reviewer                         | immutable recommendation only; retained legacy preview only   | approve/reject/select/suitable/publish/unpublish forbidden             |
| Owner                            | exact job/correction/compensation decisions defined by policy | only existing Owner CatalogueMedia services, never R7 worker authority |
| `r7-orchestrator` service        | exact job/handoff/attempt/correction/registration transitions | forbidden                                                              |
| `r7-ingress-worker`              | exact attempt/result/cleanup transition families              | forbidden                                                              |
| `r7-recovery`                    | exact job/cleanup/rollback recovery families                  | forbidden                                                              |
| External provider                | no application actor identity                                 | forbidden                                                              |

The existing Reviewer fence remains before replay/locking/mutation. Integration tests prove a
Reviewer cannot turn historical Owner evidence into success. Historical factory `published` status
still cannot create a public projection without current selection, suitability and publication.

## 7. Verification and stop boundary

Executed on package-owned PostgreSQL `smc_r7b1_test`, Garage bucket
`smc-r7b1-private-media-test`, package-specific ports, volumes and network:

- initial RED: `6 failed, 1 passed`;
- final focused R7/Reviewer/factory gate: `50 passed`;
- migration round-trip: `2 passed` (fresh, `0071→0072`, downgrade, re-upgrade);
- full backend: `1935 passed, 2 skipped`, with two inherited Starlette deprecation warnings;
- Ruff format: `496 files already formatted`; Ruff lint: pass;
- mypy: `182 source files`, no issues;
- sole/current head `20261101_0072`; Alembic drift: none;
- documentation links, Prettier and `git diff --check`: required final documentation gates.

The two skips are separately enabled Mailpit integration cases. Frontend/browser/build gates are a
scoped exclusion because R7B.1 changes no frontend, endpoint, public DTO or localization asset.

After evidence assembly the package-owned R7 tables, synthetic CatalogueMedia and bucket are
verified empty; exact containers/volumes/network are removed and package ports are verified free.

## 8. Verdict

`R7B.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

`RELEASE SCOPE: R7 INCLUDED BY OWNER DECISION`
