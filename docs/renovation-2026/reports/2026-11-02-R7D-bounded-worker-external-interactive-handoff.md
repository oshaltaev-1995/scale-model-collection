# R7D bounded worker and external/interactive handoff — run report

**Run date:** 2026-11-02

**Verdict:** **R7D LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7d`

**Accepted base:** `32497288ea79dc34fa902bb3c53a2fa2a9d27edd`

**R7C tested application inherited:** `d204ef3506f41a41bbdcfa8098fb6b779bb48d84`

**RED commits:** `911bdf77263db394962ccd30516402cba2afd042`,
`eb0baf038153d38e4b71038619b9ede9efb01eb7`

**Implementation commit:** `82583b89f361054321a9b9ce6d882cf7f0513d7f`

**Tested application commit:** `fe22f2834c0ca565e63b2c1aceaf95386bf58267`

**Final documentation/branch commit:** recorded in the external evidence metadata and final handoff;
a Git commit cannot truthfully contain its own SHA.

**Alembic:** sole/current `20261102_0073`; no R7D migration

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. What changed

R7D adds an internal provider-neutral handoff boundary in
`backend/src/scale_model_collection/r7_handoff.py` and an internal CLI in
`backend/src/scale_model_collection/r7_handoff_cli.py`. The ordinary worker now handles one
`r7_result_ingress` job kind through the existing lease/heartbeat/fencing system. The R7C service
received one narrow compatibility correction so exact registered history remains replayable after a
later terminal parent state.

Implemented capabilities:

1. byte-identical canonical export from a recursive positive allowlist;
2. explicit bounds and recursive rejection of private, personal and credential-shaped fields;
3. a complete credential-free adapter protocol;
4. only `interactive_file_v1` and a deterministic no-network local stub;
5. durable dispatch, acknowledgement, timeout and sanitized status;
6. decoded raster validation, server-computed checksum/dimensions and server-derived result/key;
7. encrypted durable ingress intent on the existing `BackgroundJob` queue;
8. lease-fenced exact worker commit and exact-key cancellation reconciliation;
9. idempotent replay/conflict handling and stable immutable history;
10. byte continuity through an explicitly invoked R7C registration and normal media worker.

R7D adds no HTTP endpoint, frontend, schema/migration, provider SDK/credentials, live call, QA pass,
automatic registration, Reviewer/Owner product workflow or public projection.

## 2. Authority and privacy result

The adapter surface receives canonical bytes and bounded public-to-provider metadata only. It never
receives a database session, settings, object-storage client, application actor, authority grant,
credential or private-media identifier. External claims cannot choose result UUIDs, storage keys,
checksums, dimensions, state or application authority.

The service and worker reuse fixed narrow identities. Current Owner role, exact job authorization,
item facts, sealed packet membership, lineage, attempt ceiling, provider/mode, deadline and parent
phase are revalidated at every effect boundary. The worker proves its lease before storage access
and again inside the domain transaction. Reviewer, ordinary user, external provider and wrong
service/worker identities gain no operation.

Operator output is an allowlist of opaque IDs, states/reasons, deadlines, attempts and checksums.
Raw prompt/evidence, personal data, credentials, tokens, buckets, keys and authorization references
are not returned.

## 3. RED evidence

The two behavior-test commits precede implementation:

- `911bdf7...`: unit and integration collection failed because the R7D module did not exist;
- `eb0baf0...`: the corrected R7C terminal-parent regression produced `3 failed, 1 passed`.

The raw RED logs and exit-status files are retained in the evidence archive. They are not described
as passing gates.

## 4. Executed verification

| Verification                          | Result                                                                            |
| ------------------------------------- | --------------------------------------------------------------------------------- |
| R7D unit                              | `14 passed in 0.06s`                                                              |
| R7D PostgreSQL + Garage + worker      | `7 passed in 5.63s`                                                               |
| corrected R7C terminal-parent replay  | `4 passed in 3.85s`                                                               |
| manual CatalogueMedia fallback parity | `1 passed in 1.42s`                                                               |
| cumulative focused R7B–R7D            | `57 unit passed`; `137 integration passed, 2 deselected`                          |
| complete unit inventory               | `1404 passed in 6.89s`                                                            |
| complete integration inventory        | `685 passed, 2 skipped` across all 126 files                                      |
| complete backend total                | `2089 passed, 2 skipped`                                                          |
| Ruff format                           | `509 files already formatted`                                                     |
| Ruff lint                             | all checks passed                                                                 |
| mypy                                  | success in `186` source files                                                     |
| migration                             | fresh upgrade, head/current, `0073→0072→0073`, no drift passed                    |
| docs                                  | Prettier, local Markdown links and cumulative diff check executed during closeout |

The two integration skips are the existing opt-in mail tests guarded by
`SMC_RUN_MAIL_TESTS=1`; the isolated R7D stack deliberately contained only PostgreSQL and Garage.
They are unrelated to the handoff boundary.

### Full-suite execution note

The first monolithic backend attempt reached `410 passed` and then stopped making progress while an
unrelated notification-preference test waited after inherited connection-pool/resource
accumulation. That exact test passed alone in `1.60s`. The full integration inventory was therefore
rerun as deterministic ten-file fresh pytest processes. All 126 integration files completed, with
the two declared mail skips above. The interrupted log and the two initial command/environment
mistakes remain in the archive as non-passing evidence.

No frontend/application route/style changed, so Angular, browser and screenshot gates were not
applicable. A deterministic stub is not described as a live provider or pilot.

## 5. Critical behavior proof

- Canonical equivalent packets have byte-identical export/checksum; changed facts conflict.
- Nested unknown/private/credential fields and oversized content fail closed.
- The stub executes without an external socket and cannot access credentials or choose a key.
- Raster type is sniffed/decoded; size, dimensions and SHA-256 come from actual bytes.
- Dispatch/acknowledgement and result ingress replay exactly; changed bytes under the same command
  conflict.
- Cancellation before worker execution removes the exact object and creates no result.
- Cancellation after the exact put reconciles that exact object before a worker storage read.
- A stale lease cannot commit; a reclaimer with the live lease can complete the same durable intent.
- Timeout is terminal and a late result is denied.
- The final normal `CatalogueMedia.content_sha256` equals the R7D/R7C result checksum.
- R7D itself leaves QA, candidate registration and every product/publication effect absent.
- Manual CatalogueMedia upload/processing remains independent of R7 availability.

## 6. Schema and cleanup

No migration or model table was added. Fresh database upgrade, `0073→0072→0073`, current/head and
autogenerate no-drift passed. Before stack removal:

- all 19 `r7_*` tables: zero rows;
- `background_jobs`: zero rows;
- `catalogue_media`: zero rows;
- exact Garage bucket `smc-r7d-private-media-test`: `0 B / 0 objects`.

Only Compose project `smc-r7d` is stopped and removed. Its exact containers, volumes, network and
ports are checked after removal; unrelated resources are not touched.

## 7. Honest limitations and deferred work

- No live provider, commercial service, provider credential or network render was tested.
- No non-production pilot or production configuration/data/storage was inspected.
- R7D does not make legal conclusions or complete R7E rights/legal qualification.
- R7D does not perform technical/factual QA, automatic R7C registration, Reviewer recommendation,
  Owner review, dry-run/orphan discovery, cumulative R7 or R8.
- PostgreSQL and object storage are not globally atomic. R7D uses durable intent, deterministic
  identity, exact-key reconciliation and lease-fenced commit; broader recovery remains R7G.
- Two SMTP opt-in integration tests were not run in this package stack.

## 8. Evidence

Evidence index:
`docs/renovation-2026/evidence/R7D-evidence-index.md`

Local evidence root:
`artifacts/renovation-2026/R7D-20261102-01/`

The self-contained ZIP, payload hash manifest, extraction verification and external ZIP SHA-256 are
generated after the final documentation commit so they can record the exact final branch SHA.

## 9. Stop

**R7D LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Independent acceptance remains pending. R7E, live-provider work, pilot, R8, accumulated-candidate
assembly, release and deployment have not started.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
