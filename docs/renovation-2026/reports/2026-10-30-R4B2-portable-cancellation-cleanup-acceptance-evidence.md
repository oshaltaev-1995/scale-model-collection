# R4B.2 run report — Portable Cancellation Cleanup & Acceptance Evidence

**Run date:** 2026-10-30 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Base:** `9a147c7e751cbe123305615de2166e79383e12a9`

**Backend implementation and tested application:** `e5180da`

**Browser/evidence harness:** `452ba17`

**Branch:** `codex/renovation-r4b2`

**Alembic:** unchanged sole/current head `20261030_0069`

**Production:** unchanged and `NOT TESTED`

## Outcome

R4B.1 remains historical local `PASS` / independent `NEEDS FIX`. Independent review accepted its
overlap, list/navigation, generation-reuse, focus and expiry corrections but demonstrated that
`asyncio.CancelledError` could leave an attempt-owned private object after worker lease loss.

R4B.2 now fences the underlying blocking storage operation, reconciles only the exact cancelled
attempt after the actual write outcome is known, preserves any database-adopted winner and always
propagates cancellation. Failed or deferred cleanup retains exact restore, attempt and key identity
instead of silently losing it.

## Red baseline

The exact base was executed against the four initial behavior-level cancellation regressions. It
produced `3 failed, 1 passed`: cancellation after an uploaded object, cancellation during a
continuing blocking `PUT`, and exact cleanup-failure identity failed; cancellation after committed
adoption already preserved the winner. The retained baseline is
`red-baseline/portable-cancellation.log`.

The bounded deferred-reconciliation case was added after the foreground-timeout implementation;
it is not misrepresented as an independently known baseline defect.

## Direct final regressions

All tests below use actual `apply_restore`. Garage cases use isolated PostgreSQL and real S3 API
operations. Barriers/events control scheduling; no timing sleep is used as proof.

1. Cancel after the original object has settled: cancellation propagates and every unadopted exact
   attempt key is absent.
2. Cancel while the blocking Garage client `put_object` is still running: the thread completes,
   cleanup then runs, and the object cannot reappear after cleanup.
3. Cancel around successful adoption of a deleted source: durable result remains `COMPLETED`, one
   imported aggregate, one new deletion generation and one purge job remain, all adopted bytes are
   readable, and replay neither duplicates nor extends the deadline.
4. Inject one exact delete failure: the event records restore UUID, attempt UUID and exact key; an
   exact retry removes it without touching a winner.
5. Force the bounded settle timeout: the deferred event retains exact identity, holds a strong task
   reference and removes the key after the late write settles.

The prior memory/Garage overlapping `StorageError` test and the separate commit/post-commit
exception regression were rerun because they protect different boundaries.

## Exact final selector coverage

One final command collected `23` parametrized cases, with no additional totals added to imply
unique-test inflation:

- `test_portable_v13_restore_round_trip_photos_duplicates_and_tenant_isolation`;
- `test_portable_apply_commit_boundary_is_atomic_and_retry_preserves_deleted_media`;
- `test_overlapping_portable_apply_failure_cannot_delete_winner_media[memory|garage]`;
- all five `test_cancelled_portable_*[garage]` cases;
- `test_concurrent_mistaken_removal_and_disposition_never_mix_states[collection|duplicate]`;
- `test_archive_soft_delete_restore_and_idempotent_purge`;
- `test_mistaken_entry_exact_generation_repeat_and_aba_safety[collection|duplicate]`;
- `test_known_historical_deletion_generation_reuse_is_rejected_without_changes`;
- `test_collection_item_deletion_constraint_rejects_invalid_three_state_combinations`;
- `test_mistaken_entry_membership_is_consistent_for_navigator_and_analytics_scopes`;
- `test_item_recovery_preserves_media_and_final_purge_retries_storage_cleanup`
  `[mistaken_entry|terminal_archive]`;
- `test_expired_lease_reclaims_and_fences_stale_worker` and
  `test_long_handler_renews_lease_before_expiry`;
- `test_share_access_fails_closed_for_account_and_resource_lifecycle`;
- `test_eligibility_counts_and_public_failures_are_current_and_non_disclosing`.

