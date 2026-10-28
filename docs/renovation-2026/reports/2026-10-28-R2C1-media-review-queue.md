# R2C.1 Catalogue Media Review Queue & Batch Preview — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2c1`

**Exact base:** `1c1e8ea187193971e70b9ac74044aae42b1b30b`

**Residual-polish commit:** `f0d390dc8430ed1e6dabc2ae306da90b822d6eb9`

**Queue/preview implementation commit:** `3fa485dfcd62fc06c7b53057a124ddc2faaa2c0a`

**Documentation closeout:** this report is committed afterward. Final pushed HEAD, upstream
equality and clean status are recorded by the Git handoff because a commit cannot contain itself.

## Executive result

The media-review route is now a compact visual queue rather than an in-memory slice of all matching
items. Owner can search and filter a large Catalogue, keep page/focus/selection in the URL, open an
exact model without losing context and select at most 20 models for an honest read-only preview.
The preview states which exact items are ready or blocked and whether each would add, replace,
retain or withhold an image. It contains no batch-publish control or hidden mutation chain.

Reviewer sees the same protected evidence as read-only. Ordinary and Guest direct access remains
denied. Current manual publication, durable Quick Publish, historical cohort fallback, old-image
preservation during replacement and append-only history are unchanged.

## Implementation surfaces

- `backend/src/scale_model_collection/catalogue_media_review.py` — set-wise exact readiness for a
  bounded list, using the same blocker and fingerprint contract as one-item publication;
- `backend/src/scale_model_collection/api/catalogue_illustration_review.py` — SQL pagination,
  filters/counts, bounded queue projection and protected read-only batch preview;
- `backend/tests/integration/test_catalogue_media.py` — state/effect/role/input/non-mutation and
  251-item query-budget regressions;
- `frontend/src/app/catalogue/media-review-page.*` — visual cards, URL state, bounded selection,
  localized blocker preview and responsive/read-only behavior;
- `frontend/src/app/core/catalogue-media.service.*` — queue contract and preview client;
- `frontend/e2e/r2c1-media-review-queue-real-api.spec.ts` — real isolated queue/preview/role/
  responsive acceptance;
- `Makefile` — reproducible `r2c1-real-e2e` gate with a fresh localized Angular build.

No model, migration, worker, public Catalogue DTO or publication mutation changed. Alembic remains
at sole head `20261028_0063`.

## Queue and query evidence

The list query applies state/source/scope/search predicates and pagination in PostgreSQL. Related
candidate counts, latest media, current selection/decision, exact readiness, item publication,
public projection and derivative grants are then resolved for the bounded page in sets. A test
compares a small fixture with 251 synthetic items and asserts that the large case uses no more than
two additional SQL statements; work does not scale as one query per card.

The tested queue states include no image, processing, review required, ready, published,
replacement and failure. Candidate source filtering distinguishes trustworthy manual, factory and
migration lineage without inventing provenance for unknown data.

## Batch preview and role matrix

| Capability                                  | Guest | Ordinary | Reviewer | Owner |
| ------------------------------------------- | ----: | -------: | -------: | ----: |
| Protected queue/list/detail                 |   401 |      403 |      Yes |   Yes |
| Read-only exact batch preview               |   401 |      403 |      Yes |   Yes |
| Existing global-media/publication mutations |    No |       No |       No |   Yes |
| New batch publication mutation in R2C.1     |    No |       No |       No |    No |

Preview input is 1–20 unique item IDs. It is non-mutating, preserves caller order, rejects
duplicates/oversize/missing rows and returns exact fingerprints, blockers, public media identity,
publication state and effect. Tests cover new, blocked, unchanged and replacement projections,
including preservation of the actually public old image while a replacement is staged.

## Verification results

