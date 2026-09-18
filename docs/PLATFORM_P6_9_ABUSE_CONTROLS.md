# Platform P6.9 — Abuse Controls

Status: **CLOSED**.

## Purpose and authoritative scope

P6.9 adds proportionate controls around the existing public-Item discussion/reporting surface. It
does not create a general account-sanctions program. The authoritative roadmap requires rate
limits, spam protection, repeated-report handling, restricted accounts where required and safe
content handling without premature machine-learning moderation.

The authoritative roadmap wording is:

> Introduce proportionate controls:
>
> - rate limits;
> - spam protection;
> - repeated-report handling;
> - blocked/restricted accounts where required;
> - safe URL/content handling.
>
> Do not overbuild machine-learning moderation before real usage exists.

The approved implementation is deliberately limited to one temporary account-level
community-posting restriction, deterministic limits for public discussion creation/editing and
Report creation, and the existing plain-text/body/mention bounds plus one-Report-per-User/Comment
invariant. There is no blocking, warning system, full account suspension, permanent ban, shadow
restriction, trust score, automatic sanction, IP/device fingerprinting or classifier.

## Community posting restriction

`CommunityPostingRestriction` is private User state. A P6.7 moderator may impose it only from a
P6.8 Report; the target User is derived from that Report's reported PublicProfile rather than from
client input. The allowed server-computed durations are exactly 24 hours, 7 days and 30 days. A
bounded normalized private reason, source Report, imposing moderator and timestamps are durable;
moderator erasure nulls attribution, while target User erasure removes the restriction.

The restriction blocks only creation of public Item roots/replies and edits to existing public
discussion content. It does not block reading, author deletion, reporting, Follow, Feed, Like,
Saved, Notifications, private collection work or account/profile management. PublicProfile
authorship rules remain independently authoritative. Expiry restores posting automatically;
moderator revocation restores it immediately. Existing content remains governed by its existing
P6.1–P6.8 lifecycle.

An authenticated affected User may read only `restricted` and `expires_at`. Public APIs and DTOs
expose no restriction flag, reason, moderator, source Report or history. Moderation detail exposes
only the active restriction identifier and dates needed for impose/revoke controls; the private
reason remains in the restriction record and AuditEvent metadata excludes it.

## Rate limits and ordering

Successful public root/reply creation shares one account budget: 20 per 10 minutes and 100 per 24
hours. Successful edits use 30 per 10 minutes. Successful new Reports use 10 per 10 minutes and 50
per 24 hours. Duplicate Reports are resolved under the same User-row lock as rate accounting and
consume no slot, including concurrent retries. Invalid or private report targets fail eligibility
before throttling, avoiding a target-existence oracle.

`CommunityAbuseEvent` is a narrow durable operational ledger for these three event classes. A row
lock on the authenticated User serializes same-account checks, preventing concurrent requests from
crossing a limit. The event row participates in the authoritative mutation transaction, so failed
mutations do not consume capacity. Discussion mutation checks are restriction-first; a restricted
User receives `COMMUNITY_POSTING_RESTRICTED`, while a limit breach receives `RATE_LIMITED` with a
bounded retry hint. Report creation is allowed while posting-restricted.

No Redis, queue, background worker or delivery channel is involved.

## Security and privacy

- Mutation ownership remains session-derived and unsafe requests retain origin/CSRF enforcement.
- Only an effective P6.7 moderator can impose/revoke; Catalogue reviewer, reporter and Item-owner
  states grant no such power. A moderator cannot restrict themself.
- The Report scopes the target; there is no arbitrary-User restriction endpoint or user search.
- Restriction/rate state is never authorization to source content and grants no Item, Media or
  ShareLink access.
- Comment/Report safe plain-text normalization, 2,000/1,000-character bounds, the ten-handle
  mention bound and XSS-safe frontend rendering remain unchanged.
- No action produces Notification, email, worker job, SocialActivity or Feed content.

## Migration and data

Migration `20261002_0039` adds `community_posting_restrictions` and
`community_abuse_events`, their constrained types, lifecycle-safe foreign keys and lookup indexes.
There is no backfill and no manual restriction or abuse-event seed data. The migration supports
fresh upgrade, prior-head upgrade and downgrade/re-upgrade.

The manual development database upgraded from `20261001_0038` to `20261002_0039` without changing
its established data: 990 CatalogueItems, 990 source links, 161 CollectionItems, 9 private Media,
260 CatalogueMedia (177 approved prototype illustrations), 750 CatalogueMedia derivatives, 4,829
fact assertions, 3 Collections and 2 Users. PublicProfiles, Comments, Notifications, Notification
preferences, Mentions, Reports, Report resolutions, posting restrictions and abuse events all
remain zero.

## Verification and boundaries

Focused backend/API/migration and frontend tests cover moderator authorization, report-scoped
targeting, duration/reason validation, duplicate-active rejection, expiry/revocation, private
self-state, restriction precedence, allowed read/delete/report paths, shared post budgets,
edit/report limits, concurrent duplicate Report handling, safe errors and absence from public DTOs.
The final closure baseline is 470 backend tests passed with the one normal-suite Mailpit opt-in skip;
the opt-in Mailpit test passed separately. Ruff format/check, strict MyPy, all 249 frontend unit
tests, 1,800/1,800 EN/RU parity, the localized production build and all 106 Playwright tests passed.
The Playwright set includes P6.9 responsive checks at 390×844, 768×1024 and 1440×900 and Axe checks
with no serious or critical finding. Markdown links, `git diff --check`, the one-head/Alembic check,
the production npm audit and the Python dependency audit all passed with no known runtime
vulnerability.

P6.10 remains the next package. P6.9 adds no notification worker, email/push delivery or realtime
transport and does not begin the Phase 6 exit audit.
