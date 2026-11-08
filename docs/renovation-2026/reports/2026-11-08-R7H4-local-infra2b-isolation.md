# R7H.4 local INFRA-2B restore isolation — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7h4`

**Exact base:** `3f40f55f29095e5923a1815a23659260c417fced`

**Committed RED:** `f0d2f28132affd05a91ee6199d32d35d4cde7829`

**Implementation / real-drill source:** `5a21a0295f866de9691224f2b42f807ad765e132`

**Final tested source:** `13e10ea27d3d4db77469bab6282ce311f0afc91e`

**Final documentation/branch:** recorded after commit in the archive's `git/final-state.txt` and
the final handoff; a commit cannot contain its own SHA

**Alembic:** unchanged sole/current `20261108_0077`; migration diff count zero

**Verdict:** `R7H.4 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Preflight and disposition

The source branch, local HEAD, upstream and remote all equalled exact base `3f40f55...`, with
divergence `0/0`, correct ancestry and a clean tracked worktree before the new branch was created.
Historical R7H.3 local `PASS` and its independently accepted correction groups remain intact.
Independent review's remaining destination-isolation finding is recorded separately and motivates
this package.

The final application diff is limited to two local/test-only scripts and one unit-test file.
Migration `0077` remains byte-identical at
`d43dc38292b3d5908ed2a07b5c55b96d638d5b1e0affd140f415bc18552f329f`.

## 2. RED and correction

Commit `f0d2f28...` records nine deterministic RED failures on the exact base: inherited restic
destination and Docker variables survive, remote/unknown Docker targets are not stopped at the
process boundary, effective Compose conflicts are not checked, and the fixture constructs a
database for non-test, foreign, reversed or query-overridden DSNs. All negative destinations use
`.invalid`; subprocess and database boundaries are stubbed.

Commit `5a21a02...` adds local Docker/context inspection, exact rendered-Compose validation,
environment pinning and structured pre-engine DSN validation. Commit `13e10ea...` adds the
simultaneous host/context ambiguity regression only. The authoritative clean-environment affected
run is `48 passed in 0.35s`, exit `0`.

One preliminary test invocation inherited repository-root `.env` values and caused three existing
configuration-default tests to fail. It is a harness-only result, is not counted, caused no code
change and is excluded from the sanitized archive. An earlier exploratory RED harness failed to
install its process stub and attempted `.invalid` name resolution; it completed no external
operation or mutation, is not counted and is also excluded. The committed RED log is the only RED
acceptance result.

## 3. Destination and zero-effect proof

The matrix in the evidence archive records these final results:

- external restic URL: ignored and replaced by the exact package Garage repository;
- remote Docker host/context and conflicting host+context: rejected before any daemon command;
- local Docker Desktop and Linux Unix endpoints: accepted;
- rendered Compose destination mismatch: rejected before build/up/run/down;
- fixture non-test, unknown host/database, seed-on-restore, verify-on-source and connection-query
  override: rejected before database construction.

Every rejected adapter case records zero external process operations. Every rejected fixture case
records zero database engines and zero SQL calls. No full Compose configuration, password, DSN or
credential is retained in evidence.

## 4. Actual isolated INFRA-2B drill

The corrected adapter was executed once at `5a21a02...` against a unique package-owned local
PostgreSQL/Garage/restic project. It completed in `77.868s`, exit `0`, and proved:

- source and restored current revision `20261108_0077` before migration;
- fail-closed rejection of contradictory declared metadata;
- restored R7 functions, enabled trigger, validated constraints and immutable-packet rejection;
- eight restored objects totalling 954 bytes; and
- a separate historical `20261103_0076 -> 20261108_0077` path with preserved sentinel.

Cleanup reports zero matching containers, volumes and networks. The Cloud entry point was not
invoked, no provider call occurred and no package port remains owned by the drill.

## 5. Gates

| Gate                                           | Result                                    |
| ---------------------------------------------- | ----------------------------------------- |
| exact committed RED                            | `9 failed` as expected, exit `1`          |
| final isolation unit cases                     | `15 passed`                               |
| full affected selection                        | `48 passed`, exit `0`                     |
| Ruff format/check + `py_compile` changed files | pass, exit `0`                            |
| actual local INFRA-2B                          | pass, exit `0`                            |
| schema/head boundary                           | sole `20261108_0077`; migration diff zero |
| cleanup                                        | zero package containers/volumes/networks  |

R7H.3's full backend `2337 passed / 2 expected skips / 2 warnings`, P7.6/P7.13, P1–P8 `8/8`,
browser `7 passed / 17 expected project skips`, Angular `786/786`, RU/EN `3849/3849`, lint,
Prettier and optimized web/native builds are inherited. The application/frontend/schema/dependency
inputs for those gates are unchanged and they were not rerun merely for volume.

## 6. Evidence and limitations

The compact sanitized archive contains the authoritative RED/GREEN logs, destination matrix,
zero-effect assertions, real-drill output, migration boundary, exact cleanup, Git state and payload
hash manifest. It deliberately excludes the two non-authoritative harness logs described above.
Its path, external SHA-256 and verified payload count are recorded in the final handoff and
`R7H4-evidence-index.md`.

Explicit limitations:

- production and Cloud.ru are `NOT TESTED / NOT DEPLOYED`;
- no remote Docker daemon, live provider/model/research service or production backup was contacted;
- the package proves local adapter/fixture isolation, not a production restore;
- cumulative R7H still requires independent acceptance before separately authorized R7I.

**Final status:** `R7H.4 LOCAL PASS — cumulative R7H pending independent acceptance`.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
