# Platform P6.1 — Comments / Discussions

Status: **CLOSED**. P6.2 was not started.

## Purpose and roadmap authority

P6.1 starts Platform Phase 6 with one bounded public-discussion surface. The authoritative roadmap
says:

> Allow discussions around suitable public entities.
>
> Possible targets:
>
> - catalogue entries;
> - public collection items;
> - public posts/activity;
> - dedicated discussion topics if justified.
>
> Start with a small coherent model.
>
> Do not immediately build a legacy forum clone with deep subforum hierarchy.

The initial target is the canonical public `CollectionItem` page. Catalogue entries, Collections,
PublicProfiles, SocialActivity/Feed cards and dedicated topics are deferred. This creates a useful
collector discussion without inventing another public-detail surface or a generic forum engine.

## Domain and identity

`PublicItemComment` contains an opaque UUID, a `CollectionItem` foreign key, an author
`PublicProfile` foreign key, bounded plain-text body, creation time and optional deletion time.
Comments are flat and ordered oldest-first by creation time plus UUID. There is no parent, reply,
edit/version, reaction, report, moderation, notification or ranking state.

Posting requires an authenticated active account with an active PublicProfile. The session chooses
the User and its profile; no client author identifier is accepted. Anonymous users and
authenticated accounts without a profile may read, but only a deliberate public identity may add
durable public UGC. The public DTO exposes only comment ID, author handle/display name, body and
creation time—never User ID, email, role, locale or account status. An Item owner may participate
but receives no moderation authority over another author's comment.

## Body and lifecycle

The body is Unicode plain text, normalized to NFC with canonical line endings, trimmed, and limited
to 2,000 characters. Empty text and unsafe control characters are rejected. HTML, Markdown, links,
embeds and attachments are not interpreted; Angular interpolation plus `white-space: pre-wrap`
renders HTML-looking input as text.

Authors may soft-delete their own comments. Repeat deletion and attempts against another author's
identifier return the same non-disclosing result. Editing is deferred to P6.2. Flat deleted rows are
omitted rather than projected as tombstones.

Target privacy is resolved live through the authoritative P4 canonical-public Item policy. A
private, archived, recoverably deleted, inactive-profile/account or ShareLink-only Item has no
read/write discussion surface. Stored comments become visible again if the same canonical Item
becomes public and eligible again. Permanent Item deletion cascades comments.

An inactive/disabled author is excluded from both list and public count while the row remains
stored; profile/account restoration may restore it. Permanent PublicProfile deletion cascades the
authored rows. P6.1 deliberately does not invent an anonymous-author tombstone policy.

## API and UI

The bounded API is:

- `GET /api/v1/public-profiles/{handle}/items/{public_item_id}/comments` — anonymous, public-safe,
  oldest-first pages; default 20 and maximum 50;
- `POST /api/v1/public-profiles/{handle}/items/{public_item_id}/comments` — authenticated active
  PublicProfile author, with existing origin/CSRF controls;
- `DELETE /api/v1/comments/{comment_id}` — authenticated author-only soft deletion.

Each request re-evaluates target and/or author lifecycle. UUID knowledge is not authorization and a
private target returns the same neutral public-not-found response. Comment count includes only rows
currently renderable under target and author lifecycle.

The canonical `/u/{handle}/items/{public_item_id}` page adds a localized Discussion section with
anonymous reading, bounded Load more, safe author links/timestamps, an active-profile composer and
author-only Delete. Anonymous viewers receive a sign-in affordance; an authenticated account
without an active profile is directed to existing profile management. ShareLink pages and private
owner Item pages gain no discussion UI.

## Security and boundaries

The discussion service reuses P4 effective public eligibility rather than treating Comment,
Follow, Feed, Like or Saved state as access evidence. It loads only safe PublicProfile authors and
does not project private Item fields, personal Media, seller, acquisition, valuation, notes,
ShareLink material or account identity. Mutation audits are operational records only.

At P6.1 closure, comment create/delete emitted no SocialActivity, notification, email or background
job and changed no Follow, Like, Saved or Wishlist state. P6.3 later added only a private durable
in-app notification for a new foreign root or reply. Comments have no reactions, mentions, reports,
moderator roles, queue or bespoke abuse system. Existing generic authentication controls and the
body bound are the only P6.1 abuse boundary; P6.9 owns broader controls. Comments are community data
and are not added to Collection portable backup.

## Migration and verification

Revision `20260924_0031` additively creates `public_item_comments`, its body constraint, lifecycle
foreign keys and indexed Item chronology. It backfills no row. Upgrade from `20260923_0030`, fresh
upgrade, downgrade/re-upgrade, constraint enforcement and both target/author cascades are covered.

Focused tests cover anonymous safe reads, author identity, normalization and XSS-like input,
pagination, no-profile rejection, target and author lifecycle, privacy withdrawal/restoration,
archive/delete, author-only idempotent deletion, ShareLink isolation and absence of Activity/jobs.
Frontend and browser coverage exercises EN/RU states, posting/deletion, responsive layouts and Axe.
The repository-standard backend, frontend, migration, localization, Playwright, dependency and
documentation gates passed: 413 backend tests plus the expected normal-suite Mailpit skip, the
Mailpit opt-in test, 216 frontend unit tests, 93 Playwright tests, and 1,662/1,662 EN/RU messages.
Both localized production builds, Ruff, strict MyPy, Markdown links, diff hygiene, one Alembic head
and `alembic check` are clean. Production npm and Python audits report no known vulnerability. The
unchanged Angular CLI development tree retains the previously documented `fast-uri` High and
`hono`/`qs` Moderate advisory groups; none is shipped in the production dependency tree.

Manual development data remained unchanged apart from applying the additive migration: 990
CatalogueItems, 990 SourceLinks, 161 CollectionItems, nine private Media, 260 CatalogueMedia, 177
approved prototype illustrations, 750 derivatives, 4,829 fact assertions, three Collections and
two Users. PublicProfile, public Collection, public Item, ShareLink, Follow, Activity, Like, Saved
and Comment counts remain zero.

P6.2 owns reply structure and comprehensive edit/delete evolution. P6.3 owns notifications, P6.5
mentions, P6.6 reporting, P6.7/P6.8 moderation, and P6.9 abuse controls. None was started here.
