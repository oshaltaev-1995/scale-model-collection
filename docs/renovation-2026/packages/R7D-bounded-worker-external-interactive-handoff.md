# R7D — Bounded worker and external/interactive handoff

**Date:** 2026-11-02

**Status:** local `PASS`; candidate for independent acceptance

**Branch:** `codex/renovation-r7d`

**Exact independently accepted base:** `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`

**Inherited R7C tested application:** `d204ef3506f41a41bbdcfa8098fb6b779bb48d84`

**R7D RED commits:** `911bdf77263db394962ccd30516402cba2afd042`,
`eb0baf038153d38e4b71038619b9ede9efb01eb7`

**R7D implementation:** `82583b89f361054321a9b9ce6d882cf7f0513d7f`

**Exact tested application:** `fe22f2834c0ca565e63b2c1aceaf95386bf58267`

**Alembic head/current:** `20261102_0073`; unchanged, no R7D migration

**Production:** unchanged; `NOT TESTED`, `NOT DEPLOYED`

## 1. Outcome and boundary

R7D implements one provider-neutral, operator-assisted handoff from an already sealed R7 generation
packet to one exact external raster result. It provides deterministic sanitized export, immutable
dispatch and acknowledgement evidence, bounded result ingress, durable worker execution,
lease/fencing enforcement, timeout, cancellation and sanitized status. The only adapters are
`interactive_file_v1` and a deterministic local test stub.

The backend does not call an image generator, does not contain provider credentials and gives an
external operator/provider no database, actor or object-storage authority. R7D ends at the existing
`accepted_for_qa` boundary. It does not create successful QA evidence, call R7C automatically,
create `CatalogueMedia`, moderate/select/mark suitable/publish anything, add participant HTTP/UI,
run a pilot or begin R7E.

## 2. Base reconciliation

| R7D requirement                                   | Base classification | Implemented result                                                                                |
| ------------------------------------------------- | ------------------- | ------------------------------------------------------------------------------------------------- |
| sealed generation packet and immutable membership | `COMPLETE`          | reused and revalidated before every new effect                                                    |
| attempt/handoff/result FSM                        | `COMPLETE`          | reused without a parallel state machine                                                           |
| exact operation authority                         | `COMPLETE`          | fixed bounded service/worker actors and existing deny-by-default grants reused                    |
| deterministic positive-allowlist provider export  | `MISSING`           | added canonical recursive-positive-schema bundle and explicit byte/field/collection limits        |
| interactive file and deterministic local adapter  | `MISSING`           | added a credential-free protocol plus only the two authorized adapters                            |
| durable dispatch/acknowledgement                  | `PARTIAL`           | added exact immutable request/receipt fingerprints and replay/conflict behavior                   |
| exact result ingress                              | `PARTIAL`           | added decoded-raster validation, server-derived identity/key and encrypted durable queue intent   |
| shared worker lease/restart/fencing               | `PARTIAL`           | added R7 handler with lease proof at preflight and atomic domain commit                           |
| timeout/cancel/resume                             | `PARTIAL`           | added bounded terminal processing and exact-key cancellation reconciliation; no implicit resume   |
| R7C replay after later terminal parent state      | `CONFLICT`          | corrected exact already-registered historical replay without permitting a new registration effect |
| QA, registration and product effects              | `OUT OF SCOPE`      | remain outside R7D and are explicitly absent                                                      |
| public participant API or live provider           | `OUT OF SCOPE`      | absent; all gates use the deterministic local stub and interactive-file contract                  |

No schema successor was justified. Existing typed R7 rows, immutable transition audit and the
leased `BackgroundJob` queue retain the required command, result, restart and audit boundaries.

## 3. Canonical provider-visible export

`build_provider_bundle()` accepts only a typed `R7ProviderExportInput` and creates canonical UTF-8
JSON bytes from an explicit recursive positive schema. The exported document is limited to:

- protocol/schema version and opaque handoff/attempt correlations;
- bounded rendering subject facts and approved instructions;
- packet, reference and instruction checksums;
- approved provider/model/model-version metadata;
- output constraints, deadline and an idempotency token.

Unknown or nested private/personal/credential fields fail closed. ORM rows and the stored packet
JSON are never serialized wholesale. Equivalent inputs produce byte-identical bytes/checksum;
changed input produces a distinct request fingerprint. Tests cover private identifiers, email,
session, credentials, DSNs, buckets/keys, authorization references, receipt tokens and unrelated
evidence.

## 4. Provider-neutral adapter and authority

`R7ProviderAdapter` exposes only prepare/export, dispatch receipt, acknowledgement, result-envelope
parsing and sanitized status. Adapters receive canonical bytes and bounded metadata, never a
database session, application settings, storage client, credential, actor or grant.

- `InteractiveFileAdapter` models an explicit offline/operator file exchange.
- `DeterministicStubAdapter` is pure in-process test/CI behavior; a socket-opening regression proves
  the exercised stub path performs no network operation.
- Provider-supplied IDs, keys, checksums, dimensions and states are treated as claims. Server code
  derives result identity and the sole temporary key.

