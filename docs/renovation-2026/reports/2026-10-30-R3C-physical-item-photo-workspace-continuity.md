# R3C Physical-item and Photo Workspace Continuity — run report

**Run date:** 2026-10-30

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3c` from
`57fda5ac552df68854d4a9d5d69e7469307451e4`

**Tested application code:** `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`

**Final browser harness:** `b3f52b011f31bb56f5c471afdce700077698d709`

**Alembic:** unchanged sole/current head `20261029_0067`; no migration and no drift

## Commits and implementation map

1. `964e19bddbf0ed9b16c6e26d51fa5e5e408b32de` — persisted local primary/order operations,
   deterministic legacy fallback, async/blob-URL fencing and Portable ZIP v1.3 round-trip parity.
2. `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee` — route-driven server item identity, exact async
   fencing, section dirty baselines, accessible navigation guard and bounded Collection return
   context.
3. `b3f52b011f31bb56f5c471afdce700077698d709` — real server and browser-local acceptance harness,
   including explicit PWA controller/manifest readiness before offline reload.

The documentation commit follows these application/test commits. No history was rewritten.

## Finding → correction → regression

| Finding                                                                                                          | Correction                                                                                                                                             | Regression evidence                                                                                                                                          |
| ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Reused `/items/:itemId` component retained the initialization snapshot and allowed late A callbacks to affect B. | Subscribe to route identity, create a new item episode, reset item-owned state, cancel/fence reads and polls, and capture exact IDs for writes.        | Actual Router A → B and Back/Forward component tests; delayed old success/error/finalizer/poll/write completion remain unable to alter B.                    |
| Edit had no persisted-field baseline or navigation guard; section feedback could imply broader success.          | Separate overview/acquisition/packaging/Tags/characteristics baselines, exact success/errors and accessible Stay/Leave plus dirty-only `beforeunload`. | Stay/Leave, Escape/focus, Cancel, clean navigation, server-error draft retention and overview-save-with-other-section-dirty regressions.                     |
| Returning from an item discarded Collection search/filter/sort/page/view/scroll/focus state.                     | Store one bounded, account-scoped session payload behind a validated UUID key and reuse `NavigationScrollService`.                                     | List → item → return, refresh → return, Quick Add, Back/Forward, invalid page and removed-filter-result component/real-browser checks.                       |
| Device-local photos stored primary/order fields but commands and import did not preserve their meaning.          | Item-scoped atomic metadata commands, deterministic fallback/promotion, safe item switching and existing v1.3 import restoration.                      | Service round-trip and mixed-item rejection; component draft-preservation, rapid-switch/blob cleanup and missing-byte errors; real IndexedDB offline reload. |
| Server photo actions needed one coherent keyboard path without disturbing drafts.                                | Retain existing pipeline and expose distinct primary/order/delete controls with stable focus and exact refresh fencing.                                | 1/2-photo component paths, ten-photo quota, backend promotion/privacy integration and real two-byte upload/worker/delete path.                               |

## Executed versus inherited gate

| Gate                             | Status                                     | Result / provenance                                                                                               |
| -------------------------------- | ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| focused Angular                  | executed after final code                  | `6` files / `138` tests pass                                                                                      |
| full Angular                     | executed once after final application code | `94` files / `621` tests pass                                                                                     |
| Angular lint                     | executed                                   | pass                                                                                                              |
| changed-file Prettier            | executed                                   | pass; XLIFF excluded because Prettier has no parser, parity checked separately                                    |
| RU/EN parity                     | executed                                   | `3,609` EN / `3,609` RU, complete                                                                                 |
| optimized localized web build    | executed                                   | pass; initial `674.88 kB`, item lazy chunk `223.12 kB`, Collection lazy chunk `89.53 kB`                          |
| optimized localized native build | executed                                   | pass with the same inherited warning set; not a device test                                                       |
| real server browser              | executed                                   | `1/1`, Ordinary owner, PostgreSQL + Garage + worker + FastAPI + Angular, `6.3 s` final run                        |
| real device-local browser        | executed                                   | `1/1`, actual IndexedDB + localized PWA offline reload, `3.2 s` final run                                         |
| affected backend boundary        | executed                                   | `3/3` private upload/quota/priority/fallback integration tests pass                                               |
| application backend              | inherited where unchanged                  | R3B.1 `9006e012b081c96d9da3ff196ace07b2788a3ecb`; upload/cleanup R3B.2 `68723561ca602e8200be023a09e74dbf7314e979` |
| Home isolation                   | accepted starting checkpoint               | R3B.3 application `2a29b22949a45b6704579e7239e193b6c81f45d6`, cumulative accepted base `57fda5ac...`              |
| schema                           | executed                                   | `heads`, `current` and `check`: sole `20261029_0067`, no new operations                                           |
| production / real data           | prohibited                                 | unchanged and `NOT TESTED`                                                                                        |

## Real server journey

The guarded fixture created only synthetic Catalogue references, an Ordinary owner and its private
Collection. The browser used the real API and object store:

1. searched the Collection, selected gallery mode and opened the exact physical item with a
   validated return key;
2. entered Edit, changed the name, invoked navigation, verified focused **Stay**, preserved the
   draft, saved only overview and restored list search/view/focus through return and Back/Forward;
3. used Quick Add to create a separate standalone physical item with name plus target Collection;
4. uploaded two generated PNG byte streams through intent/upload/finalize; the real worker created
   derivatives;
5. changed the second photo to primary, moved it first, deleted it, verified deterministic
   promotion/focus, reloaded the RU route and deleted the last ready photo;
6. verified the truthful no-private-photo state. No Catalogue/private source boundary changed.

Fixture verification reported both expected physical items and both Catalogue publications, with
no active/failed private media after the completed delete path. Exact cleanup then removed `2`
synthetic private media rows and completed all `16/16` targeted object deletions. It did not scan or
delete a broad prefix. The automation stack was stopped and `docker compose ps` was empty.

## Real local/offline journey

The browser used a fresh isolated profile and real IndexedDB. It created one local Collection and
item, generated three PNGs, selected the third as primary, moved it first and verified the same
order in the editor and card after reload. It then opened the RU localized app, waited for an active
service worker, controller and installed RU manifest, disabled the network, reloaded and verified
the same primary/order and image bytes. Captured API mutations remained exactly `[]`.

This proves browser-local behavior, not synchronization and not a physical iPhone/native-device
run.

## Visual review

Eight original viewport PNGs were inspected at original size:

1. `01-list-context-en-light-1440.png` — applied search, gallery and physical item;
2. `02-unsaved-stay-en-dark-390.png` — focused accessible unsaved-change dialog;
3. `03-two-server-photos-en-light-768.png` — two processed candidates and distinct actions;
4. `04-primary-and-order-en-dark-320.png` — selected primary/order at 320 px;
5. `05-promoted-photo-ru-dark-320.png` — RU promotion after primary deletion;
6. `06-last-photo-removed-ru-dark-390.png` — truthful last-photo empty state;
7. `07-local-primary-order-en-light-390.png` — local order, primary and card thumbnail;
8. `08-local-offline-reload-ru-dark-320.png` — restored bytes/primary/order after offline reload.

Each tested viewport had no horizontal document overflow. The first offline capture was rejected
during manual review because it showed the top of the editor rather than the evidence-bearing photo
area; the final original was recaptured after an explicit accessible scroll target. Screenshot
hashes are in `screenshots.sha256`.

## Warnings and limits

- The optimized initial bundle warning remains: `674.88 kB` versus the inherited `500 kB` warning
  and `1 MB` error threshold. Existing near-limit Catalogue component warnings remain; no hard
  budget failed and R3C did not move component styles globally to evade budgets.
- `item-page.scss`, `collections-page.scss` and the local workspace stylesheet are existing global
  style entries; their source sizes are `28,021`, `29,740` and `14,633` bytes respectively. These
  raw source sizes are not Angular `anyComponentStyle` outputs.
- The browser controls `beforeunload` wording and may suppress it under platform policies.
- Session return context is deliberately browser-session-local and expires after 24 hours. Missing
  storage falls back to normal Collection navigation.
- WebKit was not rerun because PhotoViewer internals did not change. Native acceptance here is a
  build only. Production, real users and real media were not accessed.
- R3D Navigator fields/URL contract, multi-Collection scope, Analytics, lifecycle deletion policy
  and broad R6 design remain deferred and unauthorized.

## Evidence and stop

The ignored root `artifacts/renovation-2026/R3C-20261030-01/` contains raw command logs,
Playwright JSON, screenshots, hashes, executed/inherited gate metadata, fixture results and stopped
stack evidence. A sanitized ZIP is generated after the final documentation commit so it can record
both tested application and final documentation SHAs without circularly changing repository docs.

Production remained unchanged and `NOT TESTED`. No PR, main merge, deployment, production
migration, release candidate, real-data mutation or R3D work occurred. Stop after normal branch
push pending independent acceptance.
