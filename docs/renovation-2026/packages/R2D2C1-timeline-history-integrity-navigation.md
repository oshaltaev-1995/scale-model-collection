# R2D.2C.1 — Timeline History Integrity & Navigation

**Date:** 2026-10-29

**Verdict:** `PASS` for the bounded repository-local corrective package

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch:** `codex/renovation-r2d2c1`

**Starting checkpoint:** `cacceb74a582a4196ee742819cd599ffced242fa`

**Backend integrity commit:** `11c1c2efc91678c6ff7495ce696097893f082bef`

**Tested code checkpoint:** `68148f92e0d766b915ec6694c51fdf527da67b9f`

## Why the correction was required

R2D.2C passed its repository-local build and test gate, but independent acceptance demonstrated
four correctness gaps that its original fixtures did not exercise:

1. real duplicate merge rewiring could move current media/source/fact associations and thereby
   hide a duplicate's earlier events or relabel them as survivor actions;
2. the mutable current media-review columns could erase an earlier approval after hide/unhide;
3. the timeline could advertise a historical preview URL that its own proxy rejected after merge;
4. Angular route reuse could change the item URL while retaining the previous item's workspace and
   history.

The review also reproduced an unhandled exponent cursor, found automation actor wording that
overstated execution evidence, and confirmed the remaining 320 px Logos no-logo copy was squeezed
inside a thumbnail-shaped frame. This package corrects those bounded findings without introducing
an event store, changing merge mutations, widening Reviewer rights, or starting R2D.2D.

## Finding → correction → regression map

| Finding | Source of truth | Corrected behavior | Regression evidence |
| --- | --- | --- | --- |
| pre-merge events followed mutable current attachments | original IDs, first-seen SourceRecord and immutable event rows | submission/fact/source-link history uses recorded event identity; selection/decision/publication/Quick/batch rows keep their own UUID; merge appears once in both histories | PostgreSQL test executes real `D -> S -> T`, compares IDs/times before/after and rejects duplicates |
| approval disappeared or moved after hide/unhide | immutable allowlisted media audits | approval/rejection/hide/unhide/withdraw each retain exact audit ID, time and actor; mutable row is a narrowly labelled legacy fallback | real approve/reject/hide/unhide handlers plus legacy fallback coverage |
| advertised `/items/D/.../previews/M` returned `404` after `M` moved | recorded item/media relationship | enrichment and proxy share one bounded relationship over original/current or immutable item-scoped evidence | Owner/Reviewer fetch advertised bytes; unrelated pair `404`, Ordinary `403`, Guest `401`, storage miss fallback |
| same-route RouterLink retained old workspace | ActivatedRoute param/query streams | item identity drives reset/reload; generations fence late reads/errors/finalizers/polls while durable server work continues | actual survivor → duplicate → survivor → Back → Forward plus delayed-old-response unit regression |
| `1e1000` cursor raised `OverflowError` | bounded keyset tuple contract | exact JSON types, allowlisted ranks, timezone timestamp, item/filter context and bounded event ID are validated before use | exponent, oversized/rank, wrong item/filter and timestamp-tie traversal tests |
| Quick/batch child event named Owner as executor | intent/batch authorization record | child row says `Authorized by`; no worker/System actor is invented; ordinary outcomes are localized | Angular/API assertions for success, blocked, skipped, stale and failed codes |
| no-logo explanation clipped in a thumbnail frame | actual 320 px capture | natural-height explanation and Add logo action; active preview layout unchanged | RU/EN 320/desktop real browser captures and no-overflow assertion |

## Historical identity contract

- `CatalogueFactAssertion.original_catalogue_item_id` is the fact event identity.
- `CatalogueMedia.original_target_catalogue_item_id` is the submission event identity.
- A source link is attributed through its persisted `first_seen_record_id` only when that
  SourceRecord proves the original target. Its current attachment alone is insufficient.
- Selection, suitability, independent/cohort publication, Quick Publish and batch rows stay on the
  `catalogue_item_id` they recorded; merge does not rewrite immutable history for presentation.
- `CatalogueMerge` remains visible exactly once in each duplicate/survivor history and supplies
  reciprocal navigation. A later `S -> T` merge does not make `S` disappear as a historical item.
- Current canonical attachment remains available as separate context; it is not substituted for
  event-time identity.

The SQL union still filters, orders and limits before enrichment. There is no whole-history Python
scan and no recursive merge traversal.

## Moderation contract

Current handlers now store exact `catalogue_item_id` context in approval, rejection, hide, unhide
and withdraw audit metadata. The projection uses those immutable allowlisted audits for event ID,
time, action and actor.

