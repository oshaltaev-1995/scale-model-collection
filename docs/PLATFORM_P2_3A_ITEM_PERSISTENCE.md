# Platform P2.3a — CollectionItem Lifecycle and Persistence Integrity

## Status

Complete on 2026-08-28. This package closes only P2.3a. P2.3b historical semantic reconciliation
remains separate; Packaging cardinality/taxonomy, additional Disposition semantics, item variants,
catalogue linkage, and collection movement were not implemented.

P2.3b was subsequently completed in `PLATFORM_P2_3B_HISTORICAL_SEMANTICS.md`. This historical
closure record and P2.3a migration behavior remain unchanged.

## Persistence changes

Alembic revision `20260828_0010` follows `20260828_0009` and has one focused boundary:

- a fulfilled Wishlist keeps `fulfilled_at` and its fulfilled state after final physical-item
  purge, while the composite same-owner foreign key sets only `fulfilled_collection_item_id` to
  `NULL`;
- a fulfilled entry whose item was purged cannot be reconverted or reopened;
- PostgreSQL enforces the existing API shape for optional CollectionItem production, Acquisition,
  and Packaging dates and required Valuation, Disposition, and CustomEvent dates;
- exact-day, canonical month/year bounds, ordered ranges, approximate display text, unknown bounds,
  and wholly absent optional dates retain their existing meanings;
- Acquisition and Packaging currency is nullable or three uppercase ASCII letters, matching the
  current API contract;
- migration preflight raises a named constraint violation on unexpected existing date/currency
  values. It does not trim, uppercase, reinterpret, or rewrite imported data.

The Wishlist foreign key remains composite across item ID and user ID, so tenant agreement is not
weakened. PostgreSQL's targeted `SET NULL` action clears only the nullable item ID; Wishlist
ownership remains intact.

## Lifecycle, purge, and export

The existing archive-first, 30-day recoverable soft-delete, durable purge job, fencing, media
cleanup, and retry behavior are unchanged. Regression coverage uses a realistic aggregate with
Acquisition, PackagingRecord, valuation correction, disposition correction, CustomEvent,
characteristics, media/derivatives, and Wishlist fulfilment. Final purge removes the owned item
aggregate only after media cleanup succeeds and leaves the Wishlist fulfilled.

Portable export format `1.0` already represented `fulfilled_collection_item_id` as nullable and
serializes Wishlist state from timestamps, so no schema-version change is required. A post-purge
fulfilled row exports with `fulfilled_at` present and the item link null. The Angular contract and
templates already treated the link as nullable, so there is no frontend or RU/EN copy change.

## Deferred move boundary

A future item move is same-owner only and keeps the stable physical-item ID. It may proceed only
when collection-scoped category/characteristic assignments can be preserved safely. There is no
automatic name-based mapping and no silent clearing; incompatible metadata must return an explicit
conflict. No move endpoint, service behavior, migration, or UI was added in P2.3a.

## Verification boundary

Verification covered migration from `20260828_0009`, representative pre-migration imported rows,
explicit failing preflight fixtures, direct PostgreSQL date/currency checks, Wishlist conversion and
post-purge behavior, full-aggregate cleanup/retry, portable export, and repository diff hygiene.
The focused P2.3a selection passed 11 tests. The canonical backend gate passed Ruff format/lint,
strict MyPy, and 128 tests with the one expected opt-in mail-provider test skipped. Alembic reported
one head (`20260828_0010`) and no pending model/schema operations. The affected Wishlist frontend
unit test passed; no frontend contract, template, or localized copy change was required.
