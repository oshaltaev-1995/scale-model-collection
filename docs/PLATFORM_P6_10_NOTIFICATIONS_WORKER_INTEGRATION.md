# Platform P6.10 — Notifications Worker Integration

## Purpose and authoritative boundary

P6.10 adds provider-neutral asynchronous email copies to the existing durable discussion
Notification domain. It does not move in-app Notification creation into the worker, add fan-out,
or begin P6.11.

The authoritative roadmap wording is:

> Use durable background jobs where email or asynchronous fan-out is appropriate.
>
> Do not introduce Redis/RabbitMQ merely because social features exist unless measured load
> justifies it.

The Phase 6 exit requirement that email notification delivery remain provider-neutral is preserved.

## Reconciliation and architecture

The existing PostgreSQL `BackgroundJob` queue already provides encrypted payloads, unique
kind/idempotency identity, short fenced leases, retry/backoff and terminal dead-job state. The
existing email boundary already provides File, local SMTP/Mailpit and production-adapter isolation.
P6.10 therefore adds one job kind and handler—not another worker, queue, broker or event bus.

The authoritative sequence is:

```text
trusted discussion event
  -> synchronous durable Notification
  -> optional unique NotificationEmailDelivery + encrypted BackgroundJob
  -> existing worker
  -> provider-neutral email adapter
```

In-app Notification remains application truth. Email is a secondary external copy only.

## Preference and eligible events

`NotificationEmailPreference` is private User/account state with one boolean. Absence means OFF,
so existing and new Users are opted out without backfill. It applies to the three real discussion
types only:

- `item_comment_created`;
- `comment_reply_created`;
- `mention_created`.

The existing P6.4 per-type preferences remain default-enabled and decide whether a Notification is
created. The email switch never bypasses them. It is prospective: enabling creates no historical
jobs; disabling before processing terminally suppresses queued work; re-enabling does not resurrect
suppressed deliveries. No PublicProfile is required to configure the private channel.

## Persistence, idempotency and transactions

`NotificationEmailDelivery` has one database-unique row per Notification plus `sent_at` or a narrow
terminal suppression state. When email is enabled, the delivery and encrypted
`send_notification_email` job are inserted inside the same root/reply/edit transaction as the new
Notification. The job payload is exactly one internal delivery UUID. It contains no email address,
body, title, actor text, private data or URL.

Application retries cannot create a second logical delivery. Reprocessing a sent or suppressed
delivery is a no-op. Existing worker/provider behavior still has the honest send-success/process-
crash ambiguity already owned by the P7.10 reliability audit; provider state is not application
idempotency truth.

## Worker eligibility and lifecycle

At execution the worker resolves current state and sends only when all are true:

- recipient User exists and is active;
- the current recipient email is verified;
- global email copies remain enabled;
- the Notification still passes the P6.3/P6.5 effective projection;
- safe actor, public Item context and canonical route are available.

Missing/deleted/disabled recipients, unverified email, channel opt-out, private/archived/deleted
Items, soft- or moderator-removed comments, removed Mentions and unavailable actors terminally
suppress without retry or later resurrection. Recipient PublicProfile state and Notification
`read_at` are deliberately irrelevant. Current P6.4 type settings are not rechecked because they
are prospective creation controls.

## Email privacy and localization

EN/RU multipart text/HTML messages contain only the localized event class, current escaped actor
display name/handle, current public Item name and canonical public Item URL built from configured
application base/locale paths. They contain no Comment/Reply/Mention body, Report evidence,
ownership/financial/note fields, private Media, ShareLink, tracking or user-controlled URL.

The local File and SMTP/Mailpit adapters implement the provider-neutral command. Production
notification-email templates/credentials, sending domain, SPF/DKIM/DMARC and bounce handling remain
P7.8. Transient adapter failures use existing worker retry/backoff; business suppression is terminal.

## User interface and non-goals

`/notifications/preferences` retains the three independent event switches and adds one distinct,
default-off “Send email copies” switch. The response contains only four effective booleans; owner
identity, email address and delivery/job history are absent. Updates remain authenticated,
session-owned, strict-boolean, idempotent and CSRF/origin protected.

There is no per-type channel matrix, frequency, digest, quiet hours, resend, email history/status,
push/SMS, WebSocket/SSE, Notification fan-out, Redis/RabbitMQ/Kafka/Celery, production provider
configuration or new Notification type.

## Migration and verification

Migration `20261003_0040` is additive and performs no backfill. Existing Notifications and P6.4
preferences remain unchanged; it creates zero enabled channel preferences, deliveries or jobs.
User deletion cascades the channel preference and Notification deletion cascades delivery state.

Closure verification covers transactional enqueue, minimal encrypted payload, default opt-out,
per-type suppression, self/base-Mention dedup inheritance, current eligibility, opt-out races,
terminal suppression, read-state independence, EN/RU safe content, HTML escaping, retry/idempotency,
Mailpit, migration upgrade/downgrade, frontend behavior and the full repository regression gates.

Final closure evidence: 478 backend tests passed with the two expected normal-suite Mailpit opt-in
skips; both focused Mailpit tests passed; Ruff format/check and strict MyPy passed; 249 frontend
unit tests passed; EN/RU parity was 1,804/1,804; both localized production builds passed; and all
106 Playwright tests passed, including the responsive and Axe coverage. Production npm and Python
dependency audits reported no known runtime vulnerabilities (the unchanged development-only npm
tree reports one high and two moderate advisories). Markdown links, `git diff --check`, one Alembic
head and `alembic check` passed. The final head is `20261003_0040`.

The manual development database remained at 990 CatalogueItems, 990 Catalogue source links, 161
CollectionItems, 9 private Media, 260 CatalogueMedia (177 approved), 750 derivatives, 4,829 fact
assertions, 3 Collections and 2 Users. It retained zero Notifications, NotificationPreferences,
notification email preferences, notification email deliveries and notification email jobs; the
migration created no historical delivery/backfill state.

## Completion

P6.10 is CLOSED. Platform Phase 6 remains ACTIVE. The next and only execution boundary is
P6.11 — Discussions/Notifications/Moderation exit criteria; P6.11 was not started here.
