# Platform P5.1 — Follow Model

## Purpose and roadmap authority

P5.1 starts Platform Phase 5 with the smallest durable relationship needed by later social work.
The authoritative roadmap says:

> Allow users to follow public profiles where appropriate.
>
> Define:
>
> - follow/unfollow;
> - follower/following counts if useful;
> - privacy interaction;
> - blocked users later if required.
>
> Do not introduce complex friendship semantics unless needed.

The result is a private, one-way, revocable relationship from an authenticated `User` to an active
`PublicProfile`. It is not friendship, audience approval, a visibility grant, a notification or an
Activity.

## Domain model

`PublicProfileFollow` contains an opaque UUID, `follower_user_id`,
`followed_public_profile_id`, and `created_at`. PostgreSQL enforces one row per follower/target pair,
indexes follower and target lookups, and cascades permanent User or PublicProfile deletion. No
accepted, mutual, notification, ranking, mute or block state exists.

The follower does not need a PublicProfile. The server derives follower identity from the current
session; it never accepts a follower User ID from the client. The target is the public identity,
not a raw account. Self-follow is rejected server-side.

## Stored and effective follow

A stored row records the follower's durable intent. It is effective only while the follower account
and target owner account are active and the target PublicProfile is active. Profile deactivation or
account disable suppresses the target without rewriting the row; reactivation makes it effective
again. Permanent deletion uses foreign-key cleanup.

This derived boundary is available through `effective_followed_profile_ids()` for a later Feed.
P5.1 does not query public content, create Activity, or construct a Feed.

## API and authorization

Authenticated endpoints are:

- `POST /api/v1/follows/profiles/{handle}` — idempotently follow an eligible target;
- `DELETE /api/v1/follows/profiles/{handle}` — idempotently unfollow by known public handle;
- `GET /api/v1/follows/profiles/{handle}/state` — private viewer state for the Follow control;
- `GET /api/v1/follows` — the owner's bounded Following list;
- `DELETE /api/v1/follows/{relationship_id}` — remove an unavailable retained relationship.

Unsafe requests retain the existing same-origin session, Origin/Referer and CSRF controls. Reads and
mutations are owner-scoped. Duplicate creates remain one row under the database uniqueness
constraint; unavailable targets fail without exposing private account state. Audits record only the
relationship action and identifiers, never social Activity or notification work.

## Privacy and access interaction

Following changes no Phase 4 state. It does not create or activate a PublicProfile, change
Collection/Item/Wishlist visibility, create a ShareLink, or unlock private content. A follower sees
the same public allowlists as every other visitor. PublicProfile deactivation still gates canonical
public content.

The public graph remains private in P5.1:

- there is no public followers or following endpoint;
- the followed user receives no follower dashboard or notification;
- public follower/following counts are deferred because the roadmap makes them optional and a Feed
  does not require them;
- a user's Following list and viewer state are visible only to that user.

Unavailable list entries expose only an owner-authorized relationship ID and a neutral “Profile
unavailable” presentation. They do not reveal the prior handle, display name, email, User ID or the
reason the profile is unavailable.

## Owner UX

An authenticated non-owner sees Follow/Following on an active `/u/{handle}` profile. The button
uses the separate authenticated viewer-state endpoint, so the anonymous PublicProfile DTO remains
viewer-invariant. Anonymous visitors see no mutation control, and owners cannot follow themselves.

`/following` is an authenticated, 24-row page ordered by newest follow and stable ID. Active rows
reuse the safe PublicProfile summary; unavailable rows remain removable without disclosing private
identity. The page has no recommendations, content preview, follower list or public count.

## Portability and manual data

No existing User/PublicProfile is backfilled and no manual relationship is created. Follow state is
not added to the Collection portable backup: that format remains collection portability, and an
export must not disclose other accounts' identifiers. A later account-data portability design may
address social state explicitly.

## Migration

Revision `20260920_0027` additively creates `public_profile_follows`; it does not alter the Phase 4
visibility model. Fresh upgrade, `20260919_0026` upgrade, downgrade/re-upgrade, one-head and
`alembic check` are closure gates.

## Localization, accessibility and responsive behavior

The PublicProfile action and Following workspace are localized in EN/RU. Controls retain semantic
buttons/links, visible focus, live status/error text and practical touch targets. Cards wrap on
phone, tablet and desktop without exposing avatar/private Media; P4.1's public-avatar pipeline
remains deferred.

## Verification and boundaries

Automated coverage proves active and inactive target behavior, self-follow rejection, follower
without PublicProfile, idempotent follow/unfollow, database uniqueness, lifecycle suppression and
restoration, safe unavailable rows, pagination, tenant authorization, absence of ShareLink/
visibility/private-content effects, and frontend/E2E behavior.

P5.2 owns Activity. P5.3 owns Feed. P6 owns notifications and abuse/moderation. Public graph lists,
public counts, blocking, friendship, recommendations, follower-only visibility, recipient approval,
messages, reactions and bookmarks are non-goals.
