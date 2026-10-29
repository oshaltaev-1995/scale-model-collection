# R3B.2 Bounded Image Recovery & Complete Upload Outcomes

**Date:** 2026-10-29

**Status:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Base:** `codex/renovation-r3b1` at
`c4d08fd7276b74c37072e3279c3526351d6a2941`

**Tested application code:** `68723561ca602e8200be023a09e74dbf7314e979`

**Package branch:** `codex/renovation-r3b2`

**Alembic:** unchanged sole head `20261029_0067`; no drift

## Boundary

R3B.2 closes four bounded findings from independent review of R3B.1. It changes three personal
image UI recovery paths, current-upload accounting, the isolated R3B fixture cleanup and the
existing guarded browser acceptance. It does not change the owner-image projector, application
backend APIs, database schema, storage contract, Catalogue publication eligibility, private-media
ownership, public/share DTOs or the Owner-approved presentation.

R3C, Navigator, multi-Collection scope, Analytics, R6 and production work remain outside this
package.

## Finding → correction → regression map

| Finding                                                                                                                                    | Correction                                                                                                                                                                                                                                                                              | Regression                                                                                                                                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A renewed signed URL and expiry created a fresh automatic-recovery allowance for the same logical image.                                   | Collection, Home and item detail now keep the logical item/link/source/media identity separate from the exact URL/expiry transport revision. The transport still fences callbacks, while only a real logical-source change or explicit Retry resets the one-attempt allowance.          | Actual component tests fail delivery after a successful changed URL **and** expiry; Collection/detail require manual Retry, and two Home occurrences with different initial transports share one safe result. The real browser path aborts two exact derivative deliveries and observes one automatic item metadata GET before manual Retry. |
| A media poll superseded a required replacement request with `projectionRequired=false`, leaving the hero pending forever when both failed. | The unresolved replacement requirement is durable component state across superseding polls. Only a current success clears it; the latest current failure ends pending and exposes Retry.                                                                                                | Timer-controlled actual `requestMedia` flow: ready personal photo + processing row → delete ready photo → overlapping 1.5 s poll → two failures → usable Retry → Catalogue fallback. The removed media ID never returns.                                                                                                                     |
| Validation, upload-intent or rejected direct-upload failures without a retained media ID disappeared from the settled batch result.        | The active attempt records exact retained IDs, failures without IDs and later skipped files separately. Settlement adds only current-attempt outcomes and waits for retained processing/retryable rows.                                                                                 | Valid + oversized yields `1 ready / 1 failed / 0 not uploaded`; valid + rejected direct upload + later file yields `1 / 1 / 1`; the existing retained worker-failure and historical-failure regressions remain green.                                                                                                                        |
| Fixture cleanup swallowed `StorageError`, reported success and allowed seed to continue.                                                   | Cleanup attempts every exact key, treats already-absent objects idempotently, retains precise failed keys/counts, raises after incomplete storage cleanup before deleting database evidence, and returns status 1 at the command boundary. `_seed` cannot continue past that exception. | Deterministic one-key failure proves all exact deletes were attempted and command status is nonzero; absent and successful keys complete normally. The real final cleanup reports `17/17`.                                                                                                                                                   |

## Compatibility and privacy

- The owner-image source order remains ready private photo → eligible Catalogue photograph or
  illustration → placeholder. No bytes are copied between domains.
- URL/expiry remains part of stale-callback validation. Removing it from the retry budget does not
  weaken item, link, source, media or transport fencing.
- Home keeps its compact unavailable state without a new card action. Collection and detail retain
  explicit bounded Retry.
- Upload feedback uses only the active attempt and does not blame retained historical failures or
  double-count a retained finalization failure.
- Fixture cleanup remains restricted to fixed synthetic IDs and exact discovered object keys. No
  prefix deletion or normal-development reset was added.
- Collector surfaces still omit administrative generation/research/rights evidence and show only
  an explicitly required `public_attribution`.

## Verification summary

- pre-fix focused Angular: `6 failed / 106 passed`; pre-fix fixture cleanup: `1 failed / 1 passed`;
- final focused Angular: `3` files / `112` tests pass;
- final full Angular: `93` files / `600` tests pass;
- fixture cleanup: `3 passed`; changed Python Ruff and mypy pass;
- Angular lint, changed-file Prettier and RU/EN parity (`3,596 / 3,596`) pass;
- optimized localized web and native builds pass; initial bundle remains `667.76 kB` with the
  inherited warning set and no new component-style change;
- guarded real PostgreSQL + Garage + worker + API + Angular/Playwright path: `1/1` pass. Two exact
  derivative delivery failures produce one automatic detail refresh, an unavailable state and a
  successful manual Retry;
- fixture verification found three private media rows and two Catalogue publications before exact
  cleanup; cleanup completed all `17/17` object deletions;
- sole Alembic head remains `20261029_0067`; `alembic check` reports no operations.

No application-backend file changed. R3B.2 therefore inherits, rather than reruns, R3B.1's
`32 passed` affected PostgreSQL/S3 application checks and its backend API/query evidence at
application SHA `9006e012b081c96d9da3ff196ace07b2788a3ecb`.

## Evidence and stop

The ignored evidence root is `artifacts/renovation-2026/R3B2-20261029-01/`. It contains the two
recorded red baselines, final logs, real browser JSON, exact cleanup results and one retained
re-capture of the corrected unavailable/Retry state. The four R3B.1 presentation screenshots and
their hashes remain inherited evidence; unchanged presentation was not re-accepted through a new
visual matrix.

Stop after the R3B.2 documentation commit and normal branch push. No PR, main merge, deployment,
production migration, factory execution or automatic R3C is part of this package.
