# Platform P2.8 — Personal Collection Search / Filter / Sort

## Status and boundary

Complete on 2026-08-29. P2.8 reconciles the mature private Collection browser and daily personal
search without changing the `CollectionItem` domain, database schema, Alembic history, frozen
Collector Cabinet visual language, or media architecture. PostgreSQL remains the only search store.
No external index, public/Catalogue search, tag model, or new aggregate was introduced.

## Collection query contract

`GET /api/v1/collections/{collection_id}/items` first validates that the Collection belongs to the
authenticated owner, then applies both `owner_user_id` and `collection_id` to the item query. Its
bounded contract supports:

- `view=current|former|archive|deleted`, `role=collection|duplicate`, exact lifecycle and active
  disposition kind, and optional valuation presence;
- `q` up to 200 characters across name, prototype brand/model, model manufacturer/number, article
  number, series, scale, vehicle type, description, and private notes;
- condition, manufacturer, brand, series, scale, vehicle type, and category;
- allowlisted `name|created_at|manufacturer|production_date` sorting, explicit `asc|desc`, pages from
  one, and page sizes from 1 through 100.

Text search trims outer whitespace, treats whitespace-only input as absent, escapes literal
backslash, percent, and underscore, and uses parameterized case-insensitive partial matching.
Manufacturer, brand, series, scale, and vehicle type trim the request and compare exact values
case-insensitively against trimmed stored text. All supplied predicates compose with `AND`.

Every sort uses `NULLS LAST` and `CollectionItem.id` as a deterministic secondary key. The result
query joins at most the owned READY primary thumbnail and its derivative; it does not expose logical
storage keys. The existing owner/collection, role, state, and owner analytics indexes support the
current bounded alpha query shape. No migration or speculative text index is justified without
measured evidence.

## Daily personal search

`GET /api/v1/search/items` reuses the same private text predicate, always applies the authenticated
owner and excludes soft-deleted items. Existing all/current/former/archive and holding-role scopes
remain typed. Results are ordered by `updated_at DESC, id`, include total/page/page-size, explicit
Collection and item-state context, and one ready primary-thumbnail grant where available.

The Home page requests 12 rows at a time and now exposes total count plus Previous/Next controls, so
a collector is no longer stranded on the first 12 matching or recent items. Applying or clearing a
query returns to page one. Collection-summary failure and personal-search failure are independent.

## Angular interaction and accessibility

The Collection page keeps the established one-screen Cabinet. Search has explicit apply and clear;
filters remain progressively disclosed and add brand, series, and Former-item lifecycle controls;
sort direction is explicit. Any search, filter, sort, section, or Collection change resets to page
one. A successful zero result with an active query explains that items may be hidden and offers
clear actions; a genuinely empty Collection retains Quick Add guidance. Result totals, loading, and
success use polite status semantics, while request failures use an alert and Retry.

Collection and Home requests each use cancellation plus a monotonically increasing generation.
Only the latest generation can publish rows, error, total, page, or completion state. Controls wrap
inside the existing responsive toolbar, and mocked coverage verifies EN behavior plus RU labels and
no document-level overflow at 360 pixels.

## Verification and deliberate deferrals

Backend integration coverage exercises the shared field set, Cyrillic, literal wildcard escaping,
whitespace semantics, normalized scalar filters, `AND` composition, lifecycle/role/condition,
allowlist rejection, `NULLS LAST`, UUID tie-breaking, adjacent-page stability, and foreign Collection
isolation. Angular unit coverage exercises typed request shaping, draft/apply/reset behavior, sort
defaults, page reset, stale responses, scoped errors/retry, genuine versus filtered empty state, and
daily pagination. Mocked Playwright covers composed request parameters, filtered-zero recovery,
late Collection responses, result 13 navigation, Collection context, and RU controls at 360 pixels.

P2.9 subsequently added explicit repeatable `tag_ids` with AND semantics to both private item
queries. Correlated owner-qualified assignment predicates preserve P2.8 totals and deterministic
pagination, while Tag names deliberately remain outside `q`. Acquisition-period filtering is
deferred because approximate/range semantics require
a separately approved user contract. Historical Packaging filtering is deferred rather than
matching obsolete events or reintroducing singleton assumptions. Valuation sorting is deferred
because values in different currencies are not comparable without an approved currency scope or FX
policy. P2.14 may measure representative query plans and add an index only if evidence warrants it.
P3 owns Catalogue/global search.
