# X3b — Exchange Fund Frontend

**Closed:** 2026-10-05

**Schema head:** `20261005_0044` (unchanged)

**Prerequisites:** [X1 Exchange domain](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md),
[X2 public projections](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md), and
[X3a collector Catalogue](PREPRODUCTION_X3A_COLLECTOR_CATALOGUE.md)

## 1. Closed boundary

X3b adds the contextual Exchange experience to the existing physical Item, Catalogue detail,
PublicProfile, and PublicItem surfaces. It introduces one typed Angular `ExchangeService` for the
existing X1/X2 routes and no backend route, persistence, schema migration, infrastructure service,
feature flag, or global Exchange workspace.

The Exchange UI is a state attached to a real physical `CollectionItem`. It is deliberately not a
sale listing, price card, marketplace, order, negotiation, Wishlist match, or transaction flow.
There is no `/exchange` route or sidebar entry.

## 2. Owner control and effective state

The physical Item detail contains one accessible **Available for exchange** control. PUT creates
stored intent and DELETE withdraws it. The control is serialized while a mutation is pending and
adopts only the backend response; a failed mutation visibly returns to the previous authoritative
state.

Stored intent and effective visibility remain distinct. The UI translates the X1 reason into a
short collector-facing status for private, inactive-profile, missing/unavailable Catalogue,
archived/deleted, non-owned, or unavailable-owner states. Contextual links point to the existing
visibility, profile, or Catalogue-linking surfaces. They do not perform a compound repair.

Enabling Exchange does not mutate Item visibility, create or activate a PublicProfile, link a
Catalogue record, publish Media, or change lifecycle. An existing stored offer on a terminal Item
remains withdrawable while its public state is explicitly shown as suppressed. A new offer control
is disabled for an archived, deleted, or non-owned Item.

## 3. Contextual public discovery

Catalogue detail loads the canonical record first, then requests its Exchange page by the loaded
survivor ID. It presents eligible collectors as a restrained semantic list: collector identity,
physical Item name, condition/reference metadata, date, PublicProfile link, and PublicItem link.
The section has independent loading, quiet zero, request error, cursor **Load more**, and
load-more-error states. Existing rows remain stable while another page loads.

PublicItem performs the neutral X2 offer read and shows a compact **Available for exchange** status
only while the offer remains eligible. A neutral 404 removes the status and exposes no owner reason.
PublicProfile shows a bounded Exchange section only when eligible offers exist (or when a request
error needs recovery); the normal zero result omits the section to avoid claiming that the collector
never exchanges. Profile rows do not repeat the profile owner's identity.

All public Exchange imagery is the X2-approved Catalogue primary-image projection. Personal Item
photos and private media grants are never requested or used as fallback. A missing approved image
uses the existing neutral Catalogue state. Public rows contain no private Collection name, slug,
bread crumbs, count, or membership hint; a public Item in a private parent Collection remains valid.

## 4. Stale response, language, and interaction safety

Catalogue route changes cancel item, provenance, and Exchange requests and use generation checks.
Merged records navigate to the survivor before any Exchange request. PublicProfile uses route
`switchMap` cancellation plus generation-guarded cursor requests. PublicItem reacts to route
parameter changes, cancels prior Exchange reads, and guards route identity before publication.
Owner mutations are serialized and never overlap.

All visible strings use Angular localization with explicit Russian translations. Russian uses the
collector-facing terms **Обмен**, **Обменный фонд**, **Готов к обмену**, and **Доступен для
обмена**, avoiding marketplace vocabulary. Responsive review covers 320, 390, 768, 1440, and
1920 px without document overflow. Semantic headings/lists, labelled controls, non-colour status,
live pending feedback, visible focus, keyboard Load more, touch targets, and serious/critical Axe
smoke cover all four surfaces.

## 5. Verification and explicit non-goals

Focused Angular coverage includes all service methods, cursor handling and neutral 404, owner
create/withdraw/pending/rollback/effective reasons/lifecycle behavior, canonical Catalogue reads,
public rows/pagination/zero/error states, PublicItem eligibility disappearance, PublicProfile
media and zero behavior, and stale route/mutation guards. The bounded Playwright flow proves that
creating intent while private does not publish the Item, explicit privacy publication makes the
offer effective, contextual Catalogue/Profile/PublicItem discovery works, approved Catalogue media
is used, private parent/photo data remains absent, and withdrawal removes every public state after
refresh. EN/RU, required viewport, regression, and Axe checks are included.

X3b does not add DirectMessage context or a **Propose exchange** action, modify messaging schema/API
or Messages, add Wishlist matching, add a global Exchange route/navigation item, add marketplace
or transaction behavior, emit Notifications/email, implement the C2 feature gate, upgrade Angular,
or touch factory/live data. The earlier roadmap shorthand “contact CTA” is resolved in favor of the
approved package boundary: the existing generic PublicProfile **Message** action remains unchanged,
and contextual Exchange-to-message contact belongs to I1.

**Next package:** I1 — optional immutable typed Exchange context in DirectMessage with current-state
fail-closed projection. X3b stops before I1.
