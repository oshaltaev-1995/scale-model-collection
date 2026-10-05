# X3a — Collector-facing Catalogue Browse & Detail

**Closed:** 2026-10-05

**Schema head:** `20261005_0044` (unchanged)

**Prerequisite:** [X2 Public Exchange Projections](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md)

## 1. Closed boundary

X3a adds the authenticated collector-facing Catalogue workspace that X2 reconciliation proved was
missing. It uses the existing Catalogue read API and adds no backend route, persistence, migration,
search policy, or infrastructure dependency.

The Angular routes are:

- authenticated `/catalogue` for browse, search, filters, and server pagination;
- authenticated `/catalogue/items/:catalogueItemId` for one reference record and its provenance.

The Catalogue is presented as the shared OMA VERSTAS reference library, not a shop, marketplace,
sale listing, physical holding, or exchange-offer surface. X3a contains no Exchange count, badge,
list, proposal control, discovery result, message CTA, Wishlist matching, or activation gate.

## 2. Browse contract

The browse page uses only the existing authenticated API:

- `GET /api/v1/catalogue/items` with `q`, manufacturer, Series, scale, page, and page size;
- `GET /api/v1/catalogue/manufacturers`;
- `GET /api/v1/catalogue/series`, scoped by manufacturer when selected;
- `GET /api/v1/catalogue/scales`.

Search/filter/page state is URL-backed. Every change results in server-side filtering and
pagination; the browser does not claim to filter the full corpus locally. A superseded request is
unsubscribed and guarded by a generation token, so a late response cannot replace newer results.
Cards show the approved `primary_image` projection or an explicit no-approved-image state. No
personal Item media is queried or used as fallback.

## 3. Detail and identity semantics

The detail page reads the existing CatalogueItem DTO and progressive provenance projection. It
shows the approved reference identity, primary Catalogue image, factual fields, aliases, and a
collapsed per-fact source disclosure. External source links use a new browsing context with
`noopener noreferrer`. Provenance failure is isolated from the primary record and can be retried.

The existing detail DTO exposes `merged_into_id`. When a retired record supplies that explicit
canonical pointer, the client replaces the URL with the survivor route and reads the survivor; it
does not infer identity, follow hidden heuristics, or retain a tombstone as the active record. A
physical Item's Catalogue reference now links to this canonical detail surface. The existing
reviewed correction workflow remains the only correction CTA.

## 4. Frontend architecture and privacy

`CatalogueService` is the single typed client for Catalogue item, provenance, manufacturer,
Series, and scale reads. Existing Item, contribution, and media-submission consumers now use that
service instead of duplicating the Catalogue read methods inside `CollectionService`.

All displayed fields are already-authorized Catalogue projections. The workspace does not expose
User, Collection, personal Item, acquisition, valuation, notes, storage keys, personal media,
Exchange, Wishlist, or messaging data. Both routes reuse the existing authenticated guard.

## 5. Language, accessibility, and responsive behavior

Every new visible system string has an explicit EN source and RU translation. Browse and detail
use semantic headings, labelled controls, live loading/result state, keyboard-operable cards and
pagination, accessible empty/error states, meaningful approved-image alternative text, and
progressive native `details` disclosures for source evidence.

Automated acceptance covers 320, 390, 768, 1440, and 1920 px without document overflow, EN and RU
routes, serious/critical Axe findings, browse/filter/detail flow, URL pagination state, merged
canonical adoption, missing imagery, provenance disclosure, and the Item-to-Catalogue link.

## 6. Verification boundary and next package

X3a verification includes focused and full Angular unit tests, lint, formatting, i18n parity,
localized production builds, and the isolated Catalogue Playwright/Axe suite. It deliberately
does not exercise or alter normal development data.

X3a stops here. **X3b — Exchange UI** remains a separately reviewed package and must not begin
automatically.
