# R3E Selected-owned Collection Navigator

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required base:** `codex/renovation-r3d1` at
`4596932b3ee4483db8797cfaa986fe3ad842058b`

**Accepted cumulative R3D/R3D.1:** application
`82ec792dcb6c2683f8122a902ec5e2a888e52318`, evidence harness
`14cf89a9ae70a628d017d6cabf6652d0b7f14c6f`, accepted cumulative HEAD
`4596932b3ee4483db8797cfaa986fe3ad842058b`

**R3E backend implementation:** `c565940913a68eed9805b633746cfb09b7e8575c`

**Tested application and browser harness:**
`cca2370083dddf2a6c0286bf8a1c3bd2c80b5019`

**Package branch:** `codex/renovation-r3e`

**Alembic:** unchanged sole/current head `20261030_0068`; no R3E migration; no drift

## Boundary and implementation plan

R3E extends the existing private `/collections` Navigator. It does not create another Collection
system, change item lifecycle, expand public/share DTOs, combine local/server storage, add selected
export or start R3F Analytics.

The bounded implementation plan was:

1. extract the accepted R3D filter/ordering/validation predicates into one maintained owner-private
   query helper used by both single and combined paths;
2. add strict all-or-nothing selected/all scope validation and one owner-scoped category metadata
   projection;
3. add a draft/apply Collection chooser, explicit mutation destination and canonical scope URL to
   the existing workspace;
4. extend bounded account-scoped return context and request generations with exact normalized
   scope;
5. prove ownership/privacy, Router behavior, real browser behavior, fixed query counts and 10k
   plans before documenting the package.

## Adopted API, URL and DTO contract

| Concern               | Existing compatible form                                                                    | R3E canonical form / behavior                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| combined private read | `GET /api/v1/search/items` without scope keeps legacy all-owned behavior                    | `scope=all` with no IDs, or `scope=selected` with repeated `collection_id`; page `>=1`, page size `1..50`                                              |
| selected bound        | none                                                                                        | at most `50` unique UUIDs and `100` raw values; duplicates are normalized once and UUIDs sorted                                                        |
| invalid scope         | omitted IDs were previously irrelevant                                                      | unsupported/empty/malformed/over-limit/all-plus-IDs is bounded `422`; any missing/foreign ID rejects the entire set with non-disclosing `404`          |
| one Collection        | `GET /collections/{id}/items`; UI `collection=<uuid>`                                       | legacy endpoint remains compatible; main UI canonicalizes to `scope=selected&collection=<uuid>` and shares the same predicates                         |
| several / all URL     | absent                                                                                      | repeated sorted `collection=<uuid>` for selected scope; `scope=all` contains no Collection IDs                                                         |
| old return state      | version-one `returnContext` and `collectionId`                                              | version two stores only normalized safe scope IDs/navigation state; valid v1 remains readable; genuine canonical URL wins                              |
| result DTO            | legacy personal search fields and owner image projection                                    | adds only `collection_name`, bounded scope counts and already-authorized owner image fields; no notes, storage keys, rights evidence or worker payload |
| categories            | one-Collection category endpoint                                                            | protected `GET /api/v1/collection-categories` validates the complete scope and returns exact category plus Collection identity                         |
| filters/sorts         | R3D single endpoint; legacy combined `q/view/role/tag` and `sort=created` or `sort=updated` | combined endpoint supports the full accepted R3D set; legacy sort remains unless `sort_by` is present, and supplying both is explicit `422`            |

`All` includes all server Collections owned by the account, including archived Collection
membership when the requested item view permits it. It is never a fallback for invalid, empty,
deleted or foreign selected scope. The main page still starts at the actual default Collection when
no scope is requested.

## Query and privacy behavior

`personal_item_query.py` owns the common predicates, validation, stable ordering and bounded SQL
page. Count and row queries receive identical owner/scope/filter predicates. Sorting occurs before
offset/limit, with item UUID as the unique tie. A physical item is never collapsed through name,
model number or Catalogue UUID.

Selected ownership is checked in one owner-qualified query before item access. Category identity
is checked against the same scope. Private AND-Tags retain their owner predicates. The existing
page-bounded owner image resolver runs once for returned rows; ready personal image still wins over
an eligible Catalogue fallback, and unavailable delivery remains different from absence.

The combined DTO is an explicit allowlist. Public/share APIs are unchanged. Direct tests cover a
mixed owned/foreign scope, a second account and Guest; no foreign row/count/category/image or
financial value is returned.

## Collector interaction contract

- **Change** opens a compact searchable chooser. Checkbox/radio edits are drafts; **Apply scope**
  commits once, while **Cancel**, close and Escape preserve the applied scope.
- Empty selected draft is disabled. All, one and selected-many have explicit summaries and counts.
- Scope changes reset page 1 and clear only an incompatible Collection-local category. Compatible
  category replay from URL/Back/Forward is retained.
