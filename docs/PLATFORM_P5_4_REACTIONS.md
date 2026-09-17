# Platform P5.4 — Reactions

## Purpose and authoritative scope

P5.4 adds one restrained social interaction to the existing personalized Feed. The authoritative
roadmap says:

> Introduce a minimal reaction/like mechanism if useful.
>
> Avoid excessive engagement mechanics.
>
> No gamified pressure loops.

The implemented vocabulary is exactly one positive `Like`. There are no emoji kinds, dislikes,
ratings, reaction levels, public reactor lists, engagement rankings, achievements, notifications,
or reaction-generated Activities.

## Domain and identity

`SocialActivityLike` is a durable edge from an authenticated `User` to one `SocialActivity`:

- UUID primary key;
- `user_id` with delete cascade;
- `social_activity_id` with delete cascade;
- immutable creation timestamp;
- database uniqueness on `(user_id, social_activity_id)`.

The reacting account does not need a PublicProfile. No profile is created or activated by Like.
Reactor identity remains private: only aggregate `like_count` and the current authenticated
viewer's `viewer_liked` state enter the Feed DTO. There is no liker-list, public reaction-history,
profile metric, or anonymous reaction endpoint.

Activity is the only target. PublicProfile, Collection, Item, Catalogue, Media, Follow, ShareLink,
Wishlist and future Bookmark entities cannot be reacted to through this package.

## Authorization and mutations

The narrow endpoints are:

- `PUT /api/v1/social/activities/{activity_id}/like`;
- `DELETE /api/v1/social/activities/{activity_id}/like`.

Both require an active authenticated session and the existing same-origin/CSRF protections. The
server derives the User from the session and accepts no actor ID. At mutation time the service
requires the Activity actor to be in the viewer's current P5.1 effective-follow set and the
Activity to pass the same P5.2 effective policy consumed by Feed. Missing, non-followed, retired,
private, archived, deleted or actor-ineligible targets return the same neutral unavailable result.
Self-reaction is rejected independently server-side.

Like uses a database conflict-safe insert and is idempotent. Unlike deletes the edge and is also
idempotent while the Activity is currently Feed-eligible. Responses contain only Activity ID,
authoritative aggregate count and viewer state. No generic reaction target/type API exists.

## Lifecycle and privacy

A Like is durable user intent attached to the Activity epoch:

- unfollowing hides the Activity but does not delete the Like;
- re-following restores viewer state if that same Activity remains effective;
- profile/account suppression hides Activity and reaction summary together;
- privacy withdrawal, archive or deletion makes the Activity unavailable and prevents mutation;
- stored Likes on an unavailable Activity remain internal and do not make it visible;
- re-publication creates a new P5.2 Activity with zero Likes and unliked viewer state;
- old Likes never transfer to or resurrect a new publication Activity.

P5.4 adds no unavailable-reaction management/history page. Permanent User deletion cascades the
User's Likes; SocialActivity deletion cascades attached Likes. A disabled account's stored Like
continues to count until deletion or an eligible explicit Unlike; reactor identity is never
published.

Like grants no subject access, changes no Collection/Item visibility, creates no PublicProfile or
ShareLink, and does not expose private parent context, financial fields, notes, Tags or personal
Media. Feed and canonical P4 routes remain independently authorized.

## Feed projection and performance

`GET /api/v1/feed` remains reverse chronological by Activity timestamp/UUID. Like/Unlike does not
touch Activity ordering or cursor state and no query orders by count. After selecting and safely
projecting one bounded Feed page, Feed obtains counts and viewer state for all Activity IDs with one
set-based aggregate query. There is no per-card count query, Feed persistence, fan-out, cache,
ranking score or background job.

Each Angular Feed card has one conservative server-authoritative toggle. It is disabled while the
request is pending, uses `aria-pressed`, exposes explicit Like/Liked text and an integer count, and
retains the prior state on failure. A target that becomes unavailable triggers a Feed refresh so a
stale private card is not left interactive. Pagination updates only the targeted card and retains
reaction state on existing pages.

All system copy is localized in English and Russian. Phone, tablet and desktop layouts keep the
control wrapped and touch-accessible; keyboard focus and error announcements are explicit.

## Migration and data

Migration `20260922_0029` adds only `social_activity_likes`, its unique constraint, foreign keys and
lookup indexes. It performs no backfill. Existing accounts, Follows, Activities and manual data
receive zero Likes. Social relationships/reactions remain outside the Collection portable-export
format until account-level social portability is deliberately designed.

## Security and verification

Automated coverage verifies authentication/CSRF, current Feed eligibility, self-reaction denial,
idempotency, uniqueness, multi-user aggregate counts, absence of reactor identity/sensitive fields,
viewer-without-profile behavior, unfollow/re-follow persistence, profile/subject suppression,
privacy withdrawal and independent re-publication epochs. It also verifies that Like creates no
Activity, visibility change, ShareLink, notification or email and that Feed ordering/cursors do not
depend on reaction count.

## Boundaries and non-goals

P5.5 owns saved/bookmarked public content; Like is not a bookmark. P5.6 owns the comprehensive
adversarial Feed privacy audit, while P5.4 already enforces current Follow and Activity policy.
Comments, discussions, mentions, notifications, moderation, blocking, recommendations, popularity,
trending, gamification, public engagement metrics and reactions on public resource pages remain out
of scope.

## Closure verification

Closure passed with 403 backend tests plus the expected normal-suite Mailpit skip, the Mailpit
opt-in test, 203 Angular unit tests, 86 Playwright scenarios, and 1,618/1,618 EN/RU messages. Both
localized production builds, Ruff format/check, strict MyPy, frontend format/lint, responsive and
Axe Feed smoke, Markdown links, diff checks and Alembic check pass at the single head
`20260922_0029`. Python and production npm dependency audits report no known vulnerability. The
unchanged development-only Angular toolchain tree reports one High and two Moderate advisories;
none ships in the production dependency tree, and dependency hardening remains tracked outside the
P5.4 product scope.
