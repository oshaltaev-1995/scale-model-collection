# R3 Personal Collection Contracts

**Discovery date:** 2026-10-29

**Status:** R3A source-verified contract and implementation plan; cumulative R3B independently
accepted at `57fda5ac552df68854d4a9d5d69e7469307451e4`; cumulative R3C independently accepted at
`6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`; original R3D `NEEDS FIX` remains historical and
cumulative R3D/R3D.1 is independently accepted at
`4596932b3ee4483db8797cfaa986fe3ad842058b`; cumulative R3E/R3E.1 is independently accepted at
`6b860f64352ee2275270a75b873939e93bb1e7b7`; original R3F local `PASS` plus independent
`NEEDS FIX` remains historical; corrected R3F/R3F.1 and the cumulative planned functional R3 scope
are independently accepted at `a413214f18c47896f735bf104e9297cb99889d2d`

**Baseline:** `codex/renovation-r2d2d3` at
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## 1. Purpose, authority and evidence labels

R3A reconciled the approved PRD-04, PRD-18 and PRD-19 directions with the personal-collection
application at the baseline. R3B subsequently implemented only the separately authorized
owner-image vertical slice recorded below; R3B.1 corrects independently found continuity/recovery
defects and applies the Owner's simplified collector-image presentation. R3B.2 separates the
logical image retry allowance from changing signed transports, preserves required replacement state
through media polls and completes active-attempt upload accounting. R3B.3 keeps that allowance
shared while isolating Home's visible failure state by Recent/Search occurrence, generation and
transport. Independent acceptance closed cumulative R3B at `57fda5a...`. R3C subsequently
implemented the separately authorized physical-item/photo workspace continuity slice described in
section 8. Independent review then required R3C.1 to preserve drafts through unrelated mutations,
fence local A/B async state, make return snapshots immutable and retain exact deletion truth after
a refresh failure. Independent review accepted those corrections but required R3C.2 to add the
missing editor-identity gallery boundary and separate explicit Collection navigation from
return-to-origin. Cumulative R3C was then independently accepted at `6dfd3a2...`. R3D implemented
the one-Collection Navigator, R3D.1 closed its independently found corrections, and cumulative
R3D/R3D.1 was accepted at `4596932b...`. R3E separately implements selected-owned browsing in
sections 7–8. Independent review then required R3E.1 to preserve rejected scope through every
control/async continuation and restore inactive-category read compatibility; cumulative R3E was
accepted at `6b860f6...`. R3F implements selected-owned Analytics as recorded below. Independent
review retained its backend/report evidence but required R3F.1 to preserve independent settings
and scope drafts, keep confirmed scope truthful without choice metadata and guard an incomplete
second label lookup. Independent review subsequently accepted R3F.1 and the cumulative planned
functional R3 scope at `a413214f...`. That closes R3's approved functional repository scope, not
R6 presentation/accessibility, native-device, release-candidate or production acceptance. Later
work still requires separate authorization.

The following labels are used throughout:

- **implemented** — source and an existing test demonstrate the behavior at the baseline;
- **partial** — a usable subset exists but does not meet the approved cross-surface contract;
- **missing** — the inspected route/API/domain does not provide the behavior;
- **unclear / decision needed** — current facts do not settle a material product or financial
  policy;
- **approved target** — already approved by PRD-04, PRD-18, PRD-19 or an authoritative existing
  invariant;
- **proposed** — R3A's recommended implementation shape, not an Owner-approved runtime decision.

No runtime observation was needed. Findings below are source-verified against the exact baseline;
the named existing tests were inspected, not rerun by R3A.

## 2. Invariants that R3 must preserve

1. One `CollectionItem` is one physical collectible and one ownership episode. Two identical
   models remain two separate items and are never deduplicated by Catalogue identity or descriptive
   fields.
2. A user may own multiple server Collections and has exactly one default Collection. Quick Add,
   import and Wishlist conversion retain their existing explicit/default target rules.
3. `catalogue_item_id` is optional, removable and non-authoritative over personal facts. A complete
   standalone item has no Catalogue dependency.
4. Lifecycle, holding role, archive, deletion, acquisition, packaging, valuation and timeline
   authority remain as documented in `PRODUCT.md` and `DOMAIN_MODEL.md`. R3 does not absorb the R4
   mistaken-entry/lifecycle decision.
5. Amount and currency are one value. Different currencies are never summed or ordered as though
   directly comparable without an approved conversion source.
6. Personal media, seller/source, financial values, Tags, characteristics and `private_notes` stay
   owner-private. PRD-04 does not authorize public personal photos.
7. Server collections and `/collections/local` are separate data sources. Portable ZIP is the
   explicit transfer boundary; R3 creates no synchronization or identity-merge service.

## 3. Current-state capability matrix

