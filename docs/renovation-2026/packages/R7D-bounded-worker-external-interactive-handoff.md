# R7D — Bounded worker and external/interactive handoff

**Date:** 2026-11-02

**Status:** implementation in progress; independent acceptance pending

**Branch:** `codex/renovation-r7d`

**Exact accepted base:** `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`

**Inherited tested application:** `d204ef3506f41a41bbdcfa8098fb6b779bb48d84`

**Inherited Alembic head:** `20261102_0073`

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Pre-implementation reconciliation

| R7D requirement | Base classification | Source-confirmed reconciliation |
| --- | --- | --- |
| sealed generation packet and immutable membership | `COMPLETE` | `R7GenerationPacket`, packet-reference membership and the R7B.4 sealing trigger provide the authoritative boundary |
| attempt/handoff/result FSM | `COMPLETE` | the accepted R7B state machines already represent prepared, dispatch, acknowledgement, result, timeout, cancellation and QA-input states |
| exact operation authority | `COMPLETE` | current-role resolution, fixed `r7-orchestrator`/`r7-ingress-worker` identities and database triggers are deny-by-default |
| deterministic positive-allowlist provider export | `MISSING` | no provider-visible DTO or canonical export builder exists |
| interactive file and deterministic local adapter | `MISSING` | historical factory utilities are not an accepted provider boundary |
| durable dispatch/ack orchestration | `PARTIAL` | exact transitions and receipts exist; no bounded application service coordinates them |
| exact result ingress | `PARTIAL` | result receipt and R7C temporary-key contract exist; no decoder/transport creates them from untrusted bytes |
| background-job lease/restart/fencing | `PARTIAL` | the shared worker has renewable leases and fenced terminal writes; an R7 handler must additionally fence its domain commit |
| timeout/cancel/resume | `PARTIAL` | terminal transitions exist; no R7D execution/reconciliation service currently applies them |
| R7C replay after terminal parent | `CONFLICT` | accepted R7C replay permits only paused/completed parents, while immutable registered history must replay under every later terminal parent state |
| QA, registration and product effects | `OUT OF SCOPE` | R7D must stop at `accepted_for_qa`; R7C remains explicit and later QA/product decisions remain separate |
| public participant API or live provider | `OUT OF SCOPE` | R7D is internal operator/worker transport only and uses no provider credentials or network calls |

No implementation blocker was found. The existing FSM, immutable transition audit and shared
`BackgroundJob` queue are sufficient. R7D therefore does not introduce a parallel worker or state
machine. A schema successor is not currently justified: the handoff request fingerprint, immutable
dispatch outcome, acknowledgement transition receipt, exact result receipt and encrypted durable
job intent already retain every required fingerprint and restart boundary.

## 2. Bounded implementation contract

R7D will add one internal service and CLI boundary. Provider adapters receive only canonical bundle
bytes and return bounded receipt/result values. They never receive a database session, application
settings, object-storage client, credential, actor or authority reference. The only adapters are
`interactive_file_v1` and a deterministic local stub used by tests/CI.

The provider bundle is built from a recursive positive schema. It contains only opaque handoff and
attempt correlation, approved subject facts, bounded rendering instructions, checksums, provider
metadata, constraints, deadline and request token. ORM rows and `packet_json` are never serialized
wholesale.

Result ingress derives its result identity and sole R7C temporary key server-side. The ingress
request is persisted as an encrypted existing `BackgroundJob` intent before the exact object write.
The worker revalidates the job, item, sealed packet, attempt, handoff, deadline, cancellation and its
own live lease immediately before the database effects. It decodes and hashes the stored bytes,
then atomically records the immutable result and transitions the existing FSM to the QA-input
boundary. It writes no QA, registration, moderation, selection, suitability or publication facts.

## 3. Replay and cross-system boundary

The shared queue intent is idempotent for one exact handoff/result command. Replay with identical
facts converges; reuse with changed bytes or facts conflicts. A crash after the exact object write
leaves a durable encrypted intent from which only that key can be inspected or removed. A stale
worker must prove its lease owner/token in the same transaction as the domain commit. Cancellation
before commit removes only that exact temporary object; a committed result remains truthful
immutable evidence and is never silently relabelled.

R7D does not claim PostgreSQL/object-storage atomicity. It uses deterministic identities, an
encrypted durable intent, exact-key verification and bounded compensation. Prefix or bucket scans
are forbidden.

## 4. Stop boundary

R7D ends when one exact external result is `accepted_for_qa`. It does not create successful QA
evidence, invoke R7C, create CatalogueMedia, run a provider, expose a participant API, implement
R7E–R7I, assemble a candidate, run R8, release or deploy.

Production remains unchanged and is neither tested nor deployed.
