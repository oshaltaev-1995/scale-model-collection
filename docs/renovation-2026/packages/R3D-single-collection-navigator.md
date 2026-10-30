# R3D Single-Collection Navigator

**Date:** 2026-10-30

**Status:** original local repository/package `PASS`; subsequent independent review `NEEDS FIX`;
bounded correction tracked by R3D.1

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Accepted base:** `codex/renovation-r3c2` at
`6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`

**Tested application code:** `f5d63bdc99725e711e430ccd2e3f21a08c8c8b92`

**Package branch:** `codex/renovation-r3d`

**Alembic:** sole/current head `20261030_0068`; additive nullable column, no backfill

## Authority and boundary

Cumulative R3C is independently accepted at the required base. R3D extends the existing private
one-Collection list and editor; it does not create a second collection system. This assignment
newly approves two decisions which R3A correctly treated as proposals:

1. `CollectionItem.issue_number` is optional private text up to 64 characters. Surrounding
   whitespace is trimmed, blank becomes null, and meaningful leading zeroes/alphanumeric labels
   are preserved. It is independent from model/article/Catalogue issue numbers and has no
   uniqueness constraint or inferred backfill.
2. **Acquisition price / Цена приобретения** means recorded `Acquisition.price` for every
   acquisition type. Numeric range and sort require one explicit currency; zero is present, null
   is missing, no FX conversion or automatic currency choice is performed. Analytics remains
   purchase-only for spending.

R3E selected/several/all Collection browsing, R3F subset Analytics, lifecycle policy, broad R6
redesign, server/local synchronization, selected-subset export and public financial/media changes
remain out of scope.

## Query and UI contract

The existing owner-private `GET /api/v1/collections/{collection_id}/items` remains authoritative.
Ownership is checked before the query. Count and row queries use the same predicates and the
existing bounded page receives the set-wise owner image projection.

| User concept         | API / canonical URL                                                               | PostgreSQL predicate or order                                                 | Collector UI                                         |
| -------------------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------- |
| acquisition interval | `acquired_from`, `acquired_to`                                                    | known `Acquisition` interval overlaps inclusive bounds                        | From/To plus year shortcut expanding to Jan 1–Dec 31 |
| production interval  | `produced_from`, `produced_to`                                                    | known physical-item production interval overlaps inclusive bounds             | separate production From/To/year controls            |
| date presence        | `acquisition_date_state`, `production_date_state` = `known`, `unknown`, `missing` | recorded precision/boundaries distinguish unknown from absent                 | plain-language state selects and removable chips     |
| exact model number   | `model_number_exact`                                                              | `lower(btrim(model_number))` equality                                         | exact field; `A2` never matches `A20`                |
| exact personal issue | `issue_number_exact`                                                              | `lower(btrim(issue_number))` equality                                         | exact field; `01` remains distinct from `1`          |
| seller               | `seller`; `seller_state` = `present`, `missing`                                   | exact trimmed case-insensitive equality; blank/null missing                   | seller and presence fields                           |
| acquisition price    | `price_min`, `price_max`, `price_currency`; `price_state`                         | finite decimal range in the exact selected currency; zero present             | range, ISO currency and presence controls            |
| acquisition record   | `acquisition_state` = `present`, `missing`                                        | left-joined record existence, independent of its fields                       | independent presence select                          |
| new ordering         | `sort=acquisition_date`, `acquisition_price`, `seller`; `direction`               | stored date/decimal/trimmed normalized seller, nulls last, stable item-ID tie | primary sort and direction controls                  |

Existing text, maker/brand/series/scale/type, condition, category, AND-Tag, lifecycle/role/view,
valuation/disposition filters and existing sorts remain compatible. Natural model-number ordering
keeps prefix → numeric part → suffix → normalized text → ID semantics.

Exact/month/year/range/approximate date values retain their stored boundaries and display text.
Unknown or missing dates do not match ranges. An existing acquisition with unknown fields remains
different from no acquisition. Contradictory combinations, inverted ranges, malformed dates,
non-finite/oversized decimals and price sort/range without currency return bounded `422` errors;
the UI maps those errors to the relevant field and moves focus there.

## Canonical navigation state

The URL is the applied state for Collection, section, query, filters, sort, direction, page and
gallery/table view. It is parsed before the first list request. Search, Collection, section, sort,
direction and view are primary committed controls; advanced fields have separate drafts and issue
no request until **Apply filters**.

- Apply and chip removal reset to page 1.
- Clear keeps the selected Collection and restores the documented current-section/default
  created-desc/gallery state.