- Search/filter/sort/view drafts are independent. Clear and Refresh retain the applied scope.
- Multi/all rows show their Collection. Same-named categories remain exact records and include
  their Collection label.
- Quick Add in multi/all requires an explicit destination. Collection settings are disabled unless
  exactly one concrete Collection is active; no hidden first-ID mutation target exists.
- Item ordinary Return restores scope/filter/page/view/scroll/focus. The item Collection-name link
  intentionally opens only its current single Collection/current section.
- Request, metadata, error and finalizer generations include normalized scope, so an obsolete
  selected response cannot overwrite a later All view.

The small R3D.1 carry-over is also closed: seller whitespace is normalized before conflict
validation. Spaces-only seller is absent; a real seller with `acquisition_state=missing` remains a
truthful conflict. Updated RU/EN copy no longer claims seller/date sorting itself is incompatible.

## Verification summary

- final focused PostgreSQL scope/R3D/Tag regressions: `3/3`; the R3E scope test includes singleton
  parity, selected/all, ownership/Guest, archived scope, categories, Tags, exact Unicode/natural
  order, money/missing facets, legacy DTO behavior and cursor-like page stability;
- focused Angular/Router: `3` files / `70/70`; full Angular: `94` files / `653/653` (baseline
  `645`, delta `+8`);
- Ruff and mypy (`176` source files): pass; frontend lint and changed-file Prettier: pass;
- i18n: `3,668 EN / 3,668 RU` (baseline `3,658`, delta `+10`);
- real PostgreSQL + Garage + worker + FastAPI + optimized Angular Playwright: `1/1`;
- optimized localized web/native builds: pass; initial bundle `682.61 kB`, `+1.65 kB` from the
  accepted `680.96 kB` baseline; Collection lazy chunk `139.80 kB`;
- Alembic sole/current `20261030_0068`; autogenerate drift check reports no operation.

The real browser test uses actual controls for one → selected two → All, then Back/Forward. It
asserts visible item/Collection identities, URL scope, ordinary Return, explicit Collection
destination, delayed obsolete-response fencing, controlled `503` plus real Retry, mixed-owner
`404`, empty selected `422`, Guest `401`, a fetchable Catalogue fallback image and absence of
`storage_key`. Successful reads and writes are real API operations; only the named delay and `503`
are controlled.

## 10,000-row evidence and index decision

The guarded fixture distributed 10,000 physical items across three owned Collections. At page
sizes `1` and `24`, query count stayed fixed at six for selected scope and five for All; it did not
grow with rows, selected Collections or returned items.

| Scenario                  | SQL queries | Returned / total |        Cold |        Warm |
| ------------------------- | ----------: | ---------------: | ----------: | ----------: |
| selected singleton        |           6 |       24 / 3,334 | `32.971 ms` | `20.579 ms` |
| selected two              |           6 |       24 / 6,667 | `31.899 ms` | `32.164 ms` |
| All                       |           5 |      24 / 10,000 | `33.984 ms` | `40.349 ms` |
| selected two, page size 1 |           6 |        1 / 6,667 | `25.711 ms` | `33.411 ms` |

The first small singleton request was a cold process-start `208.456 ms`; it is not hidden or
claimed as production latency. The selected-two count plan executed in `6.102 ms`, and the ordered
top-N page plan in `6.916 ms`. Existing owner/Collection indexes were used; no measured plan
justified a new migration or index. Cleanup left zero target users/items/acquisitions.

## Visual evidence, limitations and stop

Four final normal-viewport originals were inspected:

1. EN/Light/1440 chooser — `55b4f7d66b8af79cef67ece163aa8a1e25b7e4c34f7b60b1a347edef354a68e7`;
2. EN/Dark/768 selected two — `06cef187ebf0d96b3f60235a4c669c39e859042298c62a64261216148e61b9dc`;
3. RU/Light/390 All — `7479494c49ea83167dfe9125aa4745220cd0e22957731677edb4b51b455292e6`;
4. RU/Dark/320 recoverable error — `40dd8aaa92b4fcfe786b3df8c257091990da725ed577c4a544790116d411f3a4`.

No affected panel/document overflow was found. Existing initial/component-style warnings remain;
budgets and optimization were not changed. Native evidence is an optimized build, not a physical
device campaign. Offset pages remain live rather than snapshot-frozen, local Collections do not
join server scope, selected export/Analytics/Wishlist subset semantics are not implemented, and no
FX policy exists.

The exact fixture cleanup completed `6/6` known object delete calls, removed the three fixed
synthetic accounts and all E2E-created Collections/items (`users=0`, `collections=0`, `items=0`).
The isolated Compose stack and volumes were stopped/removed. Production remained unchanged and
`NOT TESTED`.

Stop after normal branch push pending independent acceptance. R3F and later packages, PR, main
merge, deployment, production migration and real-data mutation are not part of R3E.
