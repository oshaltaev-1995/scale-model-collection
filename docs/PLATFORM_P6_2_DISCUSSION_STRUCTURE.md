# Platform P6.2 — Discussion Structure

Status: **CLOSED**. P6.3 was not started.

## Purpose and roadmap authority

P6.2 evolves the P6.1 public-Item comment aggregate without expanding discussion targets. The
authoritative roadmap says:

> Support:
>
> - comments/messages;
> - authorship;
> - timestamps;
> - edit/delete rules;
> - pagination;
> - reply structure if needed.
>
> Avoid unlimited deeply nested threads.

The only target remains a canonical, currently public `CollectionItem`. Collections,
PublicProfiles, Catalogue items, SocialActivity/Feed cards, ShareLinks and dedicated topics remain
outside this package.

## Root/reply and author model

`PublicItemComment.parent_comment_id` is null for a root and points to a root on the same Item for a
reply. The service accepts exactly one reply level and rejects reply-to-reply attempts; it never
silently flattens deeper input. A composite deferred foreign key preserves the same-Item invariant,
while the service additionally requires an existing, active, non-deleted root in the currently
eligible discussion. Root and reply IDs remain stable future Report references.

Creating either form requires an authenticated active account with an active PublicProfile.
Authorship is always session-derived PublicProfile identity; following and Item ownership are not
required. At P6.2 closure, replies did not create mentions, notifications, email, jobs or
SocialActivity; P6.3 later added only the private durable in-app notification row.

## Editing and deletion

An author may edit their active root or reply whenever the target discussion is currently public.
Create and edit share the same NFC/newline normalization, trimming, Unicode plain-text,
unsafe-control rejection and 2,000-character limit. Only `body` changes; `edited_at` records the
change while `created_at`, target, parent and author remain immutable. There is no edit window,
revision table or public edit history.

Author deletion remains a soft delete and is permitted by opaque comment ID even when the target
has become unavailable, so users retain control of their UGC without receiving private target
details. A deleted reply disappears. A deleted root without visible replies disappears. A deleted
root with visible replies becomes a neutral `unavailable` tombstone that contains no body, author,
profile link or reason; the replies retain their stable root reference. Item owners and Catalogue
reviewers receive no power over another user's content.

## Lifecycle and privacy

Target eligibility is still the P4 canonical-public Item policy. A private, ShareLink-only,
archived, recoverably deleted, inactive-profile/account or otherwise unavailable Item exposes no
root, reply, count or mutation surface. Re-publication of the same canonical Item may restore its
stored discussion; comments do not use P5 publication epochs.

An inactive or disabled root author is projected as the same neutral tombstone only when visible
replies require structural continuity; otherwise the root is omitted. An unavailable reply author
causes that reply to be omitted. Reactivation may restore the original authored content. Permanent
profile/account erasure sets the comment author FK to null rather than cascading the row, so a root
author's deletion cannot destroy foreign replies. Authorless replies are omitted; authorless roots
are tombstoned only when needed. Permanent Item deletion cascades the complete discussion. The
self-FK uses deferred `NO ACTION`, preventing routine root removal while allowing the Item cascade
to remove the tree transactionally.

## Projection, ordering and pagination

Root pages remain at the P6.1 canonical Item endpoint and are ordered `created_at ASC, id ASC`,
default 20 and maximum 50 roots. Each root projection is a discriminated normal comment or minimal
tombstone with current visible reply count, a three-reply preview and `has_more_replies`. Reply
previews and counts are loaded in bounded set-based queries with a partitioned row-number window,
not one query per root.

`GET /api/v1/comments/{root_id}/replies` independently rechecks target policy and returns visible
replies in the same stable order, default 20 and maximum 50. `POST` on that route creates a reply;
`PATCH /api/v1/comments/{comment_id}` edits an author's content; the existing root create and
author delete routes remain. A public `comment_count` counts actual currently visible authored
posts, not tombstones, deleted rows or lifecycle-hidden authors.

## UI and security

The public Item page renders one modest reply indentation, bounded reply expansion, one reply
composer at a time, author Edit/Save/Cancel/Delete controls, `Edited` markers and neutral
tombstones. Replies have no Reply action. Long bodies and Russian labels wrap at phone, tablet and
desktop widths. Angular interpolation remains the only body renderer: HTML, URLs, `@handles` and
edited/reply content stay inert plain text; there are no attachments or `innerHTML` paths.

All public reads use neutral unavailable behavior and reveal neither private target state nor
hidden comment existence. Unsafe mutations retain session, exact-origin and CSRF controls. DTOs
contain only comment ID/state, safe PublicProfile summary, author-supplied body and timestamps; they
contain no User ID, email, account role/status, Item private fields, personal Media or ShareLink
material.

## Migration and verification

Revision `20260925_0032` additively adds nullable `parent_comment_id` and `edited_at`, the composite
same-Item parent constraint, parent chronology index and nullable `ON DELETE SET NULL` author FK.
Existing P6.1 rows remain roots with null edit time; no comments or replies are backfilled or
seeded. Migration coverage proves upgrade from `20260924_0031`, existing-root preservation,
same-Item enforcement, foreign-reply preservation after root-author deletion, full Item cascade,
downgrade/re-upgrade, one head and schema parity.

Focused backend, frontend and browser coverage exercises shallow creation, deep-reply rejection,
ownership, edits, ordering, tombstones, author and target lifecycle, privacy restoration, bounded
root/reply paging, preview batching, plain-text XSS safety, responsive behavior and Axe. The full
repository closure gates passed with 420 backend tests (plus the normal Mailpit opt-in skip), the
separate Mailpit test, 219 frontend tests, 94 Playwright scenarios, 1,678/1,678 EN/RU messages, both
localized production builds, Ruff format/check, strict MyPy, Markdown links, diff whitespace and
Alembic schema parity. Production npm dependencies and Python dependencies reported no known
vulnerabilities; three existing Angular CLI-only dependency advisories remain development-only and
do not ship in the production bundle. The final Alembic head is `20260925_0032`.

The development database retained 990 Catalogue items, 990 source links, 161 Collection items,
9 private Media rows, 260 CatalogueMedia rows (177 approved prototype illustrations), 750 shared
derivatives, 4,829 fact assertions, 3 Collections and 2 Users. PublicProfiles, public resources,
ShareLinks, Follows, Activities, Likes, Saved rows, comment roots and replies all remained zero; no
manual discussion data was seeded.

P6.3 owns notification semantics; P6.5 owns mentions; P6.6 owns reports; P6.7/P6.8 own moderator
roles and queue; P6.9 owns bespoke abuse controls. P6.2 adds none of them and does not add comment
reactions, bookmarks, Catalogue discussions, Activity discussions, forum categories or deep trees.
