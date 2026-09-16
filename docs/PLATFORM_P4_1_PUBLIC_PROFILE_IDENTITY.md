# Platform P4.1 — Public Profile Identity

Status: **CLOSED** on 2026-09-16. P4.2 was not started.

## Purpose and reconciliation

P4.1 introduces an explicitly created social identity without changing authentication identity or
making ownership data public. Before implementation, the account/session layer was complete;
locale, currency, reviewer capability, email and verification state correctly belonged to `User`.
Public identity, public routing and an allowlisted public projection were missing. Collection
`Media` was private and Catalogue media had a different meaning, so neither was suitable for an
avatar. Existing collection slugs were owner-scoped rather than globally public identities.

## Domain and opt-in boundary

`User 1 -> 0..1 PublicProfile`. Migration `20260917_0024` adds `public_profiles`; it creates no
profile rows and derives nothing from email, account metadata, collections, contributions, reviewer
status or private images. Existing accounts therefore remain private by default.

The aggregate stores UUID identity, owner, permanent `handle` and `normalized_handle`, Unicode
`display_name`, optional plain-text `bio` and coarse user-entered `location`, bounded ordered JSON
lists for `interests` and `{label, url}` links, `active|inactive` status and timestamps. Profile
creation time is the public “profile created” date; private account registration time is not exposed.

Interests are explicit user input (at most 10 labels of 40 characters), never inferred from a
Collection. Links are explicit and ordered (at most 5, 40-character labels and 2,048-character
HTTP/HTTPS URLs); existing external-link validation rejects credentials, local/private targets and
non-web schemes. Bio is plain text up to 500 characters. Location is one optional coarse free-text
value up to 100 characters; there are no coordinates, device/IP lookup or maps.

## Handle and lifecycle policy

Handles are 3–32 lowercase ASCII letters/digits separated only by single hyphens. NFKC, trim and
case-folding precede identity checks; a database unique constraint enforces the normalized identity.
The bounded reserved set covers current application/system routes. Handles are immutable in P4.1,
which avoids unsafe reuse and a premature redirect/history subsystem. An inactive profile stops
resolving publicly but its row and handle remain reserved. The owner can reactivate it. Disabled or
soft-deleted accounts never resolve publicly.

## API, UI and privacy

Authenticated, origin/CSRF-protected owner operations are:

- `GET /api/v1/public-profile`;
- `POST /api/v1/public-profile`;
- `PATCH /api/v1/public-profile`.

Updates lock the row and require `expected_updated_at`; stale edits fail closed. Creation, edits and
activation changes are audited without copying profile content into audit metadata. There is no
cross-user or generic administration endpoint.

`GET /api/v1/public-profiles/{handle}` is an unauthenticated exact-handle read for active profiles.
Its dedicated response allowlist contains only handle, display name, bio, location, interests,
links and public-profile creation date. It cannot serialize User, email, internal user ID, role,
locale, security state, Collection, CollectionItem, Wishlist, private Media or financial data.
Missing, inactive, disabled-owner and deleted-owner cases share a non-disclosing not-found result.

Angular exposes authenticated management at `/profile` and the restrained public identity page at
`/u/:handle`. Account and Public profile remain separately labelled. The editor explains opt-in
visibility and permanent handles, and provides edit, deactivate/reactivate and preview actions.
The public page shows only the allowlisted identity fields; external links use `noopener noreferrer
nofollow`. System text is localized in EN/RU while user text is preserved verbatim. Semantic form
labels/headings, keyboard focus, non-colour status copy, touch-sized actions and phone/tablet/desktop
layouts preserve existing accessibility conventions.

## Avatar and portability decisions

Avatar is explicitly deferred. A safe avatar needs a dedicated public-profile media aggregate,
quarantine/decoding/derivatives and a public object namespace. Reusing private CollectionItem Media
or CatalogueMedia would violate approved boundaries, while building a new media subsystem is
disproportionate to P4.1. The UI uses a decorative text initial, not a stored or remotely hot-linked
avatar.

Portable format remains `1.2`. PublicProfile is durable user-owned data, but changing the established
backup/import contract requires an explicit additive portability version and round-trip semantics.
Deferring that format change avoids silently making public identity part of Collection Core export.

## Security and verification

Input bounds and Unicode/control-character validation are enforced server-side. Mutation routes use
the existing authenticated owner and unsafe-request controls. The public DTO and integration tests
verify absence of email, account metadata, private Collection/Item identifiers and reviewer state;
private Media remains in the owner-only Media aggregate. Database constraints enforce one profile
per owner and case-insensitive handle identity. Migration verification covers previous-head upgrade,
fresh upgrade and downgrade/re-upgrade. Tests cover normalization/reserved names, unsafe links,
opt-in creation, duplicate handles, immutability, stale updates, lifecycle, disabled accounts,
owner boundaries, public projection, localization and responsive public/owner flows.

## Non-goals and next boundary

P4.1 does not add public collections/items/Wishlist, generic visibility, audience groups, directory
or search, follows, feed, activity, messaging, reactions, comments, notifications, social-provider
integration or moderation. P4.2 is the next package and owns the broader privacy model. P4.3 owns
public Collection views.
