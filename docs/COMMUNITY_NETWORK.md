# Community Network

**Status:** COMMUNITY-1 foundation complete; production capability remains OFF

**Schema:** `20261009_0047`
**Authority:** this document applies the boundaries approved in
[`PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md`](PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md).

## Product principles

Community is an editorial collector layer joining Collection and Catalogue. It is not a generic
forum, a marketplace, or a renamed legacy activity Feed. COMMUNITY-1 introduces durable authored
Posts and safe structured references; it introduces no recommendation, reaction, comment, save,
report, group, hashtag, or transaction behavior.

The physical collection remains authoritative for personal objects. A Post never copies private
object facts into its body or link row. Vehicle-specific fields stay in Catalogue/Collection domain
resolvers, while Post core sees only typed identities and neutral display projections.

## V1 Post aggregate

`Post` stores a UUID, nullable live author/profile foreign keys, required plain-text body (1–5,000
characters while live), `public|followers` audience, edit timestamp, lifecycle timestamps, and
normal created/updated timestamps. A user delete is a durable tombstone: body, links, and visible
media are removed while Post identity survives. The schema also reserves
`moderation_removed_at` so COMMUNITY-2 can remove content without replacing the Post aggregate.

Post media is provider-neutral and private:

- at most four active images;
- allowlisted JPEG, PNG, WebP, HEIC/HEIF declarations, with HEIF controlled by the existing media
  capability;
- direct upload only to a server-chosen quarantine key;
- existing decoded-image type, byte, pixel, dimension and animation validation;
- metadata-free thumbnail/gallery/detail derivatives produced by the durable PostgreSQL worker;
- short-lived application-authorized read grants; no public bucket or persisted provider URL;
- Post/media delete and account erasure remove all known object keys through idempotent jobs or the
  established erasure boundary.

## Audience and author lifecycle

`public` is readable anonymously while the author's account and PublicProfile are active.
`followers` is readable only by the author and current followers. Ownership always permits the
author to read an otherwise live Post.

Account erasure removes live identity links and all Post media. A public Post may retain its body
under the neutral `Deleted collector` author state; a follower-only Post is no longer discoverable
or readable after erasure. Deleted or moderation-removed Posts are never projected.

## Typed linked objects

`PostLinkedObject` has exactly one real nullable foreign key selected by `link_kind`. The initial
target set is:

| Kind | Create authorization | Current public projection | Delete behavior |
| --- | --- | --- | --- |
| `catalogue_item` | active canonical Catalogue item | canonical Catalogue title, maker, approved Catalogue image and route | `RESTRICT`; Catalogue merge canonicalization stores/routes to the survivor |
| `collection_item` | author's own currently public, active, non-deleted Item | current P4-effective public Item title/condition, public route, approved Catalogue image only | link row `CASCADE`; Post survives |
| `collection` | author's own currently public, active Collection | current P4-effective public Collection title and route | link row `CASCADE`; Post survives |

The database CHECK requires the discriminator and exactly one matching target; position is unique
inside a Post and bounded to ten links. `CollectionItemExchangeOffer` is deliberately excluded: it
is transient stored intent with live eligibility, not a stable authored-object identity.

Create/update validation is grouped by target kind. Read projection resolves all links on a Post
page set-wise through an explicit `CommunityLinkResolverRegistry`. Domain resolvers may understand
their own tables; Community receives only `kind`, `role`, availability, safe title/subtitle, a
canonical app route, and an optional approved/signed image. A missing, private, archived,
unpublished, inactive-owner, or otherwise ineligible target becomes one detail-free `unavailable`
projection. Personal Item photos, private parent Collection data, notes, money, owner IDs/emails,
storage keys and provider URLs are never projected.

A future collectible domain adds another typed FK, migration, resolver, and neutral projection. It
does not add vehicle fields to `Post` or introduce an opaque `(type, id)` registry.

## API and pagination

The gated API surface is:

- `POST /api/v1/community/posts`
- `GET /api/v1/community/posts/{post_id}`
- `PATCH /api/v1/community/posts/{post_id}`
- `DELETE /api/v1/community/posts/{post_id}`
- `GET /api/v1/public-profiles/{handle}/posts`
- `POST /api/v1/community/posts/{post_id}/media/upload-intent`
- `POST /api/v1/community/posts/media/{media_id}/finalize`
- `DELETE /api/v1/community/posts/media/{media_id}`

Author listing is ordered by `(created_at DESC, id DESC)` with an opaque keyset cursor and a
matching partial index. Detail/list media and links are loaded in bounded set-wise queries. No
global or ranked feed endpoint exists.

Mutations require the normal authenticated session, exact-origin/content-type and session-bound
CSRF controls. Foreign owner IDs are never accepted. Update uses an expected `updated_at` value and
row lock; stale edits fail rather than overwrite. Missing, private, or foreign resources use neutral
responses.

## Abuse baseline

The existing User-serialized `CommunityAbuseEvent` ledger adds `community_post_created` and
`community_post_edited`. Creates are limited to 10 per 10 minutes and 50 per day; edits to 30 per
10 minutes. Existing account posting restrictions remain authoritative. No engagement penalty,
reach control, automated moderator, or recommendation signal is added.

## Frontend foundation

`/community` is an authenticated, gated editorial workspace containing the v1 composer and the
current author's chronological Posts. It supports plain text, public/follower audience, up to four
images, Catalogue search links, and existing public Collection links. `/community/posts/:postId`
is a gated public-detail route; server projection remains the authority for audience access.

Cards show author, timestamp, audience, body, imagery, and native structured collectible cards.
Unavailable links disclose no former details. The navigation entry and direct routes disappear or
redirect safely while the feature is OFF. EN/RU strings, mobile wrapping/focus/touch behavior, and
serious/critical accessibility smoke are part of the package acceptance.

## Feature gate and operations

`SMC_COMMUNITY_NETWORK_ENABLED` is an independent strict boolean. It defaults to `false`, is
explicitly `false` in staging/production examples and the production Compose contract, and is
exposed only as a boolean runtime capability. Invalid values fail configuration. OFF removes
interactive backend/frontend entry points but never deletes Post data; OFF→ON→OFF→ON preserves the
forward schema.

Messaging/Exchange remains independently controlled and explicitly OFF in production. Migration
0047 is additive and may ship while Community remains OFF. COMMUNITY-1 performs no production
deployment, storage migration, DNS/TLS/provider change, or Closed Alpha activation.

## Legacy Feed coexistence and future phases

The existing `/feed` remains the chronological projection of legacy `SocialActivity` publication
events and keeps its Follow/Like behavior. New Posts do not appear there. `/community` is separate
and intentionally author-scoped; COMMUNITY-1 does not pretend this is a temporary For You feed.
Future Community packages may define Post moderation/reports, interactions, following/global
retrieval, Interest Graph, impressions, ranking, quality/trust and exploration. Any Feed migration
requires an explicit compatibility package; no legacy rows were deleted or rewritten here.

Account Data Export does not yet include Posts; its policy and safe linked-object semantics require
a later reviewed extension. COMMUNITY-2+ also owns Post report UI/evidence and moderation actions.
