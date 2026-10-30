# R3F Selected-owned Collection Analytics

**Date:** 2026-10-30

**Status:** original local repository/package `PASS` retained; independent review `NEEDS FIX`,
corrective R3F.1 follows separately

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required and independently accepted cumulative R3E checkpoint:**
`codex/renovation-r3e1` at `6b860f64352ee2275270a75b873939e93bb1e7b7`

**Package branch:** `codex/renovation-r3f`

**Tested application and browser harness:**
`822cb31a1fb614425a3ac06937f51fca02e848d9`

**Alembic:** unchanged sole/current head `20261030_0068`; no migration; no drift

## Boundary and source-to-section checklist

R3F extends the existing authenticated `GET /api/v1/analytics/summary` and `/analytics` report.
It does not create another Analytics engine, aggregate table, charting framework, state framework,
FX policy or local/server union. The accepted R3E.1 scope boundary is the model for validity and
async lifetime, but Analytics retains its distinct default: no requested scope means **All**.

The following checklist was recorded against `api/analytics.py` before application edits. Every
selected predicate is applied in PostgreSQL through the existing physical `CollectionItem` join;
no section loads all items into Python or loops once per selected Collection.

| Response section     | Existing authoritative population and limits                                                                                               | R3F selected membership insertion                                                                                              | Compatibility that must remain exact                                                                                       |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| `scope` / `filters`  | authenticated owner; All or one owner-resolved Collection; month/year and curated/duplicates/owned enums                                   | normalize and owner-resolve `1..50` unique IDs (`100` raw cap) before any metric; return bounded safe labels only for selected | All has no IDs; collection has exactly one; invalid/mixed owner is all-or-nothing; period is grouping, not date range      |
| `overview.state`     | all nondeleted physical items; lifecycle and archive counts intentionally overlap                                                          | add `CollectionItem.collection_id IN selected` to the existing item predicate                                                  | physical item ID is identity; archived remains eligible; deleted excluded                                                  |
| `overview.wishlist`  | All counts every nondeleted owner Wishlist row; collection counts explicit target match                                                    | selected counts only explicit targets in the selected set                                                                      | untargeted rows only in All; active/high/fulfilled/dismissed share the same population; no mutation                        |
| `recent_additions`   | current `owned` physical items, ordered by `created_at DESC, id DESC`, limit 8                                                             | selected membership in the existing current-item predicate                                                                     | created time is not acquisition time; archived owned items retain current eligibility                                      |
| `missing_metadata`   | current `owned` items; manufacturer/scale blanks; owner acquisition existence; ready nondeleted personal Media existence                   | selected membership in the current-item predicate                                                                              | existing “usable photo” definition is unchanged; counts remain independent                                                 |
| `acquisitions`       | acquisitions of all nondeleted scoped items; type/time/seller/source; strict precision buckets; purchase-only money; 120/240 limits        | selected membership on joined physical items in every acquisition query                                                        | zero is recorded; null is missing; currency groups never merge; nonpurchase is not spending; imprecise money stays undated |
| `dispositions`       | nonvoid dispositions of all nondeleted scoped items; type/time; sale-only proceeds; 240 limit                                              | selected membership on joined physical items in every disposition query                                                        | former and archived history remains eligible; zero/null/currency and strict precision remain unchanged                     |
| `composition`        | all nondeleted scoped items; bounded top-50 text distributions, roles/lifecycles, Collections and max-200 exact categories                 | selected membership in every distribution/group query                                                                          | Collection/category IDs retain identity; same labels do not merge; inactive assigned category remains visible              |
| `valuations.current` | current `owned` items plus valuation scope; active nonsuperseded latest row per physical item **and currency**, ordered date/creation/UUID | selected membership inside the existing CTE                                                                                    | curated/duplicate/owned meaning, distinct item counts, imprecise-date totals and separate currencies unchanged             |
| `valuations.trend`   | active nonsuperseded precise valuations; max 120 periods; period/item/currency snapshot ordering                                           | selected membership inside the eligible-history CTE                                                                            | month/year grouping and per-currency counts/totals unchanged; no inferred dates or FX                                      |
| `history`            | nonvoid `CustomEvent` rows joined to nondeleted physical items, grouped by event type                                                      | selected membership on the joined item                                                                                         | no event store or duplicate authority; former-item history stays eligible                                                  |

## Implemented API and interaction contract

- API scope is `all | collection | selected` with repeated `collection_id` values.
- `all` accepts no IDs; `collection` requires one raw UUID; `selected` requires `1..50` unique
  owned IDs and caps raw occurrences at `100`. Selected duplicates are canonicalized and sorted.
