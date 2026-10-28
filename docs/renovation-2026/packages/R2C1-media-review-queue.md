# R2C.1 — Catalogue Media Review Queue & Batch Preview

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** `1c1e8ea187193971e70b9ac74044aae42b1b30b`

**Branch:** `codex/renovation-r2c1`

**Residual-polish commit:** `f0d390dc8430ed1e6dabc2ae306da90b822d6eb9`

**Queue/preview implementation commit:** `3fa485dfcd62fc06c7b53057a124ddc2faaa2c0a`

## Objective and boundary

R2C.1 turns `/catalogue/media-review` into a server-paged, item-oriented queue for finding media
work, inspecting the current candidate and public state, selecting a bounded set of models and
previewing exact publication readiness. It remains a read-only preparation surface: it does not
batch-approve, select, decide suitability or publish.

The package preserves the five independent ADR-R2-001 states, ADR-R2-002 item checkpoints,
ADR-R2-003 Quick Publish, historical cohort compatibility, safe A→B replacement and the
ADR-R1-001 role matrix. No migration or public DTO change was required.

## Residual R2B.2C polish

The first bounded commit closes the three accepted tails without changing backend or publication
semantics:

- **View in Catalogue / Посмотреть в каталоге** is an accessible action-sized control in
  Light/Dark and at touch widths;
- a locally selected file becomes the primary preview before any empty public placeholder and is
  explicitly labelled as not yet published;
- `stale`, `blocked`, `failed` and `verification_failed` have distinct human titles and recovery
  meaning.

## Queue contract

`GET /api/v1/catalogue/review/illustrations/items` now applies search, manufacturer, series,
queue-state and trustworthy candidate-source filters in SQL, with server-side count, ordering,
offset and limit. Search covers the localized model name, canonical model name, issue number and
article number. The response adds a bounded card projection:

- human image state and whether Owner action is required;
- latest/selected candidate identity, status, thumbnail, source and candidate count;
- exact item-publication readiness and blocker codes;
- current publication state and whether a public image exists.

Candidate/selection/decision/publication rows, derivatives and signed preview grants are fetched in
sets for the returned page. The queue no longer loads every matching Catalogue item into the
application merely to paginate it. A 251-item synthetic regression proves that the SQL statement
count remains bounded rather than growing per card.

The Angular queue stores `q`, manufacturer, series, state, source, page, focused item and up to 20
selected UUIDs in the URL. Reload and browser history preserve context. Cards show image first,
model/manufacturer/series or number, human state, public availability, Owner action and one clear
**Open / Review** continuation into the exact-item workspace.

## Read-only batch preview

`POST /api/v1/catalogue/review/illustrations/items/batch-preview` accepts 1–20 unique item UUIDs.
It performs no mutation and returns, in request order:

- exact readiness fingerprint and blocker list for each model;
- selected and actually projected public media identities;
- publication state and public-projection availability;
- effect `new`, `replacement`, `unchanged` or `withheld`;
- truthful aggregate totals for ready, blocked, replacements and unchanged.

The preview reuses the same readiness predicates and fingerprint construction as the protected
single-item publication path. Duplicate IDs and oversized requests are rejected. Missing items fail
the whole preview as not found instead of silently shrinking the set.

Owner and Catalogue Reviewer can read the protected queue and preview. Reviewer remains read-only;
Owner-only detail mutations remain absent for Reviewer. Ordinary User receives `403` and Guest
receives `401` for direct protected requests.

## R2C.2 proposed contract — not implemented

The next package should add an Owner-only durable command without changing preview semantics:

1. `POST /api/v1/catalogue/review/illustrations/items/batch-publications` accepts an idempotency key
   and 1–20 unique ordered entries `{item_id, expected_publication_fingerprint}`.
2. The same Owner plus the same key and byte-identical payload resolves to the same durable batch;
   key reuse with a different payload returns conflict.
3. A durable batch record stores actor, payload hash, order and aggregate state. Each item has its
   own attempt/result record and links to the normal append-only item-publication event.
4. Execution is bounded and per item. Each item obtains the existing item/publication locks and is
   revalidated inside its own transaction. There is no cross-item all-or-nothing transaction and no
   global queue lock.
5. The terminal item result is exactly `success`, `skipped`, `stale`, `blocked` or `failed`.
   `skipped` means the exact checkpoint is already active; stale/blocked never bind themselves to a
   newer fingerprint. One item cannot turn a partial batch into a false aggregate success.
6. Replaying the same command resumes only unfinished exact attempts. A new fingerprint requires a
   new preview and explicit Owner command; retries never approve, select or create suitability.
7. `GET /api/v1/catalogue/review/illustrations/items/batch-publications/{batch_id}` exposes the
   durable per-item outcome to Owner and read-only Reviewer without storage keys or private
   evidence.

This is an implementation proposal for separate approval. R2C.1 exposes no publish button and
creates no batch-publication table, job or event.

## Verification

- backend Ruff and mypy: `PASS` (170 source files checked by mypy);
- Catalogue media integration: `PASS` — 31 tests;
- focused Quick Publish/media-review regressions: `PASS` — 29 tests;
- Alembic: current/head `20261028_0063`; no new migration;
- focused Angular: `PASS` — 21 tests;
- full Angular: `PASS` — 90 files / 520 tests;
- Angular lint and format: `PASS`;
- EN/RU parity: `PASS` — 3,167 / 3,167 catalogue units; source extraction has no missing IDs;
- localized EN/RU low-memory builds: `PASS`;
- real isolated PostgreSQL/Garage/worker/FastAPI/Angular/Playwright acceptance: `PASS` — 3/3;
- Axe serious/critical, focus restoration and 1440/768/390/320 horizontal overflow: `PASS`;
- original screenshot inspection: `PASS`.

The browser run uses five synthetic records: no image, processing/pending, ready, published and
staged replacement. It checks filters, URL persistence/reload, exact preview, role denial,
Reviewer read-only, EN/RU, Light/Dark and responsive layouts against real protected APIs. It is not
a mocked browser-only claim.

## Evidence and stop boundary

The ignored, privacy-safe evidence set is
`artifacts/renovation-2026/R2C1-20261028-01/`. Its manifest SHA-256 indexes six real-stack viewport
captures. No production, personal or real Catalogue media is present.

OPS-01 remains active. No deployment, merge to main, production migration, real-data mutation,
factory execution, batch publication, R2D, R3 or R7 work occurred. Stop after R2C.1.
