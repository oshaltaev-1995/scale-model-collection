# R4B.2 — Portable Cancellation Cleanup & Acceptance Evidence

**Date:** 2026-10-30

**Status:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r4b2`

**Base:** `9a147c7e751cbe123305615de2166e79383e12a9`

**Tested backend application:** `e5180da`

**Tested browser/evidence harness:** `452ba17`

**Alembic:** unchanged sole/current head `20261030_0069`

**Production:** unchanged and `NOT TESTED`

## Disposition of R4B.1

R4B.1 remains a historical local `PASS`, while independent review records `NEEDS FIX` at the
R4B.2 base. Its per-attempt namespace, overlap winner safety, list/navigation fencing,
generation-reuse `409`, focus flow and expired-state behavior are accepted and preserved. The
remaining defect was narrower: worker lease loss cancels `apply_restore`, but a blocking S3 write
delegated through `asyncio.to_thread` can finish after the coroutine is cancelled. The previous
exception paths did not retain or reconcile that exact attempt identity.

R4B.2 closes that cancellation boundary and supplies only the previously missing contract and
visual evidence. It does not change ADR-R4-001, recovery duration, public DTOs, local deletion,
schema or product policy.

## Cancellation contract

Every Portable attempt still owns an isolated storage namespace. Each storage `PUT` now runs in a
shielded task. If the restore task is cancelled, the write receives a bounded 30-second settle
window before exact reference-aware cleanup decides what can be deleted.

- A settled, unadopted attempt key is removed exactly and idempotently.
- A key adopted by committed `Media` or `MediaDerivative` rows is preserved.
- Cancellation is always re-raised; cleanup never turns lease loss into false success.
- A durable completed restore remains completed, and replay returns the same result without a
  second aggregate or deadline extension.
- A write that outlives the foreground bound retains a strong task reference and its exact
  restore/attempt/key identity, then receives deferred reference-aware reconciliation.
- A failed delete records the exact restore UUID, attempt UUID and outstanding key list. The same
  cleanup helper can retry those keys without touching a committed winner.

The foreground bound is not a claim of protection against an abrupt process/host death. The
package deliberately does not add a general durable cleanup queue. An operator can use the exact
recorded identity after a persistent storage outage; a host loss during the in-memory deferred
reconciliation remains an explicit residual limitation.

## Finding → correction → regression map

| Finding                                                       | Correction                                                                                  | Direct evidence                                                                                                                      |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Cancellation after a completed attempt `PUT` bypasses cleanup | explicit `CancelledError` path and exact reference-aware cleanup                            | real PostgreSQL/Garage `apply_restore` cancellation after original write; cancelled namespace absent                                 |
| `to_thread` S3 `PUT` can complete after an immediate delete   | shield the actual write and settle it before cleanup                                        | blocking real Garage client `put_object` released only after cancellation; no reappearing object                                     |
| Cancellation around commit could delete a winner              | resolve database references before each exact delete                                        | cancelled post-adoption restore remains `COMPLETED`; original/derivatives readable; replay creates no duplicate or extended deadline |
| Cleanup failure loses operational identity                    | exact keys in exception/log and safe retry through the same helper                          | controlled delete failure over real Garage, exact log assertions, successful retry, no winner mutation                               |
| A write exceeds the foreground settle bound                   | strong-reference deferred reconciliation with exact restore/attempt/key event               | controlled 10 ms bound, exact deferred event, late write settles, exact key removed                                                  |
| Owned mistaken-removal evidence was incomplete                | parameterize retained-media/purge retry and add state/scope contracts                       | owned and terminal media recovery/purge cases; invalid database states; one/selected/All Navigator and Analytics                     |
| Dark confirmation was captured during a transition            | wait for finite animations and two frames, then assert computed foreground/background/focus | settled EN 390 and RU 320 originals; real computed Dark colors and 3 px focus outline                                                |

## Evidence attribution

- The active-item overlap test proves one winning aggregate and readable committed original and
  derivative bytes in both memory and Garage variants. The deleted cancellation/adoption fixture
  separately proves one fresh deletion generation and one purge job.
- Delayed A → B list navigation remains proved by the inherited R4B.1 Angular/Router tests. The
  real browser run uses one controlled post-restore list `503`; it is not described as the A → B
  scenario.
- Browser byte equality requests the delivered `detail` derivative. Original and other derivative
  readability is established by the PostgreSQL/Garage integration tests.
- The final backend command collected `23` parametrized cases exactly once. Earlier R4B.1 totals
  such as `10 + 23 + 2 + 2` are historical run totals, not a claim of 37 unique tests.
- The RU expiry screenshot inherited from R4B.1 uses a simulated client clock; server deadline,
  restore and purge behavior are integration evidence.
- The local native confirmation remains a text assertion plus a separate editor screenshot; no
  screenshot is claimed to contain the dismissed native dialog.

## Verification and compatibility

The exact final selector set produced `23 passed` on isolated PostgreSQL/Garage. It includes nine
Portable cases (v1.3 round trip, commit/post-commit boundary, memory/Garage overlap and five
cancellation cases), eight lifecycle cases, two retained-media/purge cases, two worker lease cases,
one ShareLink case and one public/Exchange case. Ruff format/check passed for `470` files and strict
mypy passed for `177` source files.

Alembic current/heads/check reports only `20261030_0069` and no drift. R4B's `0069`
downgrade/upgrade result is inherited because no model or migration changed.

No frontend application source, styles or localization changed. The final real browser journey is
`1/1`; harness lint/format passes. The following R4B.1 gates are inherited by exact application
provenance `28f01906769a52f584df429f52300e00bc7c16cd`: full Angular `683/683`, i18n
`3,697/3,697`, optimized localized web/native builds and initial bundle `685.73 kB`. Native remains
a build result, not device acceptance.

## Visual evidence

Only the two changed originals were retained as new acceptance evidence:

| Screenshot                            | SHA-256                                                            | Settled assertion                                                               |
| ------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| `02-mistaken-confirm-en-dark-390.png` | `47c661fc91e1df4b7eda5ff9d69126536d55b8d72d96b87602b4f1108c51da05` | enabled EN Dark control, readable foreground/background, visible keyboard focus |
| `08-mistaken-confirm-ru-dark-320.png` | `ee12be99639f1f82684b3435e1baf113423a6b0ec489e5f4e8ce649bd9156397` | same settled state in narrow RU layout without horizontal overflow              |

Computed style in both captures: foreground `rgb(255, 208, 203)`, background
`rgb(50, 24, 23)`, border `rgb(143, 92, 87)`, opacity `1`, and a focused 3 px solid
`rgb(240, 154, 130)` outline. Both originals were inspected at original resolution. The settled
presentation passes, so no application color change was made.

## Cleanup and stop boundary

Every cancellation regression tracks and verifies its exact attempt/source/committed keys; the
controlled failure is retried by exact key. After later test fixture resets, the final idempotent
browser-fixture cleanup completed `6/6` known key deletes with no retry key. The isolated
automation containers, network and all three package volumes were then removed and verified
absent. Manual development and production data were not accessed.

Evidence root: `artifacts/renovation-2026/R4B2-20261030-01/`. The archive checksum is intentionally
kept in the external `.sha256` sidecar to avoid a circular payload hash.

Stop after R4B.2. R4 closeout, local recovery, transfer work, R5/R6/R7/R8, PR, main merge, release
and deployment remain unauthorized. Independent acceptance is pending.
