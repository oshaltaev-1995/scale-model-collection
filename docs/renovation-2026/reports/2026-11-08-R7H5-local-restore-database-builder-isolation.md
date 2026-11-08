# R7H.5 local restore database and builder isolation — run report

**Run date:** 2026-11-08 (Europe/Helsinki)

**Branch:** `codex/renovation-r7h5`

**Exact base:** `d1e04ae1fd15c70a8996485c4ef1bee741f551bc`

**Committed RED:** `ed90eac1361a8e50f96e52412dfe04f461bc2bc5`

**Initial implementation:** `ae124046f85a5f83bf5d950f12ae5ab1d4f10e94`

**Final implementation / tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Final documentation/branch:** recorded after commit in the archive's `git/final-state.txt` and
the final handoff; a commit cannot contain its own SHA

**Alembic:** unchanged sole/current `20261108_0077`; migration diff zero

**Verdict:** `R7H.5 LOCAL PASS — cumulative R7H pending independent acceptance`

## 1. Preflight and accepted predecessor

Local/source/upstream/remote all equalled exact base `d1e04ae...`, with divergence `0/0`, correct
ancestry and a clean tracked worktree before branching. R7H.4's local `PASS`, actual restore and
already accepted guards are preserved. The application diff remains limited to two test-only local
tools and their isolation tests.

## 2. RED reproductions and final behavior

Commit `ed90eac...` adds eight stubbed RED cases. Both otherwise valid DSNs reached `Database` when
`PGHOSTADDR=192.0.2.10` was present. Both commands also reached `Database` with `PGSERVICE` or
`PGSERVICEFILE`. Compose build inherited `BUILDX_BUILDER`, while the no-variable case had no
explicit fence against a saved builder. Result: `8 failed / 15 deselected`, exit `1`; no DNS,
daemon, engine or SQL operation occurred because process/database boundaries were replaced.

The final fixture rejects all three libpq variables before `make_url` and `Database`, then applies
the exact R7H.4 DSN checks. Final negative evidence records zero database constructors and zero SQL.

The final adapter uses the already inspected local context as Docker's explicit global context and
selects the built-in `default` docker-driver builder. Both builder inputs are fenced:

- environment `BUILDX_BUILDER` is removed; and
- a saved `buildx use` choice is overridden by explicit `--builder default` under the validated
  context.

Process interception proves that no foreign builder name, command or build context crosses the
boundary. `up --no-build` prevents implicit rebuilding.

## 3. Safe implementation adjustment

Initial commit `ae12404...` used the validated context name directly as Compose's builder name.
The first local attempt failed safely before stack creation because installed Compose v2.40
requires context-scoped buildx rather than selecting a dynamic context as a named builder. Cleanup
inspection found zero package containers, volumes and networks. No remote connection was tried.

Commit `eaee99d...` applies the supported explicit-context plus built-in-builder form. This is the
final tested source and the source used by the successful drill.

## 4. Positive drill and cleanup

The final local PostgreSQL/Garage/restic drill completed in `72.814s`, exit `0`. It proves:

- current source/restored revision `20261108_0077`;
- contradictory declared metadata rejected while the target remains untouched;
- restored R7 fingerprint functions, enabled packet-seal trigger, validated constraints and
  immutable-update rejection;
- eight restored objects totalling 954 bytes; and
- separate `20261103_0076 -> 20261108_0077` with one preserved sentinel.

The fixture's successful seed/verify execution inside the rebuilt backend image also proves that
the image contains the corrected direct fixture. Cleanup records zero package containers, volumes
and networks. Shared pre-existing local test image tags remain because they are not uniquely owned
by this package; no manual-development resource was targeted.

## 5. Executed and inherited gates

| Gate                            | Result                                   |
| ------------------------------- | ---------------------------------------- |
| committed RED                   | `8 failed / 15 deselected`, expected     |
| directed GREEN                  | `8 passed / 15 deselected`               |
| complete isolation file         | `23 passed`                              |
| final affected selection        | `56 passed`                              |
| Ruff / changed-file compilation | pass                                     |
| final local INFRA-2B            | pass, exit `0`                           |
| migration boundary              | sole `20261108_0077`; diff zero          |
| cleanup                         | zero package containers/volumes/networks |

Full backend, P7.6/P7.13, P1–P8, browser, Angular, localization and optimized builds are inherited
from exact R7H.4/R7H.3 provenance because their application, schema, frontend and dependency inputs
are unchanged.

## 6. Evidence and limitations

The sanitized archive contains RED/GREEN, both drill outcomes, override/zero-effect matrix,
migration and cleanup evidence, exact Git state and a payload SHA-256 manifest. Synthetic DSNs and
test credentials are redacted from the archived RED log. The archive is verified after separate
extraction; its path, external checksum and payload count appear in the final handoff and evidence
index.

Explicit limitations:

- production and Cloud.ru are `NOT TESTED / NOT DEPLOYED`;
- no remote daemon/builder, live provider/model/research service or production backup was used;
- the package proves local test-tool isolation only;
- cumulative R7H still requires independent acceptance before separately authorized R7I.

**Final status:** `R7H.5 LOCAL PASS — cumulative R7H pending independent acceptance`.

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7I and R8 have not started.