- Missing/foreign/mixed sets return the existing non-disclosing `404`; malformed, empty,
  contradictory and over-limit input returns predictable `422`. No partial labels or metrics are
  emitted before complete ownership validation.
- Existing fields stay compatible. Selected metadata adds only normalized IDs and safe Collection
  labels; All is not expanded into an ID list.
- The UI defaults to All only when no canonical scope was requested. Applied scope, normalized IDs,
  period and valuation scope are URL state. Draft choice/period/valuation values do not relabel or
  alter the report until Apply.
- Invalid/unavailable URL state is an authoritative recovery state. Only explicit valid Apply or a
  valid URL navigation may recover it; Collection-choice responses cannot substitute a scope.
- Complete navigation identity and component lifetime fence Collection-list and report success,
  error and finalizer paths. Retry repeats the exact last valid applied request.

## Approved R3F Wishlist rule

- All: whole-user nondeleted Wishlist population, including untargeted rows.
- Legacy collection: only rows explicitly targeted to that Collection.
- Selected: only rows explicitly targeted to one of the selected Collections.
- Active, high-priority, fulfilled and dismissed counts use the same scope population.
- Selecting every Collection matches All item aggregates, but not necessarily Wishlist when All
  includes untargeted rows. R3F changes counts only and never writes Wishlist targets or state.

## Implementation and evidence

- Backend commit `13c9e97` extends the existing endpoint and every aggregate through one
  canonical set-wise physical-item predicate. It preserves All/single response compatibility,
  resolves the complete owned set before labels or metrics, and changes no schema.
- Frontend/harness commit `822cb31` adds URL-first applied state, a separate accessible draft
  chooser, exact transient Retry, invalid-scope recovery, complete request/navigation fencing,
  same-name identity hints and compact responsive presentation. The rejected URL remains intact;
  opening recovery removes unavailable IDs only from the draft, never from applied state.
- Real PostgreSQL assertions cover every response section, distinct physical items sharing one
  Catalogue identity, inactive same-name categories, lifecycle/archive/deletion, purchase-only
  zero/null/currency rules, valuation selection, custom events and the explicit Wishlist rule.
- Angular service/Router/DOM coverage proves no initial All flash, canonical duplicate/permutation
  handling, Apply/Cancel, reload/Back/Forward, invalid/unavailable recovery, transient Retry and
  stale success/error/finalizer isolation.
- The isolated optimized browser proves real one/selected/All values, URL restoration,
  period/valuation changes, a controlled obsolete request, 503 Retry, foreign-scope recovery and
  RU/EN Light/Dark layouts at 1440/768/390/320 CSS px.

The guarded 10,000-item PostgreSQL run used `45` SQL statements for legacy
`scope=collection`, selected scope with three IDs and selected scope with all five IDs, and `43`
for All; query count did not grow per item or selected Collection. The recorded first/second
measured observations were `159.888–431.175 / 127.764–280.794 ms` across those cases; they do not
prove explicitly cold/warm database-cache states. Responses were `6,848–9,843` bytes. Separately
handwritten representative state/purchase/latest-valuation SQL plans completed in approximately
`1.84/1.50/5.39 ms`; they were not captured exact endpoint statements. The existing
owner+Collection index was used and no migration or new index was justified. Exact
performance-fixture cleanup left all target row counts at zero.

Final gates: backend Analytics `6/6`; Ruff pass; mypy `176` source files; focused Angular `17/17`;
full Angular `94` files / `668/668`; legacy Analytics Playwright `4/4`; real R3F Playwright `1/1`;
lint/changed-file formatting pass; RU/EN `3,679/3,679`; optimized localized web/native builds pass.
Initial bundle is `685.22 kB` (`+2.61 kB` from accepted R3E.1); Analytics lazy chunk is
`40.99 kB`. Existing repository budget warnings remain visible; optimization and limits were not
changed.

Four inspected originals are retained in the ignored evidence tree:

1. EN/Light selected two, 1440 — `ad0e62dd...86f9b7`;
2. RU/Dark single, 768 — `041720fd...6179bb`;
3. EN/Light All after obsolete-request fencing, 390 — `b9fd0429...0b1c7c17c`;
4. RU/Dark unavailable-scope recovery, 320 — `50391bcd...5c14ed4`.

Local/offline Collections remain separate; the native result is a build, not device acceptance.
Existing general Analytics density/collapsed-panel layout remains R6 work. Production and real
data were not accessed. R3F stops after evidence, documentation and normal branch push;
independent acceptance remains separate, and R4/R6/R7/R8 are not started.
