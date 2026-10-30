# R4B.1 — Portable Media Safety & Removal State Continuity

**Date:** 2026-10-30  
**Status:** local `PASS`; independent acceptance pending  
**Branch:** `codex/renovation-r4b1`  
**Base:** `248e5266fe94b41fded83c1a2dab29d65d637948`  
**Tested application and browser harness:** `28f01906769a52f584df429f52300e00bc7c16cd`  
**Alembic:** unchanged sole head `20261030_0069`  
**Production:** unchanged and `NOT TESTED`

## Disposition of R4B

R4B's original repository run remains a historical local `PASS`, but independent review marked it
`NEEDS FIX` at the package base. R4B.1 closes the two demonstrated defects and the bounded API/UX
gaps without changing the five Owner-approved ADR-R4-001 policies:

1. overlapping Portable apply attempts could share deterministic storage keys, allowing a failed
   attempt to delete bytes already adopted by a winning attempt;
2. delayed list removal/restoration callbacks could refresh a different navigation and a confirmed
   mutation followed by a failed read could leave the old row visible;
3. a known non-current deletion generation could reach a retained job uniqueness conflict;
4. the confirmation/recovery surface lacked the required focus and expired-deadline clarity.

## Implemented contract

### Attempt-owned Portable media

Each `apply_restore` invocation receives a fresh attempt UUID. Every original and derivative is
written under the isolated namespace
`restores/{owner}/{restore}/attempts/{attempt}/media/{media}/...`. The database transaction adopts
the exact winning keys; another attempt never overwrites them.

Cleanup is reference-aware and bounded:

- intended keys are registered before `PUT`, so ambiguous storage failure is still cleanable;
- current `Media` and `MediaDerivative` references are checked in PostgreSQL in chunks of at most
  500 keys before deletion;
- only unreferenced keys belonging to the current attempt are deleted by exact key;
- `StorageNotFound` is idempotent;
- persistent cleanup failure raises `RestoreAttemptCleanupFailed`, logs the exact restore/attempt
  IDs and object count, and never rewrites a completed restore;
- completion/result, imported aggregate, recovery generation and purge job remain single and
  stable. A losing attempt that observes the durable result returns `restore-completed` only after
  cleaning its own unadopted namespace.

This is deliberately not a new import/job framework. A persistent object-store deletion outage
still needs an operator retry against the logged isolated attempt namespace; it cannot damage the
winner's referenced bytes.

### Removal generation reuse

The soft-delete command now rejects any owner/item/purpose purge idempotency key already retained
for a historical generation with stable `409 DELETION_GENERATION_REUSED`. An exact repeat of the
currently active deletion remains idempotent. The rejection changes no item state, audit row or
background job and does not catch unrelated integrity errors as success.

### List continuity after confirmed mutation

List commands capture the exact component lifetime, navigation generation and canonical Navigator
signature. Their success, error and finalizer paths are ignored after A → B, Back/Forward to a
different state, or component destruction.

For a matching current view, the authoritative mutation response is applied immediately:

- confirmed removal deletes the row from the active owned section and updates bounded counts;
- confirmed restore removes the row from Recently Deleted and updates bounded counts;
- the subsequent item read is a separate refresh and preserves the already confirmed outcome if it
  fails;
- read failure remains visible with a safe Retry; the mutation is never replayed;
- Collection metadata is not reloaded, so unrelated unsaved Collection settings and canonical
  search/filter/page state survive.

### Bounded UX correction

- The guided Remove choice remains intact.
- The mistaken-entry consequence copy is shorter while retaining the 30-day window, permanent
  record/photo/history deletion, conditional public/share/Exchange reappearance and the rule that
  revoked access stays revoked.
- Choice → confirmation, Back, real-outcome steps, Escape and close now have deliberate focus
  movement/restoration and a tested focus trap.
- Enabled destructive controls are visually distinct from disabled controls in Light/Dark.
- An elapsed deadline removes the Restore action and displays an explicit localized “Recovery
  period ended” state; backend validation remains authoritative.
- Local IndexedDB deletion remains immediate and explicitly irreversible. No local trash or server
  recovery promise was introduced.

## Finding → correction → regression map

| Finding | Correction | Direct evidence |
| --- | --- | --- |
| Shared restore keys allow a losing attempt to delete winner bytes | Per-attempt namespace, exact-key reference-aware cleanup, immutable completed result | deterministic barrier/event test through real `apply_restore`, parametrized Memory/Garage; original and derivatives read through committed rows |
| Late list callback mutates another route/draft | navigation generation + semantic signature + lifetime fence | Angular DOM/service tests for delayed success/error, A → B → Back → Forward and destruction |
| Confirmed mutation + refresh failure shows stale row | adopt mutation response before independent read refresh | Angular removal and restoration failure/Retry tests; real browser injected one post-restore list `503` while mutation/media path stayed real |
| G1 reused after G1/G2 cycles reaches DB conflict | reject every known historical purge idempotency key | real PostgreSQL API G1 → restore → G2 → restore → G1 regression; state/job/audit unchanged |
| Missing direct removal/public boundary evidence | extend existing actual endpoint fixtures | owned/duplicate removal-vs-disposition race, expiry, ShareLink/public/Exchange suppression/restoration and revoked-link persistence |
| Recovery focus/deadline state ambiguous | deliberate focus transitions, enabled styling, deadline gate | Angular keyboard tests and real 320/390 browser states |

## Verification

Executed on isolated PostgreSQL/Garage/FastAPI/worker/Angular infrastructure:

- focused backend correction group: `10 passed` (including two memory/Garage overlap cases and two
  curated/duplicate concurrency cases);
- affected backend compatibility group: `23 passed`;
- focused public/share/Exchange group: `2 passed`;
- dedicated Portable overlap group: `2 passed`;
- Ruff format/check: `470` files; strict mypy: `177` source files;
- focused Angular: `159/159`; complete Angular: `683/683` in `94` files;
- frontend lint and changed-file formatting: pass;
- i18n: `3,697 EN / 3,697 RU`;
- optimized localized web and native builds: pass, unchanged warnings and budgets; initial bundle
  `685.73 kB` (`+0.39 kB` from R4B's `685.34 kB`);
- real isolated browser journey: `1/1`, including real private bytes, same UUID/media ID across
  remove/restore, route/read-failure fencing, keyboard confirmation, deadline state, stale command
  rejection and deleted server → local Portable → fresh server copy;
- Alembic heads/current/check: sole/current `20261030_0069`, no drift. R4B's successful local
  downgrade/upgrade proof is inherited because schema/migration files did not change.

The browser's delayed/read-error response is a narrow controlled fault injection. The mutation,
PostgreSQL rows, object bytes, worker processing and Portable import/export remain real isolated
paths. The deterministic overlap is exercised at integration level, not by timing sleeps.

## Evidence and cleanup

Evidence root: `artifacts/renovation-2026/R4B1-20261030-01/`. Seven original viewport screenshots
cover 1440/768/390/320, RU/EN and Light/Dark. Every original was inspected; no horizontal page
overflow or clipped primary action was observed. The 320 px status text wraps inside its card.

The browser harness removed its database fixture during teardown. A retained pre-cleanup observation
therefore found the fixed source row absent; it is preserved rather than hidden. The final
idempotent exact fixture cleanup completed six known object-key delete calls with no retry keys.
The automation containers, network and PostgreSQL/Garage/Mailpit volumes were then removed. Manual
development and production data were not accessed.

## Stop boundary

R4B.1 does not implement local recovery, transfer ownership, R4 closeout, R5/R6/R7/R8, a PR,
main merge, release or deployment. Independent package acceptance remains pending.
