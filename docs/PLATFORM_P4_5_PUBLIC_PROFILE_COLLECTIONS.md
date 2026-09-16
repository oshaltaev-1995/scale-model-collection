# Platform P4.5 — Public Profile Collections

Status: **CLOSED** on 2026-09-16. P4.6 was not started.

## Purpose and reconciliation

P4.5 turns the P4.1 identity page into a bounded collector-facing landing page by composing the
existing P4.2 effective-visibility policy and P4.3 safe Collection/Item projections. It adds no
visibility value, publication workflow, featured-item entity or schema migration. In the roadmap
phrase “selected items”, selection means the owner's existing explicit
`CollectionItem.visibility = public` decision.

P4.4 bearer capabilities remain a separate unlisted access mechanism. A private Collection or Item
does not appear on a profile because it has an active `ShareLink`; link existence, hint, digest and
token are not queried or projected.

## Public content API

`GET /api/v1/public-profiles/{handle}/content` is an additive endpoint, leaving the P4.1 identity
response backward-compatible. It requires the same active profile/account identity gate and returns
two independently bounded pages:

- up to six public Collection summaries by default, capped at 12;
- up to 12 public Item cards by default, capped at 24.

Both lists use case-insensitive name order with UUID as the deterministic tie-breaker. Page totals
count only effectively public content. The endpoint never reports total owned Collections, total
physical Items, hidden/private counts or financial aggregates.

A Collection summary contains only slug, name, deliberate public-safe description, its public-Item
count and an optional approved shared Catalogue image. Hero selection considers at most six
deterministically ordered public, Catalogue-linked Items per returned Collection and never personal
`Media`. A Collection with no public Items remains valid and reports zero without revealing hidden
membership.

An Item card reuses the P4.3 allowlist and approved Catalogue identity/media projector. A public Item
inside a private Collection appears as an independent public Item with no parent name, slug or
membership context. Parent context is present only when the parent Collection independently passes
the public policy.

## Privacy and media boundaries

Profile content structurally excludes email, user IDs, account/reviewer state, acquisition and
purchase data, sellers, valuations, personal totals, private notes/history, Tags, arbitrary custom
characteristics, Wishlist, import/job data, private `Media`, ShareLink state and secret material.
Only approved shared `CatalogueMedia` may appear. Prototype illustrations retain their explicit
`Prototype illustration / Иллюстрация прототипа` label and exact/base/family granularity.

All viewers—including the owner while visiting `/u/{handle}`—receive the same anonymous-safe
projection. Inactive profile/account and unavailable resources fail closed. Visibility,
archive/delete and profile-state changes are read immediately; P4.5 adds no public cache.

## UX, ordering and navigation

`/u/{handle}` retains the P4.1 identity header and adds image-first Public Collections and Public
Items sections. It provides separate pagination controls, neutral zero-public-content states and
links only to the existing canonical P4.3 routes. System text is EN/RU; user and Catalogue text is
not translated. Cards and pagination preserve semantic headings, keyboard focus, useful image text,
touch targets and phone/tablet/desktop layouts.

The owner `/profile` preview link remains the only profile-editor addition needed; P4.5 introduces
no public-content management dashboard.

## Verification and boundaries

Backend tests cover public-only counts, deterministic pagination, private/share-only exclusion,
private-parent suppression, lifecycle/profile gating, approved Catalogue imagery and absence of
private ownership/media fields. Angular and Playwright cover both sections, navigation, empty
states, EN/RU, responsive overflow and Axe accessibility.

P4.5 does not add Wishlist or Activity rendering, collector directories/search, followers,
reactions, featured items, recommendation ranking, private-photo publication or a global Item
browser. P4.6 owns comprehensive privacy-control UX; P4.7 owns the final privacy/security audit.