| User capability                                       | Current route / component / API / domain source                                                                                                                                                                          | Existing evidence                                                                                                   | State at baseline                                                        | Remaining R3 work                                                                                                                                                                                                                                           |
| ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Multiple server Collections and one default           | `/collections`; `CollectionsPage`; `GET/POST/PATCH /api/v1/collections`; selected-owned `/search/items`; default/archive/restore/delete commands; `Collection`, `User.default_collection_id`                                 | default/archive tests; R3E PostgreSQL/Router/real-browser scope tests                                                 | **implemented including R3E browse scope**                               | Preserve exact mutation targets, default invariant, all-or-nothing ownership and archived-history access. Analytics uses its separate private aggregate contract.                                                                                              |
| Create one physical item, including identical models  | Quick Add on `/collections`; `POST /collections/{id}/items`; `CollectionItem`                                                                                                                                            | `test_minimal_and_rich_items_role_dates_packaging_acquisition_and_filters`; Quick Add component tests               | **implemented**                                                          | Keep name + target as the only required creation inputs. Do not add Catalogue or taxonomy gates.                                                                                                                                                            |
| Item detail and ordinary edit/save                    | `/items/:itemId`; `ItemPage`; `GET/PATCH /api/v1/items/{id}`                                                                                                                                                             | Item page View/Edit/save/cancel/error tests; collection-item integration tests; R3C route/dirty/return regressions  | **implemented for R3C scope**                                            | R3C adds route-driven identity, exact async fencing, edit/error focus, section baselines, dirty navigation and bounded list return while preserving specialist saves. Broader visual-system work remains R6.                                                |
| Optional Catalogue link and standalone item           | Item Catalogue reference card; `PUT /items/{id}/catalogue-link`; nullable `CollectionItem.catalogue_item_id`                                                                                                             | Item-page link/unlink/suggestion tests; owner/tenant API tests; real merge rewires links to the survivor            | **implemented**                                                          | Image resolution must tolerate unlinked items, link/unlink/relink, publication changes and merge cutover without copying Catalogue facts or bytes.                                                                                                          |
| Holding role, lifecycle, valuation and history        | Item actions and timeline; explicit holding/disposition/archive/restore/delete/valuation/custom-event APIs                                                                                                               | `test_collections_items.py`; item timeline/action tests                                                             | **implemented**                                                          | Preserve semantics and history. Workspace hierarchy may improve, but R3 must not change the R4 deletion conflict or valuation authority.                                                                                                                    |
| Private photo upload and processing                   | Item photo manager; upload intent -> object upload -> finalize -> worker; `Media` and `MediaDerivative`                                                                                                                  | `test_private_upload_processing_gallery_tenant_and_delete`; real S3/worker tests; item upload/poll/error tests      | **implemented**                                                          | Reuse the quarantined pipeline, retry rules, grants and ten-photo limit. No new media store.                                                                                                                                                                |
| Private ordering, primary, replacement and deletion   | `POST /items/{id}/media/reorder`; `POST /media/{id}/primary`; `DELETE /media/{id}`                                                                                                                                       | Private-media integration; item primary/reorder/delete/focus tests; R3C local parity and real browser paths         | **implemented for R3C server/local scope**                               | Server and local workspaces expose distinct keyboard primary/order/delete actions. Local metadata commands are item-scoped and atomic; primary deletion promotes deterministically and Portable ZIP v1.3 restores the choice/order.                         |
| Personal-photo-first display                          | `ItemPage.selectedMedia`; illustration-only `catalogueHeroImage` fallback                                                                                                                                                | Item tests for personal priority, prototype fallback, load error and URL recovery                                   | **partial**                                                              | Detail supports ready private media before a Catalogue `prototype_illustration`, but excludes Catalogue photographs. Lists/search have no Catalogue fallback. Processing currently hides the fallback; delivery and source state are not a shared contract. |
| Acquisition, historical date, seller/source and money | Separate item acquisition section; `GET/PUT /items/{id}/acquisition`; `Acquisition`; shared R3D/R3E private-list predicates/sorts                                                                                        | rich-item tests; R3D truth table; R3E selected/all parity and 10k query plans                                        | **implemented for one/several/all browse**                               | Browse and Analytics keep dates, unknown values, zero/missing price and currency identity truthful; Analytics spending remains purchase-only.                                                                                                                |
| Packaging history                                     | Item progressive disclosure; list/create/correct/void APIs; `PackagingRecord`                                                                                                                                            | Collection integration and item packaging correction/void tests                                                     | **implemented**                                                          | Keep append/correct/void behavior and progressive disclosure. Not a Navigator field in approved PRD-19.                                                                                                                                                     |
| Tags, local categories and characteristics            | Item edit sections; Tag APIs; collection-scoped category/definition/value APIs                                                                                                                                           | Tag/filter/component tests and collection integration                                                               | **implemented**                                                          | Preserve Tag owner scope and category/characteristic Collection scope in multi-Collection results and Analytics.                                                                                                                                            |
| Description versus private notes                      | Distinct `CollectionItem` fields and inputs                                                                                                                                                                              | Item save tests; import/export contracts; safe public DTO tests                                                     | **implemented**                                                          | Keep separate labels and persistence. Explicit public/share projections may allowlist `description`; they never include `private_notes`.                                                                                                                    |
| One-Collection browse filters/sorts/paging            | `/collections`; `GET /collections/{id}/items`; existing dimensions plus R3D exact/date/seller/price/presence filters, new sorts and canonical URL state                                                                 | R3D PostgreSQL truth table, Router/component tests, fixed-query 10k evidence and real browser                        | **implemented for R3D single scope**                                     | URL is the applied query; advanced drafts apply explicitly, chips/Clear/Refresh/Back/Forward/item return are coherent and legacy return keys remain compatible. Several/all-owned browsing remains R3E.                                                      |
| Combined personal Navigator                           | `GET /api/v1/search/items`; shared `personal_item_query`; `CollectionService.listScopedItems`; `/collections`                                                                                                            | R3E owner/foreign/Guest PostgreSQL tests, Router/DOM tests, 10k plans and real browser                                | **implemented for R3E browse**                                           | Legacy no-scope search stays compatible; selected/all use the full R3D filter set and set-wise image/category enrichment. Analytics remains a separate aggregate endpoint.                                                                                     |
| Analytics                                             | `/analytics`; `GET /api/v1/analytics/summary`; canonical aggregate queries                                                                                                                                               | canonical plus R3F selected-scope PostgreSQL, Router/DOM, 10k and real-browser tests                                | **implemented** for All, one or selected owned Collections              | R3F preserves currency/category/lifecycle/valuation rules, adds explicit Wishlist target semantics and makes applied scope/period/valuation URL-durable.                                                                                                    |
| Public and bearer-share personal metadata             | `/u/...` and `/s/{token}`; dedicated `SafeCollectionItemProjection`                                                                                                                                                      | public-view and share-link integration tests                                                                        | **implemented safe boundary**                                            | Continue to exclude personal `Media`, money, seller/source, private notes, Tags and characteristics. Public/shared images remain eligible Catalogue projections only.                                                                                       |
| Device-local and native local workspace               | `/collections/local`; `LocalCollectionService`; IndexedDB plus OPFS/ArrayBuffer; Tauri uses the same local Angular route                                                                                                 | local service/page/E2E tests; R3C primary/order/round-trip/offline evidence; inherited native architecture evidence | **photo parity implemented; deliberately separate**                      | R3C completes safe persisted primary/order/delete and Portable ZIP v1.3 parity. The local data model/filters remain narrower; there is no Catalogue publication authority or sync, by design.                                                               |
| Import, export and restore                            | Server tabular import into one target; server export `all` or one Collection; portable restore creates new IDs/Collections; local ZIP import/export                                                                      | import/export integration and portable unit/local tests                                                             | **implemented boundaries**                                               | Navigator/scope must not silently change import targets or transfer semantics. Selected-subset export is not implemented and is outside R3 unless separately approved.                                                                                      |

### Important source-level findings

