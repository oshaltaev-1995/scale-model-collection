# Phase 2 — Multiple Collections and Personal Items

## Status

Implemented on 2026-08-23. This delivery stops before Phase 3.

## Migration

Alembic revision `20260823_0002` follows, and does not alter, Phase 1 revision `20260822_0001`. It:

- adds optional collection descriptions, `User.default_collection_id`, and the `(id, owner_user_id)` ownership key;
- creates `collection_categories`, `characteristic_definitions`, `collection_items`, `acquisitions`, `packaging_records`, and `item_characteristic_values`;
- uses composite foreign keys to prevent cross-owner and cross-collection relationships;
- adds database checks for lifecycle, holding role, condition, dates, money pairs, acquisition type, packaging status, and characteristic definition type;
- adds no valuation, disposition, archive/delete, history, media, wishlist, import/export, analytics, or catalogue persistence.

## Collections and Default Invariant

Users can list, create, view, rename, describe, select, and set a default collection. The later collector-facing UX package adds narrowly safe collection deletion: only an owned, empty, non-default collection can be deleted; every physical item state blocks deletion and no item cascade is available.

Registration persists `My Collection` for EN or `Моя коллекция` for RU, based on the submitted locale. It is an ordinary editable name thereafter, not UI substitution. A deferrable composite foreign key makes `User.default_collection_id` point to that user's own collection, while a PostgreSQL partial unique index permits at most one default flag per owner. Registration establishes both atomically; default changes lock the owner row and update the pointer and all flags transactionally, so concurrent changes finish with exactly one default.

## CollectionItem Aggregate

One item is one physical collectible/ownership episode. Create requires only collection and a nonblank name. The server always initializes:

```text
lifecycle_status = owned
holding_role = collection
```

Phase 2 exposes no lifecycle mutation field or endpoint. Optional overview fields are vehicle type; prototype brand/model; model manufacturer/number; article number; series; arbitrary scale text; colour; production historical date; condition; collection category; description; and private notes. `description` and `private_notes` stay distinct and private.

Owned items can move `collection` ↔ `duplicate` through a dedicated endpoint. The operation keeps the item ID, collection, lifecycle, and acquisition unchanged and is audited. Collection and Duplicates UI views and counts remain separate.

## OQ-TAX1 Resolution

Optional condition persists stable application codes only:

```text
mint | excellent | good | fair | poor | damaged | unknown | other
```

`restored` is not condition. Restoration belongs to a later history event or an explicit custom characteristic.

Rarity/value classification is not global. `CollectionCategory` is defined by the user inside one collection with name, sort order, and active state. Items can reference only a category from their collection. Deactivation preserves existing references and prevents new assignment; Phase 2 provides no destructive category delete endpoint. It is a collector classification, not an objective market score.

## Approximate Dates and Money

Production, acquisition, and separately acquired packaging dates share `start`, `end`, `precision`, and `display_text`. Precision is `exact_day`, `month`, `year`, `range`, `approximate`, or `unknown`. API validation rejects reversed or structurally inconsistent boundaries and requires qualifying display text for approximate values.

Money uses exact PostgreSQL decimal values and an accompanying uppercase three-character currency. Price and currency must either both be present or both absent. Phase 2 performs no FX conversion or aggregation.

Platform P2.3a later aligned PostgreSQL with the already-authoritative API shapes: all production,
acquisition, and packaging historical-date tuples are structurally constrained, and Acquisition /
Packaging currency is nullable or exactly three uppercase ASCII letters. Its migration preflight
aborts on unexpected stored data and never rewrites imported values.

## Acquisition and Packaging

> Historical note: this section records the original Phase 2 singleton implementation. Platform
> P2.3b supersedes its runtime packaging cardinality/removal semantics with multi-row historical
> records and void. See `PLATFORM_P2_3B_HISTORICAL_SEMANTICS.md`; Acquisition remains unchanged.

An item has zero or one `Acquisition`, edited through an idempotent upsert. Its type is `purchase`, `gift`, `exchange`, `inheritance`, or `other`; date, seller name, source, price/currency, and notes are optional.

An item has zero or one `PackagingRecord`:

- no row means not recorded;
- `none` means explicitly absent;
- `unknown` means the collector does not know;
- `present` means packaging is present/documented.

Packaging has its own description, acquisition date, seller/source, price/currency, and notes. The
original Phase 2 removal behavior is no longer active; P2.3b preserves rows through void.

## Custom Characteristics

Each collection can define ordered, active characteristics of type `text`, `number`, `boolean`, `date`, `select`, or `multi_select`. Select types require unique options. Item values reference both item and definition through the same collection key. The API validates every value against its definition; decimal values are stored as canonical decimal strings in JSON to avoid binary floating-point corruption.

## Search and Responsive UI

The item query is owner- and collection-scoped and provides:

- separate `collection`/`duplicate` views;
- escaped case-insensitive search over name, prototype brand/model, model manufacturer/number,
  article number, series, scale, vehicle type, description, and private notes;
- composable filters for condition, case-insensitive normalized manufacturer/brand/series/scale/
  vehicle type, category, holding role, lifecycle, disposition kind, valuation presence, and the
  existing current/former/archive/deleted views;
- allowlisted sort keys/directions;
- bounded pagination;
- table and gallery foundations.

Platform P2.8 preserved this PostgreSQL query architecture and added explicit brand and series
parameters plus deterministic `NULLS LAST` ordering with item ID as the secondary key. The Angular
Collection browser applies search and filters deliberately, resets stale pages on every query
change, protects newer requests from late responses, and distinguishes a genuinely empty state from
items hidden by filters. See `PLATFORM_P2_8_SEARCH_FILTER_SORT.md`.

Platform P2.9 adds private user-scoped Tag filtering to the same endpoints. Repeated `tag_ids`
compose with existing predicates using AND semantics through correlated owner-qualified `EXISTS`
checks; Tag names do not enter the free-text predicate.

Angular provides a responsive collection selector, default indication/change, progressive collection settings, table/gallery switch, and phone-width Quick Add. Quick Add needs only target collection and name and proceeds to the item editor. Normal item viewing is a unified photo-first collector record; editing keeps typed characteristics plus acquisition and packaging save boundaries. EN/RU labels use Angular localization and no credentials are stored in browser storage.

## Security and Tests

All unsafe calls reuse the Phase 1 same-origin session, CSRF header, and exact Origin/Referer path. Queries include `owner_user_id`; foreign tenant IDs return `RESOURCE_NOT_FOUND`. Database constraints independently prevent owner/category/characteristic relationship mismatches. Audit events contain IDs and action codes, not private notes or prices.

Integration coverage includes localized registration, concurrent default changes, minimal/rich items, role transitions, exact money, approximate dates, acquisition, packaging, characteristics, composable search/filtering, deterministic sorting/pagination, lifecycle-field rejection, and cross-tenant access. Frontend unit/E2E coverage exercises typed request shaping, query reset, stale-response protection, loading/error/filtered-empty states, mobile Quick Add, role views, table/gallery foundations, RU/EN controls, and responsive overflow.

## Deliberately Deferred

Phase 3 owns valuations, dispositions and lifecycle corrections, archive/restore, item deletion/recovery/purge, `CustomEvent`, and the assembled timeline. Phase 4 owns photos/private media. Wishlist, import/export, analytics, global catalogue, AI, billing, marketplace, community, and production deployment remain in their reviewed later boundaries.