- Refresh results is explicit and resets page 1; browser reload retains the encoded page.
- Back/Forward and ordinary item return replay the canonical query without a default-first fetch.
- Canonical parameters win when a new canonical URL also contains a compatibility return key.
  A valid legacy `returnContext` still restores old pre-canonical links; invalid, expired or
  wrong-account keys fail safely.
- The transient return context retains only bounded focus/scroll compatibility. It is not an item,
  credential, draft or signed-URL store.
- Request generations and cancellation fence old Collection/filter responses, errors, loading
  finalizers and duplicate append behavior.

Applied advanced conditions appear as compact removable chips. Optional currency guidance uses
the existing accessible click/touch/keyboard information disclosure. RU/EN, Light/Dark and
1440/768/390/320 px evidence retains image priority, explicit public credit and no horizontal page
overflow.

## Personal issue parity and privacy

- Server create/update/read and the ordinary physical-item overview editor support the new field;
  snapshot, dirty-baseline and late authoritative adoption keep newer typed drafts.
- The existing XLSX/tabular mapping and readable export include an explicit issue column. Old
  files without it remain valid.
- Portable ZIP remains v1.3. New server/local exports preserve issue; old archives restore null.
  Existing photo bytes, order and non-first primary behavior remain intact.
- Local-created and edited items use the optional property directly. No IndexedDB version bump is
  needed for an additive object property.
- Transfer mapping exposes the same explicit field without altering target/default Collection or
  dry-run behavior.
- Public/share DTO allowlists remain unchanged. A sentinel issue value is absent from the tested
  public projection; seller, finances and private media remain private.

Migration `20261030_0068` adds only nullable `collection_items.issue_number VARCHAR(64)`. Local
downgrade to `0067`, preservation of an old synthetic row, re-upgrade and drift check passed. No
historical value was inferred or copied.

## Verification summary

- backend collection/query/ownership: `14/14`;
- Portable v1.3 integration: `1/1`; public privacy allowlist: `1/1`;
- import/export/domain units: `63/63`; total relevant backend `79/79`;
- Ruff, formatting and mypy (`175` source files): pass;
- focused Angular: `5` files / `159` tests; full Angular: `94` files / `639` tests;
- lint/changed-file formatting: pass; i18n: `3,658 EN / 3,658 RU`;
- real isolated PostgreSQL + Garage + worker + FastAPI + optimized Angular Playwright: `1/1`;
- optimized localized web/native builds: pass; initial bundle `680.55 kB`, `+2.27 kB` from the
  accepted `678.28 kB` baseline; inherited warnings remain, no hard budget changed or failed.

The real browser path proves exact issue `01` versus `1`, year expansion, Apply/chips/Clear,
canonical first request on reload, item Back/Forward, field-level price validation, empty state,
issue edit/save, price sorting and a controlled `600 ms` obsolete-response race. The delay affects
only one older list read and does not fake a successful API mutation.

## 10,000-row evidence and index decision

The guarded fixture created one exact synthetic owner/Collection and 10,000 physical items with
mixed acquisitions, dates, currencies, issues and sellers. All measured pages returned at most 24
rows with a constant five SQL statements, including owner image enrichment:

| Scenario                   |          100 rows | 10,000 rows | Result    |
| -------------------------- | ----------------: | ----------: | --------- |
| default page               | `129.316 ms` cold | `13.707 ms` | 5 queries |
| RUB acquisition-price page |       `10.225 ms` | `14.373 ms` | 5 queries |
| acquisition overlap        |                 — | `14.257 ms` | 5 queries |
| exact issue                |                 — | `14.363 ms` | 5 queries |
| seller sort                |                 — | `16.906 ms` | 5 queries |

Representative `EXPLAIN (ANALYZE, BUFFERS)` executions completed in `2.937–3.653 ms` for overlap,
price and exact-issue cases. At this bounded one-owner/one-Collection shape PostgreSQL used small
sequential scans/hash joins/top-N sorts; the measurements did not justify an additional index.
No speculative index migration was added. Exact cleanup deleted the fixture owner and verified
zero remaining users/items/acquisitions.

## Evidence and stop

Ignored evidence root: `artifacts/renovation-2026/R3D-20261030-01/`. Seven original captures were
inspected at original resolution. The root contains raw logs, performance JSON/plans, browser
result metadata, screenshot/file manifests, cleanup proof and the final stopped-stack record. Its
sanitized ZIP and SHA-256 are created after the documentation commit so final SHAs can be recorded.

Stop after the normal `codex/renovation-r3d` push for independent acceptance. No PR, main merge,
production migration/deployment, real-data mutation, R3E, R3F, R4, R6 or R7 is part of R3D.
