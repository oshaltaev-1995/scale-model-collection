# Platform P6.5 — Mentions

Status: **CLOSED**. P6.6 was not started.

## Purpose and roadmap authority

P6.5 adds explicit, privacy-safe `@handle` mentions only to the P6.1/P6.2 public-Item discussion
domain and integrates them with the private P6.3/P6.4 notification boundary. The authoritative
roadmap says:

> If mentions are implemented:
>
> - validate target users;
> - avoid notification spam;
> - handle renamed/deleted accounts safely.

The package adds no reporting, moderation, blocking, generic user search, autocomplete, new
discussion target, SocialActivity, email/push delivery or worker job.

## Syntax, resolution and bounds

One shared parser recognizes `@handle` only at safe token boundaries and reuses the P4.1 ASCII
handle grammar: 3–32 lowercase canonical characters, letters/digits/hyphens, and no consecutive
hyphens. Typing is resolved case-insensitively while the normalized plain-text comment body is
preserved exactly. Punctuation and line boundaries work; email addresses, identifier substrings,
malformed tokens and Unicode lookalikes do not resolve.

Resolution occurs only during a trusted root/reply create or edit. Only a currently active
PublicProfile whose account is active becomes a Mention. Unknown or unavailable handles remain
plain text without a diagnostic or identity leak. They are never resolved retroactively. At most
10 distinct syntactically valid handles are accepted per body; the bound counts tokens before
resolution so it reveals nothing about which profiles exist. Repeated tokens create one relation.

## Durable Mention and edit semantics

`CommentMention` links one `PublicItemComment` to one nullable mentioned `PublicProfile`, with
creation and optional removal time. `(comment_id, mentioned_public_profile_id)` is unique. Stored
comment bodies remain bounded plain text—never HTML, Markdown or serialized chips.

Create and reply atomically validate the body, parse handles, resolve current public identities,
create durable rows and orchestrate notifications. Edit reconciles the same relation set:

- retained Mention: unchanged and silent;
- first-time new Mention: creates one relation and may notify;
- removed Mention: retains history with `removed_at`, making its notification unavailable;
- re-added Mention: reactivates the same row and original notification/read state, without a
  second notification.

If the first event was preference-suppressed, remove/re-add still performs no backfill. A
pre-P6.5 comment is parsed only if its author explicitly edits it after rollout. Migration performs
no historical parsing or backfill.

## Notification and preference integration

`mention_created` is the one new constrained Notification type. The recipient is the User owning
the mentioned PublicProfile; the actor is the source comment author's PublicProfile. The
Notification references the source Comment, Item and durable Mention relation and stores no body,
token, display-name, Item-title, account or Media snapshot.

Self mentions may render as links but never notify. One comment/profile pair can create at most one
Mention notification. For the same recipient and source event, an enabled ordinary item-comment or
reply notification takes precedence over the redundant Mention. If that base type is disabled but
Mentions are enabled, the explicit Mention is emitted. Third-party mentioned recipients are
independent. All decisions occur in the authoritative discussion transaction; a real required
insert failure rolls back, while preference/self/dedup suppression is a successful no-op.

The existing preference API and page now expose exactly three default-enabled in-app creation
classes: Item comments, replies and Mentions. Absence still means enabled. A User without a
PublicProfile may configure Mentions. Opt-out is prospective, leaves durable Mention metadata and
historical Notifications/read state unchanged, and re-enable never backfills.

## Privacy and lifecycle

Normal Mention notification projection requires the current Item, source Comment, actor and active
Mention relation to remain eligible. Item privacy/archive/deletion, source soft deletion, Mention
removal, or actor unavailability yields the existing detail-free unavailable card and removes the
row from effective unread count. Restoration may restore the same card without changing
`created_at` or `read_at`.

The recipient's later profile deactivation does not remove their private inbox: Notification
ownership is User state. Public discussion rendering drops the profile link and leaves the raw
`@handle` text. Reactivation can restore the link through the durable relation. Permanent mentioned
profile deletion uses `ON DELETE SET NULL`; no stale identity snapshot remains and the notification
becomes unavailable. Permanent Item deletion cascades comments, Mention relations and source
Notifications.

Mention is never ACL evidence. It grants no Follow, private Item/Collection, ShareLink, Media,
Saved, Feed or Notification access. There is no public mention graph, count, directory,
autocomplete, auto-follow or automatic reply mention.

## API, rendering and security

There is no Mention mutation API and clients submit no User/Profile IDs. The existing comment and
reply DTO adds only currently active public mentioned handles. Angular's reusable renderer splits
the authoritative plain text into text nodes and approved router links; it never uses `innerHTML`,
preserves line breaks and leaves unknown/inactive tokens as text. Mutation responses do not return
resolution diagnostics.

Authenticated discussion mutations retain session-derived authorship, current target/author
checks, exact-origin and CSRF controls. Notification preferences/read state remain recipient-only.
The model, DTOs and UI expose no User ID, email, private Item fields, comment body in Notifications,
private Media or ShareLink material.

## Schema and verification

Migration `20260928_0035` adds `comment_mentions`, extends Notification with an integrity-checked
Mention source FK, and extends the Notification and preference type constraints. It preserves all
existing rows, creates no Mention/Notification/preference backfill, sets a deleted target profile
to null, and cascades with permanent source Comment/Item deletion.

Automated coverage includes parser boundaries/case/punctuation/email/Unicode/limits; root, reply,
duplicate, self, unknown and inactive creation; retained/new/removed/re-added edit behavior;
preference prospective semantics; cross-type precedence; third-party recipients; actor/recipient/
Item lifecycle; Notification privacy; migration upgrade/downgrade/FK/constraint behavior; safe
frontend links and inert HTML; EN/RU settings/inbox copy; responsive layouts and accessibility.

Closure verification passed with 447 backend tests plus the expected normal-suite Mailpit skip, the
separate Mailpit test, 236 frontend tests, 100 Playwright scenarios, 1,717/1,717 EN/RU messages,
localized EN/RU production builds, Ruff format/check, strict MyPy, Angular formatting/lint,
Markdown links, diff whitespace and Alembic schema parity. The Mention browser scenarios cover
390×844, 768×1024 and 1440×900 and report no serious/critical Axe issue. A compatibility defect
found by the first full browser run was fixed: pre-P6.5 discussion payloads that omit additive
Mention metadata continue to render their plain-text body.

Production npm dependencies and Python dependencies reported no known vulnerabilities. The full
npm development graph retains one High and two Moderate advisories in Angular CLI tooling only;
they are absent from `npm audit --omit=dev` and the production browser dependency set.

The development database retained 990 Catalogue items, 990 source links, 161 Collection items,
9 private Media rows, 260 CatalogueMedia rows (177 approved prototype illustrations), 750 shared
derivatives, 4,829 fact assertions, 3 Collections and 2 Users. PublicProfiles, ShareLinks, Follows,
Activities, Likes, Saved rows, roots, replies, Notifications, explicit NotificationPreferences and
CommentMentions all remained zero. Migration `20260928_0035` was applied with no backfill and is the
single final Alembic head.

P6.6 owns reporting. P6.9 owns broader spam/flood/abuse policy. P6.10 owns any future delivery
channel; P6.5 creates no email, push, background job, polling, SSE or WebSocket.
