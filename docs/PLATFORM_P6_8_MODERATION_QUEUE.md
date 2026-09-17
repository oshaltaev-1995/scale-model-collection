# Platform P6.8 — Moderation Queue

## Purpose and authoritative requirement

P6.8 turns private P6.6 Reports and the P6.7 capability into a practical, bounded moderation
workflow. The authoritative roadmap requires pending reports, content review, an action and reason,
and an audit trail with explicit state transitions. The approved P6.8 slice deliberately narrows the
roadmap's possible future actions to exactly `no_action` and `content_removed`.

Reconciliation found the immutable Report/evidence domain and moderator authorization complete.
Queue projection, terminal resolution, moderation removal and moderator UI were missing. No conflict
with existing Phase 4 privacy, Phase 5 social or P6.1–P6.7 behavior was found.

## Queue, evidence and projection

`GET /api/v1/moderation/reports` provides moderator-only `open`, `resolved` and `all` bounded pages
(default 25, maximum 100). Open reports are oldest first; resolved reports are newest decision first.
`GET /api/v1/moderation/reports/{report_id}` returns the same private projection.

Every entry includes the immutable report-time reason, optional reporter details, body evidence and
time. Reporter account identity is never returned; only an internal presence boolean is exposed.
Current Comment context is distinct and appears only when the Comment, author and canonical public
Item remain eligible. Missing/private/deleted targets stay reviewable as evidence-only records.
No private Item fields, Media, ShareLink data, raw User identity or report counts are projected.

## Resolution and audit trail

`POST /api/v1/moderation/reports/{report_id}/resolve` accepts one constrained outcome plus an optional
NFC/newline-normalized plain-text moderator note of at most 1,000 characters. Resolution is terminal:
one database-unique `DiscussionReportResolution` belongs to one Report, and a row lock makes repeated
or concurrent submission return the existing decision without duplication or mutation.

The Resolution stores the private decision, nullable moderator User reference, note and time. User
erasure sets the moderator reference null but preserves the moderation record. A separate
`AuditEvent` records the acting moderator, Report resource, outcome and request context. Reporter
details, body evidence and moderator note are excluded from audit metadata.

`no_action` changes no public content. `content_removed` requires a currently actionable public
Comment unless the same target has already been removed by another Report; the resolution and
moderation lifecycle marker commit atomically. It is not hard deletion and never rewrites Report
evidence.

## Discussion and lifecycle behavior

A moderator-removed reply is omitted. A moderator-removed root is omitted without visible replies
and becomes the existing neutral `Comment unavailable` tombstone when visible replies require
thread integrity. Its author/body/reason/moderator remain absent. Removed content cannot be edited,
replied to or newly reported. The author may still exercise author deletion, preserving both author
and moderation lifecycle facts.

Existing Notifications and Mentions are not deleted and their read state is unchanged; their source
projection becomes unavailable. Permanent Item/Comment deletion keeps the P6.6 report evidence and
resolution through nullable target references. Private/unavailable content cannot be newly removed,
but an evidence-only Report can still close with `no_action`.

## Authorization, UI and privacy

All queue reads use the live P6.7 moderator dependency; resolution uses its established unsafe
origin/CSRF boundary. Catalogue reviewers, Item owners, reporters and ordinary Users gain no access.
A moderator needs no PublicProfile and receives no private-Item bypass.

Angular `/moderation` is guarded by the server capability and its navigation entry is capability
conditional. It provides open/resolved views, bounded loading, evidence/current-content separation,
optional private notes, explicit confirmation for removal and localized EN/RU states. Plain text is
rendered only through interpolation; no `innerHTML` is used.

## Migration, tests and non-goals

Migration `20261001_0038` adds the resolution table and independent Comment moderation-removal
fields without backfill. Existing Reports remain open and existing Comments remain unchanged. No
manual resolution/removal data is seeded.

Focused coverage verifies capability isolation, evidence privacy, ordering/pagination, idempotent
terminal decisions, atomic removal, tombstones/replies, author control, unavailable targets,
Notification behavior, audit minimization and migration/FK behavior. Frontend tests cover the
service, route guard, queue/detail states, decisions and localized responsive/accessible UI.

Final closure verification passed 465 backend tests with the single expected opt-in Mailpit skip,
246 frontend unit tests, 104 Playwright scenarios, EN/RU parity at 1,778 messages per locale, both
localized production builds, Ruff formatting/checks, strict MyPy, frontend formatting/lint,
responsive and Axe coverage, production dependency audits, Markdown links and diff checks. The
database has the single Alembic head `20261001_0038`, and `alembic check` reports no pending schema
operations. The opt-in Mailpit test passed separately; moderation creates no mail.

P6.8 adds no warning, restriction, suspension, blocking, spam scoring, moderation assignment UI,
appeal workflow, notification/email delivery or automatic report threshold. P6.9 owns abuse
controls; P6.10 owns worker delivery. P6.8 is CLOSED. The next package is P6.9 — Abuse controls; it
was not started.
