# Platform P6.4 — Notification Preferences

Status: **CLOSED**. P6.5 was not started.

## Purpose and roadmap authority

P6.4 gives an authenticated User private, understandable control over the two in-app discussion
notifications that actually exist. The authoritative roadmap says:

> Allow users to control appropriate notification channels.
>
> Start simple:
>
> - in-app;
> - email for selected classes.
>
> Do not create dozens of toggles initially.

This package implements current in-app creation preferences only. Social email/push delivery does
not exist and remains a P6.10 concern, so inventing channel settings before that delivery design
would misrepresent the product.

## Domain and defaults

`NotificationPreference` belongs to `User`, never `PublicProfile`. It stores only one allowlisted
notification type and an enabled boolean, with a unique `(user_id, notification_type)` constraint.
At P6.4 closure, the preference-capable types were exactly:

- `item_comment_created` — comments on the User's public Items;
- `comment_reply_created` — replies to the User's root comments.

P6.5 later added the real `mention_created` type to the same allowlist and absent-row default
semantics; it added no unrelated placeholder toggle or delivery-channel setting.

Absence of a row means enabled. Reading preferences materializes no rows, so all existing Users get
sensible enabled defaults with no backfill. Explicit rows are created only after an owner changes a
setting and cascade with permanent User deletion. No PublicProfile is required.

The settings are independent. There is no global switch, per-Item or per-actor mute, snooze,
frequency, digest, email, push, mention, moderation or hypothetical-event toggle.

## Prospective emission semantics

The Notification service remains the only trusted emission boundary. It resolves the recipient,
applies existing self-notification suppression, resolves the recipient's effective preference and
only then performs the existing idempotent Notification insert. A disabled preference is an
intentional no-op: the root/reply transaction succeeds and exposes no indication that the
recipient opted out. An actual enabled-insert database failure retains P6.3 rollback semantics.

Preferences apply only at event creation time. Disabling a type does not hide, delete, mark read or
change the unread treatment of existing rows. Re-enabling affects only future events; events missed
while disabled are never backfilled. Inbox projection, source/actor lifecycle, read state and
unread-count logic never consult current preferences.

## Private API and UI

The authenticated, session-derived owner API is:

- `GET /api/v1/notification-preferences` — explicit effective booleans for both supported types;
- `PUT /api/v1/notification-preferences/{notification_type}` — idempotently updates one
  allowlisted type from a strict boolean body.

There is no User-ID parameter, arbitrary type/key, public preference route or database-row ID in
the DTO. Unsafe updates retain exact-origin and session-bound CSRF controls.

Angular `/notifications/preferences` is an authenticated private settings page discovered from the
notification inbox. It has exactly two labelled switches with descriptions, immediate
server-authoritative saving, a shared pending boundary and accessible failure recovery. Users with
no PublicProfile or an inactive one may use it. The page adds no polling, realtime transport or
local-storage authority.

## Data boundaries and future work

Preference rows and DTOs contain no email, User ID, profile, notification history, count or source
content. Changing preferences emits no Notification, SocialActivity, Feed entry, email or worker
job. Preferences are private platform-account settings and are not added to the Collection portable
backup; a broader account-export design remains separate.

P6.5 may extend the allowlist only if it introduces a real mention notification type. P6.10 must
separately define delivery channels and must not assume these in-app-creation preferences are email
consent. Moderation/account events may require different opt-out policy and have no placeholder
settings here.

## Schema, security and verification

Migration `20260927_0034` adds only `notification_preferences`, its two-type check, unique User/type
constraint, User index and cascading User FK. It creates and backfills zero rows. Tests cover
default-without-row behavior, no-profile access, strict allowlisting/booleans, CSRF, owner
isolation, independent/idempotent updates, prospective root/reply suppression, preserved history
and unread state, re-enable without backfill, migration upgrade/downgrade and deletion cascade.

Closure verification passed with 431 backend tests plus the expected normal-suite Mailpit skip,
the separate Mailpit test, 231 frontend tests, 98 Playwright scenarios, 1,712/1,712 EN/RU
messages, localized EN/RU production builds, Ruff format/check, strict MyPy, Angular formatting and
lint, Markdown links, diff whitespace and Alembic schema parity. Playwright covers settings at
390×844, 768×1024 and 1440×900 and reports no serious/critical Axe issue.

Production npm dependencies and Python dependencies reported no known vulnerabilities. The full
npm development graph retains one High and two Moderate advisories in Angular CLI tooling only;
they are absent from `npm audit --omit=dev` and from the production browser dependency set.

The development database retained 990 Catalogue items, 990 source links, 161 Collection items,
9 private Media rows, 260 CatalogueMedia rows (177 approved prototype illustrations), 750 shared
derivatives, 4,829 fact assertions, 3 Collections and 2 Users. PublicProfiles, public resources,
ShareLinks, Follows, Activities, Likes, Saved rows, roots, replies, Notifications and explicit
NotificationPreference rows all remained zero. Migration `20260927_0034` was applied without a
backfill, and it is the single final Alembic head.

P6.10 subsequently added one separate default-off account-level email-copy preference. The three
per-type controls still govern Notification creation prospectively and are not a delivery-channel
matrix; see `PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.
