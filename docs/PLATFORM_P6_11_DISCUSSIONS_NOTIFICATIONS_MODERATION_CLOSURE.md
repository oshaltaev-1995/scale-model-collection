# Platform P6.11 — Discussions, Notifications & Moderation Closure

Status: **CLOSED**. Platform Phase 6 is **CLOSED / COMPLETE**. P7.1 was not started.

## Purpose and authoritative exit criteria

P6.11 is the integrated closure audit for Platform Phase 6. It adds no product feature, endpoint,
schema or migration and does not begin production hardening. The authoritative roadmap defines
completion by eight criteria:

1. public discussions work;
2. notifications work;
3. users can report content;
4. moderators have a safe queue;
5. moderation actions are audited;
6. spam/rate-limit basics exist;
7. private content cannot be pulled into public discussion accidentally;
8. email notification delivery remains provider-neutral.

All eight criteria pass. P6.1–P6.10 remain closed and their approved boundaries are unchanged.

## Exit evidence

| Criterion | Result | Integrated evidence |
| --- | --- | --- |
| Public discussions work | PASS | Canonical public Item pages provide anonymous bounded reads, active-PublicProfile root/reply creation, one reply level, author edit/delete, chronological ordering, lifecycle-safe tombstones and safe plain-text EN/RU UI. Deep nesting and non-Item targets remain absent. |
| Notifications work | PASS | Three constrained discussion types persist as private recipient-User state with safe PublicProfile actors, self suppression, idempotency, bounded inbox pagination, read/unread operations and detail-free unavailable projection. Type preferences are default-enabled and prospective; Mentions use durable, bounded, deduplicated metadata. |
| Users can report content | PASS | Any authenticated User, without needing a PublicProfile, can privately report a currently renderable root/reply. Reasons and details are bounded, self/duplicate/private-target attempts fail safely, and immutable report-time body evidence survives later target lifecycle changes. Reporting changes no public content or author state. |
| Moderators have a safe queue | PASS | A live private community-moderator capability, independent of Catalogue review and PublicProfile state, gates bounded queue/detail/action APIs. The queue exposes immutable evidence plus only safe current public context; a private/unavailable target never becomes a privacy bypass. |
| Moderation actions are audited | PASS | Each Report has at most one immutable terminal `no_action` or `content_removed` Resolution with outcome, time, optional private note and lifecycle-safe moderator reference. A separate `AuditEvent` records acting moderator, Report and outcome without copying evidence or the note. |
| Spam/rate-limit basics exist | PASS | Row-locked per-User event ledgers enforce shared root/reply, edit and successful-new-Report windows; Mention syntax is capped at ten distinct handles. Report-derived temporary posting restrictions block create/reply/edit only and support expiry and explicit revocation. |
| Private content cannot enter public discussion | PASS | Every discussion, reply, Report-creation and Notification projection re-evaluates the canonical Phase 4 public Item policy and author lifecycle. Private, archived, deleted, profile/account-suppressed and ShareLink-only targets expose no current discussion data. Only authorized moderators can read the immutable evidence already captured by a Report. |
| Email delivery remains provider-neutral | PASS | Durable in-app Notification remains truth. A default-off User preference may create one delivery and encrypted PostgreSQL job in the same transaction. The worker rechecks current eligibility and sends through the application `EmailService` boundary; delivery rows/jobs contain no body or private snapshot and no broker or production provider coupling was introduced. |

## Integrated Phase 6 model

P6.1–P6.10 form one bounded community-management layer:

- `PublicItemComment` attaches plain-text roots and one reply level only to a canonical public
  `CollectionItem`; Phase 4 policy remains the target authority;
- author deletion, profile/account suppression and moderation removal preserve thread integrity
  without exposing unavailable author identity or body;
- `CommentMention` resolves at trusted create/edit time against active canonical handles, stores no
  account identity and cannot grant access;
- `Notification` is private User state, not Activity, Feed, authorization or delivery state;
- `NotificationPreference` controls future creation of the three current in-app event types, while
  the separate email-copy preference is default off;
- `DiscussionReport` is private immutable moderation input with a minimal report-time text snapshot;
- community moderation is one narrow live User capability, independent of Catalogue review;
- `DiscussionReportResolution` and the moderation-removal marker provide explicit terminal action
  and durable auditability without hard deletion or automatic sanction;
- `CommunityPostingRestriction` is temporary discussion-posting state, not an account ban, and
  `CommunityAbuseEvent` stores only minimal type/time rate evidence;
