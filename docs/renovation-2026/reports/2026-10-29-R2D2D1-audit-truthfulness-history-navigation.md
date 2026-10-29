# R2D.2D.1 Truthful Media Audit, Complete History & Reliable Navigation — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` for the authorized local corrective package

**Independent acceptance:** pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r2d2d1` from
`463aa2c8e926a6fbc675fdfd7781afb649211462`

**Backend correction commit:** `deede7be1bf933a55e56affeef845c8a1873e641`

**Frontend/navigation correction commit:** `a2b6631f1aed6bcd18e17c709e7627c6ce4b474c`

**Deep-pagination correction / tested application:**
`860fef1ff18d5be1fe4d1a3e056ed02e8bd4109e`

## Result

R2D.2D.1 closes the independently confirmed D defects without changing the established workspace,
roles or write paths. The media audit now gives one consistent answer across SQL filtering, public
projection, attention reasons and the displayed exact-media relationship. Global cohort History is
complete under tied timestamps, filter/view state is reactive and compatible, and pagination no
longer delegates to unrelated browser history or stops when its bounded return path fills.

No migration, new table, backfill, public DTO, mutation endpoint or permission change was needed.
The sole Alembic head remains `20261029_0067` and `alembic check` reports no drift.

## Backend corrections

### Publication and suitability truth

The bounded SQL read now matches the authoritative publication evidence rather than approximating
it. It computes the same canonical item-facts, media-review and derivative-manifest fingerprints,
requires exact selection/decision/checksum/media association, validates canonical media and the
scope parent, and then applies filter/order/`LIMIT + 1` in PostgreSQL.

Confirmed cases now behave consistently:

1. publishing A and changing `colour_name` invalidates the exact checkpoint; unfiltered Images,
   `publication=stale` and `attention_reason=stale_publication` all include A, while `current`
   excludes it;
2. an old cohort A followed by a valid independent item publication B leaves A `historical`, not
   stale active publication;
3. a selection and decision for an old checksum no longer make changed bytes suitable;
4. valid public A plus approved alternative B leaves B truthfully unselected without a false
   missing-selection warning;
5. valid public A plus rejected B preserves A and records B's rejection without claiming the model
   has lost its usable publication.

The old post-limit `continue` mismatch path is gone. Static pages use the same predicates that
produce the DTO and attention reasons.

### Orchestration and History

The latest exact batch member controls current batch DTO/attention state. Therefore a completed A
is not pending because sibling B still runs, and an older failed A attempt no longer leaves
`batch_failed` after a later successful A attempt. Both attempts remain History events. Quick
Publish already has a schema-level unique intent per media UUID, so its exact-media current state
does not require an attempt-ranking approximation.

Cohort publication/revocation event IDs now include the immutable member item ID and action. A
three-member cohort traverses exactly once at page sizes 1 and 2 even when every timestamp ties.
Source publication UUID, item/media identity, merge attribution and recorded time remain unchanged.

UTC normalization now catches only `ValueError`/`OverflowError` around parsing and conversion. Both
`0001-01-01T00:00:00+01:00` and `9999-12-31T23:59:59-01:00` return the established bounded `422`
instead of escaping as a server error.

## Frontend and navigation corrections

- applied filter state is a signal derived from the URL; draft form edits stay separate;
- visible chips, API request and displayed rows describe the same applied state after Apply, Clear,
  Back and Forward;
- view changes preserve compatible search/scope/date filters and atomically remove incompatible
  candidate, attention or event filters;
- Previous uses an explicit filter-bound cursor path, not `window.history.back()`;
- the rolling return path is capped at 12 cursors, forward pagination remains available beyond the
  cap, and an exhausted/direct deep-link path exposes a localized First page action;
- candidate and History return focus are namespaced separately, and a bounded render retry restores
  the exact row after route-driven rendering;
- stale success/error/finalizer responses cannot overwrite the new context;
- candidate/history cards use bounded thumbnails, compact responsive layout and small readable
  unavailable-preview fallbacks;
- the four workspace tabs stay visible as a 2×2 grid at 320/390 px;
- 320 px RU filter actions stack rather than overlap.

The existing Models no-image flow still selects one unique CatalogueItem and does not infer batch
targets from multiple media rows. Audit browsing produced no write request.

## Verification

| Gate                                                 | Result                                      |
| ---------------------------------------------------- | ------------------------------------------- |
| initial backend red phase                            | 5 pass / 7 fail; retained raw log           |
| final focused audit integration                      | 13/13 pass in 15.90 s                       |
| affected PostgreSQL media/Timeline/merge/Quick/batch | 96/96 pass in 88.56 s                       |
| Ruff format/check                                    | pass for all three changed backend files    |
| strict mypy                                          | pass; 174 source files                      |
| focused Angular                                      | 34/34 pass                                  |
| complete Angular after final application code        | 93 files / 572 tests pass                   |
| Angular lint / changed-file Prettier                 | pass                                        |
| RU/EN parity                                         | 3,579 / 3,579                               |
| optimized localized web build                        | pass; optimization/budgets unchanged        |
| optimized localized native build                     | pass; optimization/budgets unchanged        |
| real PostgreSQL + Garage + worker + API + browser    | 3/3 pass                                    |
| 10,000-media performance fixture                     | pass; exact 10,000 performance rows removed |
| Alembic heads/current/check                          | sole/current `20261029_0067`; no drift      |

The initial frontend red phase recorded 5/31 failures for applied chips, compatible view state,
explicit cursor navigation, event identity and parent tab cleanup. The final focused set is 34/34.
The backend red log includes the intended counterexamples plus the valid-processed-media fixture
changes required to reach the domain assertions; it is preserved rather than rewritten as a false
claim that every stack trace represented the same runtime defect.

One late browser rerun received a synthetic-account login `401` after repeated local attempts. The
exact R2D.2D fixture was cleaned/reseeded, verification passed, and the clean final browser run was
3/3. No application assertion failed in the clean run.

## Performance evidence

The fixture created 1,000 synthetic items with 10 metadata candidates each. It created no mass
illustrations. Page size was 25.

| Request                               | Rows | Queries | Local latency |  Bytes |
| ------------------------------------- | ---: | ------: | ------------: | -----: |
| small Images control                  |   25 |      12 |    217.530 ms | 31,293 |
| Images / 10,000                       |   25 |      12 |    104.968 ms | 31,293 |
| Needs attention / 10,000              |   25 |      13 |    206.953 ms | 29,440 |
| History / 10,000                      |   25 |       4 |     40.837 ms | 21,661 |
| manufacturer + approved               |   25 |      12 |    104.826 ms | 29,125 |
| exact item + stale publication        |    0 |       2 |    142.075 ms |     66 |
| exact item + stale-publication reason |    0 |       3 |    139.857 ms |     69 |

The last two neutral-fixture measurements exercise the corrected combined predicates and bounded
plans; positive/negative membership is proved by dedicated PostgreSQL tests. Query counts remain
fixed with dataset growth. The evidence JSON includes default, attention, history, filtered and
stale-publication `EXPLAIN (ANALYZE, BUFFERS)` plans. The inherited D index remains sufficient; no
new migration was justified.

## Role, privacy and mutation evidence

The final real API/browser gate verifies:

- Owner and Reviewer protected reads;
- Reviewer has no Owner mutation controls;
- direct Ordinary `403` and Guest `401`;
- unrelated item/media preview denial;
- successful protected exact-pair derivative read;
- absence of the private sentinel and forbidden DTO fields;
- zero POST/PATCH/PUT/DELETE requests while browsing the audit;
- preserved real Models/no-image unique-item selection.

The projection still excludes CatalogueLogo, private CollectionItem/Media photos, originals,
storage keys, signed grants, closed rights evidence, worker payloads, tokens, private notes and
collector/financial information.

## Visual evidence

All eight final originals were captured after the optimized localized build and inspected manually.
The CSS viewports are represented by device-scaled PNG originals.

| File                                             | Coverage                                                          |
| ------------------------------------------------ | ----------------------------------------------------------------- |
| `01-images-exact-facts-en-light-1440.png`        | desktop Images, exact candidate facts and immediate action        |
| `02-pagination-return-en-dark-390.png`           | Page 2 item round trip and exact focused candidate                |
| `03-attention-reason-ru-dark-390.png`            | RU mobile actionable processing-failure reason                    |
| `04-cohort-history-return-en-dark-768.png`       | three distinct cohort events and non-first exact focus            |
| `05-unavailable-preview-ru-light-320.png`        | compact unavailable preview and corrected stacked filter actions  |
| `06-models-no-image-selection-en-light-1440.png` | preserved real no-image unique Models selection                   |
| `07-reviewer-readonly-ru-dark-320.png`           | neutral Reviewer read-only state and visible four-view navigation |
| `08-empty-active-filter-en-light-390.png`        | reactive active chip and truthful no-results state                |

SHA-256 values are in `metadata/screenshots.sha256` inside the evidence archive. No screenshot is
used to claim API, role or historical facts outside its frame; those claims come from the API/E2E
assertions and logs.

## Warnings and limitations

- the inherited optimized initial bundle warning is `668.20 kB` against `500 kB`;
- audit panel CSS is `6.71 kB`, media-review and item-workspace CSS are `8.00 kB`, under unchanged
  4 kB warning / 8 kB error budgets;
- cursors describe a live keyset, not a frozen queue snapshot;
- the UI retains a bounded 12-page return window, then offers First page while forward traversal
  remains available;
- no unbounded total is calculated;
- unverifiable legacy identity remains omitted or visibly qualified;
- production data, storage, schema and runtime were not accessed or tested.

## Evidence, cleanup and stop

Ignored evidence root:
`artifacts/renovation-2026/R2D2D1-20261029-01/`. It contains red/green logs, Playwright JSON,
performance measurements/plans, fixture verification, original screenshots and hashes. Exact
fixture cleanup and stopped-stack results are recorded before archive closeout. The sanitized ZIP,
checksum, final documentation SHA and remote equality are reported in the final handoff.

Production remains unchanged and `NOT TESTED`. No production migration, real data/media/logo
mutation, PR, main merge, deployment, release candidate, R3, R6, R7 or later package occurred.
Stop after R2D.2D.1.
