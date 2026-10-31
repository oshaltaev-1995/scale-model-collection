# R5B.1 Saved State, Pagination and Post Removal Concurrency — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5b1` from exact R5B checkpoint
`85cb7b698a4627648da95a8cc29d223c8a2d8b62`

**Tested frontend application:** `1bcae640a22e19b4a433b78525c57559d24e3bdc`

**Browser/evidence harness:** `e388fe29c438d312161b5b4ad8f468390c9e19e5`

**Final tested backend source:** `a053a76834b0f38ca3494c3d69289e8af08f236e`

**Schema:** unchanged sole/current Alembic head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R5B.1 closes all four independent findings while preserving the accepted Unified Saved boundary.
Rows/count/cursor now belong to their exact route state; pagination Previous uses a known Saved
predecessor; late removal responses reconcile by typed relationship without changing a later
visit; and every affected SavedPost write uses one User-first serialization order.

The original R5B local PASS is retained as historical evidence and marked independent
`NEEDS FIX`. The corrected package is locally green but still awaits independent acceptance. The
full behavior map is in the
[R5B.1 package](../packages/R5B1-saved-state-navigation-concurrency.md).

## Red baseline

| Finding | Exact pre-fix evidence                                                                                                                                                          |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F1–F3   | real Angular project stack: `10` tests, `4 failed`, `6 passed`; failures demonstrate foreign filter/page data, arbitrary Previous and double-decrement/stale-callback authority |
| F4      | deterministic real PostgreSQL interleaving reached `DeadlockDetected` with source Unsave holding User while typed Remove held SavedPost                                         |

Raw logs are retained under `docs/renovation-2026/evidence/R5B1-red-baseline/`. The old independent
frontend probe was not counted as Angular/browser evidence.

## Executed gates

| Gate                              | Actual result                                       |
| --------------------------------- | --------------------------------------------------- |
| focused backend                   | `29 passed` (`14` unit + `15` integration)          |
| Ruff check/format                 | pass on affected backend and existing source tree   |
| strict mypy                       | pass, `179` source files                            |
| focused Angular                   | `47 passed`, `7` files                              |
| final full Angular                | `703 passed`, `95` files                            |
| Angular lint / changed formatting | pass / pass                                         |
| i18n parity                       | `3,710 EN / 3,710 RU`                               |
| optimized localized web/native    | pass/pass; initial `685.73 kB`, unchanged from R5B  |
| real isolated browser             | `4 passed` in `6.4s`                                |
| Alembic heads/current/check       | sole/current `20261030_0069`; no upgrade operations |

The final browser journey uses page size 24 with 26 surviving synthetic public relationships. It
proves page 1 → Next → page 2 → Item → Back to Saved → Previous → page 1 → browser Back/Forward,
including real URL, result identity and focus. A controlled Posts `503` proves that the failed
view contains no previous All rows, total or cursor. API/Angular tests cover the scheduler races;
they are not misrepresented as browser permutations.

The first browser rerun exposed only a harness assertion that assumed query-parameter order. The
assertion was made order-independent, exact fixture cleanup/reseed was performed, and the final
application journey passed `4/4`.

## Backend concurrency evidence

The new PostgreSQL test executes both orderings:

1. typed saved-ID Remove reaches the User serialization first, source Post Unsave waits;
2. source Post Unsave reaches it first, typed Remove waits.

Both requests finish successfully, exactly one relationship mutation and quota event are recorded,
the second request becomes a no-op, and no deadlock/500 occurs. A subsequent Save creates a new
relationship ID; retrying the earlier ID does not remove it or consume an event. Existing source,
foreign/no-op, `429`, participant/CSRF and Community-OFF regressions remain green.

## Screenshots

| Original                            | SHA-256                                                            | Claim                                                   |
| ----------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------- |
| `01-neutral-post-ru-dark-320.png`   | `f07eb8c33da3fde440c71c8ef407d48983a4cf2da340f5a31e673ce7ee3779a6` | concise target-free neutral state and exact Remove copy |
| `02-posts-error-en-light-1440.png`  | `27166fe4402c9d37eac2cbfb9bd5702f29fee4c2e18be8041d4c2175624d1da6` | Posts error with no foreign rows/count/pagination       |
| `03-page-2-return-en-light-768.png` | `2bb1f26d122735524fb2be666fa1f32d9097ef84d0ed49f09eeb7d8c66bd27b9` | actual page two, total 26 and restored keyboard focus   |

All originals were inspected at source resolution. Their CSS viewports are 320×760, 1440×900 and
768×900 respectively. No horizontal overflow was observed. The tall inherited no-image regions
and tablet/header whitespace remain explicitly deferred to R6.

## Inherited and corrected evidence

The R5B 10k query campaign is inherited because this package does not change aggregate SQL,
enrichment or response shape. Its results apply only to the recorded one-author/one-viewer
synthetic dataset without media; they are not a production SLA or universal query guarantee.

The old R5B browser was Community ON. It soft-deleted a Post and removed the neutral relationship;
the Community source Saved endpoint returned `200` before and after. Community OFF remains real
PostgreSQL integration evidence, not browser evidence. The R5B `28` backend count is corrected to
`14` unit + `14` integration. Browser/benchmark fixtures create no storage objects; this is not
presented as a separate object-store inventory.

## Evidence and cleanup

- evidence directory: `artifacts/renovation-2026/R5B1-20261031-01/`
- raw gates: `logs/`
- browser JSON: `metadata/playwright-results.json`
- original screenshots: `browser/real/`
- red baseline: `docs/renovation-2026/evidence/R5B1-red-baseline/`
- payload manifest, verified ZIP and external ZIP checksum: recorded beside the evidence directory

The fixture creates zero storage objects by design. Final cleanup targets only its exact synthetic
IDs; residual database rows must be zero before the stack is removed. The final cleanup and
stopped-stack records are included in the archive.

## Limitations and stop

The optimized builds retain inherited budget warnings. `community-page.scss` remains `4.49 kB`,
below the unchanged `8 kB` hard limit; the initial bundle remains `685.73 kB`. No budget was raised
or optimization disabled. Native is build evidence only.

R5B.1 is local `PASS`, independent acceptance pending. Production remains unchanged and
`NOT TESTED / NOT DEPLOYED`. No PR, main merge, migration, release, R5C/R5D/R5E/R6/R7/R8 or
deployment was started.
