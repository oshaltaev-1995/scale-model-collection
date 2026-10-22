# Platform P2.12 — Personal Dashboard / Analytics Completion

## Closure status and boundary

P2.12 is complete as an additive reconciliation of the existing private Phase 7 Analytics summary.
It adds no database migration, index, aggregate table, cache, warehouse, external service, charting
library, public statistic, product metric, or financial portfolio calculation. Repository Alembic
head remains `20260829_0012`. Home remains the operational workspace; P2.13 has not begun.

## Authoritative request state

Analytics controls are draft input until a request is issued. Visible scope and period labels derive
from the returned `report.scope` and `report.filters`, never from unapplied controls. Starting a new
request clears the preceding report. The component cancels the preceding subscription and advances a
generation token; only the latest generation may publish data, error, or loading completion. A stale
success, stale failure, or stale finalizer therefore cannot overwrite the current request.

Collection-choice and report loading/error state are independent. Collection Retry reloads
Collections; report Retry repeats the exact last requested Analytics input. Archived Collections
remain selectable and receive the established localized archived marker.

## Additive summary contract

`GET /api/v1/analytics/summary` retains its existing allowlisted scope, period, and valuation-scope
parameters and adds typed fields:

- `recent_additions`: at most eight currently owned, non-deleted physical Items ordered by
  `CollectionItem.created_at DESC, id DESC`, for all owner Collections or one validated Collection;
- `composition.prototype_brands` and `composition.series`: the established bounded personal-text
  distribution shape with top values, unknown count, and remaining Item count;
- `missing_metadata`: population count plus independent counts for missing manufacturer, missing
  scale, no Acquisition, and no usable photo.

Recent additions describe application record creation. They do not mean Acquisition date, timeline
chronology, or last update. Home's recently updated list remains intentionally separate.

## Completeness and photo semantics

The completeness population is current non-deleted owned physical Items in the requested scope.
Both `holding_role=collection` and `holding_role=duplicate` participate. Terminal Former Items and
recovery-bin Items do not. Each metric is independent; there is no completion score and no claim
that optional collector data is required.

A usable photo is an owner-matching `Media` row with `processing_status=ready` and `deleted_at` null.
Awaiting, quarantined, processing, failed, and logically deleted Media do not satisfy the metric.
The query uses an owner-qualified correlated `EXISTS`, so multiple Media rows cannot duplicate Item
counts and no storage details enter the response.

## Distribution and existing-metric clarification

Prototype brand and series remain the collector's stored raw values. Outer whitespace is trimmed,
blank values are unknown, output is bounded and deterministic, and spelling/case variants are not
merged into a fictional global identity. P3 Catalogue owns future canonical identity.

The Cabinet shows Top 8 lists for manufacturer, prototype brand, series, and scale. Unknown Item
counts and Item counts across hidden recorded values are explicit, so the visible subset is not
presented as exhaustive. Category identities remain Collection-scoped. In selected-Collection scope,
Wishlist statistics mean Wishlist rows whose `target_collection_id` is that Collection; Wishlist is
still a user-owned aggregate rather than a Collection child.

## Preserved privacy and historical semantics

Every query remains authenticated and owner-scoped; foreign Collection IDs retain the ordinary
non-disclosing response. Soft-deleted records stay excluded. Historical Acquisition, Disposition,
and Valuation rules are unchanged. Current Valuations still exclude voided and superseded rows,
purchase/sale totals remain limited to their canonical record kinds, and every monetary result stays
separated by currency without FX conversion.

Tag analytics and historical Packaging analytics are intentionally deferred. The private summary is
not a future public-profile DTO, and alpha/product metrics remain operational concerns outside this
collector-facing surface.

## 2026-10-22 independent control matrix

`reference/import/import-analytics-control-matrix-v1.json` freezes ten input
scenarios and their expected counts before execution. The matrix distinguishes
physical copies from unique Catalogue IDs, personal Collection membership from
Catalogue series, known purchase price from missing/zero price, holding role
from lifecycle, Wishlist from ownership and each currency from every other
currency. Scenario 10 independently expects five physical items, three unique
Catalogue identities, 320 RUB plus 5 EUR recorded purchases, one missing price
and zero foreign-user records. These expectations are not derived from the
analytics implementation.

## Verification

Focused Analytics backend tests passed 4/4 and focused Analytics Angular tests passed 9/9. The full
isolated backend suite passed 185 tests with one intentional mail-only skip; the full Angular suite
passed 119 tests. Ruff format/lint, strict MyPy, Prettier, Angular lint/type-check, the localized
production build, and synchronized 995-message EN/RU catalogues passed. Four mocked Analytics
Playwright flows passed across Pixel 7, explicit 360 px, 820 px tablet, 1440 px desktop, EN/RU,
selected and archived Collection scope, retry, long values, and horizontal-overflow checks. Alembic
remained at the single `20260829_0012` head with no model drift or migration.
