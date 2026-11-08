# R7H — Controlled non-production pilot rerun

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h1-r7h-rerun`

**Historical R7H documentation base:**
`0b46fd19cef9e820e1d8f70d564c17960fec5fe4`

**R7H.1 RED / correction / documentation:** `dcd4656a78f82c122c17b8b9d309b72a2d44426c` /
`8848b10b94c35e941add3fec18c45551a81d2607` /
`0d85ce46ee2c083dbc3f5348fe3a5fb49a066442`

**R7H rerun harness and tested source:**
`95886331ab1d408ef11c1193f1c3821b120cd0c7`

**Schema:** sole/current `20261108_0077`

**Status:** `NEEDS FIX`; independent acceptance pending

## 1. Boundary

This package is the conditional Phase B authorized by the Owner after the bounded R7H.1
correction became green and its application/schema source was frozen. It reruns the complete
P1–P8 controlled-media pilot on fresh isolated PostgreSQL and Garage state. No application,
domain, schema, dependency or frontend source changed after `8848b10...`; the only later source
addition is the test-only pilot harness.

The historical R7H `NEEDS FIX` report, original ledger and original evidence ZIP remain historical
records. They are not rewritten by this rerun.

Hard boundaries retained:

- eight fresh package-owned synthetic Catalogue subjects, no real records;
- no live generator, model, search, research or external image-host call;
- deterministic package-authored rasters and interactive/manual handoff only;
- no selection, suitability, publication or revocation;
- no production access, release, deployment, R7I or R8.

## 2. Pilot matrix

| Case | Mode / result                       | Demonstrated disposition                                                                                                                                                                                                |
| ---- | ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P1   | licensed visual conditioning        | complete rights-qualified path, QA pass, registration, normal media processing, Reviewer recommendation and explicit Owner approval; not published                                                                      |
| P2   | research-grounded text-only         | zero reference membership and zero supplied pixels; dossier-bound packet follows the same complete path; no false reference provenance                                                                                  |
| P3   | licensed; technical correction      | first raster fails deterministic technical QA; immutable failed attempt and accepted correction create exact attempt 2; corrected raster passes and reaches review                                                      |
| P4   | licensed; factual/visual correction | first technically valid result records blocking visual ambiguity; correction lineage remains explicit; attempt 2 passes without automatic gate downgrade                                                                |
| P5   | licensed; cancellation              | cancellation before result adoption removes the exact temporary object and creates no result, candidate, media or product effect; resume/manifest/fresh-authority guarantees are covered by the retained recovery suite |
| P6   | Owner-guided reconstruction         | interactive-only attestation, no platform reference pixels/URLs and no legal-clearance claim; manually supplied local raster follows the ordinary result/QA/media/review path                                           |
| P7   | incomplete legacy rights            | dispatch fails before storage/result/provider/candidate/media effects; internal evidence remains protected                                                                                                              |
| P8   | licensed; replay/stale facts        | exact dispatch and receipt replay are idempotent; conflicting receipt is rejected; changed current item facts make worker adoption fail closed with no media                                                            |

Five positive subjects reached `CatalogueMedia`, Reviewer recommendation and explicit Owner review.
All five retained zero selection, zero suitability and zero publication. Three negative subjects
stopped before any public/product effect. These pilot paths are useful retained evidence, but they
do not override the failed mandatory final backend gate described below.

## 3. Production-shaped path

Positive subjects use the current service and worker boundaries:

1. Owner-scoped job and immutable subject identity;
2. mode-specific evidence and sealed packet;
3. provider-neutral interactive handoff;
4. exact result receipt into real isolated Garage;
5. ordinary background worker adoption;
6. technical and factual/visual QA;
7. exact candidate registration;
8. ordinary `process_catalogue_media` worker processing to `pending_review`;
9. protected R7 review API, Reviewer recommendation and explicit Owner approval.

The pilot never calls a provider and never bypasses the normal CatalogueMedia worker. Owner
approval remains a media-review result only; it does not select, mark suitable or publish.

## 4. Correction, cancellation and replay

P3 and P4 each retain attempt 1 at `correction_required`, an accepted and consumed exact correction
request, and attempt 2 at `completed`. The successor is tied to the same packet and subject; the
attempt ceiling remains `3`. Exact correction consumption replay returns the same successor.

P5 proves cancellation before worker adoption with exact-key removal and no partial durable result.
The cumulative R7G–R7G.4 gates separately exercise current authority, full-original-manifest resume,
lease loss/reclaim, timeout, duplicate delivery, the 3+1 ceiling, cleanup/rollback and retained
authority-job maintenance. P8 proves exact receipt replay, conflicting receipt rejection and stale
current-facts fencing on the fresh pilot stack.

## 5. Dry-run interpretation

The current product dry-run is the R7G exact cleanup/rollback plan, not a generation-job planning
API. The rerun therefore records two different controls without inventing a new contract:

- before every pipeline case, a harness preflight captures the exact requested subject/mode and a
  zero product/storage inventory;
- before every cleanup/rollback mutation in the retained recovery gates, the production
  `R7RecoveryService.dry_run()` is deterministic and read-only.

The lack of a general generation-job dry-run remains a precisely documented interface limitation;
it did not authorize scope broadening or silent writes.

## 6. Storage, privacy and public state

Garage 2.3 is used for actual handoff and CatalogueMedia processing. Exact test-owned keys are
deleted and verified unavailable. Garage does not supply immutable `VersionId`; destructive R7G
cleanup therefore remains fail closed and records a residual rather than claiming atomic deletion.
Enabled/Suspended/Disabled/null/newer-version S3 semantics remain covered by the deterministic
contract tests; real AWS/MinIO are not claimed.

Provider-visible Owner-guided/text-only bundles contain no source URL, storage URL or reference
pixels. Ordinary and Guest R7 queue reads are denied; Reviewer mutation is denied; the public
product-effect counts remain zero. Qualified legal review was not exercised.

## 7. Blocking final gate

The single shared full backend suite found a repository-level compatibility defect after the
R7H.1 application/schema checkpoint had been frozen:

- Alembic correctly reports sole/current head `20261108_0077` with no drift;
- `scripts/p7_6_postgres_smoke.py`, `scripts/p7_13_backup_restore_smoke.py` and
  `scripts/infra2b_cloud_restore_drill.py` still declare `CURRENT_REVISION = "20261103_0076"`;
- `test_deploy_safety.py` also retains the old expected head; and
- the final suite therefore ended `4 failed, 2323 passed, 2 skipped`.

An exact focused reproduction ends `4 failed` for the same four assertions. Per the Owner's Phase-B
stop rule, this foundation/tooling defect was not patched inside the pilot. The bounded Reviewer /
Owner browser journey was not started after the stop condition. A separately authorized correction
must align the operational restore/deploy smoke contract with additive head `0077`, retain the real
previous-head `0076 -> 0077` safety path, and rerun the required final gates.

## 8. Acceptance boundary

The rerun is `NEEDS FIX`, not release authorization. Frontend application source is unchanged and
accepted R7G.4 Angular/i18n/build provenance is inherited; no new browser acceptance is claimed.
R7H.1 focused correction evidence remains useful, but the shared final-suite failure also prevents
claiming the combined execution as locally complete.

Production remains unchanged and `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started and
require independent acceptance plus separate Owner authorization.
