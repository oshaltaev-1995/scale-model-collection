# P7.11 — Health and Readiness

Date: 2026-09-25
Status: **CLOSED**
Next local package: **P7.12 — Observability**

## Purpose and authoritative requirement

P7.11 defines small, truthful signals for the API, database/schema, worker, and optional external
dependencies. It is an offline-tested contract, not evidence that production or any provider is
active. The roadmap says:

> P7.11 — Health and readiness
>
> Production endpoints should distinguish:
>
> - process alive;
> - DB reachable;
> - critical dependencies ready;
> - worker state where appropriate.
>
> Do not leak secrets or internal topology.

## Reconciliation

| Concern | Starting state | Result |
|---|---|---|
| API liveness | Complete but cache behavior implicit | Preserved at `/health/live`; explicit `no-store` |
| API readiness | Partial: unbounded `SELECT 1` only | Runtime pool + query + exact supported Alembic head under one deadline |
| Schema compatibility | Missing | Derived once from Alembic's sole head; no revision duplicated in runtime code |
| Worker heartbeat | Complete in P7.10 | Reused; no second heartbeat/table/threshold |
| Aggregate accepting-worker status | Missing | Read-only database-time check |
| Per-process container health | Missing | Current P7.10 process ID file plus that exact row's heartbeat/state |
| Storage/email diagnostics | Partial provider checks | Explicit opt-in diagnostics; never part of public API readiness |
| Edge and Compose semantics | Partial | Failure preservation, `no-store`, actual API and container commands verified |

## Public HTTP contract

- `GET /health/live`: `200 {"status":"live"}`. It has no authentication, database, worker,
  storage, email, DNS, migration, session, or job dependency.
- `GET /health/ready`: `200 {"status":"ready"}` only when a runtime-pool connection is acquired,
  `SELECT 1` succeeds, and `alembic_version` contains exactly the repository's supported head.
  Failure is neutral `503 {"status":"not_ready"}`.

Both paths set `Cache-Control: no-store` on success and failure. Existing `/health/*` paths are
retained because P7.1/P7.5 and current Compose already established them. Responses never reveal a
host, database, revision, provider, endpoint, worker/job identity, count, exception, secret, path,
or commit. There is no verbose mode.

## Readiness policy and timing

The default total readiness deadline is two seconds (`SMC_HEALTH_READINESS_TIMEOUT_SECONDS`). One
`asyncio.timeout` encloses application-pool acquisition, connection establishment, both trivial
read-only queries, and context-manager cleanup. This is deliberately shorter than the normal
five-second pool wait and therefore reports real application-pool exhaustion without adding a
separate privileged connection. Cancellation returns the checked-out count to zero; repeated
failure/recovery tests found no retained connection or task.

The expected revision is resolved and cached from Alembic's script graph when the application is
built. A fresh database, missing version table, older/unknown revision, multiple heads, unusable
runtime credential, query error, pool exhaustion, or timeout is not ready. A probe never migrates,
creates, repairs, or bootstraps anything. Recovery needs no destructive reset.

API readiness is intentionally the core synchronous serving contract: application configuration,
runtime PostgreSQL access, and compatible schema. Worker, S3, and email remain separate. A media or
mail outage must not falsely disable collection/profile/catalogue reads, and an idle/dead job does
not redefine API process health. Local/test bucket management still initializes its disposable
bucket during lifespan; deployed pre-provisioned buckets are verified by activation/strict operator
checks, so a later S3 outage does not prevent the core API process from starting.

## Worker availability

P7.10 remains authoritative: database `clock_timestamp()`, a 10-second production heartbeat,
45-second stale threshold, and `running`/`draining`/`stopped` states. Aggregate availability means
at least one fresh `running` worker. No rows, only stale rows, or only draining/stopped rows means
unavailable for new jobs. A fresh replacement wins over old stale rows. Queue emptiness and
historical dead jobs do not make a fresh idle worker unhealthy.

The worker writes its already-generated unique P7.10 process identity to a container-local
owner-readable file. The per-container health command reads that identity and checks only its row;
another process cannot mask a stale local process. It neither generates an ID nor refreshes a
heartbeat. Normal shutdown removes the matching file; a hard stop leaves evidence that becomes
stale.

## Operator diagnostics

```bash
docker compose exec worker uv run python -m scale_model_collection.worker_ops availability
docker compose exec worker uv run python -m scale_model_collection.worker_ops health
docker compose exec worker uv run python -m scale_model_collection.health_ops
docker compose exec worker uv run python -m scale_model_collection.health_ops --strict
```