- `GET /collections/{id}/items` and `GET /search/items` join only a ready personal primary
  `Media`; neither returns a Catalogue fallback or a truthful source discriminator.
- Both list paths issue short-lived private grants after the page query. The implementation is page
  bounded but grant creation is per returned row; a single storage error currently fails the whole
  response.
- `ItemPage.catalogueHeroImage` deliberately waits for a successful private-media response and
  refuses fallback on a media-load error, which correctly preserves the distinction between
  absence and failure. It accepts only `prototype_illustration`, although the approved contract
  also includes `photograph`.
- The public/share projector already uses the authoritative eligible Catalogue-image resolver and
  never joins personal `Media`. R3 should reuse its publication policy, not its public route or DTO.
- Server media enforces one ready active primary when set and promotes a deterministic remaining
  ready photo when deleting the primary. A display resolver must still tolerate legacy/race data
  with ready images and no valid primary without performing a read-time mutation.
- R3D adds optional private `CollectionItem.issue_number` instead of depending on the Catalogue
  link. It retains leading zeroes/alphanumeric labels, has no inferred backfill or uniqueness rule
  and remains independent from model/article/Catalogue issue numbers.

## 4. Personal-image resolution contract

### 4.1 Approved source priority

Authenticated owner surfaces resolve an image in this order:

1. valid ready personal primary photo;
2. otherwise the first ready, active personal photo ordered by `sort_order`, `created_at`, then ID;
3. otherwise an eligible currently published Catalogue `photograph` or
   `prototype_illustration` for the linked canonical item;
4. otherwise the OMA placeholder.

The second step is a defensive display fallback, not an implicit primary mutation. Catalogue
content is labelled **Catalogue photograph** or **Prototype illustration**; it is never described as
a photo of the user's physical object. No Catalogue bytes or rights are copied into personal
storage.

Selection truth and delivery truth are separate. A known personal source whose grant/derivative
cannot be delivered is **personal image unavailable**, not “no personal photo”; Catalogue fallback
must not silently replace it. The same rule applies to a known Catalogue image whose delivery
fails: retain truthful unavailable state and a retry path rather than claiming no image exists.

### 4.2 Behavior matrix

| Situation                                                              | Baseline behavior                                              | Approved R3 behavior                                                                                                                                                                       |
| ---------------------------------------------------------------------- | -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| No personal media; no Catalogue link                                   | Detail/list placeholder                                        | Placeholder everywhere.                                                                                                                                                                    |
| No personal media; eligible linked Catalogue illustration              | Detail uses labelled prototype illustration; lists omit it     | Use the labelled Catalogue fallback on owner list/card/detail.                                                                                                                             |
| No personal media; eligible linked Catalogue photograph                | Detail and lists omit it                                       | Use the labelled Catalogue photograph on owner list/card/detail.                                                                                                                           |
| First upload pending/processing                                        | Detail shows processing instead of Catalogue fallback          | Keep any eligible Catalogue/placeholder image visible and show a separate processing state; switch only when a ready private image exists.                                                 |
| First upload fails                                                     | Failed row is manageable; fallback may reappear on detail      | Keep Catalogue/placeholder display plus a visible failed-upload recovery state. A failed row is not a usable photo.                                                                        |
| First photo becomes ready                                              | Personal image wins on detail; list uses it when primary       | Personal image wins on every owner surface after authoritative refresh.                                                                                                                    |
| Several ready photos with valid primary                                | Primary wins; gallery retains order                            | Primary is card/hero; gallery order is deterministic and user-managed.                                                                                                                     |
| Ready photos but no valid primary                                      | Detail chooses first ready; list can show no image             | Choose first ordered ready photo defensively on every owner surface; do not mutate on read.                                                                                                |
| Delete non-primary                                                     | Primary remains                                                | No display-source change; remove only that gallery member.                                                                                                                                 |
| Delete primary with another ready photo                                | Server promotes first ordered ready image                      | Promoted ready image wins after the mutation response/refresh; retain focus near the changed card.                                                                                         |
| Delete last ready personal photo                                       | Detail can restore illustration fallback                       | Restore any eligible Catalogue photograph/illustration automatically on all owner surfaces; otherwise placeholder.                                                                         |
| Private media list/grant authorization or storage request fails        | Detail shows scoped retry; list may fail as a whole            | Do not infer absence and do not show Catalogue as if selected. Keep item text readable, show personal-image unavailable/retry, and isolate one image failure from unrelated rows.          |
| Signed private URL expires or image load fails                         | Detail retries one exact media grant, then shows unavailable   | Refresh the exact grant once under owner authorization; on failure keep personal-unavailable state, no retry loop and no silent Catalogue substitution.                                    |
| Ready private row lacks the requested derivative                       | Detail shows photo unavailable                                 | Treat as personal-unavailable and expose recovery/manage action; do not reinterpret it as no photo.                                                                                        |
| Link / unlink / relink                                                 | Detail reloads one Catalogue reference; lists have no fallback | Re-resolve on authoritative mutation response. Unlink removes fallback; relink uses only the new canonical item.                                                                           |
| Catalogue image is replaced                                            | Public projector changes eligible media                        | Next owner resolution uses the same current eligible media; no personal record is rewritten.                                                                                               |
| Catalogue image is unpublished, revoked, stale or otherwise ineligible | Public projector suppresses it                                 | Suppress fallback everywhere; use placeholder only when no personal source exists.                                                                                                         |
| Catalogue duplicate is merged                                          | Merge rewires personal links to survivor                       | Resolve the survivor after commit/refresh; never continue using duplicate publication authority. A defensive legacy tombstone link fails closed rather than traversing an unbounded chain. |
| Another account guesses item/media IDs                                 | Owner APIs return non-disclosing denial                        | No display metadata, grant or private bytes cross accounts.                                                                                                                                |
| Public profile or ShareLink view                                       | Uses only approved Catalogue projection                        | Unchanged: personal photos never appear. PRD-04 is owner-display policy, not public-personal-media consent.                                                                                |
| Local browser/native on-device item with local photos                  | First ordered local photo is shown                             | Local ready photo remains first. Primary/order parity may be improved in the photo-workspace package.                                                                                      |
| Local/native on-device item with no photo                              | Placeholder, even if an imported Catalogue snapshot exists     | Keep placeholder while offline/local. A snapshot cannot prove current publication eligibility. Account mode opened in the system browser follows the server contract.                      |

