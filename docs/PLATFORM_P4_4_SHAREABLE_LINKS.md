# Platform P4.4 — Shareable Links

Status: **CLOSED**

P4.4 adds revocable, read-only bearer capabilities for a `Collection` or `CollectionItem`. It does
not add a third visibility value: `private`, `public`, and shared-by-link remain separate concepts.
P4.2 continues to own stored visibility and P4.3 continues to own canonical public routes.

## Capability and persistence model

`ShareLink` belongs to one owner and exactly one target. The database retains the SHA-256 digest of
a cryptographically random 32-byte URL-safe token plus an eight-character non-secret recognition
hint. The 256-bit raw token is returned only on create/regenerate and is never stored in the
database or audit metadata. One active link is allowed per Collection and per Item; prior revoked
rows remain as history. Token lookup and active-target lookup are indexed.

Initial links do not expire. Revocation is mandatory and immediate. Regeneration revokes the old
capability and creates a fresh one atomically. Disabled/deleted account state and target
archive/delete state fail closed at read time; account reactivation resumes an otherwise active
link. Visibility changes do not create, revoke, or otherwise mutate a link.

The generic browser route is `/s/{token}` and the anonymous API is `/api/v1/shared/{token}`. Unknown,
malformed, revoked, disabled-owner, archived and deleted cases use the same neutral 404. Tokens do
not contain owner or target identifiers. Owner GET/create/revoke/regenerate operations are
tenant-scoped under `/api/v1/share-links/...`; unsafe operations use the existing session,
origin/CSRF and audit controls. Audits record the action and target type, never the token.

## Safe read models

Share reads reuse the P4.3 safe Item fact and approved-Catalogue-media projection, not owner DTOs.
They deliberately authorize an otherwise-private target but expose no broader fields than P4.3:
money, sellers, acquisition/history, valuation, private notes, Tags, custom characteristics,
private identifiers and personal `Media` are absent. Pending/rejected/hidden/superseded Catalogue
media remains excluded; approved prototype illustrations keep their exact/base/family labels.

A Collection capability is live: all current active, non-archived, non-deleted Items in the
Collection are projected, and later additions become visible until revocation. Pagination is
bounded and deterministically ordered. An Item capability projects only that Item and discloses its
parent only when the parent is independently public through P4.3. A PublicProfile is optional; an
active profile supplies the existing public owner summary, while its absence yields neutral owner
presentation without email or account fallback.

Private `Media` remains owner-only. The share route does not mint media grants and uses a neutral
placeholder when approved shared Catalogue media is absent. Share credentials and hashes are
excluded from portable export.

## Owner and anonymous UX

Contextual Collection and Item controls show state, create, copy, revoke and regenerate actions.
The raw URL remains selectable immediately after creation; later sessions show only the hint and
offer regeneration because no recoverable plaintext is stored. Collection creation explicitly
warns that the link covers current and future active Items. The UI explains that a public route and
an unlisted bearer link are independent.

Anonymous EN/RU pages use the P4.3 read-only visual language, carry a `noindex, nofollow, noarchive`
robots directive, and the application applies `no-referrer` to avoid leaking token paths through
outbound referrers. No third-party resources, recipient tracking, passwords, edit capabilities,
public-profile listing, discovery endpoint, Wishlist share, or viewer analytics were added.
Infrastructure access logs can still include request paths; production proxy/log redaction remains
a Phase 7 deployment-hardening requirement.

## Migration, testing, and boundaries

Migration `20260919_0026` adds only `share_links`; P4.2 visibility values are unchanged. Migration
tests cover current-head upgrade, constraints, downgrade/re-upgrade and fresh-head behavior.
Backend tests cover hashing, raw-token absence, single-active-link integrity, owner isolation,
neutral failure, live Collection behavior, Item parent privacy, lifecycle suppression,
regeneration, revocation and safe fields. Angular and Playwright coverage exercises contextual
controls, EN/RU anonymous pages, responsive layout, Axe, neutral failures and absence of private
media/ownership fields.

P4.5 profile Collection listings and P4.6 central privacy controls remain deferred. P4.4 creates no
enumeration or profile-gallery behavior.