The new owned-media case retains personal media and private history through recovery, then proves
exact purge plus retry after a controlled storage failure. The database constraint case rejects
four invalid three-state combinations. The scope case proves mistaken removal and restore across
legacy one-Collection, selected and All Navigator plus the corresponding Analytics modes without
changing ownership, money or currency rules.

## Gate results

| Gate                                    | Result and evidence type                                                                               |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Exact-base cancellation baseline        | `3 failed, 1 passed`; direct red reproduction                                                          |
| New cancellation regressions            | initial `4 passed`, bounded-deferred `1 passed`; direct real PG/Garage with controlled barriers/faults |
| Final exact selector set                | `23 passed in 17.12 s`; direct, unique collected cases                                                 |
| Ruff format / check                     | `470` files / pass                                                                                     |
| Strict mypy                             | `177` source files / pass                                                                              |
| Browser harness lint / format           | pass / pass                                                                                            |
| Real isolated browser                   | `1 passed in 11.1 s`; real PostgreSQL/Garage/FastAPI/worker/Angular plus one controlled list `503`     |
| Alembic current / heads / drift         | sole/current `20261030_0069`; no new operations                                                        |
| Full Angular / i18n / web+native builds | inherited `683/683`, `3,697/3,697`, optimized pass at exact unchanged app `28f0190...`                 |

No frontend application source, styles, strings or budgets changed. The inherited initial bundle is
`685.73 kB`; no build or device claim is expanded. R4B's successful local `0069`
downgrade/upgrade is inherited because schema and migration files are unchanged.

## Evidence truthfulness

- The active overlap fixture proves one aggregate and readable committed bytes; deleted adoption
  separately proves generation and purge-job uniqueness.
- A → B delayed-navigation isolation is inherited Angular/Router evidence. The final browser uses
  one controlled failed read after restore, not delayed A → B navigation.
- Browser byte equality is the delivered `detail` derivative; integration tests prove originals
  and other derivatives.
- Dark confirmation captures wait for finite animations plus two animation frames and assert actual
  enabled foreground/background/focus. No color change was necessary.
- The inherited RU expiry image is a simulated client-clock presentation; server deadline behavior
  is proved through integration.
- The native warning is asserted as dialog text and a separate editor screenshot, not as a claim
  that a dismissed native dialog appears in the image.

## Visual inspection

| Screenshot                            | SHA-256                                                            | Result                                    |
| ------------------------------------- | ------------------------------------------------------------------ | ----------------------------------------- |
| `02-mistaken-confirm-en-dark-390.png` | `47c661fc91e1df4b7eda5ff9d69126536d55b8d72d96b87602b4f1108c51da05` | settled EN Dark enabled control and focus |
| `08-mistaken-confirm-ru-dark-320.png` | `ee12be99639f1f82684b3435e1baf113423a6b0ec489e5f4e8ce649bd9156397` | settled RU Dark narrow layout and focus   |

Both originals were inspected. Computed styles report foreground `rgb(255, 208, 203)`, background
`rgb(50, 24, 23)`, border `rgb(143, 92, 87)`, opacity `1` and a visible 3 px focus outline. No
horizontal overflow or clipped confirmation action was found.

## Cleanup and residual limitation

Each cancellation test tracks its exact source/attempt/committed objects and asserts their final
state. The controlled delete failure is followed by a successful exact retry. After subsequent
fixture resets, final idempotent cleanup completed `6/6` known browser-fixture key deletes with no
retry key. Compose shutdown removed and verified absence of the isolated containers, network and
PostgreSQL/Garage/Mailpit volumes.

The 30-second foreground bound is deliberate. If a write exceeds it, in-process deferred
reconciliation retains exact identity. Abrupt host/process loss during that in-memory task is not
claimed safe; operators must use the exact logged restore/attempt/key data. No general durable
cleanup queue was added.

Evidence root: `artifacts/renovation-2026/R4B2-20261030-01/`. The ZIP checksum is stored in the
external `.sha256` sidecar after documentation finalization, avoiding a circular manifest.

## Stop

R4 closeout, local recovery, transfer work, R5/R6/R7/R8, PR, main merge, release and deployment did
not start. Independent acceptance remains pending.
