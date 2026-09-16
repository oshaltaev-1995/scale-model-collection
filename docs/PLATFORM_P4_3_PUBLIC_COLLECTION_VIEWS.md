# Platform P4.3 — Public Collection Views

Status: **CLOSED** on 2026-09-16. P4.4 was not started.

## Purpose and reconciliation

P4.3 turns the P4.2 stored/effective visibility policy into two read-only anonymous projections.
It reuses the active `PublicProfile` identity gate, owner-scoped stable Collection slugs, stable
CollectionItem UUIDv4 identifiers, the central visibility evaluator, and the approved Catalogue
primary-media projection. No migration or public-data seeding was required.

The routes are:

- `/u/{handle}/collections/{collection_slug}`;
- `/u/{handle}/items/{collection_item_uuid}`.

The matching API routes are bounded under `/api/v1/public-profiles/{handle}/...`. A Collection slug
is stable and owner-scoped, so equal slugs under different handles do not collide. Item UUID is an
opaque route identifier, not authorization or a secret share token; every read independently
enforces effective public eligibility. P4.4 retains ownership of secret, unlisted or expiring links.

## Eligibility and independence

A Collection is returned only when it is explicitly public, active, owned by the requested active
profile/account, and accepted by the P4.2 policy. A standalone Item has the same independent gates.
There is no inheritance:

- public Collection + private Item: the Item is absent from the list and public count;
- public Collection + public Item: the Item is listed;
- private Collection + public Item: the standalone Item resolves, but parent name, slug, count and
  membership context are absent.

Missing, private, profile-suppressed, account-suppressed, archived, deleted, cross-owner and invalid
identifiers all use the same non-disclosing public 404. Profile/account reactivation restores access
without rewriting resource visibility. Collection slug changes do not occur on ordinary rename;
P4.3 adds no redirect-history mechanism.

## Explicit public DTOs and data minimization

The backend queries only the relationships needed for the public response and never serializes an
owner DTO. Public Collection data is limited to slug, name, deliberate description, public owner
handle/display name, bounded page metadata, public-visible count and public Item projections.
Public Item data is limited to route UUID, deliberate name/description, current non-financial model
identity fields, condition, production-date representation, a compact Catalogue identity and an
independently public parent summary when applicable.

Structurally absent are user/email/account IDs, acquisition or purchase facts, prices, seller/source
data, valuation, lifecycle/disposition history, private notes, arbitrary Tags/custom
characteristics, Wishlist state, imports/jobs/audit metadata, hidden Collection membership, private
media IDs/object keys/read grants and private inventory totals. Collection pagination is capped at
48 (the client uses 24), ordered case-insensitively by Item name with UUID tie-breaker, and counts
only eligible public Items. A public Collection with zero public Items is valid and reveals no
hidden count.

## Media boundary

Personal CollectionItem `Media` remains owner-only regardless of Item visibility and is never
queried by the public service. A linked Item may show only the existing approved primary shared
`CatalogueMedia` projection, including safe short-lived derivative URL and public attribution.
Pending, rejected, hidden and superseded media remain outside that projection. Without approved
shared media, the page shows a neutral placeholder—never a private-photo fallback.

Generated shared assets retain `Prototype illustration / Иллюстрация прототипа` plus exact/base/
family granularity, so they cannot masquerade as photographs of the collector's physical model.

## Owner and public UX

Collection settings and Item detail provide compact Private/Public controls through P4.2's
stale-safe owner APIs. Stored public state remains selectable without a profile; the UI explains
that the page is unavailable until the profile is active. `View public page` appears only for an
effectively public resource. Quick Add remains private by default and there is no broad privacy
center (P4.6).

Anonymous Collection and Item pages use the Collector Cabinet visual language, safe browser titles,
image-first responsive layouts, semantic navigation, keyboard-visible links, labelled pagination,
meaningful image alternatives and non-colour status text. System copy is localized in EN/RU;
collector and Catalogue content remains in its source language. `/u/{handle}` remains identity-only;
P4.5 owns profile Collection listings.

## Security and verification

Integration coverage proves allowlisted response shapes, explicit child visibility, private-parent
suppression, profile/account/lifecycle fail-closed behavior, cross-owner/invalid identifier safety,
approved shared-media inclusion and private-media isolation. Frontend and browser coverage verifies
anonymous rendering, contextual controls/preview, EN/RU prototype labels, neutral unavailable
states, responsive behavior, Axe smoke and absence of financial/seller/private-note projections.

No global user/Collection/Item discovery endpoint, public search, Wishlist view, private-media grant,
token, signed share ID, cache/CDN layer, profile gallery or social behavior was added. P4.4 owns
shareable-link semantics; P4.5 owns public-profile Collection discovery; P4.6 owns comprehensive
privacy controls.
