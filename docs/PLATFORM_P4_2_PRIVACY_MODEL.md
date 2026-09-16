# Platform P4.2 — Privacy Model

Status: **CLOSED** on 2026-09-16. P4.3 was not started.

## Purpose and reconciliation

P4.2 establishes enforceable visibility preferences for personal resources without creating public
Collection, Item, or Wishlist pages. Reconciliation found that `PublicProfile` already has the
profile-level public identity gate approved in P4.1; `Collection` and `CollectionItem` needed
explicit visibility; Wishlist is an owner-level aggregate over `WishlistItem` rows and therefore
supports one owner-level preference. No Activity or follower/audience domain exists.

The current vocabulary is deliberately only `private | public`. A follower, friend, or approved-
audience state would be unsafe because the server cannot yet identify or enforce that audience. It
may be added only with the relationship model that makes it enforceable. Activity visibility is
deferred until an Activity domain exists.

## Stored and effective visibility

Migration `20260918_0025` adds NOT NULL, database-defaulted and constrained visibility to
`Collection` and `CollectionItem`, and `wishlist_visibility` to `User`. Every existing row is
backfilled `private`; every ORM/server creation path also defaults to `private`. Import, Wishlist
conversion and Catalogue linkage never infer or inherit public visibility.

Stored visibility records owner intent. Effective public eligibility is computed by the central
policy and returns a bounded reason:

- `resource_private`;
- `profile_missing`;
- `profile_inactive`;
- `account_inactive`;
- `resource_archived`;
- `resource_deleted`;
- `public_eligible`.

A stored public preference is effectively eligible only while the owner account and PublicProfile
are active and the resource is neither archived nor deleted. Deactivating a profile or account does
not rewrite preferences; reactivation restores eligibility. P4.2 does not add an anonymous read
route, so eligible means suitable for the later P4.3 projection, not already published.

## Collection, Item, and Wishlist rules

Collection and Item visibility are independent and explicit. A public Collection does not publish
private Items. A public Item may later have a standalone public projection while its private parent
Collection remains undisclosed. A future public Item DTO must not leak parent title, notes,
financials, internal IDs, or membership context unless separately authorized. Archive suppresses a
Collection or Item; recoverable and permanent Item deletion suppresses it fail-closed.

The owner-level Wishlist setting covers the stable private Wishlist aggregate. It establishes only
future eligibility; no public Wishlist projection is added. Any future projection must exclude
maximum-price planning, notes, sourcing and other private data.

## Owner API and concurrency

Authenticated owner-only inspection and mutation use:

- `GET|PUT /api/v1/privacy/collections/{collection_id}`;
- `GET|PUT /api/v1/privacy/items/{item_id}`;
- `GET|PUT /api/v1/privacy/wishlist`.

Unsafe requests use the existing session, origin and CSRF checks. Mutations lock the owner-scoped
row and require `expected_updated_at`; stale writes fail closed. Changes are audited by identifier
without copying personal content. Cross-owner identifiers return the normal non-disclosing 404.
Normal owner search/read behavior is unchanged.

## Media and shared Catalogue boundary

`CollectionItem.visibility` never publishes private `Media`. Existing photos retain owner-only
grants and private object keys, even when an Item is public-eligible. Later public projections may
use approved shared `CatalogueMedia` or prototype illustrations under existing Catalogue rules;
Catalogue media receives no personal privacy flag. Catalogue linkage also has no effect on stored
or effective visibility.

## Portability and UI boundaries

Portable format `1.2` remains compatible and receives additive fields: Collection and Item rows
carry their visibility, while all-owner exports include one `PrivacySettings` row for Wishlist
visibility. Imports continue to create private resources and do not trust external visibility.

P4.2 intentionally adds no Collection/Item public page and no broad privacy settings interface.
The API and owner DTOs expose durable state for integration; P4.3 owns public read allowlists and
P4.6 owns comprehensive privacy-controls UX. P4.4 owns token/share-link semantics. Existing P4.1
profile management remains separate from resource visibility.

## Security, verification, and non-goals

The database constrains the vocabulary, the API enforces tenant ownership server-side, and the
central policy prevents future routes from inventing inconsistent gates. Tests cover migration
backfill/round-trip, defaults, profile/account/lifecycle suppression, parent/child independence,
stale and cross-owner mutation, no anonymous content routes, private Media, portability and absence
of follower states.

P4.2 does not add followers, audiences, Activity/feed, public search/enumeration, share tokens,
public DTOs, public analytics, public private-media grants, or P4.3 rendering.