### 4.3 Resolver placement and DTO boundary

**Implemented in R3B:** one owner-private, set-wise display-image resolver now serves the existing
Collection page, all-Collection personal search and item-detail read model. It reuses the
authoritative Catalogue publication projector for linked candidates rather than duplicating those
predicates in Angular.

The additive owner DTO keeps source/delivery and private processing as independent axes:

```text
display_image:
  source                personal | catalogue
  content_kind          personal_photo | photograph | prototype_illustration
  media_id
  url
  url_expires_at
  media_type
  width
  height
  alt_text
  public_attribution    Catalogue only, nullable

display_delivery_state  ready | unavailable | none
personal_media_state    none | processing | failed | ready
personal_media_summary  independent ready/processing/failed counts
```

This prevents the frontend from guessing source from a URL or treating a delivery failure as
absence. `public_attribution` remains only the already allowlisted Catalogue attribution and is
rendered only when the exact media records `attribution_required=true`. Research/reference URLs,
generation prompts/notes, rights evidence and review workflow stay administrative and are not part
of the owner image DTO. Storage keys, originals and private operational data are never returned.

R3B.1's presentation rule is deliberately quieter than R3B's initial universal source captions:
Collection/Home/search cards show the image without repeated “Your photo / Catalogue photograph /
Catalogue illustration” text. Item detail uses **From Catalogue / Из каталога** plus an accessible
optional explanation that this is a shared model reference rather than the collector's physical
item. An explicit required public credit remains visible beside the displayed image and is never
hidden inside that disclosure.

For a list page, PostgreSQL must select/paginate items first, then batch-load/rank personal media,
linked Catalogue context and eligible publication state for only that page. SQL query count must be
constant with page size; no per-item SQL, full-Collection scan or browser-side Catalogue fetch is
allowed. Page size remains bounded (recommended maximum 50 for the combined Navigator). Grant or
protected-proxy work is bounded to the chosen visible images. One failed image delivery must not
make unrelated item metadata unreadable.

R3B required no schema change or cache. Each read observes current primary/order/link/publication
state. Upload completion, primary/order/delete, link/relink and Catalogue mutation responses trigger
a focused reload. Expired URL recovery asks once for a new exact authorized delivery reference per
logical item/link/source/media load episode; changing only URL/expiry does not reset that allowance.
Exact transport identity still fences stale callbacks. There is no background copy or durable
fallback URL.

## 5. Physical-item workspace UX map

This is a textual interaction contract, not a visual redesign.

### 5.1 Everyday path

1. **Collection Navigator:** search, Collection scope and sort are the first controls. Advanced
   filters are closed by default; applied conditions remain visible as removable chips.
2. **Quick Add:** Collection and name create a private physical item. Optional Catalogue link and
   all specialist metadata remain optional.
3. **View item:** the first screen shows the resolved image, item name, key facts, Collection and
   lifecycle/holding context. **Edit item** is the primary content action; **Add/manage photos** is
   available without first entering the database-like form.
4. **Edit:** focus moves to the editor heading or first relevant field. Identity and ordinary facts
   remain primary. Description/private notes, acquisition, packaging, Tags/category,
   characteristics and history use clear progressive disclosures without deleting fields or
   merging their authoritative save operations.
5. **Save/recovery:** each save reports what was saved. Validation moves focus to the first invalid
   control. A server error preserves the draft and offers retry. Successful overview save may keep
   the editor open, but must not imply that separately saved acquisition/packaging/Tags/characteristic
   drafts were committed.
6. **Return:** a list-originated item carries a safe internal return context. Back, explicit return,
   refresh and browser Back/Forward reconstruct scope, filters, sort, page, scroll and focused card.
   A direct item URL falls back to the default Navigator state.

### 5.2 Navigation and dirty-state rules

- The item component must react to item-route identity changes rather than reading only
  `route.snapshot`; late responses and media polling from an old item cannot populate a new item.
- Any dirty overview or specialist draft is explicit. Internal route change and browser refresh use
  the established accessible confirmation pattern; Cancel restores the last authoritative data.
- A confirmation is not needed when no draft differs or after a successful authoritative save.
- Item links may carry only a validated internal `/collections` return URL/state. No arbitrary
  external redirect is accepted.
- On return, focus is restored to the originating item card when it still exists. If filters no
  longer match after a real mutation, the page shows the truthful refreshed result and a stable
  heading, not a phantom card.
- Photo viewer, photo-management dialog and progressive disclosures retain keyboard operation,
  Escape close and trigger-focus restoration.

### 5.3 R3 versus R6

R3 owns item-specific task hierarchy, image resolution, Add/manage-photo discoverability, editor
entry focus, dirty navigation, list/item return state, field grouping and the 1/2/10-photo behavior
on changed personal surfaces. R6 retains shared shell/sidebar contrast (`R2-UI-002`), broad
typography/spacing/token rebalance, global component proportions (`R2-UI-001`/`003`) and the wider
cross-browser accessibility sweep. If R3 changes `PhotoViewer`, it must verify its own focus and
Safari-relevant behavior; a general viewer redesign remains R6.

## 6. PRD-19 Collection Navigator contract

### 6.1 Existing behavior to retain

- full-text-like owner-private substring search over useful personal fields, including private
  notes;
- exact trimmed case-insensitive filters for manufacturer, prototype brand, series, scale and
  vehicle type;
- condition, collection-local category and AND-semantics private Tag filters;
- current/former/archive/deleted, lifecycle, holding role, disposition and valuation-presence
  dimensions where currently available;
- name, creation time, manufacturer, natural model number and production-date sorts;
- nulls last and stable item-ID tie-breaking;
- server pagination and request-generation fencing.

### 6.2 Approved and implemented R3D query semantics

