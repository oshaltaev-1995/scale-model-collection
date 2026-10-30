# R3E.1 Scope Recovery Boundaries & Inactive Category Compatibility — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3e1` from exact R3E HEAD
`8be3d91b25dded99d88dcd1634f48ba0e2c6ea56`

**Tested application:** `e7a424b2ec07923b85252b058aee6e5291e80f90`

**Browser/evidence harness:** `68508db9fb6d98aded586ae007e09fc91b20a9e6`

**Alembic:** unchanged sole/current head `20261030_0068`; no drift

## Disposition and delivered correction

Independent review marked R3E `NEEDS FIX` while retaining its successful local evidence. R3E.1
closes only the two reported defects:

1. the Collection page now carries an authoritative invalid-scope recovery state that blocks all
   scope-dependent reads and canonical URL writes until a deliberate valid chooser Apply or real
   valid navigation;
2. all Collection-list, category/definition-metadata and item continuations are fenced by the
   complete navigation generation and component lifetime;
3. the shared owner read filter accepts an exact inactive category still assigned to an existing
   item, while active-only create/changed-assignment rules remain intact.

No schema, public/share DTO, Collection lifecycle, private-image priority, taxonomy, Analytics or
local/offline contract changed.

## Red baseline

New behavior-level regressions were first run against the required R3E implementation:

| Baseline | Result | Reproduced defect |
| --- | ---: | --- |
| frontend Router/DOM | `5 failed / 45 passed` | contradictory/oversized fallback, same-signature Back no-op, late metadata revival, stale Collection-list restoration |
| real PostgreSQL endpoint | `1 failed` | inactive retained category returned `422 ITEM_CATEGORY_INVALID` |

Raw red logs are retained separately from final gates. The browser and component tests use
controlled held requests and explicit terminal completion; the old fixed `900 ms` obsolete-request
sleep was removed.

## Final gate results

| Gate | Result |
| --- | --- |
| focused Angular/Router | `3` files / `77/77` |
| full Angular | `94` files / `660/660` |
| focused PostgreSQL | `4/4` |
| backend static | Ruff pass; mypy `176` source files pass |
| frontend static/i18n | lint/changed-file formatting pass; `3,669 / 3,669` |
| real isolated browser | PostgreSQL + Garage + worker + FastAPI + optimized Angular `1/1` |
| optimized builds | localized web/native pass; initial `682.61 kB`; Collections chunk `143.97 kB` |
| schema | sole/current `20261030_0068`; no drift |
| production/real data | prohibited; unchanged and `NOT TESTED` |

Full Angular and both optimized builds were run once after final application changes. The later
commit changes only the real browser/evidence harness. Existing initial/component-style warnings
remain; optimization and hard budgets are unchanged. The initial bundle is unchanged from R3E;
the Collections lazy chunk grows from `139.80 kB` to `143.97 kB` (`+4.17 kB`).

## Behavior and security evidence

- contradictory All+ID and 51-ID URLs remain visibly rejected; Retry/Refresh/Clear and
  representative controls produce neither All/default/partial requests nor fallback rows;
- chooser Cancel preserves the rejected URL; valid Apply is the deliberate recovery path;
- valid selected/All transient failures retain their exact scope and ordinary Retry;
- valid A → invalid → Back/Forward restores the correct valid/invalid page even when A has the
  same semantic signature as the previous valid state;
- held category metadata and Collection-list success/error/finalizers cannot write state, URL or
  start item reads after invalid navigation, another scope or destruction;
- Quick Add cannot acquire an implicit mutation target during recovery;
- inactive retained categories filter truthfully in legacy singleton, combined singleton,
  selected A+B and All; same-name records remain Collection-local;
- missing, foreign and out-of-scope categories remain rejected without disclosure;
- assigning an inactive category to a new/different item remains prohibited, while an unrelated
  edit preserves an unchanged existing assignment.

The real browser journey extends the existing R3E harness. It uses the actual optimized SPA and
isolated APIs, holds a real metadata request, enters an invalid URL through history, verifies that
Refresh/Clear cannot escape it, waits for request completion/cancellation, explicitly recovers in
the chooser and exercises an inactive-category URL through Back/Forward. Direct API assertions are
not counted as UI recovery coverage.

## Executed versus inherited evidence

Executed in R3E.1: the red/final Angular regressions, the four focused PostgreSQL tests, Ruff,
mypy, lint, formatting, i18n parity, Alembic head/current/drift, optimized web/native builds, the
extended real browser journey, two changed-state screenshots and exact fixture cleanup.

Inherited unchanged from R3E: 10k query counts/plans and response-size observations, unaffected
Catalogue/media/Portable suites, public/private DTO evidence, normal scope-transition visuals and
the broader R3D filter truth table beyond the directly affected focused tests. Backend page/count/
enrichment shape did not change; R3E.1 only corrects category read validation.

## Evidence, cleanup, limitations and stop

Evidence root:
`artifacts/renovation-2026/R3E1-20261030-01/`. It contains raw red/final logs, Playwright JSON,
two original screenshots with SHA-256 manifest, exact fixture/cleanup output, stopped-stack proof,
document snapshots and Git state. The final immutable documentation SHA and evidence ZIP checksum
are recorded outside the ZIP after the documentation commit, avoiding a circular self-hash.

The final fixture check found the expected synthetic `users=3`, `collections=5`, `items=6`,
`categories=1`; cleanup deleted exactly `6/6` known object keys and left each target row count at
zero. The isolated Compose project and volumes were removed.

Limitations are unchanged: pages are live offset views; R3F Analytics is not implemented; local
Collections do not join server scope; native evidence is a build rather than a device campaign;
existing shared style/bundle warnings remain future R6 work. Independent acceptance is pending.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, real-data mutation, R3F, R6 or R7 occurred. Stop after the normal branch push.
