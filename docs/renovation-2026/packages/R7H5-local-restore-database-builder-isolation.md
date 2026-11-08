# R7H.5 — local restore database and builder isolation

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7h5`

**Exact base:** `d1e04ae1fd15c70a8996485c4ef1bee741f551bc`

**Committed RED:** `ed90eac1361a8e50f96e52412dfe04f461bc2bc5`

**Initial implementation:** `ae124046f85a5f83bf5d950f12ae5ab1d4f10e94`

**Final implementation / tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Schema:** unchanged sole/current `20261108_0077`

**Status:** `R7H.5 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Bounded correction

R7H.4 remains a historical local `PASS`. Independent review accepts its real local restore and
existing destination guards, but identified two remaining client-side override paths. R7H.5 changes
only the local INFRA-2B adapter, its direct fixture, focused tests and Renovation documentation.

No product, factory, frontend, migration, cloud entry point, publication rule, dependency or
production configuration changes.

## 2. PostgreSQL client destination

The direct fixture now rejects any nonempty `PGHOSTADDR`, `PGSERVICE` or `PGSERVICEFILE` before
parsing the allowlisted DSN and before constructing `Database`. It then retains all R7H.4 checks:
exact `test` environment, psycopg driver, migration user, command-specific host/database, port 5432
and no query overrides.

The error names only the conflicting variable, never its value, password or full DSN. Directed
tests cover both `seed` and `verify`; the rejected paths instantiate zero database engines and
therefore issue zero SQL or network calls. Clean exact source/restore configurations remain
accepted.

## 3. Docker builder destination

The adapter continues to validate the Docker endpoint from local context metadata without
contacting a remote daemon. Linux's standard Unix socket is normalized to the verified `default`
context; Docker Desktop continues through its verified `desktop-linux` context.

Build execution is now explicit:

`docker --context <validated-local-context> compose ... build --builder default`

`BUILDX_BUILDER` is removed and the explicit built-in docker-driver builder overrides any saved
`buildx use` selection. The foreign builder is not inspected and receives neither a command nor
build context. Service startup uses the same explicit context with `--no-build`, preventing a
second implicit selection.

## 4. Verification and stop

Committed RED contains eight deterministic failures: source/restore `PGHOSTADDR`, source/restore
`PGSERVICE` and `PGSERVICEFILE`, plus environment and saved-builder selection. Final directed tests
are `8/8`, the complete isolation file is `23/23`, and the affected selection is `56/56`.

One final package-owned PostgreSQL/Garage/restic drill at tested source `eaee99d...` passes current
`0077`, contradictory metadata rejection, restored R7 trigger/function/constraint checks and a
separate historical `0076 -> 0077` upgrade, followed by exact cleanup. The broader unchanged gates
remain inherited from R7H.4/R7H.3 as requested.

R7H.5 does not independently accept cumulative R7H and does not authorize R7I, R8, release or
deployment. Production remains unchanged — `NOT TESTED / NOT DEPLOYED`.
