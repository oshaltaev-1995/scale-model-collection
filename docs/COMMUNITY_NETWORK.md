# Community Network

**Status:** COMMUNITY-7 implementation acceptance complete; production capability remains OFF

**Schema:** `20261010_0051`
**Authority:** this document applies the boundaries approved in
[`PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md`](PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md).

## Product principles

Community is an editorial collector layer joining Collection and Catalogue. It is not a generic
forum, a marketplace, or a renamed legacy activity Feed. COMMUNITY-1 introduced durable authored
Posts and safe structured references. COMMUNITY-2 added calm social interaction and safety,
COMMUNITY-3 added chronological distribution, COMMUNITY-4 added private normalized interests and
deterministic personalized ranking, COMMUNITY-5 adds rendered impressions, explicit feedback,
fatigue, diversity, and bounded exploration, COMMUNITY-6 adds the platform theme system, and
COMMUNITY-7 closes conservative trust/abuse and cross-browser acceptance. Groups, hashtags,
reputation scores and transaction behavior remain absent.

The physical collection remains authoritative for personal objects. A Post never copies private
object facts into its body or link row. Vehicle-specific fields stay in Catalogue/Collection domain
resolvers, while Post core sees only typed identities and neutral display projections.

## V1 Post aggregate

`Post` stores a UUID, nullable live author/profile foreign keys, required plain-text body (1–5,000
characters while live), `public|followers` audience, edit timestamp, lifecycle timestamps, and
normal created/updated timestamps. A user delete is a durable tombstone: body, links, and visible
media are removed while Post identity survives. The schema also reserves
`moderation_removed_at`; COMMUNITY-2 uses it to replace removed public content with no ordinary
projection while retaining the aggregate and bounded moderation evidence.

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
- `GET /api/v1/community/feed/latest`
- `GET /api/v1/community/feed/following`
- `GET /api/v1/community/feed/for-you`
- `POST /api/v1/community/feed/impressions`
- `PUT|DELETE /api/v1/community/feed/preferences/posts/{post_id}`
- `PUT|DELETE /api/v1/community/feed/preferences/authors/{handle}`
- `POST /api/v1/community/posts/{post_id}/media/upload-intent`
- `POST /api/v1/community/posts/media/{media_id}/finalize`
- `DELETE /api/v1/community/posts/media/{media_id}`
- `PUT|DELETE /api/v1/community/posts/{post_id}/reaction`
- `POST|GET /api/v1/community/posts/{post_id}/comments`
- `PATCH|DELETE /api/v1/community/comments/{comment_id}`
- `PUT|DELETE /api/v1/community/posts/{post_id}/save`
- `GET /api/v1/community/saved`
- `DELETE /api/v1/community/saved/{saved_id}`
- `POST /api/v1/community/posts/{post_id}/reports`
- `POST /api/v1/community/comments/{comment_id}/reports`
- `GET|POST /api/v1/moderation/community-reports[...]`

Author, Latest and Following listings are ordered by `(created_at DESC, id DESC)` with opaque
keyset cursors. `latest` is optional-auth chronological discovery; `following` and `for-you` are
authenticated. For You uses a signed, viewer-bound ranked cursor described in
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md). Detail/list media and links are
loaded in bounded set-wise queries. No ranking metadata is returned.

Post list projections compute reaction/comment totals and the current viewer's reacted/saved state
set-wise. Reaction, comment-root, saved-Post and moderation-report lists use opaque keyset cursors.
Comment pages contain a bounded set of top-level comments plus their one-level replies; recursive
thread traversal and per-Post viewer-state queries are deliberately absent.

Mutations require the normal authenticated session, exact-origin/content-type and session-bound
CSRF controls. Foreign owner IDs are never accepted. Update uses an expected `updated_at` value and
row lock; stale edits fail rather than overwrite. Missing, private, or foreign resources use neutral
responses.

## Interactions, discussion, and saves

`PostReaction` exposes one `appreciation` state per user/Post. Its unique constraint makes add and
remove idempotent. Counts are live derived, never ranking inputs, and reacting creates no
notification. Deleted users lose their reaction by FK cascade.

`PostComment` is owned by Community, not legacy Feed. A comment has a real Post FK, nullable
self-FK constrained to the same Post, plain text up to 2,000 characters, and one logical reply
level. Editing uses the current timestamp as an optimistic concurrency token. User deletion and
moderator removal clear the body but keep a neutral tombstone so valid replies remain. Account
erasure clears author identity and shows `Deleted collector`. Every read and mutation reuses the
authoritative current Post audience and bidirectional block policy.

`SavedPost` is a private user/Post relationship. Save/unsave is idempotent, no public count or
notification exists, and listing rechecks current Post access. An inaccessible row projects only
its opaque saved-row identity and time so the user can remove it without learning stale Post data.

