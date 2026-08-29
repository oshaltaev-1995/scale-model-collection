# Phase 7 — Canonical Analytics and Experience Hardening

## 1. Status and Boundary

Phase 7 was implemented and validated on 2026-08-23. It adds tenant-scoped analytics derived directly from canonical records and hardens the responsive collection experience. It does not add an analytics event store, aggregate table, cache, external search engine, or distributed infrastructure.

Phase 8 operations, provider selection, cross-collection item movement, global catalogue, AI, billing, marketplace, and community/social features remain outside this phase.

## 2. Canonical Analytics Contract

`GET /api/v1/analytics/summary` is the versioned, authenticated coarse-grained endpoint used by the Analytics workspace. It accepts only these allowlisted filters:

- `scope=all|collection`;
- `collection_id` only when `scope=collection`;
- `period=year|month`;
- `valuation_scope=curated|duplicates|owned`.

Supplying a foreign collection returns the ordinary non-disclosing not-found response. Ambiguous scope combinations are rejected. Every query carries the authenticated owner boundary and excludes soft-deleted items. The response is assembled from current canonical records; no response data is persisted as an alternative source of truth.

The UI issues one summary request per selected filter state. The endpoint uses a constant number of SQL statements rather than a statement per item. Synthetic tests enforce a maximum of 45 statements for the complete report and separately confirm that collection lists, personal search, Wishlist, and item timeline remain bounded.

## 3. Counting Semantics

The state overview reports:

- `curated`: active, owned items with `holding_role=collection`;
- `duplicates`: active, owned items with `holding_role=duplicate`;
- `sold`, `exchanged`, `gifted`, `lost`, and `disposed`: the corresponding lifecycle state;
- `archived`: every non-deleted item with `archived_at`, independently of lifecycle.

An archived terminal item therefore contributes to both its lifecycle and `archived`. Soft-deleted items contribute to neither. Archive remains orthogonal to lifecycle and holding role. P2.3b adds the `disposed` bucket; both `disposed` and `other` disposition kinds contribute through lifecycle `disposed`, while disposition-type analytics retain their exact kind.

Wishlist analytics are operational counts only: active, high priority, fulfilled, and dismissed. All-collection scope includes the user's Wishlist. Selected-collection scope includes only rows explicitly targeting that collection and identifies that narrower meaning in the API. Maximum desired prices are never counted as spending.

## 4. Acquisition and Disposition Semantics

Acquisition analytics include recorded count, acquisition type, strict period series, seller/source distributions, purchase spending, missing-price count, and records whose date precision is insufficient for the requested series.

Only `acquisition_type=purchase` with both amount and currency contributes to spending. Gifts, exchanges, inheritance, other acquisitions, and Wishlist planning values do not. Seller/source values are trimmed but otherwise retain the collector's exact text; there is no fuzzy grouping or hidden taxonomy.

Disposition analytics use only non-void authoritative `Disposition` records. Type and strict period series remain separate. Only `kind=sale` with both amount and currency contributes to sale proceeds. Exchanges, gifts, losses, and sales without proceeds do not create financial totals.

Every monetary total and series is grouped by its recorded currency. MVP performs no FX conversion and never combines currencies.

## 5. Historical-Date Rules

Strict monthly series include only `exact_day` and `month`. Strict yearly series include `exact_day`, `month`, and `year`. `range`, `approximate`, and `unknown` are excluded from strict time buckets and surfaced through explicit insufficient-date counts or undated monetary totals.

Structured boundaries remain authoritative for grouping. Collector-friendly `display_text` is preserved on the source record and is never parsed to invent precision.

## 6. Composition and Valuation

Composition derives from the item record and reports manufacturer, scale, vehicle type, condition, lifecycle, holding role, collection, and assigned collection category. Blank values are counted as unknown. Text values are trimmed but not case-folded or fuzzily merged.

Category identity includes collection ID and category ID. Categories with matching labels in different collections remain separate. This preserves the existing collection-scoped taxonomy boundary.

Current valuation uses the latest valuation that is neither void nor superseded, independently per physical item and currency. Ordering is valuation date followed by creation time and ID as deterministic tie-breakers. The default scope is currently owned curated items; users may select duplicates-only or all-owned items. Current totals remain separated by currency.

Valuation trends use strict date precision and carry the latest eligible value for each item/currency through the observed series buckets. Current values with approximate, ranged, or unknown dates remain in the current total but are identified outside the trend.

## 7. UI and Experience Hardening

The dedicated lazy-loaded Analytics workspace provides all-collection and selected-collection scope, year/month grouping, and valuation-scope controls. It uses semantic cards, lists, an accessible CSS bar view, and a tabular valuation trend without a charting dependency. Loading, retry, empty, imprecise-date, and missing-money states are explicit. EN and RU translations are complete, controls stack at phone width, tables scroll within their own region, and long collector/category text wraps.

