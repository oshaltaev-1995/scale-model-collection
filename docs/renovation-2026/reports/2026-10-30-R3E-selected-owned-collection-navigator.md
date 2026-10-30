# R3E Selected-owned Collection Navigator — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3e` from
`4596932b3ee4483db8797cfaa986fe3ad842058b`

**Backend implementation:** `c565940913a68eed9805b633746cfb09b7e8575c`

**Tested application/browser harness:** `cca2370083dddf2a6c0286bf8a1c3bd2c80b5019`

**Alembic:** unchanged sole/current head `20261030_0068`; no drift

## Independent disposition and delivered changes

Independent review accepted cumulative R3D + R3D.1 at the required base. The original R3D
`NEEDS FIX` remains historical; R3D.1 closes it. R3E implements only selected-owned browsing:

1. a shared owner-private query helper now supplies the same filters, validation, ordering and
   page-bounded result shape to the single and combined list APIs;
2. `GET /api/v1/search/items` accepts strict `all` or selected `1..50` owned UUID scope, caps raw
   values at `100`, rejects malformed/incompatible input and validates the complete set before
   access;
3. a bounded protected scope-category endpoint carries exact Collection identity;
4. `/collections` has draft Apply/Cancel selection for one/several/All, exact mutation target,
   Collection-labelled results, truthful counts and canonical scope URL/history;
5. bounded account-scoped return context v2 and full-scope request generations preserve old v1
   contexts while fencing obsolete rows/errors/finalizers;
6. seller whitespace is normalized before conflict validation and the acquisition-conflict copy
   now describes only real details/price conflicts.

No schema, public/share API, lifecycle, personal-image priority, export, Analytics or local-store
contract changed.

## Gate results

| Gate                   | Result                                                                       |
| ---------------------- | ---------------------------------------------------------------------------- |
| PostgreSQL focused     | selected-owned scope + R3D singleton + private Tags `3/3`                    |
| focused Angular/Router | `3` files / `70/70`                                                          |
| full Angular           | `94` files / `653/653`                                                       |
| backend static         | Ruff pass; mypy `176` source files pass                                      |
| frontend static/i18n   | lint/changed-file formatting pass; `3,668 / 3,668`                           |
| real isolated browser  | PostgreSQL + Garage + worker + FastAPI + optimized Angular `1/1`             |
| optimized builds       | localized web/native pass; initial `682.61 kB`; Collection chunk `139.80 kB` |
| schema                 | sole/current `20261030_0068`; no autogenerate drift                          |
| production/real data   | prohibited; unchanged and `NOT TESTED`                                       |

Full Angular was executed once on final application code; it was repeated once only because the
first successful invocation could not create its evidence log directory. Both runs were
`653/653`; the captured raw log is the second run. The later change only strengthened the separate
Playwright harness and did not alter built application source.

## Security, compatibility and live behavior

- selected ownership uses one all-or-nothing owner query; mixed owned/foreign or nonexistent scope
  returns `404`, never partial rows or counts;
- malformed/empty/too-large/all-plus-ID scope returns bounded `422`; raw and normalized bounds are
  separate;
- omitted scope keeps legacy all-owned personal search only when there are no IDs; IDs without
  explicit selected scope are rejected;
- legacy `sort=updated|created`, `q/view/role/Tags`, DTO/image behavior and the one-Collection
  endpoint remain compatible;
- genuine canonical scope precedes return context, normalized ID permutations are one semantic
  state, and invalid state never broadens to All;
- current section/category/filter predicates apply to total and rows before SQL pagination;
- public/share DTOs remain untouched, and no storage key, rights evidence, prompt, worker payload
  or unrelated private record enters the combined projection.

The real browser path used the same SPA session for one → two → All and Back/Forward, then verified
ordinary item Return versus explicit Collection destination. It also observed a real Catalogue
fallback image and protected DTO, an exact delayed obsolete request, a controlled recoverable
`503`, mixed-owner `404`, empty selected `422` and Guest `401`.

## Performance and visual observations

The bounded 10k fixture held query count at `6` for singleton/selected and `5` for All, including
page-bounded image enrichment. Large cold/warm API observations were `20.579–40.349 ms` except the
separately disclosed `208.456 ms` first small process-start request. Response size at 24 rows was
about `18 kB`; one row was `838` bytes. Count and ordered-page plans executed in `6.102 ms` and
`6.916 ms`; no new index was justified.

Four final originals cover EN/RU, Light/Dark and 1440/768/390/320 CSS px. They show the compact
chooser, applied selected scope, All scope and a readable error/Retry state. All were inspected at
original resolution, and affected panels plus document width remained bounded. Their exact hashes
are in the package and screenshot manifest.

The optimized initial bundle is `682.61 kB`, `+1.65 kB` from accepted R3D.1 `680.96 kB`. Inherited
initial and component-style warnings remain; no hard budget or optimization changed. Optimized
native output is build evidence only, not device acceptance.

## Cleanup, limitations and stop

The 10k fixture left zero target users/items/acquisitions. Final browser cleanup completed exact
`6/6` known object delete calls and left fixed synthetic `users=0`, `collections=0`, `items=0`.
The isolated backend, worker, PostgreSQL, Garage and Mailpit stack and volumes were stopped/removed.

Deliberate limitations: pages are live offset views, not frozen snapshots; selected export and R3F
Analytics are absent; Wishlist subset semantics remain unchanged; local/server Collections remain
separate; category IDs remain exact Collection-local records; there is no FX aggregation. Existing
shared UI density/budget warnings remain R6 work.

Evidence root: `artifacts/renovation-2026/R3E-20261030-01/`. The sanitized ZIP binds raw gates,
Playwright JSON/logs, 10k measurements/plans, four originals/hashes, cleanup and stopped-stack proof
to exact tested/final SHAs.

Production remained unchanged and `NOT TESTED`. No PR, merge, deployment, production migration,
real-data mutation, R3F, R4, R6 or R7 occurred. Stop after the normal branch push for independent
acceptance.
