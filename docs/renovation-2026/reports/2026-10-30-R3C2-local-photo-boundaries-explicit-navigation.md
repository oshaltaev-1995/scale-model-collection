# R3C.2 Local Photo Boundaries & Explicit Collection Navigation — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3c2` from
`f8f16c077123b2e21de1d330a613fdbea007d8ec`

**Tested application code:** `41da37393245fd4a0e1b630b33fd64f98771243c`

**Final browser harness:** `c701064dfbb136074e61ccdc0675830879a5784d`

**Alembic:** unchanged sole/current head `20261029_0067`; no migration and no drift

## Commits and implementation map

1. `41da373` — local editor photo/viewer lifetime boundary, scoped loading/error/Retry, explicit
   Collection destination and deterministic component/Router regressions.
2. `c701064` — real server holding-role/navigation journey and real two-item IndexedDB gallery
   journey with one bounded 320 px capture.
3. The documentation commit follows these application/test commits. Exact final documentation and
   remote SHAs are recorded in the sanitized evidence metadata and final handoff.

Published history was not rewritten.

## Independent finding disposition

R3C.1 remains successful evidence for its four original correction groups, 47/47 supplied manifest
entries, Portable v1.3 non-first-primary proof, `136/136` focused and `632/632` full Angular gates,
and its two real browser paths. Independent acceptance nevertheless marked cumulative R3C.1
`NEEDS FIX` because the editor identity transition and explicit Collection destination were not yet
correct. R3C.2 closes those two gaps without reopening or restating the accepted mechanisms.

## Red baseline and deterministic correction evidence

The two new component regressions were retained and executed on the exact required base. The raw
baseline reports `3 failed / 96 passed`:

- A's thumbnail/viewer remained while B's `listPhotos()` promise was pending;
- B's rejected photo-list promise escaped and left A visible instead of showing B-scoped recovery;
- the Collection-name link still included the origin return key after a real in-component move to
  Duplicate.

Final component tests control only the relevant delay/failure: deferred B membership and one
synthetic B list rejection. They inspect the rendered editor before resolution, after success,
after failure and after Retry. Existing late-A success/rejection, overlapping finalizer/busy and
destroyed-view regressions remain in the same focused run. The actual Router test uses the existing
link and real `CollectionsPage`, not a reconstructed query helper.

The final focused run reports `139/139` across five affected files. The full application suite was
run once after final application code and reports `635/635` across `94` files.

## Real server journey

The isolated PostgreSQL + Garage + worker + FastAPI + optimized Angular path passed `1/1`:

1. restored the original Collection/search/gallery snapshot and traversed its item with browser
   Back/Forward;
2. preserved the R3C.1 dirty draft and Catalogue-unlink behavior, then saved the overview;
3. used the real holding-role endpoint to move the physical item into Duplicate;
4. inspected the actual Collection-name link and proved it carried current Collection +
   `section=duplicate` with no origin return key;
5. clicked that link and asserted the rendered Duplicate tab, blank explicit-destination search and
   the moved item;
6. returned to the item, used the ordinary top return link and proved the captured Collection
   search was restored without pretending the duplicate still matched it;
7. returned the item to Collection through the real endpoint and retained the existing immutable
   browser-history, upload/order/primary/delete/retry/RU fallback journey.

The only controlled API failure remains the previously accepted `503` on the media-list GET after
a successful real DELETE. It is not used to fake any successful R3C.2 mutation or navigation.

Fixture verification found both reference physical items, zero active/failed private media and two
Catalogue publications. Exact cleanup removed `2` synthetic private-media rows and completed
`16/16` targeted object deletions without a bucket scan or broad prefix deletion.

## Real local/offline journey

The browser-local path passed `1/1` with real IndexedDB and no API mutations. It created item A with
three original PNGs, kept the third image primary while moving it first, then created item B with a
different original PNG. It opened B → A → B → A and asserted each photo grid contained only the
current item's filenames/bytes. It then retained the accepted full reload and RU offline localized
PWA restart, including primary/order and loaded-byte assertions.

This successful journey proves ordinary storage/browser integration. Deferred component tests,
not the happy-path browser timing, are the deterministic proof for the pending/rejection race.

## Executed versus inherited gate

| Gate                           | Status                                     | Result / provenance                                                  |
| ------------------------------ | ------------------------------------------ | -------------------------------------------------------------------- |
| two-finding red baseline       | executed on required base                  | `3 failed / 96 passed`; raw output retained                          |
| focused Angular                | executed after final application code      | `5` files / `139` tests pass                                         |
| full Angular                   | executed once after final application code | `94` files / `635` tests pass                                        |
| lint / changed-file formatting | executed                                   | pass / pass                                                          |
| RU/EN parity                   | inherited because no strings changed       | unchanged `3,609 / 3,609`                                            |
| optimized localized web        | executed                                   | pass; initial `678.28 kB`, item `226.53 kB`, Collection `89.62 kB`   |
| optimized localized native     | executed                                   | pass with the same warning categories; build only, not a device test |
| real server browser            | executed                                   | `1/1`; actual role mutations and route/list assertions               |
| real browser-local             | executed                                   | `1/1`; two IndexedDB items plus reload/offline path                  |
| backend/privacy                | unchanged and inherited                    | cumulative R3B `57fda5ac...` and accepted R3C/R3C.1 unchanged paths  |
| schema                         | executed                                   | sole/current `20261029_0067`; no drift/new operation                 |
| production / real data         | prohibited                                 | unchanged and `NOT TESTED`                                           |

## Visual review, warnings and limitations

Only `10-local-item-boundary-en-dark-320.png` is new. It was inspected at original resolution after
the browser had asserted one B photo, no A filename in B's gallery, loaded pixels and no document
overflow. R3C/R3C.1 captures are inherited because this package adds no style or broader layout
change.

- Initial bundle is `678.28 kB` against the inherited `500 kB` warning and `1 MB` error threshold,
  an increase of `1.68 kB` from R3C.1. Existing stylesheet warnings remain; no hard budget failed.
- `media-review-page.scss` and `catalogue-item-workspace-page.scss` remain at `8.00 kB`, not above
  the hard component error threshold. No styles were moved globally to evade budgets.
- Failure copy reuses the existing bounded local-operation message and Retry translation. No new
  locale unit was added; RU/EN `3,609 / 3,609` is inherited exactly.
- Native evidence is an optimized build, not physical-device acceptance.
- The package does not claim every browser scheduler interleaving; controlled deferred component
  regressions provide that proof.
- R3D Navigator, selected Collection scope/Analytics and broad R6 polish remain deferred and
  unauthorized.

## Evidence and stop

The ignored root `artifacts/renovation-2026/R3C2-20261030-01/` contains raw red/final logs and exit
statuses, Playwright JSON, the inspected original, fixture verification/cleanup, schema checks and
stopped-stack evidence. The sanitized ZIP is generated after the final documentation commit so it
can record exact application, browser-harness and documentation SHAs without changing repository
history.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, release candidate, real-data mutation or R3D work occurred. Stop after the normal branch
push pending independent acceptance.
