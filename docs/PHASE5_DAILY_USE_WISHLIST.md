# Phase 5 — Daily Collection Use and Wishlist

## Status and Scope

Phase 5 was implemented on 2026-08-23. It adds a separate user-scoped Wishlist aggregate, transactional conversion to ownership, bounded personal search across collections, and a restrained daily home/navigation layer. It does not add import/export execution, analytics charts or aggregates, catalogue persistence/search, AI, billing, public sharing, marketplace, or community features.

The historical Phase 5 statement above describes the original MVP boundary.
The approved 2026-10-21 Catalogue Wave B extension adds an optional exact
Catalogue identity, series snapshot, exact Catalogue picker and published-scope
progress without changing manual Wishlist semantics. See
[`CATALOGUE_WISHLIST_PROGRESS_HOME.md`](CATALOGUE_WISHLIST_PROGRESS_HOME.md).

Cross-collection movement of an existing `CollectionItem` remains deferred. Collection-scoped categories and custom-characteristic definitions need explicit transfer semantics before such a move can preserve data safely.

## Migration and Wishlist Persistence

Alembic revision `20260823_0005_phase5_wishlist.py` follows Phase 4 without modifying earlier migrations. It creates `wishlist_items` with:

- owner, name, optional manufacturer/model/article/scale, desired variant and desired condition;
- optional exact `maximum_price`/ISO-style currency pair;
- stable `low | normal | high` priority, defaulting to `normal`;
- private notes and nullable preferred `target_collection_id`;
- mutually coherent fulfilment, dismissal, soft-removal, timestamps, and one fulfilment link.

`WishlistItem` is a desired object, never a `CollectionItem` lifecycle value or placeholder owned item. It has no media aggregate. In the original MVP it had no Catalogue foreign key; the later optional exact Catalogue link preserves all manual rows and keeps `name` as the only required manual input.

The optional target is a preference, not ownership. Every create/update/convert path validates that an explicit target belongs to the current user. The database clears the preference if its collection is later deleted. Conversion uses an explicit valid target, then a still-valid preferred target, then the user's current default collection. The confirmation UI always shows the target.

## State Semantics

State is derived rather than persisted as a redundant enum:

```text
active      fulfilled_at NULL and dismissed_at NULL
fulfilled   fulfilled_at present; item link present until that physical item is finally purged
dismissed   fulfilled_at NULL and dismissed_at present
```

Database constraints require a fulfilment timestamp whenever a direct item link exists, forbid simultaneous fulfilment/dismissal, and allow each resulting `CollectionItem` to fulfil at most one Wishlist entry. Dismissal means “no longer wanted” and can be reactivated. Fulfilled entries remain as private provenance and cannot be edited, reactivated, or manually removed through the Phase 5 API. After final physical-item purge, PostgreSQL clears the direct link but retains `fulfilled_at`, so the entry remains fulfilled.

An incorrect fulfilment is not undone by silently deleting or orphaning its `CollectionItem`. The user must first resolve/archive/delete that owned record through existing item rules; a future reviewed correction command may then reopen the Wishlist entry. Phase 5 returns a conflict rather than inventing an unsafe shortcut.

## Priority and Maximum Price

Priority is a simple user-chosen taxonomy: `low`, `normal`, or `high`. There is no scoring algorithm.

`maximum_price` is the collector's current private desired purchase ceiling. It uses PostgreSQL `NUMERIC(20,4)` and requires an uppercase three-letter currency whenever present. It is not acquisition history, is not included in public URLs/logs, and is never copied to `Acquisition.price`. There is no FX conversion.

## Transactional Conversion

`POST /api/v1/wishlist/{id}/convert` is the sole normal Wishlist-to-ownership command:

```text
lock owner-scoped active WishlistItem
  -> resolve and lock an owned target Collection
  -> create one owned CollectionItem with selected holding_role
  -> optionally create one user-confirmed Acquisition
  -> set fulfilled_at and fulfilled_collection_item_id
  -> write the narrow audit event
  -> commit everything together
```

Any failure rolls back the new item, acquisition, fulfilment link, and audit record. A forced acquisition-insert failure is covered by a real PostgreSQL rollback test.