| Check                                                 | Result                         |
| ----------------------------------------------------- | ------------------------------ |
| Backend Ruff / mypy                                   | `PASS`; mypy checked 170 files |
| Catalogue-media integration                           | `PASS` — 31 tests              |
| Quick Publish/media-review regressions                | `PASS` — 29 tests              |
| Alembic current/head                                  | `PASS` — `20261028_0063`       |
| Focused Angular                                       | `PASS` — 21 tests              |
| Full Angular                                          | `PASS` — 90 files / 520 tests  |
| Angular lint / format                                 | `PASS`                         |
| EN/RU i18n catalogue parity                           | `PASS` — 3,167 / 3,167         |
| Localized EN/RU builds                                | `PASS`                         |
| Real isolated API/storage/worker/browser acceptance   | `PASS` — 3/3                   |
| Axe serious/critical, keyboard/focus, narrow overflow | `PASS`                         |
| Original-resolution visual inspection                 | `PASS`                         |
| `git diff --check` before implementation commit       | `PASS`                         |

The isolated browser fixture used PostgreSQL, Garage, the real media worker, FastAPI and freshly
built localized Angular. It created only synthetic records and bytes, exercised real protected
responses without API interception, and cleaned up its fixture.

## Visual review and SHA-256

Evidence root: `artifacts/renovation-2026/R2C1-20261028-01/`.

| Capture                                    | SHA-256                                                            |
| ------------------------------------------ | ------------------------------------------------------------------ |
| `01-owner-queue-en-light-1440.png`         | `9ce567d3229062f251eb2bb8f0169e1b0c99fa20e497ff0e5f3bd87a9ab8d8b7` |
| `02-owner-batch-preview-en-light-1440.png` | `993725d3f1acfc66f5da0450794937a176e1e34c6dfc471f294f40dd8947cc9c` |
| `03-owner-queue-en-dark-768.png`           | `40afe19bbb93735f0bd1ee66eb76dafc65cbc70c7246d1f4f9b8c558ef9e54c6` |
| `04-owner-ready-filter-ru-light-390.png`   | `76c697c83fd4bb772da25f3784e57222d6f186f92b5b9ca2bde83b2e446fbf3d` |
| `05-owner-ready-filter-ru-light-320.png`   | `0979b4791f0fa673e55047bbb1899b4281bc3fb8469e2c34ab79ee7bdc131ed0` |
| `06-reviewer-read-only-en-light-390.png`   | `9f06d8a166e1bb120755d01c688a9b0731eade780371521a6ba0ef290a4c9b85` |

The captures were inspected at original resolution. Desktop shows a dense four-card queue and the
exact preview without a fake publish action. Dark tablet styling remains legible. RU 390/320 cards
keep primary content and controls visible without horizontal overflow or an empty selection bar.
Reviewer shows neutral read-only detail with no mutation controls. Named viewports are CSS sizes;
PNG dimensions in the manifest include Playwright device scaling.

## R2C.2 proposal and limitations

The exact R2C.2 proposal is recorded in the package document: an Owner-only, idempotent durable
batch command containing independent item publication fingerprints, per-item transactions and
locks, bounded execution, append-only audit linkage, read-only result inspection and honest
`success/skipped/stale/blocked/failed` outcomes. R2C.1 implements none of those mutations.

Remaining limitations:

- there is no Owner-wide durable processing/failure history beyond the item-oriented queue;
- there is no batch-publication command, job or audit table;
- production data volume/runtime, production storage and real Catalogue media remain `NOT TESTED`;
- full release gate was deliberately not run.

During documentation closeout, the Owner-approved Personal Collection Navigation addendum was
recorded as future PRD-19 in ROADMAP, BACKLOG and DECISIONS only. It preserves exact fact/date/
currency distinctions and ownership/privacy boundaries, requires discovery before bounded R3
packages, and caused no R2C code or R3 implementation.

`PASS` is justified for R2C.1: the queue is server-paged and visually usable, exact preview is
bounded and non-mutating, role boundaries and prior publication guarantees pass real isolated
tests, visual evidence was inspected and the package stops before R2C.2.