Navigation now exposes the current page with `aria-current`. Collection, Wishlist, transfer, analytics, item, home, and account feature routes are lazy-loaded, reducing the production initial bundle. Item detail distinguishes loading from load failure, offers a safe return path, guards common form submissions against double submission, preserves clear lifecycle/holding/archive actions, and wraps long timeline text.

Shared, explicitly workspace-scoped form/surface CSS was extracted from the item and transfer components. This removed both pre-existing component-style budget warnings without increasing the configured budgets. The localized production build has no bundle, component-style, or missing-translation warning.

## 8. Query Evidence and Indexes

The deterministic synthetic generator creates multiple collections, collection-scoped categories/characteristics, duplicate-looking physical items, all lifecycle/holding/archive combinations, soft-deleted items, acquisitions, packaging, valuations, dispositions, custom history, media metadata, Wishlist rows, multiple currencies, and every historical-date precision. It is private-data independent and supports `SMC_ANALYTICS_SCALE_ITEMS=10000`.

The scale test passed at both 3,000 and 10,000 physical items. It verifies constant statement count for the report and bounded result sizes of 100 collection items, 50 search results, 100 Wishlist rows, and a fixed-query assembled timeline.

Local PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` evidence on the 3,000-item dataset showed:

| Path | Main plan characteristic | Local execution |
|---|---|---:|
| item state overview | index-only scan on owner/analytics index, zero heap fetches | 4.2 ms |
| acquisition yearly series | bounded hash join/aggregate; sequential scan selected because the single synthetic tenant owns most rows | 28.6 ms |
| active disposition grouping | small bounded aggregate; sequential scan correctly cheaper at this cardinality | 1.7 ms |
| current valuation selection | in-memory sort/window with `row_number() <= 1` | 9.7 ms |

These local timings are evidence, not production SLO promises. The planner appropriately chooses sequential scans where the one synthetic owner selects most of a small table.

Migration `20260823_0007` adds only measured access-path indexes:

- item owner/deleted/lifecycle/role/archive overview;
- acquisition owner/precision/date series;
- active disposition owner/type/precision/date history;
- active valuation owner/currency/precision/date/creation history.

No schema object stores an analytics result. Production index changes remain measurement-led.

## 9. Validation Evidence

Phase validation includes:

- backend Ruff format/lint and mypy;
- fresh Alembic upgrade through `20260823_0007`, current-head and drift checks;
- fixture-level analytics correctness and two-user/foreign-identifier isolation;
- void/supersession, deterministic current valuation, separate-currency, imprecise-date, and collection-scoped-category cases;
- 3,000- and 10,000-item synthetic scale runs plus manual `EXPLAIN (ANALYZE, BUFFERS)` review;
- Angular lint, formatting, unit tests, localized production build, and phone Playwright analytics flow;
- full backend/frontend and local Docker checks recorded in the task commit/CI.

## 10. Deferred Work

Phase 8 owns private-beta operational readiness: queue/admin hardening, MFA enforcement for admin, backups/restore evidence, monitoring/runbooks, production capacity measurements, provider-specific deployment, and invite controls. Phase 7 does not select production infrastructure or providers and does not begin Phase 8 automatically.

## 11. Platform P2.12 Completion Addendum

Platform P2.12 reconciles and completes the mature Phase 7 surface without replacing its canonical
queries. The summary additively includes eight recent current Items ordered by
`CollectionItem.created_at` then ID, raw personal prototype-brand and series distributions, and
independent missing-manufacturer, missing-scale, no-Acquisition, and no-usable-photo counts. Recent
additions are distinct from Home's deliberately recently updated list and from Acquisition history.
The completeness population is every non-deleted Item with lifecycle `owned` in the requested
owner/Collection scope, across curated and duplicate holding roles. Former and recovery-bin Items do
not contribute. Ready, non-deleted owner-matching Media is the only usable-photo state.

The UI shows the first eight values of each bounded text distribution and explicitly reports unknown
items and Item counts hidden across remaining values. Selected-Collection Wishlist counts continue
to mean Wishlist rows whose target preference identifies that Collection. Archived Collections
remain inspectable and are visibly marked. Report data and labels always come from the same applied
response; generation guards and cancellation prevent an older success, failure, or finalizer from
publishing over the latest request. Collection-choice and report loading/error/retry states are
independent.

No migration, index, cache, aggregate table, chart library, public projection, Tag analytics,
Packaging analytics, FX conversion, or portfolio calculation was added. P2.14 retains realistic
performance and consistent-snapshot review.