For older data, `CatalogueMedia.reviewed_at` can prove only one final current approved/rejected row
state. It is used only when no allowlisted moderation audit exists and the item relationship is
still unchanged or the review time demonstrably predates the merge. It is explicitly marked
`legacy_current_state`; it does not invent intermediate transitions. An old audit without item
metadata is accepted only while current and original media attachment still agree.

## Protected historical previews

Projection and proxy use the same recorded relationship predicate. A media/item pair is accepted
only when supported by current/original attachment or an immutable selection, decision,
item/cohort publication, Quick Publish, batch result or exact item-tagged media audit. An unrelated
pair remains `404`.

Only a processed thumbnail is proxied to Owner/Reviewer. Responses retain `private, no-store`,
`nosniff` and safe content-type handling. DTOs still exclude object keys, signed URLs, originals,
checksums, rights evidence, worker payloads, grants, tokens and private `CollectionItem` media. A
post-projection storage error swaps the image for a local non-retrying fallback while keeping the
event text readable.

## Route-driven workspace identity

The existing `/catalogue/manage/items/:catalogueItemId` component now observes relevant route
params and query state rather than reading a one-time snapshot. An item change clears record,
tombstone, timeline, candidate, form, notices, errors, confirmation and item-specific image state.
Generation checks prevent late success, failure, finalization or polling from changing the new
item. An already authorized durable backend operation is not cancelled by route navigation.

History and candidate query changes for the same item remain non-destructive. Safe return context
is preserved, direct history entry remains lazy, create/draft transition remains supported, and a
tombstone remains non-editable. No global reuse override or full page reload was added.

## Small presentation corrections

- Suitability, Quick-step and batch-result outcomes are visible in ordinary RU/EN content.
- Parent Owner identity is labelled as authorization for automated child rows.
- Preview load failure no longer leaves a broken-image icon or retry loop.
- The completed merge event links survivor to original read-only history and back.
- The Logos no-logo state uses a natural-height text/action layout; active-logo sizing, rights,
  confirmations and recovery are unchanged.

## Schema and compatibility

No schema change was required. Alembic remains the sole head `20261029_0066` and autogenerate finds
no drift. Existing event IDs/timestamps and all immutable media/publication histories are preserved.
The merge mutation, publication fail-closed controls, public DTO, Reviewer read-only role and Logo
durability contract are unchanged.

## Verification summary

| Gate | Result |
| --- | --- |
| Ruff format/check | `PASS`; 453 files / no findings |
| mypy | `PASS`; 173 source files |
| affected PostgreSQL timeline/merge/publication/media | `PASS`; 50/50 |
| focused Workspace/Timeline/Logos Angular | `PASS`; 50/50 |
| complete Angular suite | `PASS`; 555/555 across 92 files |
| Angular lint / focused Prettier / i18n | `PASS`; 3,454 EN / 3,454 RU |
| exact optimized `npm run build` | `PASS`; 668.20 kB initial |
| exact optimized `npm run build:native` | `PASS`; 668.20 kB initial |
| real PostgreSQL + Garage + FastAPI + Angular + Playwright | `PASS`; 2/2 plus fixture verify/cleanup |
| Alembic head/check | `PASS`; sole `20261029_0066`; no drift |
| manual visual inspection | `PASS`; ten original viewport captures plus contact sheet |

The unchanged initial 500 kB warning remains. Final component warnings are 7.98 kB for Logos and
8.00 kB for the item workspace, below the unchanged 8 kB hard error threshold. No optimization or
budget setting changed.

## Genuine legacy limits

- A moved source link with no resolvable first-seen SourceRecord cannot be assigned to an original
  item honestly and may be absent from that legacy history.
- A moved legacy moderation audit without exact item metadata has unknowable event-time item
  identity and is not claimed for the survivor.
- A row-only legacy review proves a final approved/rejected row state at its stored review time, not
  an unrecorded sequence of transitions.
- No historical completeness is claimed beyond evidence actually persisted by existing rows.

## Evidence and stop

Privacy-safe ignored evidence is under
`artifacts/renovation-2026/R2D2C1-20261029-01/`. The sanitized ZIP contains raw logs, commands and
exit results, source mapping, before/after merge/moderation assertions, navigation results, ten
original screenshots with SHA-256 manifest, tested/final Git metadata and exact synthetic
database/storage cleanup evidence.

Production runtime, schema, storage and data are unchanged and `NOT TESTED`. No production access,
migration, real Catalogue/Logo mutation, PR, `main` merge, deployment, release candidate, R2D.2D,
R3, factory, R6 redesign or R8 work occurred. Stop after R2D.2C.1; later work requires separate
Owner acceptance and authorization.
