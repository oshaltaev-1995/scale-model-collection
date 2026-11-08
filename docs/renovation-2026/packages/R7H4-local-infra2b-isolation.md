# R7H.4 — local INFRA-2B restore isolation

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h4`

**Exact base:** `3f40f55f29095e5923a1815a23659260c417fced`

**Committed RED:** `f0d2f28132affd05a91ee6199d32d35d4cde7829`

**Implementation / real-drill source:** `5a21a0295f866de9691224f2b42f807ad765e132`

**Final tested source:** `13e10ea27d3d4db77469bab6282ce311f0afc91e`

**Schema:** unchanged sole/current `20261108_0077`

**Status:** `R7H.4 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Bounded correction

Independent review accepted R7H.3's strict validator, actual local restore, `0076 -> 0077`
historical path, A-before-B chronology, public projection and role boundaries. It retained one
bounded `NEEDS FIX`: the two new test-only entry points did not independently constrain their
effective destinations. R7H.4 changes only those local tools, their directed unit tests and this
documentation.

The package does not change product code, frontend application, migrations, dependencies,
publication rules, factory behavior or production tooling. It does not contact Cloud.ru or a
provider/model/research service.

## 2. Local adapter boundary

`scripts/infra2b_local_restore_drill.py` now owns the complete destination contract before any
Docker-daemon operation:

- inherited `P713_BACKUP_REPOSITORY`, region and Docker/Compose target overrides cannot redirect
  the run;
- the effective Docker selection must be one unambiguous local Unix endpoint, including a normal
  Docker Desktop context on macOS or `/var/run/docker.sock` on Linux;
- a remote, TLS, conflicting or ambiguous Docker target is rejected after local context metadata
  inspection and before build, up, run or down;
- rendered Compose JSON is kept in memory and checked for the exact package Garage repository,
  region, source/restore PostgreSQL targets, test environment, storage endpoints, buckets, network
  and service set;
- only unique package project names, volumes and exact cleanup remain permitted.

The guard never prints the rendered Compose configuration, credentials or a full repository URL.
It does not change the user's global Docker context or the shared Cloud.ru entry point.

## 3. Direct fixture boundary

`backend/scripts/infra2b_r7_restore_fixture.py` validates its effective SQLAlchemy URL before a
`Database` object can be constructed:

- environment must be exactly `test`;
- `seed` accepts only `source-db:5432/smc_p713_source_test`;
- `verify` accepts only `restore-db:5432/smc_p713_restore_test`;
- driver, migration user, port and an empty connection-query map are checked explicitly;
- unknown, external, reversed or query-overridden destinations fail without exposing password or
  full DSN.

The fixture therefore has the same fail-closed boundary when called directly. Rejection tests use
an exploding database constructor and prove zero database engines and consequently zero SQL calls.

## 4. Verification contract

Committed RED reproduces nine exact-base failures with `.invalid` destinations and stubbed process
or database boundaries. Final directed coverage contains 15 isolation cases and the complete
affected selection is `48 passed`. A real package-owned PostgreSQL/Garage/restic drill then proves
that the allowlisted path still works: current `0077` restore, contradictory metadata rejection,
R7 trigger/function/constraint checks and a distinct historical `0076 -> 0077` upgrade all pass.

The real drill ran at implementation SHA `5a21a02...`. Final tested source `13e10ea...` differs
only by an additional unit regression for the ambiguous simultaneous Docker host/context case; no
runtime code changed after the drill.

Full backend, P7.6/P7.13, P1–P8, browser, Angular, localization and optimized builds are inherited
from the exact accepted R7H.3 checkpoint because their source is unchanged. The R7H.3 run report
remains the authority for those counts.

## 5. Stop boundary

R7H.4 does not independently accept cumulative R7H and does not authorize R7I, R8, release or
deployment. Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