- `NotificationEmailDelivery` and the existing PostgreSQL worker provide secondary opt-in email
  copies through the provider-neutral email adapter.

The Phase 6 endpoint surface is correspondingly narrow: public Item root/reply reads; authenticated
author root/reply/edit/delete; private notification inbox/read/preferences; private Report creation
and current-User Report state; moderator capability/queue/detail/resolution/restriction actions; and
the affected User's minimal restriction state. All unsafe endpoints retain session-bound CSRF and
exact-origin checks.

## Privacy, security and lifecycle result

Known Comment, reply, Notification, Report and restriction identifiers do not bypass tenant, role
or current public-target policy. Discussion/public DTOs contain no account identity, private parent
context, financial/seller/note/Tag/custom-field data, Wishlist/Saved internals, ShareLink credential
or private Media/object grant. Notification and email contain no Comment body. Report evidence,
moderator notes and restriction reasons remain private to their approved internal surfaces.

Moderation removal is distinct from author deletion: a removed reply disappears, while a removed
root becomes a detail-free tombstone only when visible replies require it. Other Reports remain
durable. Report count never removes content or restricts an account, and content removal never
automatically imposes a restriction. The community moderator capability grants no general access
to Collections, Items, Media, account email, social state or another User's private settings.

The audit found zero unresolved Critical, High, Medium or Low runtime/security defects. Reviewed
informational items are the host-default Node engine mismatch (closure used the supported bundled
Node 24 runtime), the development-only npm advisory path, the provider-send/process-crash ambiguity
already assigned to P7.10, and production provider/domain,
SPF/DKIM/DMARC, bounce and topology work assigned to Platform Phase 7. Production npm and Python
dependency paths are clean.

## Development-data and migration integrity

Manual development data remained unchanged: 990 CatalogueItems, 990 SourceLinks, 161
CollectionItems, nine private Media, 260 CatalogueMedia, 177 approved generated prototype
illustrations, 750 CatalogueMediaDerivatives, 4,829 CatalogueFactAssertions, three Collections and
two Users.

PublicProfile, public Collection, public Item, Follow, Activity, Like, Saved, root Comment, reply,
Mention, Notification, in-app preference, email preference, email delivery, Report, community
moderator, moderation Resolution, moderator-removed Comment, posting restriction, abuse-event and
notification-email-job counts remained zero. P6.11 seeded no product, social or moderation data.

No migration is required. The single Alembic head remains `20261003_0040`, and `alembic check`
reports no pending schema operation.

## Deferred work

Additional discussion/report targets, deeper threading, edit revisions, comment reactions, Mention
autocomplete, report history/withdrawal, public moderator discovery, assignment UI, appeals and
restore, warnings, full suspension/ban, User blocking, trust/reputation, IP/device controls, ML
moderation, digests, push, realtime transport and channel-specific preference matrices are optional
later enhancements rather than failed Phase 6 criteria. Discussion reporting already covers the
public UGC introduced by Phase 6; a User-to-User Block edge is not needed for the current public-only
target and temporary restriction model.

Production email provider/domain setup belongs to P7.8. Broader worker fencing, heartbeat,
operational visibility, dead/stuck recovery and the documented provider-send/process-crash window
belong to P7.10. The application has durable idempotency and makes no exactly-once delivery claim;
that bounded reliability deferral does not defeat the provider-neutral Phase 6 integration.

## Verification and closure

Existing automated coverage maps directly to all eight criteria: discussion structure and privacy;
Notification emission, lifecycle, preferences and Mentions; Report evidence/isolation; moderation
authorization, queue, resolution and audit; rate limits/restrictions; provider-neutral notification
email; and every Phase 6 migration. No ceremonial P6.11 test was added.

The closure gate passed 72 focused Phase 6 tests with the expected Mailpit opt-in skip, 478 full
backend tests with two expected Mailpit opt-in skips, Ruff format/check, strict MyPy, two explicit
Mailpit tests, 249 frontend unit tests, EN/RU parity at 1,804 messages each, both localized
production builds, and all 106 Playwright tests including phone/tablet/desktop and serious/critical
Axe smoke. Markdown links, diff hygiene, worker startup/handler registration, production npm and
Python audits, one Alembic head and `alembic check` also passed.

Platform Phase 6 — Discussions, Notifications & Moderation is complete. The next roadmap boundary
is Platform Phase 7 — Production Hardening & Closed-Alpha Readiness, specifically P7.1 — Production
topology. P7.1 was not started.
