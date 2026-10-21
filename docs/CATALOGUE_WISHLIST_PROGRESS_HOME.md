# Catalogue-linked Wishlist, series progress, and Home

Status: Wave B release candidate, 2026-10-21. Production evidence is recorded
only after the protected Selectel gate, backup, migration and smoke complete.

## Exact Wishlist identity

Migration `20261021_0056` adds an optional `catalogue_item_id` and a localized
series snapshot to the existing private `WishlistItem` aggregate. Existing
manual Wishlist rows are preserved without fuzzy backfill. A linked row stores
the exact published, non-merged `CatalogueItem` UUID plus a readable snapshot
of its name, manufacturer/publisher, series, issue, article, scale and variant.

`PUT /api/v1/wishlist/catalogue/{catalogue_item_id}` is idempotent for an
active row. A partial unique index on `(user_id, catalogue_item_id)` protects
double clicks and concurrent retries while leaving fulfilled and dismissed
history intact. Catalogue identity snapshot fields cannot be edited through a
linked Wishlist row; private priority, target, notes, desired condition and
variant remain editable.

The one Add dialog has two explicit modes:

- **From Catalogue** searches by text or common maker/series/scale filters and saves the exact
  Catalogue identity.
- **Manual** keeps the original name-only path for items outside Catalogue.

Catalogue cards and detail expose an accessible heart action outside the card
link. Dismissing a linked wish preserves its row; adding it again creates a new
active row without erasing the earlier history. An attempt to reactivate an
older exact row while a newer active row exists fails explicitly with `409`
rather than surfacing a database conflict. Wishlist and current ownership are
deliberately independent.

## Acquisition and existing physical items

Conversion remains transactional and repeat-safe. A Catalogue-linked wish can
either:

1. create one physical `CollectionItem` with the exact Catalogue UUID; or
2. link one existing current (`owned`) item owned by the same user, filling its empty
   Catalogue link only when it does not conflict.

The second mode does not create a duplicate physical object. A repeat returns
the already-linked result. Desired price and desired condition still do not
become acquisition facts automatically.

Catalogue merges rewire Wishlist history to the survivor. If both identities
have an active row for one user, the obsolete row is dismissed before the FK is
moved, preserving history while satisfying the active uniqueness invariant.
Portable JSON already contains the FK; readable RU/EN exports now include the
Catalogue item UUID and series explicitly.

## Published-scope progress

Progress is calculated from the immutable published Catalogue content
revision introduced by Wave A, never from the current page, media count or
draft rows. Current ownership is:

```text
DISTINCT CatalogueItem UUID
WHERE CollectionItem belongs to the viewer
  AND lifecycle_status = owned
  AND deleted_at IS NULL
```

Duplicates therefore close one position. Selling one of two copies keeps the
position closed; ending ownership of the final copy makes it missing. Archive
alone does not change ownership, and Exchange availability is not a
disposition. Unlinked personal items are never guessed into a series.

Series and the explicit Saratov presentation group use their active immutable
revision as the denominator. The API returns owned/missing counts, missing UUIDs,
revision number and publication timestamp. Draft future issues do not change
that denominator. Progress endpoints are viewer-scoped and never expose
another user's private CollectionItems.

## Home and Catalogue surfaces

Home now composes bounded existing services into four compact blocks:

- physical items ordered by their actual `created_at`;
- owned published scopes and personal progress;
- Catalogue records with a real non-null OMA `published_at`;
- Community activity already authorized for the viewer.

Historical Catalogue imports intentionally have no OMA publication timestamp
and are excluded from the New in Catalogue block. Empty blocks remain useful
and compact; Home never redirects an empty established account back into
onboarding.

Catalogue browse and series pages add server-side `all | owned | missing`
filters. Detail and cards show exact Wishlist state, and Add to collection uses
the existing CollectionItem workflow with the exact Catalogue UUID. No
parallel owned checkbox or browser-side completeness calculation exists.

## Validation and invariants

Focused coverage includes idempotent exact Wishlist creation, linked identity
immutability, both conversion modes, portable identity retention, published
revision denominators, draft exclusion, duplicate/last-copy lifecycle changes,
locale-aware labels, ownership filters, migration round-trip and existing
frontend regressions. The full candidate must still pass the protected release
gate before deployment.

Community, Messaging/Exchange and Closed Alpha flags are not changed by this
package. The Wave A media-publication gate and Catalogue asset history remain
unchanged.