Fixed `r7-orchestrator` and `r7-ingress-worker` identities retain their existing narrow operation
families. Neither can approve/reject media, select, decide suitability, publish/unpublish, create a
Reviewer recommendation or access private `CollectionItem` media.

## 5. Durable execution and replay

Before export, dispatch, acknowledgement, ingress and worker commit, R7D checks the exact current
job grant/phase, active authorized Owner, unchanged item facts, subject/packet/attempt/handoff
lineage, packet seal and recomputed membership, attempt ceiling, mode/provider, deadline and
cancellation state.

Immutable fingerprints bind the export bytes, dispatch request, external receipt,
acknowledgement, provider/model version and exact decoded result. An identical idempotency replay
returns the recorded outcome. Changed facts under the same command conflict. Scope denial remains
non-disclosing.

Ingress validates size, sniffed/decoded raster type and dimensions and calculates checksum from the
bytes. It persists an encrypted `BackgroundJob` intent before the temporary-object write. The
server alone derives the result UUID and exact R7C-compatible temporary key. Only one pending result
is allowed for an exact handoff under its lock.

The existing worker processes `r7_result_ingress` with the standard lease, heartbeat, bounded
attempt, retry and redacted-error machinery. It proves the live lease before storage read and again
inside the parent-first locked transaction that creates the immutable result and transitions the
handoff/attempt/result graph. A stale worker cannot commit or remove a newer owner's object.

## 6. Cancellation, timeout and cross-system integrity

Cancellation/terminal state wins before a pending worker and removes only the exact derived
temporary object. If the exact put already committed, the durable intent makes that effect
reconcilable before the worker reads it. Prefix and bucket scans/deletes are not used. A result
committed before a later terminal parent transition remains truthful immutable history.

Timeout is idempotent and rejects a late result. Cancelled, timed-out and failed handoffs do not
resume implicitly. A later operation requires a separately authorized attempt/handoff; old
evidence is not rewritten.

The integration proof follows identical raster bytes through R7D ingress, explicit QA fixtures,
explicit R7C registration and the ordinary media worker. The final
`CatalogueMedia.content_sha256` equals the R7D result/registration checksum. The explicit QA/R7C
steps in this regression are test setup; the R7D service itself never performs them.

R7C was narrowly corrected so replay of an already registered result remains exact after later
`cancel_requested`, `cancelled`, `completed` or `failed` parent state. This does not authorize a
new media/job or bypass current authorization for a new registration.

## 7. Operator surface

`smc-r7-handoff` provides `export`, `acknowledge`, `ingress`, `timeout` and `status`. Mutations
require both `--apply` and the exact confirmation `EXECUTE EXACT R7 HANDOFF`. Output is allowlisted
to opaque IDs, state/reason codes, deadlines/attempt counts, checksums and cleanup-required state.
It excludes prompts/evidence payloads, personal data, credentials, tokens, buckets, keys and
authorization references.

## 8. Verification result

| Gate                                                 | Result                                                     |
| ---------------------------------------------------- | ---------------------------------------------------------- |
| RED unit contract                                    | expected collection errors before implementation           |
| RED PostgreSQL/worker contract                       | expected collection errors before implementation           |
| RED R7C terminal-parent replay                       | `3 failed, 1 passed` before correction                     |
| focused R7D unit                                     | `14 passed`                                                |
| R7D PostgreSQL + Garage + worker                     | `7 passed`                                                 |
| R7C terminal-parent replay                           | `4 passed`                                                 |
| manual CatalogueMedia fallback                       | `1 passed`                                                 |
| cumulative R7B–R7D focused suite                     | `57 unit passed`; `137 integration passed, 2 deselected`   |
| complete unit inventory                              | `1404 passed`                                              |
| complete integration inventory, fresh-process chunks | `685 passed, 2 skipped`                                    |
| complete backend total                               | `2089 passed, 2 skipped`                                   |
| Ruff format/lint                                     | `509 files already formatted`; all checks passed           |
| mypy                                                 | no issues in `186` source files                            |
| migration                                            | fresh head, `0073→0072→0073`, current/head/no-drift passed |

The two skips are existing opt-in SMTP tests; this stack did not include Mailpit. The first
monolithic integration process reached `410 passed` before inherited connection-pool/resource
accumulation stalled an unrelated notification-preference test. That test passed alone. The full
126-file integration inventory was therefore executed in bounded ten-file fresh pytest processes,
and every file completed; the two opt-in mail tests were the only skips. The interrupted attempt is
retained as non-passing evidence rather than hidden.

No frontend file, API route or visual surface changed, so Angular/browser/screenshot gates are not
applicable to this backend/internal-operator package.

## 9. Cleanup and residual limits

The isolated `smc-r7d` database ended with zero rows in all 19 `r7_*` tables, `background_jobs` and
`catalogue_media`. The exact Garage test bucket ended at `0 B / 0 objects`; package containers,
volumes and network are removed during closeout and package ports are verified free. Production and
unrelated Docker resources are untouched.

R7D is not a live-provider test or pilot. Provider/legal qualification, automatic QA execution,
Reviewer recommendations, Owner workflow, broad orphan discovery/dry-run, pilot, cumulative R7,
R8, release and deployment remain separately gated.

## 10. Stop

**R7D LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

R7E is not started. Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
