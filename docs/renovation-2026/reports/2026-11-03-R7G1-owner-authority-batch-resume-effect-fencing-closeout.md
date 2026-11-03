# R7G.1 Owner authority, batch resume and effect-fencing — run report

**Run date:** 2026-11-03

**Verdict:** **R7G.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7g1`

**Exact base:** `de0ed8835afecfd93effc9f69ee229dc131b5a1c`

**Committed RED:** `e033ace3915337f27ec1008edd13418664bfcfd1`

**Implementation:** `9e07b4a4a35277fa1ccd278eb07ee7e1e1415b58`

**Final application/schema revision:** `bae5a99588f164b7a96770a74b8db44e96decd69`

**Final tested source:** `c2520df1d95274cc4b3f330c32312183caf6d7a8`

**Final documentation SHA:** recorded in the external Git-state evidence and final handoff; a
commit cannot contain its own SHA.

**Alembic:** sole/current amended unreleased `20261103_0076`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Entry state and migration decision

The branch was created from exact R7G documentation SHA `de0ed883...`. Local, upstream and remote
R7G were equal with divergence `0/0` and a clean tracked worktree. Independent review's R7G
`NEEDS FIX` disposition is retained; prior local results are not rewritten as acceptance.

Git ancestry and remote inspection showed migration `0076` existed only on the unaccepted R7G
branch and had no shared/non-ephemeral consumer. R7G.1 therefore amended `0076` in place in normal
new commits, as authorized, while preserving every accepted migration through `0075`.

## 2. Committed RED and finding-to-correction map

Three test commits culminate in exact RED `e033ace...`. Its detached worktree execution against the
same isolated PostgreSQL contract produced `22 failed, 1 passed in 82.33s`. The failures cover:

| Independent finding                           | Correction                                                                            | Regression evidence                                                                |
| --------------------------------------------- | ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| UUID/static phrase could mint Owner authority | protected `OwnerAdminUnsafeAuth` grant/cancel API; CLI consumes but cannot issue      | wrong/inactive/deleted/revoked Owner, stale grant, replay and extended-batch tests |
| batch-wide resume                             | exact per-registration prior map, expected successor map and one-successor constraint | three-subject create/complete/cancel/partial/resume/replay conflicts               |
| cancellation/lease TOCTOU                     | DB row serialization at exact effect boundary                                         | deterministic two-session cancellation, reclaim and renewal-loss barriers          |
| get/check/delete race                         | versioned read + Garage-safe conditional self-copy fence before exact delete          | changed-after-read retained in memory and real Garage                              |
| successor retry reset                         | durable chain ID/offset/limit, `resume` distinct from one allowed extension           | exhaustion, wrong-state extension and unlimited-chain rejection                    |
| application-only parity                       | PostgreSQL grant/authorization/target fingerprints, triggers and delete fences        | direct-SQL late insert/mutation/lineage/ordinal/authorization negatives            |
| graph/dry-run snapshot gaps                   | full graph lock/revalidation; repeatable-read, read-only dry-run                      | two-session graph mutation and snapshot tests                                      |
| downgrade overclaim                           | migration-owned refusal separated from broader operational preflight                  | empty round trip, v2-only preflight and active/terminal/resumed direct downgrade   |

Implementation commit `9e07b4a` closes the runtime boundary. Commit `bae5a99` preserves immutable
legacy compensation history while requiring the complete seal for new/resumed work. Commit
`c2520df` adds direct data-bearing downgrade coverage; it changes tests only.

## 3. Authority result

The server issues one ten-minute, action-specific `R7OwnerRecoveryGrant` only after current Owner
session/role and the full exact operation graph are locked and revalidated. The grant binds
manifest, graph, targets, prior events, expected event IDs, nonce, idempotency, authorization
reference and audit correlation. It is one-way and exact replay is stable.

The CLI now requires a server-issued grant ID. It can dispatch that exact grant but cannot create a
user actor or Owner/cancel authorization from operator input. Reviewer, ordinary participants,
service identity and worker retain no Owner product authority. There is no frontend route.

The first cumulative R7B–R7G.1 run honestly failed `6` tests (`312 passed`) because strict new
seals rejected immutable pre-R7G history and migration/ORM nullability differed. The correction
retains old events as history-only while new/resumed events require full seals. The six focused
regressions then passed, final cumulative passed `318/318`, and schema drift returned clean.

## 4. Subject resume, attempts and dry-run

A three-subject integration scenario demonstrates independent event/job creation, one completed
subject, one cancelled subject and one partial/failed subject. Resume creates only eligible
subject successors and retains exact durable target authority after partial object deletion. Exact
replay returns the same rows; changed subject facts or mappings fail closed.

The chain-wide budget is three normal attempts plus one exact `extended_attempt`. It is durable in
authorization and background-job facts and checked again at execution. Resume does not reset it,
and a second extension is impossible.

Dry-run uses one `REPEATABLE READ READ ONLY` PostgreSQL snapshot. Concurrent graph changes are not
mixed into the assessment. Counts for grants, actors, authorizations, events, targets and jobs stay
unchanged; storage operation counters stay zero; provider/model/research calls stay zero.

## 5. Storage linearization and recovery

An explicit compatibility probe found that the isolated Garage 2.3.0 instance has no version IDs,
ignores conditional headers on delete/put, but correctly returns `412` for a stale
`CopySourceIfMatch`. R7G.1 therefore uses an exact-key conditional same-key copy as the byte-version
linearization point under locked database ownership, validates the resulting ETag, then deletes.

Real Garage integration proves:

- exact unchanged bytes delete;
- a replacement made after inspection is retained;
- no neighbouring key is discovered or removed;
- there is no bucket/prefix listing;
- retry after the defined DB/storage crash boundaries remains idempotent.

Cancellation committed before this boundary and expired/reclaimed/renewal-lost leases prevent the
effect. Cancellation after a completed boundary records the truthful deleted outcome; no event can
claim cancellation while concealing an unrecorded delete.

## 6. Migration result

Fresh full-chain upgrade, predecessor-to-head, empty downgrade/re-upgrade, sole/current head and
no-drift all pass. Eight migration cases pass; three direct data-bearing compensation shapes
(active, terminal and resumed) refuse downgrade.

Intrinsic migration refusal covers rows in R7G grant/authorization/target/cleanup/rollback tables.
The read-only operational preflight separately detects v2 registration/attribution and retained R7
media. Those wider conditions are not claimed as intrinsic `0076` downgrade blockers. Recovery is
a compatible forward fix/application rollback with evidence retained; no destructive backfill or
automatic data deletion exists.

## 7. Executed gates

| Gate                                              | Result                                           |
| ------------------------------------------------- | ------------------------------------------------ |
| committed exact RED                               | `22 failed, 1 passed in 82.33s`                  |
| R7G + R7G.1 final                                 | `36 passed in 74.37s`                            |
| cumulative R7B–R7G.1                              | `318 passed in 260.44s`                          |
| manual/public/Quick Publish/campaign              | `67 passed in 71.82s`                            |
| full backend                                      | `2209 passed, 2 skipped, 2 warnings in 1517.02s` |
| real Garage conditional fence                     | `1 passed in 2.39s`                              |
| migration matrix                                  | `8 passed in 38.06s`                             |
| direct active/terminal/resumed downgrade          | `3 passed in 12.79s`                             |
| Ruff                                              | `528` files formatted; all checks passed         |
| mypy                                              | no issues in `192` source files                  |
| full Angular                                      | `103` files, `786/786`                           |
| lint / i18n / Prettier                            | pass; `3849 EN / 3849 RU`; all files formatted   |
| optimized web/native                              | pass; initial `693.18 kB`                        |
| Markdown links / secret hygiene / cumulative diff | recorded in final evidence ledger                |

The two backend skips are the unchanged opt-in Mailpit identity/notification tests. The two
warnings are inherited FastAPI HTTP-422 deprecation warnings in existing Catalogue tests. The
optimized builds retain inherited bundle/component warnings; budgets and optimization were not
changed. Frontend diff from the exact base is empty.

The complete backend ran after final application/schema changes at `bae5a99`; the later
`c2520df` commit adds migration tests only. No successful mock-only test is presented as Garage
effect-fencing evidence.

## 8. Privacy, cleanup and limitations

The evidence archive is sanitized: no raw object key, credential, signed URL, private-media data,
protected evidence, prompt or session token is retained. Exact synthetic database rows and object
keys are checked before the package-owned isolated stack is removed. Package containers, volumes
and network are removed and ports are verified free; unrelated Docker resources are not touched.

No screenshots are supplied because R7G.1 changes no frontend file or UI. Creating decorative
captures would not demonstrate the server/worker/storage contract.

Not tested: production, deployment, release, merge, live provider/model/research, qualified legal
conclusions, R7H pilot, cumulative R7, R8, schema-owner/TRUNCATE resistance, a separately proven
least-privilege runtime DB role, native devices or assistive-technology hardware.

Evidence root and ZIP are listed in
[`R7G1-evidence-index.md`](../evidence/R7G1-evidence-index.md). Independent acceptance remains
pending.

**R7G.1 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7G.1.