| Dimension                              | Final field/query semantics                                                                                                                  | Unknown and ordering behavior                                                                                                                                                                                 |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Acquisition date range/year            | `acquired_from`, `acquired_to`; year UI expands to Jan 1/Dec 31. A recorded historical interval matches when it overlaps the query interval. | Absent and `precision=unknown` do not match a date range; expose `acquisition_date_state` with `known`, `unknown` and `missing`. Sort uses `date_start`, then `date_end`, then item ID; unknown/missing last. |
| Scale-model production date range/year | `produced_from`, `produced_to`, using the same interval-overlap rule on `CollectionItem.production_*`.                                       | Keep separate from `created_at`, acquisition date and prototype-vehicle year. Expose `production_date_state`; preserve current production-date sort.                                                          |
| Exact model number                     | `model_number_exact`; trimmed, case-insensitive exact comparison, never `%term%`.                                                            | `A2` does not match `A20`. Current natural sort remains prefix -> numeric portion -> suffix -> normalized text -> item ID, null/blank last.                                                                   |
| Magazine issue                         | `issue_number_exact`, combined optionally with exact `series`.                                                                               | R3D adds the approved nullable private field. Standalone items work; article/model/Catalogue issue is never substituted and leading zeroes remain meaningful.                                                   |
| Seller                                 | exact trimmed case-insensitive `seller`, plus `seller_state` with `present` or `missing`; retain free-text primary search independently.     | Do not rewrite recorded spelling. Seller sort uses trimmed case-insensitive value with blank/null last and item ID tie.                                                                                       |
| Acquisition price                      | `price_min`, `price_max`, `price_currency`, plus `price_state` with `present` or `missing`. Zero is present.                                 | A numeric range or price sort requires one explicit currency; records in other currencies and missing values do not participate. No FX conversion.                                                            |
| Acquisition record                     | `acquisition_state` with `present` or `missing`, independent of date/seller/price presence.                                                  | A gift/exchange/other record may exist without a price; absence is not zero.                                                                                                                                  |
| New sorts                              | `acquisition_date`, `acquisition_price`, `seller`, with `asc` or `desc`.                                                                     | Date/seller nulls last. Price sort requires currency and compares decimal values only within that currency. Stable item ID tie.                                                                               |

`approximate` and `range` dates retain their stored boundaries/display text. Overlap is the least
surprising filter: a year-precision or broad range is included when it can intersect the requested
period, rather than pretending to be an exact day. The UI displays precision; it does not silently
upgrade it.

Prototype-vehicle year is not a current standard `CollectionItem` field and must not be inferred
from `production_date`. Article number, model number and issue number are distinct. General search
may still find article/model text, while each exact filter uses its own column.

### 6.3 Approved acquisition-price policy

PRD-19 says both acquisition price and purchase-price sort. Current `Acquisition.price` can exist
with any acquisition type, while Analytics counts spending only for `purchase`.

R3D newly approves the label **Acquisition price / Цена приобретения** and applies range/sort to
recorded `Acquisition.price` for every acquisition type. Range or sort always requires one explicit
currency; zero is present and null is missing. No FX or automatic currency selection is performed.
Analytics retains its existing purchase-only spending rule and valuation/packaging money is not
substituted.

### 6.4 URL and interaction contract

The URL is the applied state. Draft advanced controls do not issue requests until **Apply**.
Applied scope, query, view, sort, direction, filters, page and display mode are encoded with stable
allowlisted keys. Active chips expose every non-default condition and remove one condition at a
time. **Clear** resets filters/search/sort/view to documented defaults inside the current applied
scope. Apply/Clear reset to page 1; Back/Forward replays URL state without an extra stale request.
A browser reload restores
the already-applied URL state, including its page, and an item return uses that same state. R3D's
explicit **Refresh results** command intentionally resets to page 1.

Invalid combinations receive bounded `422` errors server-side and a field-level UI explanation.
Examples include price range without currency, `from > to`, scope IDs with `scope=all`, an empty
selected scope and unsupported sort/filter pairs. The browser never fetches all items to filter,
sort, count or paginate.

## 7. One, several or all owned server Collections

### 7.1 Implemented R3E browse API extension

R3E evolves the existing owner-private `GET /api/v1/search/items` projection into the canonical
combined Navigator instead of creating a second collection system. Current parameters remain
compatible, while the endpoint also accepts the rich R3D filters/sorts and:

```text
scope=all | selected
collection_id=<uuid>       repeated for selected scope
page>=1
page_size<=50
```

A one-Collection view is `scope=selected` with one ID. The current `/collections/{id}/items`
endpoint can remain compatible while the page migrates; it should not become a second divergent
filter implementation indefinitely.

- `scope=all` accepts no IDs and includes the owner's server Collections under the selected item
  view/lifecycle rules. Archived Collection membership does not erase owner history.
- `scope=selected` requires `1..50` unique IDs. Raw repeated values are separately capped at `100`
  before normalization, so duplicate flooding cannot bypass a bound.
- Validate all IDs in one owner-qualified query before item access. A malformed ID is `422`; any
  missing/foreign ID rejects the whole scope with the normal non-disclosing `404`. Never return a
  partial mixed-owner result.
- Normalize duplicate input IDs once. API and canonical URL identity sort UUIDs; UI labels use the
  owner's Collection name ordering.
- Default Collection-page scope remains the actual active default Collection. “All Collections” is
  an explicit choice, not a fallback for a broken default invariant.
- A requested malformed, contradictory, oversized, empty or unavailable scope remains invalid
  until explicit valid chooser Apply or real valid navigation. It cannot broaden to All/default/
  previous scope through Retry, Refresh, Clear, filters, sorting, paging or late Collection/
  metadata/item work. Omitted scope alone retains the compatible default-Collection entry.
- Scope validity and every dependent async continuation share the complete navigation and
  component-lifetime boundary. Obsolete success, error and finalizer paths cannot write state/URL
  or start another request. A valid scope's transient network error retains ordinary Retry.
- Page ordering is the requested sort plus item UUID. Each physical item appears once by its own
  ID. Two items linked to the same Catalogue UUID remain two results.
- Existing page/total semantics remain offset-based. It is a live view:
  concurrent mutations can move membership between pages. Browser reload restores the applied URL
  page; a future explicit **Refresh results** action may reset to page 1. No snapshot claim is made.

### 7.2 Implemented R3F Analytics API extension

R3F extends the existing endpoint rather than creating a new aggregate store:

```text
GET /api/v1/analytics/summary
scope=all | collection | selected
collection_id=<uuid>       one for collection; repeated for selected
```

`all` and `collection` remain backward compatible. `selected` requires all-or-nothing
ownership validation and bound as browse. Every aggregate applies `CollectionItem.collection_id IN
(...)` in PostgreSQL; it does not fetch item rows into Python.

- Counts deduplicate only by `CollectionItem.id`; distinct physical items never collapse through
  Catalogue linkage.
