# Catalogue-linked Wishlist, series progress, and Home

Status: deployed in Wave B, 2026-10-21. Production runs schema
`20261021_0056`; protected evidence and the rollback boundary are recorded
below.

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

Current Favourites cards use an additive read-only Catalogue label projection in the
requested RU/EN locale. The stored Wishlist name, manufacturer and series remain
snapshots; language switching never rewrites them or translates a manual row. When
the linked public Catalogue record is unavailable, the UI retains those snapshots.
New Catalogue additions take their initial snapshot from the requested locale;
idempotent retries preserve the existing row. This presentation correction does
not enable personal Collection routes or conversion in the current web release.
Generated manufacturer/series snapshots fit the existing 160-character columns,
with an explicit ellipsis when needed; the public Catalogue label projection
retains the complete label. This bound never changes a manual or existing row.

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

The Catalogue-linked Add form persists every field it presents: desired
variant, desired condition, maximum price and paired currency. Manufacturer and
series grids expose the same action/state as the all-model grid and detail. The
Wishlist catalogue selector uses paginated search instead of silently stopping
at 20 results. The acquisition chooser searches up to the bounded existing
personal-item result set rather than only the first 50 rows, while the backend
still enforces ownership and exact identity. Desired budget is never copied
into actual acquisition price.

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

## Web catalogue and the main collection

The signed-in web catalogue shows a private count next to each manufacturer,
navigation group and series. `GET /api/v1/catalogue/collection-counts` returns
sparse totals for the current viewer. Each published, unmerged catalogue ID
counts once per applicable scope across the active main collection. An entry
must have an explicit catalogue link. Different executions, colours and
generations of one card count once. Unlinked entries, duplicates, former
holdings, archived collections, favourites and trash do not add positions.

The checklist appears only for completed series marked complete whose positive
expected size equals the number of currently published cards. Both the count
and the paginated `ownership=missing_from_collection` query use this live
catalogue and the same main collection membership rule. Brand, search and
page filters affect the displayed list while the progress bar covers the
whole series. Guests see only the ordinary public catalogue count.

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

The explicit Saratov presentation group uses its active immutable revision
as the denominator. Series use the active revision's positions that still
belong to that series and are publicly visible. Both the progress counts and
Home's owned-series eligibility use that same boundary. This excludes positions
left behind by historical scope changes while keeping the original revision
and members intact. A newly published position joins the checklist when the
current membership is published as a new revision. The API returns owned and
missing counts, missing UUIDs and the reference revision's number and publication
timestamp. Draft issues do not change the denominator. Progress endpoints are
viewer-scoped and protect other users' private CollectionItems.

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
frontend regressions. The exact `40878b661efbb6144de5443150c5c847f650a2d7`
candidate passed the protected Selectel gate: 1,700 backend tests passed with
4 skipped, 403 frontend unit tests passed, and Playwright passed 158 tests with
1 explicit skip and no retries. Both production images had zero Critical/High
findings.

Community, Messaging/Exchange and Closed Alpha flags are not changed by this
package. The Wave A media-publication gate and Catalogue asset history remain
unchanged.

## Production checkpoint

Wave B migrated `20261021_0055` to `20261021_0056` and deployed immutable
backend digest
`sha256:5e34e8ce030f8e19f887e10f2b2236d7006e96b08ee42b3429f9431a70955e6a`
and edge digest
`sha256:a3afa5db9a33b64ad664d9eec9f26aa2a169a53b0c5aa937dedf3e76b3d2bcd8`.
The independent backup/rollback boundary is
`20261021T054117Z-f2a53e2d/2c58b83e35c61cdcf03e10b751a4ef27618886902799a54e2229e5a5229ce515`.

The bounded Catalogue, collection, readiness and worker smoke passed. Before
and after migration the database retained 6 users, 7 collections, 11 physical
collection items, 1,042 Catalogue records, 1,304 Catalogue media rows, 3,492
Catalogue derivatives, 10 personal-media rows, 30 personal derivatives, 64
active item-media decisions and one active cohort publication. Only the
Alembic revision changed. The host resource sample remained operational but is
recorded honestly as `warning` because `/` was at 74.23% and swap was in use;
this is an operations follow-up, not a fabricated healthy result.

## Production count hotfix

The manufacturer page initially rendered every per-series total as zero even
though the series and Catalogue records were present. Release
`a7e9f59426f569698146c7688078d0d33a047a0c` fixes the read model by returning
the actual series count from the backend; it makes no schema or data change.
The exact backend digest is
`sha256:0cc984962401527f792778c6e23a28df827a06c41b28fccafa9aad07cc6c90d8`;
the edge digest remains
`sha256:a3afa5db9a33b64ad664d9eec9f26aa2a169a53b0c5aa937dedf3e76b3d2bcd8`.

The full protected Selectel gate passed again with zero Critical/High findings.
Production remained on schema `20261021_0056` and reused the verified
independent backup boundary
`20261021T054117Z-f2a53e2d/2c58b83e35c61cdcf03e10b751a4ef27618886902799a54e2229e5a5229ce515`.
The bounded Catalogue, collection, readiness and worker smoke passed, and all
pre/post account, collection and media counts listed above remained identical.
The deployment record is
`/var/lib/omaverstas/deployments/release-a7e9f59426f569698146c7688078d0d33a047a0c/20261021T080744Z`.

Authenticated production browser verification confirmed the corrected
DeAgostini totals: 310 «Автолегенды СССР», 56 «Автолегенды СССР. Грузовики»,
39 «Автолегенды. Новая эпоха» and 80 «Автомобиль на службе» records. Compose
recreated PostgreSQL because the immutable release path changed its config
hash; the named production volume was retained, schema and bounded data counts
were unchanged, and the service returned healthy before application smoke.
