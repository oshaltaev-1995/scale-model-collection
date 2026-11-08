# R7G.4 durable authority-job retention and worker-maintenance closeout — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Verdict:** **R7G.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

**Branch:** `codex/renovation-r7g4`

**Exact R7G.3 documentation base:**
`a61b785fd8eda1e7a32d0d32383706a31401686c`

**Inherited R7G.3 tested application/source:**
`5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Committed RED:** `e4ff8f3b72516606654819ad89f447024df5542a`

**Implementation / final tested application and tests:**
`02851417cfbd2a34393a369293bdb16b5320b8f7`

**Final documentation SHA:** recorded externally in final Git-state evidence and the handoff; a
commit cannot contain its own SHA.

**Alembic:** unchanged sole/current `20261103_0076`

**Production:** unchanged — `NOT TESTED / NOT DEPLOYED`

## 1. Entry state and independent disposition

Preflight verified exact base `a61b785...`, ancestry, clean tracked worktree, local/upstream/remote
equality and divergence `0/0` before creating `codex/renovation-r7g4`. The inherited tested source
`5effca2...` remains an ancestor. No frontend, migration, dependency or lockfile changed; migration
`0076` has the same SHA-256 before and after this application slice.

R7G.3 keeps its historical `LOCAL PASS` and authentic accepted evidence. Independent review's
later `NEEDS FIX` is recorded separately: generic terminal-job maintenance selected durable exact
R7 authority jobs, whose deletion migration `0076` correctly forbids. The resulting transaction
rollback could stop `Worker.run_forever()` before registration and polling. The prior commit-time
authority, full-manifest, exact-result and exact-version correction groups are retained.

## 2. RED reproduction and correction

Test-only commit `e4ff8f3...` builds complete sealed exact cleanup/rollback graphs through normal
service/queue paths, ages terminal R7 and ordinary jobs, and exercises actual PostgreSQL
constraints. On the unchanged R7G.3 application it produces `2 failed / 1 passed`:

- direct pruning raises `R7 background authority history cannot be deleted`; the transaction
  rolls back and both eligible ordinary old jobs remain;
- actual worker startup raises from the same startup-maintenance transaction before polling; and
- the separate explicit direct-delete test passes, proving the existing trigger remains effective.

Implementation `0285141...` adds exactly one predicate to each generic terminal-job delete:
`BackgroundJob.r7_authority_payload IS NULL`. It does not catch the exception, disable maintenance,
enumerate string job kinds, weaken migration `0076` or design a new archival lifecycle.

Final direct PostgreSQL evidence proves old ordinary `SUCCEEDED`/`DEAD` jobs are removed, a recent
control remains, old R7 `SUCCEEDED`/`DEAD` jobs and their exact payload/graph remain, consumed-grant
replay succeeds, repeated pruning is healthy, and explicit direct deletion is still rejected.
Actual bounded `Worker.run_forever()` reaches registration/polling and stops cleanly.

## 3. Executed validation

| Gate                                   | Result                                                                    |
| -------------------------------------- | ------------------------------------------------------------------------- |
| committed R7G.4 RED                    | `2 failed, 1 passed in 5.93s`                                             |
| final direct retention/worker contract | `3 passed in 5.85s`                                                       |
| affected worker reliability + R7G.4    | `16 passed in 13.99s`                                                     |
| focused R7G–R7G.4                      | `129 passed, 1 explicit S3 opt-in skip in 259.38s`                        |
| cumulative R7B–R7G.4                   | `401 passed, 4 explicit S3 opt-in skips in 530.28s`                       |
| manual/public/Quick Publish/campaign   | `86 passed, 2 inherited warnings in 103.17s`                              |
| full backend                           | `2278 passed, 20 explicit opt-in skips, 2 inherited warnings in 1533.08s` |
| Ruff format/lint                       | `531` backend files already formatted; all checks pass                    |
| mypy                                   | no issues in `192` source files                                           |
| Alembic current/head/drift             | pass; sole/current `20261103_0076`; no new operations                     |
| frontend                               | inherited unchanged R7G.3 application evidence; no rerun                  |

The cumulative inventory is counted once at its broadest R7 selector; overlapping focused runs are
not added together. One nonfinal shell-glob cumulative invocation ordered `test_r7g1_*` before its
base fixture module and left queued jobs for `run_once()`; it ended `392 passed / 9 failed / 4
skipped`. The same unique inventory in domain order R7B→R7G→R7G.1→R7G.4 passed `401/401`. This is
retained as a test-harness ordering limitation, not hidden as a successful gate. An initial mypy
call from the repository root missed backend configuration; the exact backend command then passed.

Frontend source is byte-unchanged from `5effca2...`, so R7G.3's Angular `786/786`, RU/EN
`3849/3849`, lint, genuine Prettier and optimized web/native builds (initial `693.18 kB` and
existing warnings) are inherited. No screenshot is manufactured for a backend-only retention
query correction.

## 4. Schema, cleanup and limitations

No migration was added or amended. The package verifies the unchanged sole/current head and drift
against its isolated database while inheriting R7G.3's accepted fresh full-chain, `0075→0076`,
downgrade/re-upgrade and data-bearing evidence.

The disposable `smc-r7g4` PostgreSQL namespace contains synthetic package fixtures only. Final
evidence records exact database inventory, isolated project teardown, zero package containers/
volumes/networks and free package port. No object-storage service or object is used by this
correction.

Not tested: production, deployment, release, merge, live provider/model/research calls, external
versioned S3, qualified legal decisions, a future R7 whole-graph archival policy, R7H, R7I or R8.
The package does not claim schema-owner/disabled-trigger/`TRUNCATE` resistance or a separately
proven least-privilege runtime database role.

Evidence is indexed in
[`R7G4-evidence-index.md`](../evidence/R7G4-evidence-index.md). Independent acceptance remains
pending.

**R7G.4 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. Stop after R7G.4; R7H has not started.
