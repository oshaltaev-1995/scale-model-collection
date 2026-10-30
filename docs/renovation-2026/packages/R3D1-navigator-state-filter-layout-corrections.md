# R3D.1 Navigator State, Filter Truthfulness & Layout Corrections

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required base:** `codex/renovation-r3d` at
`014302707d8b93be2d67b0ecca5c5dd6c9199c6e`

**Application correction:** `82ec792dcb6c2683f8122a902ec5e2a888e52318`

**Browser/evidence harness:** `14cf89a9ae70a628d017d6cabf6652d0b7f14c6f`

**Package branch:** `codex/renovation-r3d1`

**Alembic:** unchanged sole head `20261030_0068`; no R3D.1 migration

## Disposition and boundary

Independent review preserved R3D's successful local implementation and evidence, but classified
the original R3D package as `NEEDS FIX` for state-replay, filter-truthfulness, layout and bounded
evidence gaps. R3D.1 corrects only those findings. It does not start selected-Collection browsing,
selected Analytics, synchronization, a new persistence layer or broad R6 redesign.

The owner-private list endpoint, page-bounded image resolver, personal issue field, price/currency
policy, Portable v1.3, public DTO allowlists and migration `0068` remain authoritative.

## Finding → correction → regression map

| Finding | Correction | Direct evidence |
| --- | --- | --- |
| Canonical A → B → Back A could skip because the signature used the still-selected Collection instead of the route target. | Canonical query/signature accepts the parsed target Collection before deciding whether to replay it. | Real Angular Router A/B Back/Forward test plus real PostgreSQL/API browser assertions of URL, row identity and request Collection ID. |
| Cross-Collection replay cleared the route's category before the request. | Replay preserves the already parsed category; an explicit user Collection change still clears Collection-local category state. | Router test asserts exactly one filtered request per Back/Forward transition; existing explicit-selection regression remains green. |
| `collectionId + returnContext` was mistaken for a complete canonical URL. | Only canonical `collection` proves canonical state; a valid legacy `collectionId + returnContext` restores its bounded snapshot. Genuine canonical parameters still win over a compatibility key. | Router regression covers legacy snapshot and canonical override separately. |
| `acquisition_state=missing` rejected compatible missing facets and seller/date ordering. | Frontend normalization and backend validation permit missing date/seller/price facets and null-safe seller/date sorts; actual acquisition details and price sorting remain contradictions. | PostgreSQL truth table asserts exact result identities/totals and predictable `422` codes; URL reload and Back/Forward preserve valid combinations. |
| Selecting acquisition-price sort with Filters closed hid the recovery field and visually left the invalid sort selected. | The disclosure opens, the currency field receives focus, the visible select returns to the applied sort, drafts/results remain unchanged, and a user-supplied currency enables normal price sorting. | Rendered DOM regression starts closed; real browser verifies focus, alert, unchanged results and actual `100 → 10` descending price order. |
| Expanded desktop Filters competed for the toolbar row and could overflow. | The secondary toolbar is a bounded grid; an open filter panel spans the full next row, while narrow layouts return to one column. | Element-bound geometry plus document-width checks at 1440/768/390/320 CSS px and four inspected originals. |
| Issue/Portable and performance proof was incomplete or imprecisely worded. | Added a real server → local edit/export → server restore issue journey, real legacy v1.3 archives without `issue_number`, an offline local issue edit, page-size 1/24 comparison and count plan. | Real worker/Garage browser flow, server and local legacy regressions, PWA journey and guarded 10k result JSON. |

## Canonical and legacy navigation contract

1. A URL with canonical `collection` plus its query/filter/sort/page/view parameters is the applied
   state. It wins even when a compatibility `returnContext` is also present.
2. A legacy link using `collectionId` and a valid bounded `returnContext` restores that snapshot;
   invalid, expired or wrong-account contexts still fail safely.
3. A route replay uses the target Collection and that Collection's category atomically. There is
   no intermediate unfiltered request.
4. A deliberate Collection-selector change clears the old Collection-local category. Back,
   Forward and item return do not masquerade as that deliberate change.

## Compatible-absence truth table

For `acquisition_state=missing`, the following remain valid because they describe the same absent
record: `price_state=missing`, `seller_state=missing`, `acquisition_date_state=missing`, any
combination of those three, and seller/acquisition-date ordering with stable item-ID ties.

