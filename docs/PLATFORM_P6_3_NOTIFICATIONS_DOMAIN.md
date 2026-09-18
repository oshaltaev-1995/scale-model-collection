# Platform P6.3 — Notifications Domain

Status: **CLOSED**. P6.4 was not started.

## Purpose and roadmap authority

P6.3 adds durable, private, owner-scoped in-app notifications for the two discussion events already
approved by P6.1/P6.2. The authoritative roadmap says:

> Introduce durable notifications for meaningful events.
>
> Potential types:
>
> - reply;
> - comment;
> - mention;
> - follow;
> - catalogue contribution decision;
> - moderation action;
> - important account event.
>
> Keep in-app notification semantics independent of email delivery.

Notification is a private recipient read model. It is not SocialActivity, Feed, an audit/security
event, an email job, an ACL or a snapshot of source content.

## Domain and trusted emission

`Notification` belongs to a recipient `User`, optionally references a visible actor
`PublicProfile`, and explicitly references one source `CollectionItem` plus one
`PublicItemComment`. Its constrained initial vocabulary is:

- `item_comment_created`: a foreign author created a root comment on the recipient's public Item;
- `comment_reply_created`: a foreign author replied to a root written by the recipient.

Root comments notify only the Item owner. Replies notify only the root author; the Item owner does
not receive an additional copy. Actor and recipient equality suppresses self-notifications.
Edits, deletes, Follow, Like, Saved, publication and profile lifecycle transitions emit nothing.
At P6.3 closure, Mentions remained inert plain text. P6.5 later extended the constrained vocabulary
and lifecycle projection with `mention_created`; it did not change the P6.3 recipient/read/privacy
model or add a delivery channel.

The comment service calls the notification service after the new comment has been flushed and
inside the same API transaction. A notification failure therefore rolls back the discussion
mutation. A unique idempotency key derived from type, source comment and recipient, combined with
PostgreSQL conflict-safe insertion, creates at most one row for a logical event. There is no public
notification-creation endpoint and no historical backfill.

## Data minimization and lifecycle

The row stores no comment/reply body, Item-title snapshot, actor-name snapshot, email, private Item
field, Media or ShareLink material. Normal projection resolves the current safe actor summary,
current public Item name and canonical public Item route. Notification existence never authorizes
that route.

Every list/count operation derives current effectiveness from the source comment, P6 author
lifecycle and the authoritative P4 canonical-public Item policy. When the source Item is private,
archived or recoverably deleted, the source comment is soft-deleted, or the actor profile/account
is unavailable, the stored row projects only as a neutral `unavailable` entry containing its ID,
timestamp and read state. It exposes no actor, source or reason. Unavailable unread rows stay
truthfully unread in storage but are excluded from the unread badge and mark-all operation. If the
same Item/actor becomes eligible again, current context returns without another notification and
the original read state is preserved.

Permanent recipient deletion cascades the recipient's rows. Permanent Item/source-comment
deletion cascades source notifications. Permanent actor-profile deletion sets the actor reference
null, preserving private inbox history as an unavailable card without stale identity.

## Read state, APIs and inbox

`read_at IS NULL` means unread. Reading does not mutate source content, and there is no mark-unread
or user-delete operation in P6.3. The authenticated, session-derived owner API is:

- `GET /api/v1/notifications?page=&page_size=` — newest-first owner inbox, default 20, maximum 50;
- `GET /api/v1/notifications/unread-count` — currently effective unread count;
- `PUT /api/v1/notifications/{notification_id}/read` — idempotent owner-only read;
- `PUT /api/v1/notifications/read-all` — marks only the current recipient's effective unread rows.

Foreign and unknown UUIDs have the same neutral not-found result. Unsafe mutations retain the
existing exact-origin and session-bound CSRF controls. Recipient IDs, actor User IDs and email are
never returned.

Angular `/notifications` is an authenticated private inbox with loading, empty, failure,
pagination, normal/unavailable and read/unread states. A normal card links only to the canonical
public Item; opening that source marks the row read. The authenticated navigation fetches a plain
numeric unread count on normal application load and after local read operations. There is no
WebSocket, SSE, interval polling or local-storage source of truth.

## Architecture and performance

`NotificationService` owns trusted emission, self-suppression, idempotency, effective projection,
listing, unread count and read mutations. Controllers never insert rows. One bounded list query
outer-joins all actor/source/target lifecycle data, and one set-based predicate drives unread count
and mark-all; there is no per-card query. Recipient/time, recipient/read, actor, Item and source
indexes support owner pagination, unread lookup and lifecycle cleanup.

Migration `20260926_0033` adds only `notifications`, constrained types, explicit source FKs and the
required indexes. It creates zero rows. Recipient and Item deletion cascade as described; actor
deletion is `SET NULL`. No preference, mention, delivery or worker columns were added.

## Security and verification

Focused tests cover root/reply recipient rules, self-suppression, idempotency, transactional
rollback, source and actor lifecycle, unavailable projection, re-publication/reactivation,
soft/permanent deletion, read state, effective unread count, pagination, CSRF, owner isolation,
foreign direct IDs and forbidden DTO fields. Migration tests cover previous-head upgrade, empty
backfill, type/idempotency constraints, FK behavior, downgrade/re-upgrade and schema parity.

Closure verification passed with 426 backend tests plus the expected normal-suite Mailpit skip, the
separate Mailpit test, 226 frontend tests, 96 Playwright scenarios, 1,699/1,699 EN/RU messages,
localized EN/RU production builds, Ruff format/check, strict MyPy, Angular lint, Markdown links,
diff whitespace and Alembic schema parity. Playwright covers the inbox at 390×844, 768×1024 and
1440×900 and reports no serious/critical Axe issue. Production npm dependencies and Python
dependencies reported no known vulnerabilities. `npm audit` reports one High and two Moderate
packages only in the Angular CLI development graph; they are absent from `npm audit --omit=dev` and
the production browser bundle.

The development database retained 990 Catalogue items, 990 source links, 161 Collection items,
9 private Media rows, 260 CatalogueMedia rows (177 approved prototype illustrations), 750 shared
derivatives, 4,829 fact assertions, 3 Collections and 2 Users. PublicProfiles, public resources,
ShareLinks, Follows, Activities, Likes, Saved rows, discussion roots/replies and Notifications all
remained zero. The final Alembic head is `20260926_0033`; no historical or manual notifications
were created.

The inbox is text-only and exposes no comment body, private Media, acquisition price, seller,
valuation, notes, taxonomy, private parent or ShareLink data. It does not change Phase 4 visibility
or any Phase 5 Follow/Activity/Feed/Like/Saved behavior. Root/reply creation still emits no
SocialActivity, email or background job.

## Deferred boundaries

P6.4 owns notification preferences. P6.5 owns mention parsing and any mention notification type.
P6.6–P6.8 own reporting/moderation events. P6.10 owns provider-neutral worker delivery. Follow,
Like, Saved, publication, push, email, realtime transport, retention/deletion UI and mark-unread are
not part of P6.3.

P6.10 subsequently added an optional provider-neutral email copy as separate delivery state and a
PostgreSQL worker job. Notification creation, availability, read state and DTOs remain unchanged;
see `PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.
