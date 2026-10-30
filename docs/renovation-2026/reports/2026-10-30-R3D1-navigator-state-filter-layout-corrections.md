# R3D.1 Navigator State, Filter Truthfulness & Layout Corrections — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3d1` from
`014302707d8b93be2d67b0ecca5c5dd6c9199c6e`

**Tested application:** `82ec792dcb6c2683f8122a902ec5e2a888e52318`

**Test/evidence harness:** `14cf89a9ae70a628d017d6cabf6652d0b7f14c6f`

**Alembic:** unchanged sole/current head `20261030_0068`; no R3D.1 migration

## Independent disposition and commits

Independent review retained the R3D local results but marked cumulative R3D `NEEDS FIX`. R3D.1
reproduced the requested defects on the exact base and closes only those findings:

1. `82ec792` — target-Collection canonical replay, category preservation, legacy/canonical
   precedence, compatible missing-acquisition validation, truthful price-sort recovery and
   full-width expanded filter geometry with regressions;
2. `14cf89a` — real Router/browser/Portable/PWA coverage, old v1.3 no-key restore, measured page
   size/count plans and exact transfer-artifact cleanup;
3. documentation/evidence metadata follows without rewriting the two tested commits.

## Corrected behavior

- Collection identity is part of the canonical target signature before replay. A → B → Back A →
  Forward B loads the requested owner Collection and its category, once, without a stale or
  intermediate unfiltered request.
- Explicit Collection selection still clears local category; route replay preserves the route's
  category. Canonical `collection` state wins over a compatibility key, while the legacy
  `collectionId + returnContext` form remains restorable.
- Missing acquisition combines truthfully with missing date/seller/price facets and seller/date
  sorts. Actual details, present states, ranges/currency and price sort remain rejected.
- A closed filter disclosure opens before currency focus. The invalid price choice no longer
  appears applied; existing results and advanced drafts remain. Applying `RUB` then enables the
  normal descending price request and returns the real `100` row before `10`.
- Expanded filters occupy a full bounded second row on desktop and a single column on narrow
  layouts; geometry assertions find no control outside the panel and no page overflow.
- New and structurally valid old Portable v1.3 archives prove leading-zero/alphanumeric issue
  behavior across server/local/server and null-without-inference on both runtimes.

## Gate results

| Gate | Result |
| --- | --- |
| raw red baseline | Angular `5 failed / 34 passed`; PostgreSQL compatible-missing request `422` |
| focused Angular | corrected Collection page `39/39`; affected `4` files / `145/145` |
| full Angular | `94` files / `645/645` |
| PostgreSQL | Collection/query/ownership `14/14`; Portable legacy/photo round trips `2/2` |
| real browser | Navigator + cross-runtime Portable `1/1`; PWA/offline issue round trip `1/1` |
| backend static/schema | Ruff, format, mypy pass; sole `20261030_0068`; no drift |
| frontend static/i18n | lint and changed-file formatting pass; `3,658 / 3,658` |
| optimized builds | web and native pass; initial `680.96 kB` |
| production/real data | prohibited; unchanged and `NOT TESTED` |

The real Navigator browser test uses actual API mutations, PostgreSQL rows, Garage export/restore
objects and the worker. It verifies request targets and visible row identities rather than mocked
success responses. The local PWA journey uses real IndexedDB and offline reload. No controlled
delay or fake successful mutation is used in the new real browser run.

## Executed versus inherited evidence

Executed here: exact canonical A/B history, Collection-local category replay, legacy snapshot,
compatible absence, closed-filter recovery, actual price ordering, four viewport geometry states,
server → local edit/export → server restore, real old v1.3 no-key restore in frontend/backend,
offline issue persistence, 1/24 page sizes and count plan.

Inherited unchanged from R3D: migration downgrade/re-upgrade proof, public/share privacy sentinel,
XLSX/readable export, broader issue editor matrix and the accepted full photo-byte/order/non-first-
primary campaign. R3D.1 reran the focused Portable photo integration test but did not repeat an
unrelated storage/device campaign.

## Performance and build observations

The original R3D wording is corrected: `100` and `10,000` are dataset sizes, not response page
sizes. Every original measurement returned at most `24` rows. On the 10k dataset:

- exact issue page size `1`: total `92`, returned `1`, five queries, `18.773 ms`, `1,000` bytes;
- exact issue page size `24`: total `92`, returned `24`, five queries, `18.163 ms`, `22,958` bytes;
- exact-issue count plan: `3.276 ms` execution;
- other warm measurements: `19.398–29.312 ms`; cold small default: `99.413 ms`.

The application query shape is unchanged and no plan justified another index. Web/native initial
bundle is `680.96 kB`, `+0.41 kB` from R3D's `680.55 kB`. Existing initial and component-style
warnings remain; budgets and optimization stayed enabled.

## Visual inspection

The four originals listed with SHA-256 in the package were inspected at original resolution.
They cover EN/RU, Light/Dark and 1440/768/390/320 CSS px. Desktop/tablet filters use the full second
row, mobile currency recovery exposes and focuses the exact field, applied price state is visible,
and no horizontal overflow was detected. They are normal viewport captures, not stitched pages.

## Cleanup, limitations and stop

Fixture cleanup completed `8/8` exact object deletes and left `fixture_users=0`; the 10k fixture
left zero target users/items/acquisitions. The isolated Compose stack was stopped. No manual local
database, unrelated local collection, broad bucket prefix or real object was touched.

Known limitations remain deliberate: URL traversal is live rather than snapshot-frozen; local and
server collections do not synchronize; no FX, selected-owned browsing/Analytics or physical-device
acceptance exists. The screenshot at 320 px demonstrates field focus mid-panel rather than a broad
mobile redesign.

Evidence root: `artifacts/renovation-2026/R3D1-20261030-01/`. The sanitized ZIP includes exact raw
logs, performance results/plans, browser outcome, screenshots and hashes, command/exit metadata,
cleanup and stopped-stack proof. Its final SHA-256 and the documentation/remote SHA are recorded in
the evidence metadata and final handoff.

Production remained unchanged and `NOT TESTED`. No PR, merge, deployment, production migration,
real-data mutation, R3E, R3F, R4, R6 or R7 occurred. Stop after the normal branch push pending
independent acceptance.