- Lifecycle/archive/deletion, curated/duplicate and current valuation rules remain unchanged.
- Money remains grouped by currency. No total or sort compares RUB, EUR and other currencies.
- Category rows already include Collection ID/name and remain separate even when labels match.
- Wishlist for `all` retains the existing whole-user nondeleted scope; legacy `collection` matches
  its explicit target; `selected` counts active/high-priority/fulfilled/dismissed rows only when
  their explicit target is in the selected set. Untargeted rows remain only in `all`. This is the
  approved R3F rule and changes no Wishlist data or workflow.
- Stable Collection selection, period and valuation scope are canonical applied URL state and
  survive Back/Forward/refresh. Draft selection is separate. Invalid/unavailable requested scope
  cannot broaden through Retry, Collection choices or stale report work; explicit valid Apply or
  real valid navigation is required.
- R3F.1 separates the chooser's scope draft from the toolbar period/valuation draft. Opening,
  cancelling, closing or escaping the chooser cannot erase pending settings. Settings-only Apply
  may reuse only the exact normalized applied scope confirmed by the current successful report;
  new/unconfirmed scope still requires valid choice metadata and backend validation.
- Applied selected membership/count comes from the exact request. Matching report/choice metadata
  may enrich names but cannot shrink A+B to A when metadata is missing or stale. Main-page
  validation is visible beside the control that caused it.
- Complete ownership is resolved before labels or metrics. Selected metadata is bounded; All is
  not expanded into an unbounded Collection list. Guest remains `401`, mixed/missing/foreign sets
  return the established non-disclosing `404`, and malformed/contradictory/boundedness failures
  return `422`. If a Collection disappears between ownership and label lookups, the complete
  request returns the same non-disclosing `404` rather than partial labels or an internal error.

### 7.3 Local/native limitation

Selected server Collections apply only to account/server mode. The local workspace may continue to
choose one local Collection and calculate local statistics; it does not send local IDs to server
Analytics. Native account mode opens the HTTPS service in the system browser and follows the server
contract. Combining local and server records or synchronizing them is outside approved R3.

## 8. Bounded implementation sequence

Every package below needs separate authorization and stops after its own evidence/report.

### R3B/R3B.1/R3B.2/R3B.3 — Owner personal-image resolver and corrective continuity slice

**Current state:** cumulative R3B independently accepted at
`57fda5ac552df68854d4a9d5d69e7469307451e4`. R3B.3 tested application code remains
`2a29b22949a45b6704579e7239e193b6c81f45d6`. Production remains `NOT TESTED` and `NOT DEPLOYED`.

- **Outcome:** server Collection cards and item detail use ready personal photo -> eligible
  Catalogue photograph/illustration -> placeholder with truthful source/error state.
- **In:** set-wise owner resolver and additive owner DTO fields for exactly
  `GET /api/v1/collections/{id}/items`, `GET /api/v1/search/items`, and
  `GET /api/v1/items/{id}` plus its existing detail consumer; one-Collection list cards, personal
  search consumers and detail hero; photograph parity; delete-last/link/revoke/replace/merge
  refresh; current UI hierarchy only. Here **owner** means the ordinary authenticated owner of the
  physical `CollectionItem`, not Owner Admin or Catalogue Reviewer.
- **Out:** broad item-editor/navigation redesign, local/native primary and reorder controls,
  Navigator filters, multi-scope, public personal photos, personal `issue_number`, and acquisition/
  purchase price-policy decisions. This describes the R3B boundary; R3D later resolves the personal
  issue and Acquisition-price decisions without expanding R3B.
- **Reuse/change:** reuse private `Media`, derivatives/grants, `approved_primary_rows`, Catalogue
  `primary_image_projections`, current placeholder and PhotoViewer. Replace Angular-only
  illustration guessing with server source metadata.
- **Schema:** none expected. Stop if correctness requires copied bytes or a new publication rule.
- **Acceptance:** no/first/multiple/no-primary/delete-last; processing/failed/request failure;
  expired/missing derivative; link/unlink/relink; photograph/illustration; stale/revoked/replaced;
  real merge; cross-owner denial; public/share sentinel absence; fixed SQL query count at page 1 and
  page 50; RU/EN responsive browser flow.
- **Gate:** focused backend/media/publication tests, Angular list/detail tests, real isolated
  PostgreSQL + object-storage + worker + browser vertical slice, localized optimized build because
  application DTO/template code changes.
- **Observed evidence:** the bounded Collection projection used `8` SELECTs for both 1 and 50
  physical Items; focused/affected backend, full Angular, optimized web/native builds and the real
  PostgreSQL + Garage + worker + browser flow passed. The real flow covered Catalogue fallback,
  ready private replacement, delete-last restoration, failed upload, publication revocation and
  Guest/foreign-owner denial. Public and bearer-share DTOs remain unchanged.
- **R3B.1 correction:** mutation responses preserve the authoritative projection; confirmed source
  deletion cannot revive stale media after a failed refresh; list/Home recovery is request- and
  source-revision-fenced; duplicate Home occurrences share recovery; upload feedback is exact to
  the current media IDs. Collector presentation hides administrative illustration provenance,
  keeps cards quiet and renders only an explicit required public credit.
- **R3B.2 correction:** one automatic allowance is bound to logical item/link/source/media identity
  while exact URL/expiry continues to fence stale callbacks; an unresolved replacement survives
  superseding media polls; files that fail before retaining a media ID remain in the current upload
  outcome; exact fixture cleanup now fails visibly and prevents seed after incomplete deletion.
- **R3B.3 correction:** Home keeps that automatic allowance shared but scopes visible failure to
  the exact Recent/Search occurrence and URL/expiry transport. Generation-fenced callbacks and
  target-local clearing prevent one refreshed section from hiding or reviving the other while
  retaining shared success/failure when both captured occurrences remain current.

### R3C — Physical-item and photo workspace continuity

**Current state:** local repository/package `PASS` on `codex/renovation-r3c`; tested application
code `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`; independent acceptance pending. No server schema
or IndexedDB version changed.

- **Outcome:** creating, viewing, editing and managing 1/2/10 photos is one understandable,
  keyboard-safe path with reliable return and dirty-state behavior.
- **In:** edit-entry focus, error focus, honest section saves, dirty guard, route-driven identity,
  list return/scroll/focus, photo-manager primary/order/delete controls, local persisted
  primary/order parity where safe.
- **Out:** lifecycle/removal policy, broad R6 typography/shell redesign, server/local sync.
- **Reuse/change:** existing ItemPage, photo manager, PhotoViewer, dialog focus and navigation scroll
  utilities. Preserve every field and specialist record behind progressive disclosure.
