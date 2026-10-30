# R4B.3 — Portable Adoption Cancellation Fence

**Date:** 2026-10-30

**Status:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r4b3`

**Base:** `0d5d2bc2095bae447e67b7cc9163fb9f5e10d118`

**Tested backend application:** `7471f434d361ec2d6f9a47d41c27e481a84f9f59`

**Inherited frontend application:** `28f01906769a52f584df429f52300e00bc7c16cd`

**Inherited browser/evidence harness:** `452ba17ac9cb7fe70ea89dc77fde1d850cb14bd3`

**Alembic:** unchanged sole/current head `20261030_0069`

**Production:** unchanged and `NOT TESTED`

## Historical disposition

R4B.2 remains a historical local `PASS`, while independent review records `NEEDS FIX` at this
package's exact base. Its continuing-`PUT` settling, deferred write reconciliation, exact recovery
identifiers, owned lifecycle coverage, settled Dark screenshots and corrected evidence attribution
are accepted and preserved. The remaining defect was one narrower transaction-exit race:
reference-aware cleanup could run while SQLAlchemy's shielded PostgreSQL commit was still in
progress, see no committed references and delete the restored original plus derivatives before the
commit made those references visible.

R4B.3 changes only that adoption/cancellation boundary, its direct integration regressions and
bounded programme documentation. The five accepted ADR-R4-001 decisions, UI, schema, recovery
duration and public/private projection rules are unchanged.

## Exact outcome fence

`apply_restore` now runs the database adoption in a named task and waits through `asyncio.wait`.
Cancelling the caller or losing the worker lease therefore does not cancel the exact adoption task.
The cancellation path waits up to 30 seconds for that task's conclusive outcome before any
destructive cleanup decision:

- successful task completion occurs only after the SQLAlchemy transaction context completed its
  commit; reference-aware cleanup then preserves every adopted original/derivative key;
- a non-cancelled task exception occurs only after transaction exit completed rollback; only then
  may exact unadopted attempt keys be removed;
- an unresolved task retains its restore UUID, attempt UUID and exact key list, plus a strong
  reconciliation-task reference; cleanup is deferred until the adoption outcome is conclusive;
- an explicitly cancelled adoption task is ambiguous because SQLAlchemy's internal shielded
  transaction-exit task may still be running; it is logged with exact identity and the objects are
  retained, never treated as proof of rollback;
- caller cancellation is always propagated. A completed restore is not reported as success to the
  cancelled caller, and replay remains idempotent.

This closes the timing window because the ordinary reference query can no longer execute before
the task that owns the transaction context has completed commit or rollback. Merely repeating an
unlocked `SELECT` while commit is pending would not establish that outcome and is not used.

## Finding → correction → regression map

| Finding                                                              | Correction                                                                      | Direct regression                                                                                                                                                                                           |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cleanup wins the race against SQLAlchemy's shielded transaction exit | separate adoption task plus conclusive task-outcome fence                       | deterministic barrier inside the actual `AsyncSessionTransaction.__aexit__`; exact-base result is cleanup first and four missing committed objects, corrected result is outcome first and all four readable |
| Rollback must not retain a losing attempt or damage a later winner   | wait for actual rollback, then run the existing attempt/reference-aware cleanup | forced real transaction rollback leaves no partial imported aggregate; four loser keys are absent; retry commits a disjoint winner that survives repeated loser cleanup                                     |
| Foreground wait expires before the transaction outcome               | strong-reference deferred adoption reconciliation; no early deletion            | controlled 10 ms bound records exact restore/attempt/four-key identity; all keys remain before resolution; later commit is reconciled without deleting adopted bytes                                        |
| Existing upload cancellation boundaries must remain distinct         | retain R4B.2 write-settling and exact cleanup paths unchanged                   | all five inherited `test_cancelled_portable_*` cases plus the three new adoption cases pass together (`8/8`)                                                                                                |

## Direct and inherited verification

The exact-base red run used actual `apply_restore`, isolated PostgreSQL and Garage, and paused the
real SQLAlchemy transaction exit. It failed with `first_boundary='cleanup'`; after the actual
commit was released, the restore was `COMPLETED` while its original and all three derivatives were
missing. Exact teardown still removed/verified all seven tracked fixture objects.

The corrected focused run passes commit, rollback and deferred-outcome scenarios (`3/3`), and the
combined cancellation run passes all eight distinct cancellation boundaries (`8/8`). One final
explicit selector command collected `26` parametrized cases once: the R4B.2 set of `23` plus the
three new adoption cases. It passed `26/26` on isolated PostgreSQL/Garage. The nine Garage-backed
Portable cases emitted per-test accounting with no failed deletes or remaining tracked keys.

Ruff format/check passed for `470` files and strict mypy passed for `177` source files. Alembic
current/heads/check reports sole/current `20261030_0069` and no drift; no migration was added.
R4B's successful local `0069` downgrade/upgrade evidence is inherited unchanged.

No frontend application, style, localization or browser harness changed. In accordance with the
bounded package, Angular `683/683`, RU/EN `3,697/3,697`, optimized web/native builds and the
`685.73 kB` initial bundle are inherited at exact frontend application `28f0190...`. The R4B.2
real browser journey and its two independently accepted settled Dark originals are inherited at
harness `452ba17...`; they were not rerun or presented as new R4B.3 evidence. Native remains build
evidence, not device acceptance.

## Limits and stop boundary

The bounded and deferred reconciliation tasks are in-process. Abrupt process or host loss during
an unresolved adoption is still not claimed safe, and no general durable cleanup queue or schema
was added. Ambiguity fails safe by retaining exact objects and actionable identity rather than
deleting possibly committed bytes.

Evidence root: `artifacts/renovation-2026/R4B3-20261030-01/`. Its external ZIP checksum avoids a
circular payload hash and is recorded after final documentation is committed.

Stop after R4B.3. R4 closeout, local recovery, transfer work, R5/R6/R7/R8, PR, main merge, release
and deployment remain unauthorized. Independent acceptance is pending.