## Reports, evidence, and moderation

`CommunityContentReport` has a typed `post|comment` discriminator backed by one real FK, reporter,
bounded reason/details, resolution, and minimum evidence. Duplicate reporter/target reports return
the existing report without another quota event. Reports never become public and ordinary APIs do
not expose reporter identity.

At report creation, the exact plain-text target and only the Post's ready gallery derivatives are
copied to a private `community/moderation-evidence/...` namespace. No collection, private profile,
personal Item photo, unrelated Post, or provider URL is copied. Evidence is scheduled for purge at
90 days. An active legal/safety hold prevents purge without extending ordinary retention policy.
Account erasure removes identities but does not prematurely destroy still-retained safety evidence.

The existing moderator workspace lists the keyset-paginated queue and uses short-lived grants for
private image evidence. `no_action` dismisses a report. `content_removed` clears Post text/links and
queues media deletion, or clears a Comment body, leaving the public neutral lifecycle state.
Restoration is intentionally absent: redaction and object deletion are destructive, so a false
promise of safe restore would be misleading. Moderator notes are private.

## Blocks and notifications

An active `UserBlock` in either direction makes the other collector's live Community Post,
comments and interaction endpoints neutral-unavailable. It cannot be bypassed by reaction, reply,
save, follow, or report requests. Historical report evidence remains available only to authorized
moderators under retention policy.

The existing Notifications aggregate now supports `community_post_comment_created` and
`community_comment_reply_created`. A foreign top-level comment notifies the Post author; a reply
notifies the root-comment author. Current Post privacy, block, author, and comment state is
rechecked before content is projected. Unavailable sources become detail-free notification rows.
No notification or email is generated for reactions, saves, reports, or moderator actions.

## Trust and abuse boundary

The User-serialized `CommunityAbuseEvent` ledger covers Post create/edit, reaction and save changes,
comment create/edit, reports, and COMMUNITY-7 derived Post/comment deletion evidence.
Post creates remain 10/10 minutes and 50/day; Post edits 30/10 minutes; reactions and saves 60/10
minutes; comments 20/10 minutes and 100/day; comment edits/deletes 30/10 minutes; reports 10/10
minutes and 50/day. Idempotent reactions, saves, and duplicate reports do not consume another
event. Existing posting restrictions govern authored Post/comment mutations.

`community_trust.py` adds deterministic domain-neutral exact-duplicate, executable-scheme, link,
low-information, similar-unlinked-content, and delete/recreate checks. Obvious spam is rejected with
a neutral collector-facing error; lower-confidence signals create a distinct automated review
record while the content remains normally audience-visible. No quarantine, reach penalty,
recommendation signal, shadow ban, or autonomous account sanction exists. The optional
provider-neutral assessment seam may only allow or request review and fails back to the
deterministic result. Full behavior, privacy inventory and acceptance evidence are in
[`COMMUNITY_ACCEPTANCE.md`](COMMUNITY_ACCEPTANCE.md).

## Frontend foundation

`/community` is an authenticated, gated editorial home with default `For You`, `Following`, and a
secondary chronological `Latest` tab plus a compact composer. It supports plain text,
public/follower audience, up to four images, Catalogue
search links, and existing public Collection links. `/community/posts/:postId` is a gated
public-detail route; server projection remains the authority for audience access.

Cards show author, timestamp, audience, body, imagery, structured collectible cards and quiet
reaction/comment/save/report affordances. Detail adds an editorial discussion surface, one-level
replies, own edit/delete, neutral tombstones and a discreet bounded report dialog. The Community
workspace contains a private Saved section, including removable detail-free stale rows. Public
Profiles reuse the same card for the viewer-authorized Post chronology, without a total that could
leak follower-only existence. Follow/unfollow refreshes that chronology immediately. Existing
moderation and notification workspaces handle the new types. The navigation entry and direct
routes disappear or redirect safely while the feature is OFF. EN/RU strings, 320–1920px layouts,
visible focus/touch targets and serious/critical accessibility smoke are part of acceptance.

COMMUNITY-6 changes presentation only. Community composer, ranked tabs, Post cards, linked-object
references, discussions, feedback menus and state surfaces use the platform semantic theme tokens
in Light and Dark. Scores, candidate sources, interest terms, exploration labels and other ranking
mechanics remain invisible. User media and Catalogue art are never theme-filtered. No feed,
moderation, privacy, recommendation or API semantics changed.

## Network distribution

`GET /api/v1/community/feed/latest` selects only live `public` Posts. A live active author and
PublicProfile are required, except for the established anonymized public-Post state after account
erasure. An authenticated viewer's bidirectional blocks are applied in the candidate query.
Follower-only Posts never enter Latest.