The Wishlist row lock serialises concurrent conversions. A repeated/double-click/network-retry request returns the existing linked item with `already_fulfilled = true`; it never creates another physical item. If that linked item was later permanently purged, conversion returns a conflict and still does not reopen the entry or create a second item. The one-result constraint provides an additional persistence safeguard.

The user chooses `holding_role = collection | duplicate` at conversion; `collection` is the default. Both create an owned item directly, without a later role-change workaround.

## Field Mapping

Only fields with identical meaning copy automatically:

| Wishlist | CollectionItem | Behavior |
| --- | --- | --- |
| `name` | `name` | copied |
| `manufacturer` | `model_manufacturer` | copied |
| `model_number` | `model_number` | copied |
| `article_number` | `article_number` | copied |
| `series` | `series` | copied |
| `scale` | `scale` | copied |
| `desired_variant` | none | not copied automatically |
| `desired_condition` | none | not copied automatically |
| `maximum_price` | none | never copied to actual price |

The conversion form separately asks for an optional actual condition and optional actual acquisition. Acquisition supports `purchase`, `gift`, `exchange`, `inheritance`, or `other`, a precise/approximate historical date, seller/source, actual price/currency, and notes. No acquisition record is required.

## Wishlist and Personal Search APIs

Owner-scoped endpoints provide:

- bounded active/fulfilled/dismissed lists with search, priority, target-collection, and scale filters;
- create with only a name, update while not fulfilled, dismiss, reactivate, and soft removal;
- locked idempotent conversion;
- bounded `/search/items` across the user's collections, returning explicit collection, lifecycle, holding-role, archive, and ready primary-thumbnail context.

Wishlist search covers name, manufacturer, model number, article number, series, and private notes. Platform
P2.8 aligned personal item search with the Collection browser's broader private predicate: name,
prototype brand/model, model manufacturer/number, article number, series, scale, vehicle type,
description, and private notes. Literal `%`, `_`, and backslash input remains escaped. The query always
includes a tenant predicate, excludes soft-deleted items, paginates deterministically by updated time
then item ID, and joins primary thumbnails in the same database query. It uses PostgreSQL only; no
external index is introduced.

## Daily Navigation, Media, RU/EN, and Mobile

The authenticated shell now links Home, Collections, Wishlist, and Account. Home exposes the default collection, direct Current Collection/Duplicates/Former Items/Archive/Recently Deleted links, Quick Add, Wishlist, and recent/personal search. Counts are existing operational collection counts, not analytics persistence. Recent items derive from canonical `updated_at`; no recent/event/aggregate table was added.

The Collections page accepts section and Quick Add query context, preserving the existing single filtered screen rather than duplicating state pages. Personal-search cards always show their Collection and state context. Platform P2.8 adds an explicit total and bounded Previous/Next navigation to the daily personal results, resets to page one on search/clear, protects current results from late requests, and reports search failures separately from Collection-summary failures. Existing Phase 4 ready primary thumbnails are reused; Wishlist has no photo upload.

All system Wishlist/home/search labels and validation messages are translated in EN/RU. Phone layouts stack forms/cards, keep state tabs horizontally usable, show the target and holding role during conversion, and use native touch controls. Playwright covers the full phone add/high-priority/target/acquired/duplicate/actual-acquisition flow and cross-collection daily search.

## Security and Validation Boundary

All Wishlist mutations reuse Phase 1 opaque sessions, CSRF header, and exact Origin/Referer checks. Queries and conversion links are owner scoped; foreign Wishlist IDs and target collections return the established not-found response. Desired and actual monetary values remain private and are absent from application logs.

Backend acceptance covers CRUD/state, money pairing, filters, dismissal/reactivation, explicit/default targets, both holding roles, optional/no acquisition, safe mapping, repeated/concurrent conversion, forced rollback, search context, soft-delete exclusion, and cross-user access/search/target attacks.

## Deferred Work

Phase 6 owns secure XLSX import and portable ZIP export. Later phases own analytics and production hardening. Wishlist media, price scraping, scoring, cross-collection item movement, complex fulfilment undo, public Wishlist, and provider selection remain outside Phase 5. Exact Catalogue assistance and personal published-scope progress were subsequently implemented by the separately approved Wave B package.
