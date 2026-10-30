# R3E.1 Scope Recovery Boundaries & Inactive Category Compatibility

**Date:** 2026-10-30

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Required R3E base:** `codex/renovation-r3e` at
`8be3d91b25dded99d88dcd1634f48ba0e2c6ea56`

**Last independently accepted cumulative checkpoint:** R3D/R3D.1 at
`4596932b3ee4483db8797cfaa986fe3ad842058b`

**Tested application:** `e7a424b2ec07923b85252b058aee6e5291e80f90`
(`fix(collections): preserve invalid scope boundaries`)

**Browser/evidence harness:** `68508db9fb6d98aded586ae007e09fc91b20a9e6`
(`test(collections): extend R3E recovery acceptance`)

**Package branch:** `codex/renovation-r3e1`

**Alembic:** unchanged sole/current head `20261030_0068`; no migration; no drift

## Independent finding and package boundary

Independent review retained R3E's local results but marked cumulative R3E `NEEDS FIX` for two
bounded defects:

1. a rejected canonical Collection scope could be replaced by All, the default Collection or a
   previous applied scope through Retry, Refresh, Clear or a late metadata/list continuation;
2. owner read filtering rejected an inactive category even though existing items legitimately
   retained that exact assignment and both category metadata paths still exposed it.

R3E.1 changes only the existing Collection Navigator's scope validity/lifetime boundary, the
shared owner read-query category predicate, directly related copy/tests and the real R3E browser
journey. It does not redesign the Navigator, change taxonomy or lifecycle, extend Analytics,
alter public DTOs, add a state framework or change schema.

## Corrected scope contract

Requested scope and applied scope are now distinct states. A malformed, contradictory,
oversized, empty, deleted, foreign or otherwise unavailable canonical scope remains invalid until
the collector deliberately applies a valid scope or performs a real navigation that supplies one.

- Scope is validated before item or scope-metadata reads.
- Invalid scope clears current rows/categories and exposes a concise **Choose Collections**
  recovery action. It does not expose the ordinary data-request Retry action.
- Refresh, Clear, search, filters, sort, section, page, view, Quick Add and URL synchronization all
  respect the same recovery invariant; none can serialize or request a fallback scope.
- The rejected URL remains unchanged. The chooser is a draft; Apply with a valid one/several/All
  scope is the explicit recovery point and Cancel preserves the rejected intent.
- More than `50` selected choices produces a visible RU/EN limit message and disables Apply;
  selections are never truncated. The separate `100` raw-ID server bound remains unchanged.
- Omitted scope still uses the active default Collection under the compatible entry contract.
- A transient item-read failure for a valid scope retains its scope and ordinary Retry behavior.
- Valid A → invalid URL → browser Back to the same valid A re-applies A even when its signature
  matches the last valid signature; Forward restores the invalid state.

The page now owns one navigation generation across Collection-list, category/definition metadata
and item requests, plus request-local generations. Accepting an invalid target, switching scope or
destroying the component first invalidates and unsubscribes the old continuations. Every late
success, error and finalizer checks both request identity and page/navigation lifetime before it
may write loading/error/rows/categories/URL state or start the next request. An obsolete
Collection-list response cannot restore an old scope, and old metadata cannot revive a rejected or
destroyed page. Existing item/image request fencing is preserved.

## Inactive-category read compatibility

`query_owner_items` still requires exact category ID, current-user ownership and membership in the
requested Collection scope, but no longer requires the category itself to be active for a read
filter. This deliberately differs from `_active_category`, which continues to protect create and
changed-assignment commands.

The real PostgreSQL regression proves all four read shapes:

- old `/collections/{id}/items` singleton;
- selected singleton through the combined endpoint;
- selected A+B;
- All owned Collections.

Each returns only the retained item with truthful total/order/context. Same-named categories in
different Collections remain distinct. Missing, foreign and out-of-scope IDs keep the established
non-disclosing rejection. Creating or changing an assignment to inactive stays prohibited, while
an unrelated edit may retain its existing inactive assignment. No category is reactivated,
removed, hidden from metadata or rewritten.

## Red baseline and regression map

| Finding | Exact-base failure | Corrected behavior | Regression evidence |
| --- | --- | --- | --- |
| contradictory `scope=all` plus owned ID | invalid page; Retry requested All and Clear/Refresh could canonicalize it | no scope-dependent request or URL rewrite; explicit chooser Apply only | Router/DOM deferred tests and real browser invalid-state journey |
| selected URL with 51 IDs | invalid page; Retry could request default Collection | visible limit, no truncation, Apply disabled, rejected URL retained | component API-parameter/call-absence assertions |
| same-signature Back recovery | A → invalid → Back could no-op | A reloads; Forward restores invalid | Router history regression and real browser assertions |
| late metadata/list work | obsolete completion could clear error, write URL or start items | full navigation/lifetime generation suppresses every obsolete callback/finalizer | controlled success/error/destruction component regressions; held real metadata request |
| inactive category read | real endpoints returned `422 ITEM_CATEGORY_INVALID` | existing retained assignment is readable in singleton/selected/all | real PostgreSQL endpoint matrix plus URL/history browser path |

The retained red logs report `5 failed / 45 passed` in the 50-test frontend baseline and one
failing PostgreSQL inactive-category test. The final behavior tests do not merely mirror a helper:
they drive Router/DOM controls, inspect outgoing API calls and settle controlled asynchronous
success, error and finalizer paths.

## Verification summary

- focused Angular/Router: `3` files / `77/77`;
- full Angular: `94` files / `660/660`;
- focused real PostgreSQL: `4/4`, including selected scope, inactive-category compatibility, R3D
  singleton Navigator and private Tag AND filtering;
- real PostgreSQL + Garage + worker + FastAPI + optimized Angular Playwright: `1/1`;
- Ruff pass; mypy pass for `176` source files; frontend lint and changed-file formatting pass;
- RU/EN parity: `3,669 / 3,669`;
- optimized localized web/native builds pass; initial bundle remains `682.61 kB`; Collections lazy
  chunk is `143.97 kB` (`+4.17 kB` from R3E);
- sole/current Alembic head `20261030_0068`; no drift.

The existing R3E 10k query-count/plan evidence is inherited: the only backend application change
removes the inappropriate `is_active` read predicate from the already bounded category-validation
query. Page, count, ordering and enrichment shapes did not change, so no broad benchmark matrix or
new index was justified.

## Visual evidence, cleanup, limitations and stop

Two changed-state originals were inspected at original resolution, with browser assertions for
the relevant panel bounds and no horizontal overflow:

1. EN/Light/390 invalid-scope recovery —
   `a35be88faec4ccc364e29f072fd8fb914ecf1ea020ed56a8a2845c1b4dee5d4c`;
2. RU/Dark/390 retained inactive-category result —
   `d30c1576f633b9f60575076cec705fa7e84f92f348e7b0a294a71f5d03abdde5`.

Unchanged R3E views remain inherited. Existing initial/component-style warnings remain; budgets
and optimization were not relaxed. Native evidence is an optimized build, not physical-device
acceptance. Offset pages remain live rather than snapshot-frozen. R3F selected-owned Analytics,
local/server union and FX aggregation remain outside this package.

The guarded fixture deleted exactly `6/6` known storage objects and left target synthetic
`users=0`, `collections=0`, `items=0`, `categories=0`. The isolated stack and its volumes were
stopped and removed. Production remained unchanged and `NOT TESTED`.

Stop after normal branch push for independent acceptance. R3F and later packages, PR, main merge,
deployment, production migration and real-data mutation are not part of R3E.1.