The request remains contradictory when it claims actual data: a nonblank exact seller,
`seller_state=present`, known/explicitly-unknown date, date range, `price_state=present`, price
range/currency or acquisition-price sort. Those combinations retain bounded `422
ACQUISITION_FILTER_CONFLICT` (or the more specific existing price/date validation code). No
ownership, Decimal, currency or public-projection rule was relaxed.

## Executed and inherited verification

Executed on the final application content:

- red baseline: focused Angular `5 failed / 34 passed`; isolated PostgreSQL compatible-missing
  request reproduced the previous `422`;
- focused affected Angular: `4` files / `145` tests; corrected Collection page `39/39`;
- full Angular: `94` files / `645/645`;
- PostgreSQL Collection/query/ownership: `14/14`; Portable legacy plus accepted photo/order/
  primary round trip: `2/2`;
- real optimized Angular + PostgreSQL + Garage + worker + FastAPI browser Navigator/Portable:
  `1/1`; installed/offline IndexedDB/Portable journey: `1/1`;
- Ruff, backend formatting, mypy (`175` source files), frontend lint and changed-file Prettier:
  pass; i18n `3,658 EN / 3,658 RU`;
- optimized localized web/native builds: pass at `680.96 kB`, `+0.41 kB` from R3D's `680.55 kB`;
- Alembic sole head `20261030_0068` and drift check: pass.

R3D's broader server editor, XLSX/readable export, public privacy sentinel, migration downgrade/
upgrade and accepted photo-byte campaign are inherited because R3D.1 does not change those paths.
R3D.1 directly re-executes the new legacy/no-key and cross-runtime Portable gaps rather than
claiming the inherited runs cover them.

## Performance correction

The original report's “100-row and 10,000-row pages” wording was inaccurate. The runs compare
datasets containing 100 and 10,000 records; every response is bounded to its requested page size.

On the same 10k dataset, exact-issue page size `1` and `24` both reported total `92` and five SQL
statements. They returned `1` (`1,000` bytes, `18.773 ms`) and `24` (`22,958` bytes, `18.163 ms`)
rows respectively. The representative exact-issue count plan completed in `3.276 ms`. Other warm
10k measurements were `18.163–29.312 ms`; the first small default request was a cold `99.413 ms`.
No query implementation changed and no measured plan justified an index.

## Visual evidence and warnings

Four normal viewport originals were inspected:

1. EN/Light/1440 full-width expanded filters —
   `af6a3da384a5869a35069736c9bec1d09fa5043bc00871cbe93bff83d265d821`;
2. EN/Dark/768 expanded filters —
   `05f4a08e20fc10f8f2727d9cf1a93aef16daabad9fc080f3ffd4a111997ff6eb`;
3. RU/Dark/320 currency recovery and focused field —
   `ce88eba4f2983c7fdb8aa1142af7eb4dc6307473255737eeb7052d925901293e`;
4. RU/Light/390 applied currency and actual price order —
   `facda7ff18c822ce4fac8270d0b2240fa2f96b599b9a7d08ff673c2ed3210258`.

The inherited 500 kB initial-bundle warning and existing component-style warnings remain. No hard
budget, optimization or component-style placement was changed; the Collection page has no new
component-style warning. Native evidence is an optimized build, not physical-device acceptance.

## Cleanup, evidence and stop

The guarded browser cleanup enumerated and deleted exactly `8/8` fixture-owned objects, removed
the three fixed synthetic accounts plus their generated records, and a final query returned
`fixture_users=0`. The 10k fixture separately left zero users/items/acquisitions. The automation
backend, worker, PostgreSQL, Garage and Mailpit stack was stopped and its Compose listing is empty.

Ignored evidence root: `artifacts/renovation-2026/R3D1-20261030-01/`. The sanitized ZIP binds raw
logs, command outcomes, performance JSON/plans, browser evidence, screenshots/manifests, cleanup
and stopped-stack proof to the tested and final Git SHAs.

Stop after the normal `codex/renovation-r3d1` push for independent acceptance. No PR, main merge,
production migration/deployment, real-data mutation, R3E, R3F, R4, R6 or R7 is part of R3D.1.
