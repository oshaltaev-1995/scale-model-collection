# R4B run report — Recoverable Mistaken-entry Removal

**Run date:** 2026-10-30 (Europe/Helsinki)  
**Base:** `6e37cc7c35ad820aa6d9b8efd6ec10ec1649082d`  
**Branch:** `codex/renovation-r4b`  
**Tested application/browser-harness revision:** `08d191a40c7f7ba9daeda43bc557afec72297b2a`  
**Result:** local `PASS`; independent acceptance pending  
**Production:** unchanged and `NOT TESTED`

## Result

The approved owned-item exception is implemented without fabricated lifecycle history. Removal,
restore and purge use an exact persisted generation; the same generation does not extend its
deadline or duplicate jobs/audit, and prior generations fail stale after ABA. Portable deleted
copies receive a single fresh generation in the same transaction as their durable restore outcome.
The Owner flow is one Remove entry with truthful outcome/mistake choices, visible 30-day/permanent-
loss and permission-reappearance consequences, and a deadline-labelled Recently Deleted state.

## Executed verification

- Backend changed-file Ruff format/check and mypy: `PASS` (`470` formatted files checked,
  `177` typed source files).
- PostgreSQL/Garage focused integration: `62 passed` across lifecycle, Portable, Wishlist,
  personal-image, private-media and Tag regressions.
- Alembic: `0069` sole/current; isolated `0069 -> 0068 -> 0069`; `alembic check` reports no drift.
- Focused Angular service/item/list/local tests: `172 passed`.
- Full Angular suite: `676 passed` in `94` files.
- Angular lint and RU/EN parity: `PASS`; `3696 / 3696` messages.
- Optimized localized web and native builds: `PASS`; initial bundle `685.34 kB` (`+0.05 kB`
  versus accepted R3F.1 `685.29 kB`). Existing budget warnings remain; no budget was relaxed.
- Real isolated PostgreSQL + Garage + worker + FastAPI + optimized Angular + Playwright: `1/1`.
  It removed the synthetic owned item, observed Recently Deleted, restored the same UUID, repeated
  removal, proved the prior restore generation receives `409 ITEM_STATE_STALE`, and restored the
  current generation.

## Visual evidence inspected at original resolution

1. `01-remove-choice-en-light-1440.png` — desktop EN decision.
2. `02-mistaken-confirm-en-dark-390.png` — narrow dark confirmation and visible consequences.
3. `03-recently-deleted-en-dark-390.png` — narrow card with truthful purpose/deadline.
4. `04-remove-choice-ru-light-768.png` — RU tablet decision.

No horizontal overflow was found in the checked narrow confirmation. The screenshots are synthetic
and contain no real user data. SHA-256 values are in the evidence manifest.

Evidence archive: `artifacts/renovation-2026/R4B-20261030-01.zip`; SHA-256
`dbdd879cdc60990b524dc72c782713ee7e08933ea54e7c456b6da8df969e10ba`. The archive passed
`unzip -t` and contains a non-circular payload hash manifest.

## Cleanup and limitations

Exact fixture cleanup removed all six known Garage objects and fixture rows; the isolated automation
stack and its three named volumes were stopped/removed. The normal development database/store and
production were untouched. Native output was built but not tested on a physical native device.
Local/offline recovery, transfer/exchange ownership, full production/R8 gates and deployment remain
out of scope. Independent acceptance is still required.

## Git checkpoint

Implementation commits are reviewable backend and frontend/harness slices, followed by this
documentation checkpoint. Final local/upstream/remote equality, divergence and exact SHAs are
recorded after the normal push in the evidence summary and final handoff.