- **Schema:** server none expected. Local IndexedDB version change should be unnecessary because
  `sortOrder`/`isPrimary` already exist; prove upgrade compatibility before changing schema.
- **Acceptance:** create -> item -> edit -> save/error/retry -> return; unsaved navigation/refresh;
  Back/Forward and delayed old response; 1/2/10 photos, primary/reorder/delete, URL expiry, focus and
  Escape; web/local/native boundaries; RU/EN Light/Dark 1440/768/390/320.
- **Implemented contract:** route/query-driven item episodes fence reads, polls, mutations and
  finalizers; section-specific persisted-field baselines drive accessible Stay/Leave and
  dirty-only `beforeunload`; a 24-hour account-scoped session key restores only bounded existing
  Collection state through `NavigationScrollService`.
- **Local parity:** exact-item atomic primary/order/delete operations normalize legacy metadata
  deterministically, revoke obsolete object URLs and restore existing Portable ZIP v1.3
  `sort_order`/`is_primary` without a new format or store version.
- **Evidence:** `138` focused and `621` full Angular tests, `3` affected backend integration tests,
  one real PostgreSQL/Garage/worker/API/browser path, one real IndexedDB offline path, `3,609` EN
  and `3,609` RU i18n units, optimized web/native builds and eight inspected originals. Production
  is unchanged and `NOT TESTED`.

### R3C.1 — Corrective continuity contract

**Current state:** local repository/package `PASS` on `codex/renovation-r3c1`; tested application
code `04241a42b848666d4e789d584639d5f7e8edc7fd`; independent acceptance pending. No backend,
server schema, IndexedDB version, localization or style changed.

- A response from Catalogue link/unlink, holding-role, lifecycle or reload may update authoritative
  non-draft state but must not replace unsaved overview fields. A save response updates only the
  baseline for the draft version it captured and cannot erase later edits.
- Item and Collection async work is bound to its captured identity/generation. Applicability is
  checked before state, object-URL, feedback, focus, loading and finalizer changes. A completed
  write stays on its original target; only obsolete view effects are discarded.
- A valid saved return context represents the list actually left and wins over a stale originating
  `section` query. A restored list visit immediately receives a fresh immutable UUID snapshot;
  account retention remains bounded to 32 entries and 24 hours.
- After successful private-media DELETE, the exact media ID is immediately absent from cards,
  selection, viewer, grants and actions. A failed list refresh retains error/Retry but cannot
  restore known-deleted state or fabricate promotion/fallback.
- Portable ZIP v1.3 order and primary are independent: `[A, B, C]` may retain `C` as primary
  without reordering it. Original bytes remain unchanged.
- **Evidence:** candidate red `7 failed / 117 passed`; final `136` focused / `632` full Angular,
  real isolated server `1/1`, real IndexedDB/offline `1/1`, lint/format, optimized web/native,
  unchanged i18n `3,609 / 3,609`, sole Alembic `20261029_0067` and one inspected recovery capture.

### R3C.2 — Local photo boundary and explicit-destination correction

**Current state:** local repository/package `PASS` on `codex/renovation-r3c2`; tested application
code `41da37393245fd4a0e1b630b33fd64f98771243c`; independent acceptance pending. No backend,
server schema, IndexedDB version, localization or style changed.

- An actual local editor identity transition A → B invalidates A's displayed gallery, selected
  photo and viewer before B becomes actionable. It releases only URLs owned by the abandoned view,
  shows B-scoped loading, converts current B read failure into error/Retry and ignores obsolete
  failures. Same-item refresh remains a separate episode.
- The Collection-name link is an explicit current destination and carries only the authoritative
  Collection and section. The top Back/Return link alone restores the saved source list. Existing
  immutable snapshots, stale-query protection and safe fallback remain unchanged.
- **Evidence:** required-base red `3 failed / 96 passed`; final `139` focused / `635` full Angular,
  real isolated server `1/1`, two-item IndexedDB/offline `1/1`, lint/format, optimized web/native,
  unchanged i18n `3,609 / 3,609`, sole Alembic `20261029_0067` and one inspected 320 px capture.

### R3D — Single-scope Collection Navigator

- **Current state:** original R3D `NEEDS FIX` remains historical; cumulative R3D/R3D.1 is
  independently accepted at `4596932b3ee4483db8797cfaa986fe3ad842058b`.
- **Outcome:** one Collection has the approved date/exact/seller/price/presence navigation with
  canonical durable URL state, advanced drafts, chips, Clear/Refresh and request fencing.
- **Schema:** sole head `20261030_0068` adds nullable private `CollectionItem.issue_number`; no
  backfill or uniqueness constraint. Server/editor/local/import/export/Portable v1.3 parity is
  implemented and public allowlists remain unchanged.
- **Out:** selected multi-Collection aggregation and Analytics subset.
- **Evidence:** `79` relevant backend tests; `159` focused / `639` full Angular; one real isolated
  browser journey; RU/EN `3,658 / 3,658`; optimized web/native; constant five-query pages and
  measured plans over 10,000 items. Plans did not justify another index.

### R3D.1 — Navigator state/filter/layout correction

- **Current state:** original R3D independent `NEEDS FIX` remains historical; R3D.1 application
  `82ec792dcb6c2683f8122a902ec5e2a888e52318` and evidence harness
  `14cf89a9ae70a628d017d6cabf6652d0b7f14c6f` close it; cumulative acceptance is
  `4596932b3ee4483db8797cfaa986fe3ad842058b`.
- **Canonical precedence:** canonical `collection` and its applied state win over a compatibility
  key. A legacy `collectionId + returnContext` link may restore its valid bounded snapshot.
- **Replay:** target Collection and its category apply atomically. Explicit selector changes clear
  Collection-local category; Back/Forward/item return preserve the route's category.
- **Absence:** `acquisition_state=missing` is compatible with missing date/seller/price facets and
  seller/date ordering. Actual/present details, ranges/currency and price sorting remain conflicts.
- **Presentation:** closed-filter price recovery opens the disclosure, restores the visible applied
  sort and focuses currency; expanded desktop filters span a full second row without overflow.
- **Evidence:** affected Angular `145/145`, full `645/645`, PostgreSQL `14/14 + 2/2`, real browser
  `1/1 + 1/1`, cross-runtime and old-archive Portable evidence, page-size `1/24` and count plan,
  four inspected originals; sole head remains `20261030_0068`.