`GET /api/v1/community/feed/following` selects live `public|followers` Posts whose active author
profile is currently followed by the authenticated viewer. The timeline deliberately excludes the
viewer's own Posts: its meaning remains a pure view of current follows. Unfollow, audience change,
profile suppression, account lifecycle, moderation removal, or either-direction block affects the
next read immediately. Erased authors cannot remain in Following because the effective Follow
target no longer exists.

Both sources use strict `(created_at DESC, id DESC)` keyset selection and return the common
`{source, items, next_cursor}` envelope. Candidate retrieval is the only source-specific layer.
The shared Post projector then resolves authors, typed links, bounded media, reaction/comment
counts and viewer reacted/saved state set-wise; comments are not expanded into cards. This keeps
the Post card unaware of selection rationale. COMMUNITY-4 fills that seam with bounded
affinity/social/recent candidates without changing the card or interaction contract. No score or
ranking metadata reaches the client.

The existing author index `(author_public_profile_id, created_at, id)` and Follow indexes support
the bounded Following/profile paths. At current Closed Alpha scale, Latest is bounded to at most 48
candidates and does not justify a new write-amplifying index; its query plan and row growth must be
revisited before broad activation. COMMUNITY-3 therefore adds no migration or materialized feed.

## Interest Graph and For You v2

Migration `20261010_0049` adds neutral `InterestTerm`, derived `PostInterestTerm`, and private
source-attributed `UserInterestSignal` rows. Current Catalogue/Collection knowledge is isolated in
a versioned scale-model extractor; Community ranking receives normalized terms and a neutral
feature vector only. Collection ownership is the strongest cold-start source, followed by explicit
saves, reactions/comments, and deliberately weak authored-content evidence.

`GET /api/v1/community/feed/for-you` merges bounded affinity, followed-author, and recent-public
candidate sets, deduplicates by Post, applies current safety/privacy before ranking, and uses the
same Post projector as the chronological sources. `ForYouRankerV1` combines capped affinity,
14-day half-life freshness, a small social feature, saturated engagement, and structured richness.
The V2 HMAC cursor freezes ranking time, records delivered IDs and a deterministic exploration
seed, and rejects V1 cursors without exposing scores. A rendered Post is acknowledged only after
50% viewport visibility for one second; signed viewer-bound tokens are batched and idempotent.
Private reversible Post/author preferences, seven-day seen suppression, bounded 30-day fatigue,
domain-neutral author/topic diversity, and roughly one-in-twelve exploration are authoritative in
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md).

## Feature gate and operations

`SMC_COMMUNITY_NETWORK_ENABLED` is an independent strict boolean. It defaults to `false`, is
explicitly `false` in staging/production examples and the production Compose contract, and is
exposed only as a boolean runtime capability. Invalid values fail configuration. OFF removes
interactive backend/frontend entry points but never deletes Post data; OFF→ON→OFF→ON preserves the
forward schema.

Messaging/Exchange remains independently controlled and explicitly OFF in production. Migrations
0047–0051 are additive and may ship while Community remains OFF. COMMUNITY-7 performs no production
deployment, storage migration, DNS/TLS/provider change, or Closed Alpha activation.

## Legacy Feed coexistence and future phases

The existing `/feed` and `SocialActivity` rows remain intact as the compatibility view of legacy
Collection/Item/Catalogue publication events. New Posts do not appear there and legacy Activities
do not enter Community timelines. When Community is enabled, the shell exposes `Community` as the
publication destination and hides the competing legacy `Feed` navigation link; `/feed` itself
remains reachable for compatibility. When Community is disabled, the legacy link remains. A later
explicit deprecation package must inventory unique legacy Like/save behavior, decide any data
transition, remove the route only with compatibility evidence, and must not rewrite historical
Activities implicitly.

COMMUNITY-4 remains the first Interest Graph and base-ranking foundation. COMMUNITY-5 owns real
rendered impressions, negative feedback, fatigue, diversity, and bounded exploration. The complete
V2 contract, privacy model, and deferred boundaries are in
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md). Latest remains explicitly
chronological and is never labeled For You.

Account Data Export 1.3 includes the requester's Posts, comments, reactions, private saved Post
references, and submitted Community report reason/outcome without evidence snapshots, moderator
notes, or stale target content. It also includes private source-attributed recommendation terms and
evidence counts and explicit recommendation preferences, plus a bounded retained-impression
summary, but never raw impression rows, internal strength, or rank scores. Permanent erasure
anonymizes Posts and comments, cascades private reactions/saves/interest signals/impressions/
preferences, removes object media through the
existing boundary, and retains only bounded report evidence until its ordinary purge deadline.
