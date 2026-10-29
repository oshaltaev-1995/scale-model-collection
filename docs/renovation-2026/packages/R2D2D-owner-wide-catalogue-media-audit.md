# R2D.2D Owner-wide Catalogue Media Audit

**Date:** 2026-10-29

**Status:** `PASS` at repository/package level; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r2d2c2` at
`a765310d92b823a443ca528fd0de530764c033c6`

**Package branch:** `codex/renovation-r2d2d`

**Tested code:** `ab17b2df3e3663d388aecc3218dbb7c971cb1bc4`

## Boundary

R2D.2D extends the existing `/catalogue/media-review` workspace with bounded global-media reads.
It adds no parallel administration route, event store, queue-state table, factory command,
publication shortcut or Reviewer mutation. `CatalogueLogo`, private `Media`/`CollectionItem`, public
Catalogue DTOs and every existing Owner write remain outside the new projection.

The existing R2C item-readiness grid and selective publication workflow stay available as the
item-oriented **Models** area of the same workspace. The new media audit has three views:

- **Images** — one row per real `CatalogueMedia` UUID, including historical alternatives;
- **Needs attention** — the same media rows, filtered by derived reason codes;
- **History** — immutable recorded media decisions and workflow outcomes, not unfinished queue
  membership.

No-image CatalogueItems remain in the existing Models grid. The audit never fabricates a media row
for them.

## Source and exact-media mapping

| Projected fact | Source of truth | Exact-media rule |
| --- | --- | --- |
| technical state | `CatalogueMedia.processing_status`, `error_code` | always the row's own UUID |
| rights completeness | allowlisted declaration columns interpreted by the existing publication rule | never returns evidence bodies, URLs, notes or permission references |
| preview | existing `CatalogueMediaDerivative(kind=thumbnail)` plus protected exact item/media proxy | the list performs no storage HEAD/read-grant call and never returns a key |
| active selection | non-superseded `CatalogueItemMediaSelection` for the media's current attached item | a selection retained on an original/tombstone item is historical, not survivor selection |
| selection history | any selection whose `catalogue_media_id` is the row | shown as historical only; it does not make the row current |
| suitability | non-superseded decision matching the exact active selection, media UUID, checksum and fingerprint | older/mismatched decisions are `stale`, never copied from another candidate |
| current public bytes | existing fail-closed public projector for the page's item IDs | `current` only when the projected canonical media UUID is this row's UUID |
| publication history | exact item/cohort publication membership for the row | historical or revoked evidence never implies current public availability |
| lineage | exact `CatalogueIllustrationAttempt`, exact selection source, Quick Publish intent or submitter evidence | values are `factory`, `manual_upload`, `migration` or honest `unknown` |
| Quick Publish | intent whose `catalogue_media_id` is the row | pending and failed families remain distinct |
| selective batch | member whose recorded `catalogue_media_id` is the row | item-only membership without a recorded media UUID is not attached to an arbitrary candidate |
| merge context | `catalogue_item_id`, immutable `original_target_catalogue_item_id` and accepted Timeline evidence | current workspace and original/tombstone history links remain distinct through `D -> S -> T` |

`CatalogueLogo` and private personal media are absent from every source query.

## Attention reasons

Reasons are derived in PostgreSQL before ordering/pagination. A row can expose more than one reason;
the first code below defines deterministic attention ordering.

| Code | Exact predicate and scope |
| --- | --- |
| `processing_failed` | this media row is `failed` |
| `rights_incomplete` | this exact non-withdrawn row does not satisfy the existing basis-specific rights predicate |
| `review_needed` | this row is `pending_review` or an exact duplicate awaiting an Owner decision |
| `missing_active_selection` | this row is the newest approved candidate on its current item and no exact active selection exists |
| `stale_suitability` | this row is the exact active selection but has no current exact matching suitability decision |
| `rejected_replacement` | this exact active candidate has `replacement_required`, or the newest rejected candidate has no recorded public basis to fall back to |
| `stale_publication` | the latest exact item/cohort publication names this media but current selection, suitability, technical, rights, derivative or public-projection predicates no longer agree |
| `quick_publish_pending` | the exact media intent is `awaiting_upload`, `processing` or `advancing` |
| `quick_publish_failed` | the exact media intent is `stale`, `blocked`, `failed` or `verification_failed` |
| `batch_pending` | an exact recorded batch member for this media is queued/running/verifying |
| `batch_failed` | an exact recorded batch member terminated `stale`, `blocked` or `failed` |

A rejected old alternative does not mark a model broken merely because it still exists. Item-wide
work without an exact recorded media identity stays in the established Models/readiness view.

## Protected DTOs and endpoints

The bounded protected surface is additive:

```text
GET /api/v1/catalogue/review/media/audit
GET /api/v1/catalogue/review/media/audit/history
```

Both require `ReviewerAuth`: Owner and Catalogue Reviewer may read; Ordinary receives `403` and
Guest `401`. The candidate DTO is a strict allowlist of media/item UUIDs, human model context,
allowlisted state codes, small dimensions, timestamps, exact relationship summaries, attention
codes and an opaque protected thumbnail path. The history DTO follows the accepted R2D.2C source
mapping and exposes event ID/time/type, human item context, exact allowlisted media/resource IDs,
short outcome and authorizer semantics. Neither response contains originals, storage keys, grants,
raw payloads, rights evidence, review notes, email, tokens or private collector data.

Filters are enumerated: localized search, manufacturer/series, exact item/media, evidenced lineage,
technical state, rights completeness, selected state, suitability state, publication state,
attention reason, orchestration state and inclusive UTC date boundaries. Naive timestamps, reversed
ranges and unsupported combinations return the normal bounded `422` response. Page size is 1–50.

## Cursor and changing-queue semantics

Cursors are URL-safe opaque JSON with a fixed version, view kind, SHA-256 filter-context binding and
the exact SQL order tuple. Types, timezone, enum/rank bounds, UUID/event ID length and context are
validated before use.

- Images: descending `(created_at, media_id)`.
- Needs attention: ascending reason rank, then descending `(created_at, media_id)`.
- History: descending `(occurred_at, source_rank, event_id)`.

Static traversal over unchanged rows has no duplicate or omission, including timestamp ties. This
is a **live** keyset, not a database snapshot. New rows before the cursor appear after refresh;
deletion removes rows; a mutable attention/status change may move a row between pages. The client
drops the cursor and refreshes when a filter/view changes or when a returned row no longer matches.
A timestamp high-water mark is not claimed to freeze mutable membership.

## Implemented query and performance contract

The candidate path applies every filter, ordering expression and `LIMIT page_size + 1` in
PostgreSQL first. Exact active selection/decision, latest item publication, lineage, Quick Publish,
batch and derivative existence use bounded joins/subqueries in the page query. Page enrichment then
batch-loads only the returned item/media IDs and invokes the existing set-wise public projector; it
does not issue a query or storage call per card.

History is one bounded SQL `UNION ALL` over the already accepted moderation, selection,
suitability, item/cohort publication, Quick step and batch result sources. It is filtered and
limited once globally; it never calls every per-item Timeline or assembles the global history in
Python/browser memory.

The final isolated run used 1,000 synthetic CatalogueItems and 10 candidates per item. At a fixed
page size of 25, the measured API results were:

| Projection | SQL statements | Local latency | Response bytes |
| --- | ---: | ---: | ---: |
| Images, seven-row control set | 12 | 149.619 ms | 9,345 |
| Images, 10,000 rows | 12 | 48.968 ms | 30,281 |
| Needs attention, 10,000 rows | 13 | 73.839 ms | 29,440 |
| History, 10,000 rows | 4 | 386.186 ms | 22,344 |
| manufacturer + approved filter | 12 | 38.572 ms | 29,125 |

The query count is page-size/dataset-size independent. `EXPLAIN (ANALYZE, BUFFERS)` showed that the
candidate-to-item join needed a bounded per-item order index. Additive migration
`20261029_0067_catalogue_media_audit_order_index.py` adds
`(catalogue_item_id, created_at, id)`; local downgrade/upgrade and drift checks pass with sole head
`20261029_0067`. The attention expression deliberately disables PostgreSQL JIT only for that read
transaction because measured compilation cost exceeded execution cost. No production migration was
run.

History remains a global bounded union over authoritative sources. Its instrumented cold
`EXPLAIN` is slower than the warmed API measurement, but it still filters/orders/limits in SQL,
returns 25 rows in four statements and never performs per-item Timeline calls or browser-side
collection. This is recorded honestly for later scale monitoring rather than hidden by an
unbounded cache or new event store.

## Implemented workspace and verification

The existing route now has four cohesive views: **Models**, **Images**, **Needs attention** and
**History**. Models retains the R2C readiness/no-image/selective-batch workflow. The three audit
views use server pagination and URL state, fence late requests, prevent duplicate appends, restore
exact candidate focus on return and expose no mutation control. Additional filters are collapsed
behind an accessible disclosure; active filters remain visible. Owner and Reviewer share the read
projection, while the Reviewer receives one neutral read-only explanation.

The final gate passed:

- Ruff formatting/check and strict mypy over 174 source files;
- 71/71 affected PostgreSQL media, Timeline, merge, Quick Publish and batch tests;
- 93 Angular files / 564 tests, lint and 3,578/3,578 EN/RU messages;
- optimized localized web and native builds under unchanged 4/8 kB component budgets;
- 3/3 real PostgreSQL + Garage + FastAPI + worker + Angular + Playwright scenarios;
- exact 10,000-row and browser fixture verification/cleanup, with zero remaining performance rows;
- nine original RU/EN, Light/Dark, 1440/768/390/320 captures manually inspected.

The initial 668.20 kB bundle warning remains. The new audit component is 5.97 kB and the parent
workspace is 7.98 kB, both below the unchanged 8 kB error limit. Repository-wide Prettier still
reports two inherited unrelated files; all changed frontend files pass formatting.

## Known limitations

- Cursors describe a live keyset, not a frozen queue snapshot; status changes can move membership
  and the UI refreshes from page one when context changes.
- No unbounded total count is calculated. `returned_count` is only the current page.
- Legacy media/source identity is projected only where the accepted R2D.2C mapping proves it;
  unknown associations are omitted or visibly qualified rather than guessed.
- A thumbnail can disappear after projection. The proxy remains authoritative and the UI replaces
  a failed image with a readable local fallback without a retry loop.
- Factory integration, private personal media, broad visual-system work and production remain
  outside this package.

## Stop boundary

R2D.2D does not authorize production, real media, deployment, PR/merge, R3, R6 redesign, R7 factory
integration or later work. Implementation, verification and evidence remain isolated and synthetic.
