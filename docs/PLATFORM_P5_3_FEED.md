# Platform P5.3 — Feed

Status: **CLOSED**

## Purpose and roadmap authority

P5.3 composes P5.1 effective follows and P5.2 currently effective social Activities into the first
useful personalized Feed. The authoritative roadmap says:

> Create a feed based on approved public activity.
>
> Initial feed may prioritize:
>
> - followed users;
> - relevant catalogue/collecting interests;
> - recent public contributions.
>
> Avoid opaque algorithmic ranking initially.
>
> Chronological or lightly ranked feed is sufficient.

The initial product is deliberately narrower: an authenticated viewer receives a reverse-
chronological stream from currently effective followed PublicProfiles only. There is no interest
inference, recommendation, trending, promoted content, global contribution injection, or ranking
score. A contribution Activity appears when its actor is followed.

## Query architecture and access

`GET /api/v1/feed` derives viewer identity from the authenticated session. The viewer does not need
a PublicProfile. `FeedService` first calls P5.1's `effective_followed_profile_ids()`, then P5.2's
`list_effective_activities_for_actor_profiles()`. It creates no `FeedEntry`, follower inbox, cache,
fan-out copy, background job, or new schema.

Results use `created_at DESC, SocialActivity.id ASC`. A validated URL-safe cursor carries only the
last timestamp/UUID pair; clients neither deserialize arbitrary data nor choose another viewer.
The default page size is 20 and the maximum is 50. Repeating an unchanged cursor query is stable.
Appending new Activity does not disturb older cursor pages.

Unfollowing removes the actor from the next query immediately. Re-following includes the actor's
currently effective historical Activity; P5.3 does not apply a “since follow date” boundary.
Profile/account suppression removes actor Activity without deleting the Follow. Reactivation
restores only Activity still eligible under P5.2.

## Safe Feed projection

Every card is structured, not backend-localized prose. It contains only:

- Activity ID, type, and creation time;
- actor handle and display name from the public identity;
- bounded Activity snapshot title;
- current canonical Collection or Item route when one exists;
- safe contribution kind;
- compact current Catalogue identity and currently approved primary CatalogueMedia when available.

Collection and Item links use the existing P4.3 routes. No suitable anonymous Catalogue detail
route exists, so contribution cards render safe identity without inventing one. Collection cards do
not derive a hero in this first version; Item/contribution cards may use approved shared
CatalogueMedia. Prototype illustrations preserve their explicit label and exact/base/family
granularity. Personal `Media` is never queried.

The DTO structurally excludes User ID, email, account/reviewer state, follows, acquisition, price,
seller/source, valuation, notes, Tags, custom characteristics, Wishlist, ShareLink, private parent
Collection, personal Media, audit and job data. Following does not widen the public allowlist.

## Privacy and lifecycle

Activity existence is never authorization. The P5.2 query rechecks actor profile/account and
subject visibility, retirement, archive, delete and Catalogue-currentness on every request. The API
then reloads only current active actors and public/current subjects before creating routes, dropping
a card that disappears during projection rather than returning stale content.

`public -> private` retirement removes the old Activity. A later explicit publication produces a
new Activity; the old epoch never resurfaces. ShareLink-only content creates no Activity and cannot
enter Feed. Feed does not grant access: every card links only to an independently authorized public
route.

## Owner UX

Angular adds authenticated `/feed` alongside, rather than replacing, the private Home workspace.
The responsive timeline supports loading, request failure with retry, true empty state, bounded
“Load more”, pagination failure, actor/profile navigation, public subject navigation, localized
timestamps, approved shared imagery and prototype labels. Request generations prevent an older
response from overwriting a retry. The empty state links to `/following` without offering collector
recommendations or search.

All system copy is localized in EN/RU. The page uses a semantic ordered activity list, card
headings, meaningful links and image alternatives, live status/error text, keyboard-visible
controls and wrapping phone/tablet/desktop layouts.

## Security and performance

The endpoint is authenticated and accepts no User ID. Effective follows and Activities are queried
set-wise; actor, subject and Catalogue projection loads are bounded by the page and use bulk
queries. Approved-image projection is likewise batched, so card rendering has no per-card database
query loop. The cursor is length-bounded and strictly validates timestamp, timezone and UUID.

No public/global Activity API, self-Activity injection, private-resource route, ShareLink route,
realtime socket, polling, unread/seen state or persistent client cursor exists.

## Migration, data and tests

No migration is required; Alembic remains `20260921_0028`. The package creates no historical or
manual Feed data, Follows, Activities or public resources.

Backend coverage exercises authentication, viewer-without-profile access, followed-only actor
composition, chronological cursor paging, malformed cursors, DTO forbidden fields, withdrawal and
re-publication epochs, profile suppression/reactivation, unfollow/re-follow, a followed Catalogue
contribution, and ShareLink-only exclusion. Angular coverage exercises the service contract, route
guard, all three cards, safe
Catalogue/prototype display, loading/empty/error/retry, cursor append and stale-response protection.
Playwright covers the representative followed-publication, privacy withdrawal/re-publication,
unfollow/re-follow, share-only and no-viewer-profile flows.

Closure verification passed with 400 backend tests (plus the expected normal-suite Mailpit skip),
the Mailpit opt-in test, 200 Angular unit tests, 85 Playwright scenarios, 1,613/1,613 EN/RU messages,
both localized production builds, Ruff format/check, strict MyPy, frontend format/lint, Markdown
links, diff checks and Alembic check at the unchanged single head `20260921_0028`. Python and
production npm dependency audits are clean; the unchanged Angular development-toolchain tree still
reports one High and two Moderate advisories already classified as non-production tooling in the
P4.7/P4.8 security records.

## Boundaries

P5.4 owns reactions. P5.5 owns bookmarks. P5.6 owns the comprehensive adversarial Feed privacy
audit; P5.3 already consumes effective policy and knowingly leaks no private content. Comments,
notifications, recommendations, interests ranking, global discovery, collector suggestions,
moderation and Feed persistence/fan-out remain outside this package.