Worker checks return `available` or `unavailable`; exit 0 means available and exit 1 means not.
`health_ops` reports `database`, `worker`, `storage`, and `email` using only `ready`, `available`,
`configured`, `unavailable`, `incompatible_schema`, `not_configured`, `unverified`, and `not_checked`. Exit 0 means the requested
policy passed, exit 1 means database/schema diagnostic failure, and exit 2 means a required worker
or strict dependency did not pass. Output contains no identifiers, URLs, provider responses, user
data, or secrets.

Default diagnostics do not fan out: storage and email are `not_checked`. `--strict` performs a
bounded S3 `HeadBucket` (no listing, object key, write, grant, or delete). The Postbox runtime
account deliberately retains only `postbox.sender`, so it cannot use the identity read API without
broadening production IAM. Strict diagnostics therefore report `configured` after validating the
local fixed endpoint/region/sender and mounted credential contract; they do not claim provider
availability or DKIM state and send no mail. Identity/DKIM is verified separately during activation
with a temporary editor grant, followed by a controlled live send after that grant is removed. A
local adapter or absent production configuration reports `not_configured`; an inaccessible bucket
reports `unavailable`. None can become fake provider success. Postbox/Yandex storage activation remains externally gated;
P7.8 remains **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING**.

## Least-secret and privacy boundaries

The public API never probes Postbox and therefore does not receive the worker-only static keys.
Runtime and migration database credentials remain separate; probes use only the runtime role. Storage uses
the existing scoped S3 adapter. No health mode bypasses P7.3 validation or P7.9 file-backed secret
loading. Failures log only a generic component failure and public responses contain no exception.
No request accepts a URL, credential, object key, user/job/worker ID, or arbitrary target.

Probes create no users, sessions, tokens, notifications, jobs, worker heartbeats, objects, grants,
or mail. Database work is two small read-only exact queries. Manual logical counts after verification
remain 2 Users, 311 succeeded BackgroundJobs and no other job states, 9 Media, 260 CatalogueMedia,
0 NotificationEmailDeliveries, 4 Collections, 162 CollectionItems, and 990 CatalogueItems.

## Nginx and container semantics

P7.5 routes `/health/*` to FastAPI before localized SPA fallback. The isolated real-API HTTPS test
confirmed healthy JSON, backend `503` preservation, `no-store`, no Angular fallback, and no false
HTTP 200 when the upstream process is absent. Host/SNI and existing security headers remain intact.

Compose meanings are deliberately narrow:

- PostgreSQL `pg_isready`: server accepts a connection; not schema/application readiness.
- API healthcheck: `/health/ready`; not worker/S3/email readiness.
- Worker healthcheck: this exact process has a fresh `running` P7.10 row; not handler/provider proof.
- Edge `nginx -t`: configuration/process check; not backend readiness.
- Garage/Mailpit checks: local fixture processes only; not production activation.

The worker still depends on API readiness in local automation, while API readiness never waits for
the worker, so there is no circular startup condition. P7.10 draining and signal handling are
unchanged. Docker health status is observation only; this package adds no restarter or repair.

## Failure matrix and evidence

Focused tests cover healthy database/schema; live during database outage; bounded 503 and recovery;
real pool exhaustion and zero checked-out connections after repetition; fresh and unsupported
schema with no automatic migration; absent/stale/draining/stopped/fresh-replacement worker states;
per-instance isolation; idle worker and historical job independence; storage failure isolated from
liveness; unactivated email reported as unverified/not checked; no row/object/email side effects;
minimal public output; edge 503 preservation; and existing fail-closed configuration.

On the 2026-09-25 developer-Mac/Docker run, direct readiness returned database-outage `503` in
0.222 seconds and the HTTPS edge preserved it in 0.129 seconds. These are local verification
measurements, not production SLOs; the enforced complete deadline remains two seconds.

`scripts/p7_11_health_smoke.py` creates a uniquely named disposable PostgreSQL/Garage/API/worker/
HTTPS-edge project, uses the real application and migrations, stops/restarts only its own database,
and removes its volumes. Sanitised evidence is written to ignored
`.artifacts/p7_11_health_smoke.json`. It never touches the manual stack or an external provider.

## P7.12 handoff and remaining activation

P7.12 may observe endpoint success/latency, stale/no accepting worker, queue age, expired leases,
dead jobs, storage-operation failures, and email/provider failures. It must not turn these public
probes into a topology dump. Domain/DNS, Yandex credentials/bucket, Postbox credentials/sender/DNS,
and real deployment checks remain later owner-authorised activation work. No dashboard, exporter,
alert transport, logging deployment, repair action, migration, or P7.12 implementation was added.
P7.14 now consumes API readiness and exact worker availability as deployment success gates; it does
not broaden the public probe contract.

## C2 delta

Feature OFF is a healthy operating mode. The capability adds no dependency and does not alter
`/health/live`, `/health/ready` or worker availability. Exact backend/worker/edge image smoke proved
readiness and worker health with the feature OFF and ON.
