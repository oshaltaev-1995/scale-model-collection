# R4B.3 run report — Portable Adoption Cancellation Fence

**Run date:** 2026-10-30 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Base/final R4B.2 documentation:** `0d5d2bc2095bae447e67b7cc9163fb9f5e10d118`

**Base R4B.2 backend application:** `e5180da6c4a400800f4fd5327a4c5f27a8b8a216`

**Tested R4B.3 backend application:** `7471f434d361ec2d6f9a47d41c27e481a84f9f59`

**Inherited frontend application / browser harness:** `28f01906769a52f584df429f52300e00bc7c16cd` / `452ba17ac9cb7fe70ea89dc77fde1d850cb14bd3`

**Branch:** `codex/renovation-r4b3`

**Alembic:** unchanged sole/current head `20261030_0069`

**Production:** unchanged and `NOT TESTED`

## Outcome

Independent review retains R4B.2's historical local `PASS` but records `NEEDS FIX` for one exact
commit-boundary defect. Its accepted `PUT`-settling, deferred-write cleanup, exact retry identity,
owned lifecycle tests, settled Dark screenshots and evidence corrections remain unchanged.

R4B.3 makes destructive attempt cleanup depend on the conclusive outcome of the exact adoption
task. Caller cancellation no longer reaches that task. Commit completion exposes authoritative
references before cleanup; rollback completion permits exact unadopted cleanup; a bounded unknown
outcome retains exact keys and reconciles later. Cancellation still propagates to the worker.

## Direct red baseline

The behavior test was added to the exact base while leaving application logic at
`0d5d2bc...`. It used the real PostgreSQL/Garage fixtures, actual `apply_restore` and a deterministic
barrier inside `AsyncSessionTransaction.__aexit__`; there was no timing sleep.

Result: `1 failed` as expected. Cleanup started before the outcome fence; after releasing the real
commit, the durable restore was `COMPLETED` but the exact original, thumbnail, gallery and detail
objects were all missing. The test fixture then deleted and HEAD-verified absence for all seven
tracked exact keys (`failed_delete_keys=[]`, `remaining_keys=[]`). This is separate from the
independent extracted-source control and is the requested actual PostgreSQL/Garage reproduction.

## Direct green regressions

1. **Commit:** cancellation occurs while actual transaction exit is held. Before release, all four
   attempt objects remain. After release, the cancelled caller raises `CancelledError`, the restore
   is `COMPLETED`, one imported item exists, the deleted copy has one fresh generation and one
   matching purge job, and original plus three derivatives are readable. Replay preserves IDs,
   generation and deadline.
2. **Rollback:** the real transaction exit is forced through rollback. No partial imported
   aggregate remains; the four loser keys are absent. A retry commits a disjoint winner, and
   repeating exact loser cleanup cannot delete winner bytes.
3. **Unknown/deferred:** a 10 ms outcome bound expires while commit remains held. The foreground
   caller is cancelled; all four objects remain and the event records exact restore/attempt/key
   identity. The strongly referenced reconciliation observes the later commit and preserves all
   adopted bytes.

The three new cases pass `3/3`; all eight old/new cancellation cases pass `8/8`. The existing
post-commit adoption proof remains distinct and passing.

## Exact final selector coverage

One final command collected and passed `26` parametrized cases exactly once:

- Portable v1.3 round trip and commit/post-commit atomicity;
- overlapping Portable apply failure in memory and Garage;
- all eight `test_cancelled_portable_*[garage]` cases, including three new adoption-outcome cases;
- concurrent mistaken removal/disposition for curated and duplicate holdings;
- archive recovery/purge, exact-generation ABA for both holdings, historical generation rejection,
  database state constraint and one/selected/All Navigator/Analytics membership;
- retained private media/final purge for mistaken-entry and terminal-archive paths;
- worker lease reclaim and long-handler renewal;
- ShareLink lifecycle and public Exchange fail-closed behavior.

The exact selector list and raw output are retained in
`final/backend-final-exact-selectors.log`. Earlier focused runs are not added to the `26` unique
count.

## Gate results

| Gate                               | Result                                                             | Evidence                                      |
| ---------------------------------- | ------------------------------------------------------------------ | --------------------------------------------- |
| Exact-base adoption race           | expected `1 failed`; cleanup first, four committed objects missing | `red-baseline/adoption-commit-race-final.log` |
| New commit/rollback/deferred cases | `3 passed`                                                         | `final/adoption-fence-focused-clean.log`      |
| All cancellation boundaries        | `8 passed`, `26` unrelated deselected                              | `final/portable-cancellation-8.log`           |
| Final exact selector set           | `26 passed in 19.62 s`                                             | `final/backend-final-exact-selectors.log`     |
| Per-test Garage object cleanup     | nine tracked fixtures, zero failed deletes and zero remaining keys | `metadata/exact-object-cleanup.txt`           |
| Ruff format / check                | `470` files / pass                                                 | `final/backend-static.log`                    |
| Strict mypy                        | `177` source files / pass                                          | `final/backend-static.log`                    |
| Alembic current / heads / drift    | sole/current `20261030_0069`; no upgrade operations                | `final/alembic.log`                           |
| Frontend/browser                   | deliberately inherited; application and harness unchanged          | exact R4B.2 provenance above                  |

No new migration, screenshot, frontend test, browser run or build was required. The inherited
frontend gates are Angular `683/683`, RU/EN `3,697/3,697`, optimized web/native builds and initial
bundle `685.73 kB`. The inherited real browser result is `1/1`; its two settled Dark captures retain
SHA-256 `47c661fc...` and `ee12be99...`. They are not attributed to this backend run.

## Cleanup, schema and residual risk

Every Garage-backed Portable regression records exact object counts and verifies absence after
fixture teardown. The intentionally red run also cleaned and verified its seven tracked keys. This
test-object accounting is independent of R4B.2's historical browser-fixture `6/6` cleanup. The
package's isolated containers and volumes are removed after evidence finalization; no manual or
production data is included.

The remaining limitation is explicit: an abrupt process/host loss can interrupt the in-memory
deferred adoption reconciliation. An explicitly cancelled adoption task is also treated as
ambiguous because SQLAlchemy's internal shielded transaction exit may outlive it; exact objects are
retained and logged rather than deleted. R4B.3 adds no durable cleanup queue and makes no host-loss
guarantee.

Evidence root: `artifacts/renovation-2026/R4B3-20261030-01/`. The payload manifest is non-circular;
the evidence ZIP's SHA-256 is stored in an external sidecar. The final documentation/remote SHA is
recorded in evidence metadata and the handoff after the documentation commit.

## Stop

R4 closeout, local recovery, transfer work, R5/R6/R7/R8, PR, main merge, release and deployment did
not start. Independent R4B.3 acceptance remains pending.
