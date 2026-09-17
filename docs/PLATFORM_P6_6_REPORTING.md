# Platform P6.6 — Reporting

Status: **CLOSED**. P6.7 was not started.

## Purpose and roadmap authority

P6.6 introduces private, durable moderation input for the user-generated public discussion content
already delivered by P6.1–P6.5. The authoritative roadmap says:

> Users need a way to report:
>
> - comments;
> - public profiles;
> - public collection content;
> - catalogue content;
> - other user-generated public material.
>
> Reports must be durable and auditable.

The first coherent target is an active public Item root or reply (`PublicItemComment`). Public
profiles, Collections/Items themselves, Catalogue, SocialActivity/Feed, ShareLinks, Notifications
and other resources remain deliberate future extensions. There is no generic arbitrary-target
reporting engine.

## Reporter, eligibility and input

The reporter is an authenticated `User`, never a PublicProfile. Anonymous reporting is absent; an
account without an active PublicProfile may report. Following is irrelevant, an Item owner may
report another author's content, and server-side ownership prevents self-reporting.

Creation independently requires the Comment/Reply to be a currently rendered normal entry under
the canonical P4 Item and P6 author lifecycle policy. Private, ShareLink-only, archived, deleted,
inactive-author and tombstone targets fail with neutral public-unavailable behavior. A visible reply
behind a root tombstone remains independently reportable.

Reasons are constrained to `spam`, `harassment_or_abuse`, `hate_or_discrimination`,
`privacy_or_personal_information` and `other`. Optional context is Unicode/NFC normalized plain
text with canonical newlines and a 1,000-character limit; unsafe controls are rejected. `other`
requires nonblank context. Neither field accepts HTML, Markdown or attachments.

## Durable evidence and lifecycle

`DiscussionReport` stores the private reporter and current Comment, author-profile and Item
references, constrained reason/context, creation time, and an immutable copy of the exact normalized
Comment body visible at submission. This snapshot is intentional moderation evidence and differs
from Notification's no-snapshot model: later edit, soft deletion, privacy withdrawal or permanent
target erasure cannot rewrite or erase what was reported.

The evidence contains no Item private fields, price, seller, valuation, notes, Media, ShareLink,
email, raw account identity or broad PublicProfile snapshot. Reporter, reported author, Comment and
Item foreign keys use `ON DELETE SET NULL`; permanent erasure anonymizes/unlinks the Report without
destroying its evidence. One partial unique reporter/Comment index makes sequential and concurrent
duplicate submission idempotent while allowing a historical Report to survive nullable lifecycle
references.

Reports are immutable in P6.6. There is no edit, withdrawal, reporter history page, status,
resolution, moderator assignment, action taxonomy or report-reading product API. P6.8 may later
consume the stable record and current nullable references.

## API and UI

The authenticated, session-derived API is:

- `POST /api/v1/comments/{comment_id}/reports` — validates current public eligibility and creates or
  confirms the reporter's one durable Report;
- `GET /api/v1/discussion-reports/state?comment_ids=...` — returns only which of at most 50 requested
  IDs the current User already reported.

Clients never submit reporter, author or Item IDs. The state response contains no reason, context,
evidence, other reporter, count or moderation state and is loaded in batches alongside already
rendered cards. Public Comment DTOs remain viewer-independent.

The canonical public Item page shows Report only on another author's normal root/reply for an
authenticated viewer, including an account without a PublicProfile. Anonymous viewers, the
author's own cards and tombstones have no action. The accessible EN/RU dialog offers the five
localized reasons and bounded context, retains a failed draft, and changes only the current
viewer's quiet `Reported` state after authoritative success. The Comment remains visible to
everyone.

## Privacy, security and package boundaries

Unsafe creation retains exact-origin and session-bound CSRF checks. UUID knowledge is not
authorization, and Report/state IDs never grant access to the Comment, Item, Media or ShareLink.
Reason, context, evidence and reporter identity appear in no public/profile/discussion/Feed/Saved/
Notification/Mention DTO. Reporter profile deactivation is irrelevant; reporter/author account
erasure preserves anonymized evidence.

Reporting performs no hide, delete, tombstone, lock, profile/account action, automatic threshold or
public count. It creates no Notification, email/job or SocialActivity and changes no Follow, Feed,
Like, Saved, NotificationPreference or Mention. P6.7 owns narrow moderator roles, P6.8 owns queue
and decisions, and P6.9 owns broader report-spam/abuse controls. None was started here.

## Schema and verification

Migration `20260929_0036` additively creates `discussion_reports`, its reason/evidence/detail
constraints, partial reporter/Comment uniqueness, lifecycle-safe foreign keys and lookup indexes.
It performs no backfill and creates no manual Report.

Automated coverage verifies root/reply and no-profile reporting, self-report rejection, bounded
validation, idempotency/database concurrency protection, direct private/tombstone UUID denial,
visible-reply behavior, immutable evidence across edit/delete/privacy/erasure, anonymizing FK
semantics, private bounded owner state, CSRF and cross-user isolation. Frontend and browser coverage
verifies foreign root/reply controls, no own/anonymous/tombstone action, failure draft retention,
safe plain text, EN/RU, phone/tablet/desktop layouts and serious/critical Axe results.

The repository closure gates passed with 451 backend tests plus the expected normal-suite Mailpit
skip, the separate Mailpit test, 239 frontend tests, 102 Playwright scenarios, 1,736/1,736 EN/RU
messages, localized EN/RU production builds, Ruff format/check, strict MyPy, frontend format/lint,
Markdown links, diff whitespace and Alembic schema parity. Production npm and Python dependency
audits report no known runtime vulnerability; the existing Angular CLI-only development advisories
remain outside the production dependency tree.

Manual development data remained unchanged apart from applying the additive migration: 990
CatalogueItems, 990 SourceLinks, 161 CollectionItems, 9 private Media, 260 CatalogueMedia (177
approved prototype illustrations), 750 derivatives, 4,829 assertions, 3 Collections and 2 Users.
PublicProfiles, social/discussion state, Notifications, explicit NotificationPreferences,
CommentMentions and DiscussionReports remain zero. The single final Alembic head is
`20260929_0036`.

The next package is P6.7 — Moderation roles. It was not started.
