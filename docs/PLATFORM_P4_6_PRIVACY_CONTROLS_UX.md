# Platform P4.6 — Privacy Controls UX

Status: **CLOSED** on 2026-09-16. P4.7 was not started.

## Purpose and reconciliation

P4.6 makes the P4.1–P4.5 privacy model understandable without changing it. The durable model still
has two visibility values (`private | public`) and a separate `ShareLink` capability. The package
adds no audience, inheritance rule, public Wishlist page, bulk publisher, privacy preference table
or migration.

The authenticated `/privacy` workspace is an exposure overview, not an inventory matrix. It lets an
owner answer which profile/content routes are public, which otherwise-private resources have an
active bearer link, and how to stop either kind of access. Publishing additional resources remains
a contextual decision on the Collection or Item page.

## Two independent access dimensions

User-facing copy consistently distinguishes:

- **Private** — unavailable through canonical public routes; a separately created link may still
  grant its bounded access;
- **Public** — intended for canonical public routes while account, profile and resource lifecycle
  gates pass;
- **Shared by link** — an unlisted, read-only bearer capability that does not change visibility or
  add the target to a profile.

The UI never presents these as one mutually exclusive three-state control. Every exposed resource
shows Visibility and Link access separately. Making a resource private does not revoke its link;
deactivating `PublicProfile` does not revoke any link. Confirmation copy calls out these effects.
A public Collection changing to private does not rewrite child Item visibility, so independently
public Items continue through their standalone routes.

## Owner overview API

`GET /api/v1/privacy/overview` is owner-authenticated and bounded independently for public
Collections, public Items and active ShareLinks. It returns:

- optional PublicProfile state and safe identity fields;
- stored-public Collection and Item counts and paginated summaries;
- the existing effective-access reason for each public resource;
- owner-safe parent context for public Item management;
- active link target, visibility, availability, non-secret eight-character hint and timestamps;
- the existing Wishlist visibility preference.

It does not enumerate private resources, return raw tokens/digests, load personal Media, or include
email, sessions, money, sellers, notes or ownership history. Active links whose target is archived
remain manageable but are labelled unavailable. Queries are tenant-scoped, indexed, deterministic
and capped at 24/48 rows; all mutations continue through the existing stale-safe P4.2 and P4.4
commands.

## Workspace and actions

The workspace has five sections: Public profile, Public content, Share links, Wishlist privacy and
plain-language access help. It provides canonical public previews only when effective eligibility
passes, links to existing profile/resource management, and permits only exposure-reducing central
actions:

- Public Collection or Item → Private;
- revoke an active ShareLink;
- regenerate a ShareLink, invalidating the old URL.

Regeneration shows the raw URL once in in-memory component state. Refresh returns to the safe hint
and regeneration explanation; no browser storage is used. The page deliberately has no “publish
everything”, all-private-resource list, mass toggles, followers/audiences, audit browser or global
revoke operation.

## Profile, Wishlist and media behavior

The profile section links to the P4.1 editor instead of duplicating it. Missing/inactive profiles
explain that stored public settings remain while canonical routes are suppressed, and a prominent
notice explains that ShareLinks continue independently.

Wishlist visibility is displayed honestly as preserved state. Because no public Wishlist consumer
exists, P4.6 does not encourage or mutate it and explicitly says that entries and maximum-price
planning are not published.

Personal `Media` remains owner-only. The help text states that Public visibility and ShareLinks use
approved Catalogue imagery where available and never publish private Item photos.

## UX, localization and security

The responsive card/list layout avoids desktop-only tables, wraps long names and link hints, and
uses semantic headings, labelled pagination, explicit non-colour status text, keyboard-operable
links/buttons and accessible state feedback. System copy is complete in EN/RU; user-entered names
are unchanged.

The route is guarded in Angular and the API independently requires the authenticated owner. Query
and mutation paths remain tenant-scoped; unsafe actions retain CSRF/origin, optimistic concurrency
and audit controls. Responses contain neither raw ShareLink credentials nor their hashes, personal
Media URLs, financial facts, account email or unrelated private resources.

## Boundaries and verification

P4.6 reuses P4.1 identity, P4.2 policy/mutations, P4.3 public routes, P4.4 link lifecycle and P4.5
profile composition. It does not perform the P4.7 final privacy/security audit, add public Wishlist
rendering, Activity/follower controls, caching, new visibility values or schema.

Focused backend, Angular and Playwright coverage verifies bounded owner-only projection, profile and
link independence, private-Collection/public-Item explanation, make-private warnings, one-time raw
URL behavior, revocation, pagination, EN/RU, responsive layouts and Axe. Full regression retains
Alembic head `20260919_0026`.
