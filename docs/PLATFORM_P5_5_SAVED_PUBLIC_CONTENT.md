# Platform P5.5 — Saved / Bookmarked Public Content

## Purpose and authoritative scope

P5.5 provides one private “save for later” relationship for existing canonical public collector
content. The authoritative roadmap says:

> Optionally allow saving public catalogue/social content for later reference.
>
> Keep this separate from Wishlist unless the product semantics clearly overlap.

Saved is a private reference, Wishlist is acquisition intent, and Like is a social reaction to an
Activity. The three concepts have separate models, APIs and controls and never mutate one another.

## Targets and identity

`SavedPublicContent` belongs to an authenticated `User`; the User needs no PublicProfile. It points
to exactly one `Collection` or `CollectionItem` through explicit foreign keys. Database checks,
partial-null uniqueness constraints and indexes enforce one target, one bookmark per User/target,
bounded owner ordering and deletion cleanup. There are no arbitrary polymorphic targets, folders,
labels, notes, ranking fields or snapshots.

The target is the canonical public resource, not the `SocialActivity` that announced it. Feed
Collection and Item Activities therefore save their Collection or Item; Catalogue-contribution
Activities are not saveable because there is no canonical public Catalogue detail surface. Direct
CatalogueItem, PublicProfile, Activity, ShareLink, Wishlist, Media and private-resource bookmarks
are deferred or out of scope.

Self-save is rejected because owners already manage their resources directly. Saved identity and
lists are owner-private. No endpoint publishes saver identities, target counts, popularity or
another User's Saved list.

## Authorization and APIs

Creation resolves the same handle/slug or handle/public-Item identity as the P4 canonical routes
and reuses the effective Collection/Item visibility policy. The target must be public, active,
unarchived/undeleted and owned by an active account with an active PublicProfile. ShareLink
possession is never accepted as eligibility and no share token is stored.

The authenticated endpoints are:

- `PUT /api/v1/saved/collections/{handle}/{collection_slug}`;
- `PUT /api/v1/saved/items/{handle}/{public_item_id}`;
- separate Collection and Item `.../state` reads for authenticated public-page personalization;
- `GET /api/v1/saved` with `all`, `collection` or `item` filter and pages capped at 48;
- `DELETE /api/v1/saved/{saved_id}`, owner-scoped and repeat-safe.

The server derives User identity from the session. Save is conflict-safe and idempotent; removal is
idempotent and a foreign User cannot affect the row. Existing session, CSRF and origin controls
apply. Public Collection and Item DTOs remain viewer-independent.

## Privacy lifecycle

Saved rows contain only relationship identifiers and creation time. They store no title, owner,
image, route or other target snapshot. The owner list resolves current P4 public-safe projections:

- a currently eligible target shows its canonical public summary and route;
- a target made private, archived, recoverably deleted, profile-inactive or account-ineligible is
  represented only as “Content unavailable”, saved time and Remove action;
- no former/current title, owner, image, parent or suppression reason is returned;
- the same target becoming public again makes the retained bookmark available again;
- permanent User, Collection or Item deletion cascades the corresponding relationship.

This intentionally differs from SocialActivity epochs: old publication Activity remains retired,
while a bookmark follows the stable canonical resource identity. Bookmark existence never grants
resource access. A public Item under a private Collection remains saveable, but its parent is absent
from the Saved projection. Only approved current CatalogueMedia/prototype illustrations may appear;
private Media never does.

## Product surfaces and performance

Angular adds an authenticated `/saved` workspace ordered by newest saved time and stable UUID. It
offers All, Collections and Items filters, bounded pagination, accessible removal (including for an
unavailable placeholder), and explicit Saved-versus-Wishlist guidance. Authenticated foreign
viewers receive separate Save state/actions on canonical public Collection and Item pages; owners
do not. Share pages have no Save action.

Feed adds a structured `save_target` only for Collection/Item Activities. Catalogue contribution
Activities receive `null`. The Feed service batch-loads viewer bookmark state for the already
selected Activity page; the Saved workspace bulk-loads target/profile data and public projections.
Neither path performs one query per card. Save state never changes Activity timestamps, Feed cursor
or chronological order.

All controls are conservative server-authoritative toggles with pending/error states,
`aria-pressed`, visible focus and touch-sized actions. English and Russian copy, 390×844,
768×1024 and 1440×900 layouts, keyboard behavior and Axe smoke are covered.

## Boundaries and portability

Save/unsave creates no Wishlist entry, Like, Follow, ShareLink, SocialActivity, notification, email
or job and contributes no recommendation/ranking input. Unfollowing removes Feed Activities on the
next query but leaves a still-public Saved target available. No public bookmark page, graph, count,
bulk action or target-owner awareness exists.

Saved social state is not included in the Collection portable backup. It depends on other Users'
public resources and belongs in a future deliberately designed account/social portability format.
P5.6 owns the comprehensive Feed privacy enforcement audit; P5.5 already applies current effective
visibility and provides no knowingly unsafe exception.

## Migration and verification

Migration `20260923_0030` adds only `saved_public_content`, its one-target check, uniqueness,
cascading foreign keys and lookup indexes. It performs no backfill and creates no manual bookmarks.
Focused backend, frontend and Playwright coverage verifies idempotency, owner isolation, effective
public eligibility, ShareLink exclusion, unavailable suppression/republication, private-parent and
private-Media boundaries, Feed batching, Like/Wishlist/Follow independence, EN/RU, responsiveness
and accessibility.

P5.6 remains the next package and was not started by P5.5.