### R3E — Selected-owned Collection browsing

- **Current state:** local repository/package `PASS` on `codex/renovation-r3e`; independent review
  retained its evidence but marked it `NEEDS FIX`; backend
  `c565940913a68eed9805b633746cfb09b7e8575c`, tested application/browser harness
  `cca2370083dddf2a6c0286bf8a1c3bd2c80b5019`.
- **Outcome:** one, several or all owned server Collections share the same Navigator, filters and
  page-bounded image resolver.
- **In:** repeated normalized ID scope (`50` unique / `100` raw), all-or-nothing ownership,
  Collection-labelled rows, exact Collection-local categories, stable SQL paging, canonical URL,
  bounded return context, draft Apply/Cancel and explicit mutation destination.
- **Out:** Analytics subset and any local/server union.
- **Schema:** none expected; indexes only from measured plans.
- **Evidence:** focused PostgreSQL `3/3`, Angular/Router `70/70`, full Angular `653/653`, real
  isolated browser `1/1`, RU/EN `3,668/3,668`, fixed five/six-query 10k pages, four inspected
  originals, web/native builds and unchanged sole head `20261030_0068`.

### R3E.1 — Scope recovery and inactive-category compatibility

- **Current state:** local repository/package `PASS` on `codex/renovation-r3e1`; tested application
  `e7a424b2ec07923b85252b058aee6e5291e80f90`, browser/evidence harness
  `68508db9fb6d98aded586ae007e09fc91b20a9e6`; independent acceptance pending.
- **Outcome:** invalid/unavailable canonical scope remains authoritative until deliberate valid
  recovery, and all scope-dependent requests share navigation/lifetime fencing. Existing inactive
  category assignments remain readable without weakening assignment commands.
- **In:** blocked fallback serialization/requests, valid chooser recovery, same-signature Back,
  `50`-choice draft feedback, Collection/category/item continuation fencing and exact inactive
  category owner/scope validation.
- **Out:** Navigator redesign, taxonomy changes, Analytics, local/server union and schema changes.
- **Read/write distinction:** inactive category is valid only when it proves an existing exact
  owner/scope read filter. `_active_category` continues to require active status for create or
  changed assignment; unrelated edits may retain an unchanged inactive assignment.
- **Evidence:** red frontend `5 failed / 45 passed` plus one real PostgreSQL failure; final focused
  Angular/Router `77/77`, full Angular `660/660`, focused PostgreSQL `4/4`, real browser `1/1`,
  RU/EN `3,669/3,669`, two inspected changed-state originals, optimized web/native builds and
  unchanged sole/current head `20261030_0068`.

### R3F/R3F.1 — Selected-owned Collection Analytics

- **Current state:** R3F local `PASS` evidence at tested application/browser-harness
  `822cb31a1fb614425a3ac06937f51fca02e848d9` is retained; independent review marked it
  `NEEDS FIX`. Corrected R3F.1 at tested application
  `f0f76708b6eb8e6c2f75e7b90fb296147bdff19c` and browser harness
  `e4c658bd603909eed143d821d340c95a51affd7e` is independently accepted with cumulative R3 at
  `a413214f18c47896f735bf104e9297cb99889d2d`. Production is `NOT TESTED` and `NOT DEPLOYED`.
- **Outcome:** Analytics computes the existing report for an explicit owned subset while keeping
  currencies and category identities truthful.
- **In:** selected scope validation, set-wise aggregate predicates, URL state, Collection labels and
  approved selected-target Wishlist semantics.
- **Out:** FX conversion, new aggregate tables, local/server analytics union and R6 chart redesign.
- **Schema:** none expected.
- **Acceptance:** all/single/selected parity; foreign/mixed/empty scope denial; distinct physical
  items; lifecycle/archive/deletion; current valuations; RUB/EUR/unknown; same category name in two
  Collections; seller/source privacy; bounded representative query plans; RU/EN browser flow.
- **Evidence:** original R3F PostgreSQL `6/6` and inherited 10k aggregate measurements; R3F.1
  backend Analytics/guard `8/8`, Angular `675/675`, focused `24/24`, legacy/new Analytics browser
  `4/4 + 1/1`, RU/EN `3,681/3,681`, two inspected originals and unchanged sole/current Alembic
  head `20261030_0068`.

## 9. Source index used by R3A

The current-state findings were traced through these exact-baseline sources rather than inferred
from roadmap text:

- backend domain and owner APIs: `backend/src/scale_model_collection/models.py`,
  `api/collections.py`, `api/media.py`, `api/analytics.py`, `api/wishlist.py`,
  `api/transfers.py` and `catalogue_merges.py`;
- Catalogue/public privacy boundary: `api/catalogue.py`, `catalogue_media.py`,
  `api/public_collection_views.py` and `api/share_links.py`;
- server Collection UI: `frontend/src/app/collections/collections-page.ts`, its template/spec,
  `item-page.ts`, its template/spec and `frontend/src/app/core/collection.service.ts`;
- Analytics UI/service and local/native boundary: `frontend/src/app/analytics/`,
  `frontend/src/app/core/local-collection.service.ts`, the local Collection page/specs and
  `docs/NATIVE_MACOS_IOS_ARCHITECTURE.md` plus `docs/LOCAL_PORTABILITY_OFFLINE_CHECKPOINT.md`;
- representative existing integration evidence:
  `backend/tests/integration/test_collections_items.py`, `test_private_media.py`,
  `test_analytics.py`, public-view/share-link tests and the corresponding Collection/item/local
  Angular specs.

The listed baseline tests were inspected by R3A rather than executed. R3B later executed its own
focused, affected and real-stack gates; their exact results are recorded in the R3B package and run
report and do not retroactively turn R3A into runtime evidence.

## 10. Decisions and stop boundary

R3D resolves the two decisions previously left open by R3A: optional private personal issue storage
and currency-qualified Acquisition price semantics are Owner-approved and implemented only from
this package forward. This does not retrospectively change the status of the earlier proposal.

Local/server separation, currency grouping, private-media privacy, item identity and Catalogue
publication eligibility remain unchanged. R3 selected-owned browsing and Analytics are functionally
accepted at the repository checkpoint, while R4/R6, a release gate and deployment require separate
authorization. Production remains unchanged and `NOT TESTED`.
