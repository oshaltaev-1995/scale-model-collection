# R2D.2C — Catalogue Provenance & Activity Timeline

**Date:** 2026-10-29

**Verdict:** `PASS` for the authorized repository-local package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch:** `codex/renovation-r2d2c`

**Starting checkpoint:** `20368fd35bab7049543dcd6fe4292c95ac43ead4`

**Logos carry-over commit:** `9a3ebbd`

**Timeline implementation/tests commit:** `e603699`

## Scope and outcome

R2D.2C adds a protected, read-only per-item Catalogue history without creating a second event
store or changing public Catalogue DTOs. Owner and Catalogue Reviewer can inspect recorded
authoring, provenance, media, selection/suitability, item/cohort publication, Quick Publish,
selective-batch, and duplicate-merge evidence in one compact workspace section. Ordinary users
receive `403`; guests receive `401`.

The bounded Logos carry-over was completed first and remains frontend-only. Category and adaptive
target labels now form one coherent selector, the duplicate selected summary is hidden only for
this opt-in use, mobile fields stack, the status badge and current preview remain compact, obsolete
success copy clears on a new edit, and stale Load-more responses cannot mix an old query/cursor into
the active results.

## Read projection contract

`GET /api/v1/catalogue/review/items/{catalogue_item_id}/timeline` supports:

- default page size 25 and hard maximum 50;
- repeatable bounded `record`, `provenance`, `media`, `publication`, `automation`, and `merge`
  family filters;
- opaque cursors bound to the exact item and canonical sorted family set;
- deterministic descending `(occurred_at, source_rank, event_id)` ordering in both SQL and cursor
  comparison;
- stable source-derived event identities and explicit allowlists for message parameters, actor
  labels, related context, and technical details;
- original duplicate/tombstone history plus a survivor link, without redirecting or relabelling the
  original item's earlier events.

The projection reads existing domain rows listed in
`design/R2D2C-timeline-source-map.md`. `AuditEvent` supplies only allowlisted supporting evidence;
domain-backed actions are not emitted again from audit rows. Mutable `updated_at` values, current
selection state, and present-day roles are not expanded into invented history.

Actor names appear only when the recorded user still has an active display-safe public profile.
Missing evidence is labelled unavailable; email and an invented “System” actor are never used as a
fallback.

## Privacy and preview boundary

Timeline DTOs never pass through raw source, audit, evidence, operation, or worker payloads. They
exclude private originals, object keys, signed grants, rights evidence bodies, legal notes,
permission references, tokens, private `CollectionItem` data, personal images, collector identity,
and finances.

Preview availability is checked against the processed derivative, but the timeline returns only an
opaque protected API path. The separate Reviewer/Owner preview proxy rechecks exact item/media
correlation, returns only allowlisted thumbnail media types with `private, no-store`, and never
reveals an object key or S3 presigned URL. A storage miss leaves the text event usable.

## Bounded execution and schema

The database combines source-specific projections with `UNION ALL`, applies the exact cursor/order
and page limit before enrichment, then batch-enriches only the returned page. Integration coverage
holds the endpoint to at most six SQL statements with 80 matching and 500 unrelated synthetic
audit rows.

Measured PostgreSQL plans justified one additive index migration:
`20261029_0066_audit_resource_timeline_index.py`. On 4,383 audit rows with 81 matching rows, the
representative query uses `ix_audit_events_resource_created`, six shared buffer hits, and 0.156 ms
execution. The forced sequential reference filtered 4,302 rows, used 74 shared hits, and took
0.471 ms. Downgrade/upgrade and autogenerate checks pass with one Alembic head.

No history table, backfill, source-row rewrite, destructive migration, or production migration was
performed.

## Workspace UX

The existing item workspace contains one native, collapsed **History / История** section. Opening
it lazily loads the first page; `?history=1` preserves a direct/Back/Forward entry. Human event
titles, time, safe actor and useful thumbnails lead. Family filters, Load more, retry, empty,
preview-unavailable and end states are explicit; UUIDs and technical codes stay in an accessible
details disclosure.

Item/filter/page generations fence late success, failure and finalization effects. Merged
tombstones open as read-only history with survivor context, and Reviewer sees no mutation controls.
RU/EN, Light/Dark, keyboard/Escape/focus, and 1440/768/390/320 layouts were exercised without
horizontal overflow.

## Verification

| Check                                                      | Result                                         |
| ---------------------------------------------------------- | ---------------------------------------------- |
| Backend Ruff format/check                                  | `PASS`; 453 files / no findings                |
| Backend mypy                                               | `PASS`; 173 source files                       |
| PostgreSQL timeline integration                            | `PASS`; 4/4                                    |
| Alembic downgrade/upgrade/current/check                    | `PASS`; sole/current `20261029_0066`; no drift |
| Focused Timeline/Workspace Angular                         | `PASS`; 33/33                                  |
| Complete Angular unit suite                                | `PASS`; 550/550 across 92 files                |
| Frontend lint / changed-file Prettier                      | `PASS`                                         |
| i18n parity                                                | `PASS`; 3,442 EN / 3,442 RU                    |
| Exact `npm run build`                                      | `PASS`; optimized EN/RU; 668.20 kB initial     |
| Exact `npm run build:native`                               | `PASS`; optimized EN/RU; 668.20 kB initial     |
| Real Timeline PostgreSQL/Garage/FastAPI/Angular/Playwright | `PASS`; 2/2 plus verify/cleanup                |
| Final real Logos activation/recovery regression            | `PASS`; 3/3 plus verify/cleanup                |
| Original-resolution visual inspection                      | `PASS`; 12 SHA-256-indexed captures            |

The existing 500 kB initial-bundle warning remains. `catalogue-logo-page.scss` is 7.98 kB and the
pre-existing item workspace is 8.00 kB, both below the unchanged 8 kB error threshold; the new
Timeline component produces no component-budget warning. No budget, optimization, or locale
configuration changed.

Repository-wide Prettier still reports the unchanged R2C.2 E2E file and the already-unformatted
workspace template. This package does not perform a mass formatting rewrite. Every new/changed
TypeScript, standalone Timeline template/style, and E2E source passes focused Prettier; the full
application passes lint and `git diff --check`.

## Evidence and stop

Ignored evidence root: `artifacts/renovation-2026/R2D2C-20261029-01/`. The sanitized closeout ZIP
contains raw final logs and exit results, the source map, query plans/cardinality, structured
Playwright results, 12 selected original screenshots with a SHA-256 manifest, Git metadata, and the
synthetic fixture/storage verification and cleanup outcome. Its final package checksum is recorded
in the Git handoff and inside the evidence metadata.

Production runtime, schema, storage, real Catalogue/Logo records, native Tauri runtime, accumulated
release gate, and deployment are `NOT TESTED` and unchanged. No production access or mutation,
real record/image mutation, PR, `main` merge, deployment, R2D.2D, R3, factory, or R8 work occurred.
R2D.2D remains the next planned package and requires separate Owner authorization.
