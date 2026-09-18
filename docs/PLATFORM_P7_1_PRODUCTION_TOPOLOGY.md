# Platform P7.1 — Production Topology

Status: **CLOSED**. Platform Phase 7 is **ACTIVE**. P7.2 was not started.

## Purpose and authoritative requirement

P7.1 approves the initial **logical** production topology for Closed Alpha. It does not select a
host, provider, region, domain, capacity, production configuration, proxy implementation, secret,
monitoring product or backup mechanism. The authoritative roadmap says:

> P7.1 — Production topology
>
> Define final initial topology.
>
> Expected starting shape:
>
> - reverse proxy;
> - Angular frontend;
> - FastAPI backend;
> - durable worker;
> - PostgreSQL;
> - private S3-compatible storage;
> - transactional email provider;
> - monitoring/observability;
> - off-host backups.
>
> Remain a modular monolith.
>
> No Kubernetes unless a measured requirement appears.

This document is the Architecture Decision Record for **Initial Closed-Alpha Production
Topology**.

## Decision record

### Context

The completed application is one Angular client and one FastAPI modular monolith. FastAPI and a
separate worker share one PostgreSQL database; PostgreSQL is also the durable job queue. Private
media and transfer artifacts use an S3-compatible adapter. Transactional email uses an
application-owned adapter and worker jobs. Phase 6 added notification-email work to the same queue
without adding a broker or a second application service.

The repository has a strong local and automation topology, but it deliberately has no production
reverse proxy, provider configuration, static-serving image, monitoring stack or backup job. Those
are later Phase 7 implementation packages, not gaps to disguise in P7.1.

### Decision

The initial production application remains a **containerized modular monolith** with these logical
units:

1. `reverse-proxy` — the sole normal internet ingress and TLS boundary;
2. `frontend` — immutable localized Angular static artifacts served directly by the proxy;
3. `backend` — one internal FastAPI application service;
4. `worker` — one initial internal long-running process built from the same backend release;
5. `postgres` — one private authoritative relational database and durable job queue;
6. an external or privately reachable S3-compatible object-storage service;
7. an external transactional-email provider;
8. internal telemetry plus at least one external uptime observer;
9. an off-host backup destination.

The public application and API use one origin. The proxy serves localized Angular routes and sends
`/api/...` to FastAPI. It may also route narrowly approved health paths. No Node server or Angular
SSR process is part of the production design.

### Consequences

- Session-cookie, CSRF and exact-origin assumptions stay simple and unchanged.
- Backend and worker can restart independently, while using one release and schema contract.
- PostgreSQL, job state and object storage remain the durable authorities; containers stay
  disposable.
- Closed Alpha prioritizes recovery and operational clarity over high availability.
- A single application host is a viable starting hypothesis, but its capacity and the physical
  placement of PostgreSQL remain unapproved until P7.2/P7.6.
- No microservice, Kubernetes, Redis, RabbitMQ, service mesh or distributed cache is justified.

### Deferred decisions

P7.2 decides measured host size and physical placement. P7.4 selects the hostname. P7.5 chooses and
configures the proxy/TLS implementation. P7.6–P7.9 choose and configure PostgreSQL, storage, email
and secrets. P7.10–P7.18 implement reliability, health, observability, recovery, security and
deployment operations. P7.1 supplies no production values for any of them.

## Current architecture reconciliation

| Component | Classification | Current evidence and P7.1 result |
| --- | --- | --- |
| Angular frontend | **PARTIAL** | Local/automation builds produce localized `/en` and `/ru` artifacts and a development Node server proxies `/api` and `/health`. Production adopts immutable static artifacts served by the reverse proxy; the development server is not promoted. |
| FastAPI backend | **COMPLETE conceptually** | One application factory, versioned API, request IDs, typed configuration and DB readiness already exist. Production ingress, concurrency and limits remain later configuration. |
| BackgroundJob worker | **COMPLETE conceptually** | A distinct process uses the same backend code, PostgreSQL queue, fenced renewable leases, S3 and email adapters. One initial process is assumed; P7.10 owns remaining operational hardening. |
| PostgreSQL | **COMPLETE conceptually** | One store holds domain, session, audit and job state. Local/CI use private Compose networking and loopback host binds. Production placement, tuning, credentials and protection remain P7.2/P7.6. |
| Object storage | **COMPLETE conceptually** | The provider-neutral S3 adapter uses private internal keys and short-lived grants. Garage 2.3 is local/CI only; a production provider is unselected. |
| Email | **PARTIAL** | Provider-neutral worker delivery exists, with local File/SMTP and a Brevo account-email adapter. Production provider/domain/templates and notification-email provider support remain P7.8. Mailpit is local/automation only. |
| Reverse proxy | **MISSING by design** | The security/routing contract exists, but there is no production proxy configuration. P7.5 implements it. |
| Health/readiness | **PARTIAL** | FastAPI has process liveness and DB readiness. Worker heartbeat and production dependency/readiness policy remain P7.10/P7.11. |
| Logs/monitoring | **PARTIAL** | Backend/worker support correlated structured JSON logs. Aggregation, metrics, dashboards, external uptime and alerts are absent and belong to P7.12. |
| Backups | **MISSING by design** | Requirements exist, but no production backup or restore system is configured. Off-host protection is mandatory in P7.13. |
| Process/container boundaries | **PARTIAL** | Development and automation Compose separate frontend, backend, worker, PostgreSQL, Garage and Mailpit. Production packaging/networking/restart/resource policies remain later work. |

There is no architectural conflict. The existing abstractions map directly to the approved
topology and should be preserved.

## Approved logical topology

```text
                         PUBLIC / UNTRUSTED
 Browser ---------------------------------------------------------------+
    | HTTPS                                                             |
    v                                                                   |
+----------------------+                                                |
| reverse-proxy / TLS  | <---- external uptime observer                 |
+----------+-----------+                                                |
           |                                                            |
           +---- /, /en, /ru, static assets ----> Angular build artifact|
           |                                                            |
           +---- /api (+ approved health) -----> FastAPI backend        |
                                                    |                    |
                         PRIVATE APPLICATION NETWORK|                    |
                                                    v                    |
                                              PostgreSQL                 |
                                            domain/sessions/             |
                                             audit/jobs                  |
                                                    ^                    |
                                                    |                    |
                                            durable worker               |
                                             /           \               |
                                            v             v              |
                                 private S3-compatible   transactional   |
                                       storage           email provider  |
                                            |                            |
                         EXTERNAL TRUSTED PROVIDERS ---------------------+

 Internal host/application/database/provider signals -> monitoring/alerts
 PostgreSQL backups + object-storage protection       -> off-host destination
```

The diagram shows logical relationships, not a commitment that every private unit occupies one
machine. Object storage, email, monitoring and backup services are independent external failure
domains. PostgreSQL may be colocated or external; that is deliberately unresolved.

## Physical-placement hypothesis

P7.2 should evaluate one dedicated Collector application host running:

- reverse proxy;
- the Angular static artifact;
- FastAPI;
- one worker;
- potentially PostgreSQL, only if measured capacity, isolation and recovery evidence support it.

S3-compatible storage, transactional email, off-host backup storage and an external uptime observer
may be external services. This is a testable starting hypothesis, not a provider or placement
decision. If PostgreSQL is colocated, host loss takes both the application and live database
offline; off-host backup is therefore mandatory. A managed or separate PostgreSQL service may
reduce that failure coupling but must be justified by P7.2/P7.6 evidence.

## Deployment-unit responsibility matrix

| Unit | Purpose | Internet exposure | Persistent state | Inbound | Outbound / dependencies | Secret categories | Restart/failure effect |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `reverse-proxy` | TLS, routing, static delivery, headers and request limits | Public HTTPS; optional HTTP only for redirect/certificate flow | TLS/config only, not domain truth | Browser, uptime probe | Static artifact, backend | TLS/certificate mechanism where required | Entire app is externally unreachable |
| `frontend` | Versioned localized Angular static artifact | None independently; delivered by proxy | None | Proxy file read | Same-origin API from browser | **None**; public config only | UI/static assets unavailable; API may remain alive |
| `backend` | FastAPI modular monolith and authoritative request processing | Internal only | None locally | Proxy | PostgreSQL, S3; enqueues email/jobs in PostgreSQL | DB, session/CSRF, job encryption, S3; provider settings needed for startup contract | API unavailable; worker may continue queued work |
| `worker` | Durable job processing for media, transfers, purge and email | No public listener | Bounded temporary files only | PostgreSQL polling | PostgreSQL, S3, email provider | DB, job encryption, S3, email provider | Web mostly works; jobs accumulate/retry |
| `postgres` | Domain/session/audit data and BackgroundJob queue | Private only | Authoritative relational volume | Backend, worker, migrations, trusted operations | Backup destination/monitoring as configured later | DB credentials, backup credentials where applicable | Domain operations and worker stop |
| S3-compatible storage | Private originals, derivatives, Catalogue media, import/export objects | Provider endpoint only; no public bucket | Authoritative object data | Backend/worker; browser only via scoped grants | Provider platform/protection | S3 access keys | Media/transfers impaired; relational functions may partly continue |
| Email provider | Transactional delivery | Provider API endpoint, not app ingress | Provider delivery metadata only; app jobs remain truth | Worker | Mail recipients/provider systems | Provider API credential, sender/domain config | Email retries/fails; in-app Notifications remain |
| Monitoring/uptime | Observe proxy, app, worker, DB, host and provider failures | External probe reaches approved public health route only | Operational telemetry | Logs/metrics/probes | Alert destination | Monitoring/alert credentials | Reduced detection; app can keep running |
| Off-host backup destination | Survive application-host loss | No public application access | Encrypted backup/protection copies | Controlled backup workflow | Restore target/tooling | Backup encryption/storage credentials | Live app unaffected; recoverability degrades |

There is no public database administration UI. Moderation and narrow administration remain
role-protected routes inside the same FastAPI application; operator database access is a separate
trusted workflow.

## State and disposability

Authoritative persistent state is:

- **PostgreSQL:** all relational domain data, sessions, audit history, notification/moderation
  state and the durable BackgroundJob queue;
- **object storage:** private accepted originals, generated derivatives, shared Catalogue media,
  quarantined transfer inputs and time-bounded generated exports according to their lifecycle.

The proxy, static frontend artifact, backend and worker are replaceable release components. Local
container filesystems must not be the sole authority for sessions, jobs, media or notification
state. Worker temporary files are bounded scratch space and may be lost on restart. No currently
approved application flow requires irreplaceable host-local data. Production TLS state, proxy
configuration and operational logs require their own controlled configuration/retention, but they
are not application domain truth.

Local Compose volumes for PostgreSQL, Garage and Mailpit intentionally preserve development data.
They are not a production storage or backup design.

## Ingress, routing and trust zones

The approved public route shape is one not-yet-selected hostname:

```text
https://<app-host>/       -> localized Angular application
https://<app-host>/api/…  -> FastAPI
```

Same-origin deployment matches the existing `__Host-` session cookie, session-bound CSRF header,
exact Origin/Referer checks and restricted CORS policy. A second public API hostname is not needed.

| Zone/unit | Conceptual exposure |
| --- | --- |
| Reverse proxy | Public TCP 443; TCP 80 only when needed for redirect/certificate lifecycle |
| Frontend artifact | No port when served directly by proxy; internal only if packaging later uses a static container |
| FastAPI | Private service port only (the current image listens on 8000) |
| Worker | No inbound network listener |
| PostgreSQL | Private database port only; never internet-routed |
| S3 provider | Authenticated provider endpoint; bucket private; browser uses only scoped grants |
| Email/monitoring/backup providers | Outbound authenticated provider endpoints; no authority over app access |

Logical trust zones are **public/untrusted client**, **public ingress**, **private application**,
**private data**, and **external trusted providers**. The proxy is not proof that backend, DB or
worker dependencies are ready.

## Secrets inventory

P7.9 will choose storage, injection and rotation. P7.1 records categories only:

- backend: database credential, session/CSRF security material, encrypted-job payload key, S3
  credentials and any provider configuration it must validate;
- worker: database credential, encrypted-job payload key, S3 credentials and email-provider
  credential/sender settings;
- migration/operations: least-privilege database and backup/restore credentials;
- reverse proxy: TLS private material or certificate-automation credentials where applicable;
- monitoring/backup helpers: their own narrow credentials and encryption material.

The Angular build contains **no server secret**. Only intentionally public configuration such as
route/base information may be embedded. Credentials never pass to browser code.

## Critical data flows

### Authenticated web request

```text
Browser -> HTTPS proxy -> FastAPI -> PostgreSQL
                              \----> S3 only when the operation needs object metadata/grants
```

The proxy forwards only trusted proxy metadata according to P7.5. FastAPI remains the authorization
boundary.

### Private media

```text
Browser -> FastAPI authorization -> short-lived exact-scope grant
Browser -> S3-compatible provider using that grant
Worker  -> S3-compatible provider using server credentials
```

Storage credentials and object keys never become general frontend authority. Buckets remain
private.

### Durable background job

```text
FastAPI transaction -> PostgreSQL domain change + BackgroundJob
worker claim/lease  -> handler -> fenced completion/retry/dead state in PostgreSQL
```

The worker is not embedded in the web process. One worker is the initial assumption; scaling is a
later measured decision.

### Notification email

```text
Notification -> NotificationEmailDelivery + BackgroundJob
             -> worker -> current-eligibility check -> EmailService -> provider
```

In-app Notification remains authoritative. Provider failure cannot corrupt inbox truth, and no
request handler sends the email synchronously.

### Backup

```text
PostgreSQL backup ---------+
                           +-> encrypted/protected off-host destination
object-storage protection -+
```

P7.13 decides tools, retention and restore drills. A copy on the application host alone is not a
backup for this topology.

## Startup, migrations and release compatibility

- PostgreSQL readiness precedes normal backend and worker service readiness.
- Storage/email outages follow existing bounded failure behavior; later health policy will decide
  which dependencies gate startup or readiness.
- Alembic migration is one explicit deployment step. Backend and worker replicas never race
  migrations at startup.
- The worker starts only against a compatible schema.
- Frontend, backend and worker are one application release. Backend and worker should use the same
  source/image version; the frontend artifact is built from the same release commit.
- Rollback must coordinate frontend, backend, worker and database-schema compatibility.

The initial production model remains Docker/Compose-style containers. A reviewed production
Compose topology is appropriate for Closed Alpha, but P7.1 adds no production Compose file: real
environment values, proxy configuration, mounts, limits, provider endpoints and secrets belong to
later packages. Current local and automation Compose behavior remains unchanged.

## Health, logs and monitoring boundary

Current FastAPI endpoints distinguish `/health/live` from DB-backed `/health/ready`. The target
topology additionally requires:

- backend process liveness and dependency-aware readiness;
- worker process/heartbeat, queue-age and dead/stuck-job visibility;
- proxy ability to serve both static assets and API traffic;
- PostgreSQL availability/capacity and host CPU, memory, disk and filesystem pressure;
- object-storage and email failure signals;
- backup success/freshness and TLS expiry;
- at least one independent external uptime/readiness observer.

Existing backend/worker structured logs and request IDs are useful foundations. P7.12 chooses no
enterprise stack by default, but must collect proxy access/error, backend, worker and appropriate
PostgreSQL operational logs with safe retention and alerting.

`/s/{token}` and `/api/v1/shared/{token}` carry bearer credentials in their paths. P7.5, P7.12 and
P7.16 must suppress or redact those path values in proxy/access/error/telemetry systems. Query
strings, signed storage URLs, session/CSRF/reset tokens and private payloads likewise do not belong
in logs.

## Failure modes and recovery posture

| Failure | Expected high-level effect |
| --- | --- |
| Reverse proxy/TLS | Application inaccessible from the internet |
| Frontend artifact/static delivery | UI unavailable; backend may still be healthy internally |
| FastAPI | API unavailable; worker can continue eligible jobs |
| Worker | Web paths largely remain available; durable jobs accumulate or wait for lease recovery |
| PostgreSQL | Backend domain operations and worker queue stop |
| Object storage | Media/upload/import/export work is impaired; some relational features may continue |
| Email provider | Email jobs retry/fail/suppress according to policy; in-app Notifications remain valid |
| Monitoring | Detection and diagnosis degrade without changing domain truth |
| Backup workflow/destination | Live service may continue, but recovery guarantees degrade and must alert |

If proxy, frontend, backend, worker and PostgreSQL share one host, one host incident can stop the
entire live application. External storage and email may remain available but are insufficient to
restore relational truth. Off-host PostgreSQL backup and tested restore are therefore non-negotiable.

Closed Alpha makes no high-availability claim. It favors durable state, restartability, explicit
recovery and tested backups over multi-node PostgreSQL, active-active services, multi-region
deployment or automatic failover. Provider geography/data-processing implications remain explicit
later decisions; no EU/Russia dual topology is introduced.

## Current repository-to-production mapping

| Repository asset | Current role | Production treatment |
| --- | --- | --- |
| `compose.yaml` | Persistent local development with loopback ports, bind mounts, Garage and Mailpit | Preserve unchanged; not a production manifest |
| `compose.automation.yaml` | Isolated test/E2E PostgreSQL, Garage, Mailpit, backend and worker | Preserve unchanged; never points at manual or production state |
| `infra/docker/backend.Dockerfile` | Shared backend/worker Python image foundation | Candidate release artifact; hardening and runtime policy are later packages |
| `infra/docker/frontend.Dockerfile` | Node-based local development server | Not the production runtime; production consumes built static assets |
| `frontend/tools/localized-dev-server.mjs` | Local/E2E static fallback plus API proxy | Development-only; production routing belongs to the reverse proxy |
| `backend/.../config.py` | Typed environment validation and unsafe production-default rejection | Preserve; P7.3 inventories and finalizes environment separation |
| `backend/.../api/health.py` | API liveness and DB readiness | Preserve; P7.11 expands the production contract |
| `backend/.../worker.py` and `jobs.py` | Separate PostgreSQL-backed durable worker | Preserve; P7.10 hardens operational behavior |
| `storage.py` / `email.py` | Provider-neutral adapters | Preserve; P7.7/P7.8 select and configure real providers |
| `.github/workflows/ci.yml` | Verifies backend, frontend, E2E, migrations, audits and images | Release/deployment automation remains P7.14/P7.18 |

No current application flow stores unique domain truth only in a container filesystem. Mailpit,
Garage bucket management, reload servers, loopback port publication, source bind mounts and mutable
development volumes are explicitly non-production behavior.

## Phase 7 handoffs

| Package | Required handoff from this topology |
| --- | --- |
| P7.2 Capacity planning | Measure backend CPU/RAM, one-worker concurrency/footprint, PostgreSQL footprint, proxy/static cost, Argon2id, peak image processing, import/export disk and memory, storage growth and expected Closed-Alpha concurrency; decide application-host size and validate DB placement hypothesis. |
| P7.3 Environment separation | Classify public base URL/locale paths, DB URL, S3 endpoint/public signing endpoint/bucket/region, email adapter/provider, cookie/security mode, trusted origins/CORS, worker lease/poll settings, log mode/level and all resource limits without assigning secrets here. |
| P7.4 Domain and DNS | Select one public application hostname. A separate public API hostname is unnecessary under the approved same-origin route. |
| P7.5 Reverse proxy/TLS | Implement TLS, static localized routing, `/api` proxying, headers, trusted client IP, compression/cache, request/upload/timeouts and bearer ShareLink path log redaction. |
| P7.6 PostgreSQL | Decide physical placement, credentials/roles, connection-pool limits, memory/disk, monitoring, migration access and operational backup interface. |
| P7.7 Object storage | Select provider/region/bucket, private policy, narrow CORS, signing behavior, versioning/lifecycle and backup/protection; validate real image/HEIC and transfer flows. |
| P7.8 Transactional email | Select/configure provider, sender/domain, SPF/DKIM/DMARC, account and notification email support, provider errors and bounce handling. |
| P7.9 Secrets | Store/inject/rotate the listed component credentials without repository or frontend exposure. |
| P7.10 Worker reliability | Review lease/fencing, dead/stuck work, heartbeat, graceful shutdown and the known provider-send/process-crash ambiguity; do not add a broker without evidence. |
| P7.11 Health/readiness | Finalize safe proxy/backend/worker liveness and readiness checks without topology leakage. |
| P7.12 Observability | Choose minimal logs, metrics, external uptime and alerts for proxy, backend, worker, PostgreSQL, host, storage/email and backups. |
| P7.13 Backup/restore | Protect PostgreSQL plus object storage off-host, set retention, automate verification and perform an isolated restore drill. |
| P7.14 Migrations/deploy safety | Define predeploy backup and one-owner migration step before compatible backend/worker rollout; prohibit per-replica migration races. |
| P7.15 Admin recovery | Provide narrow audited operator recovery paths for accounts, verification, jobs and approved repairs; no generic DB UI. |
| P7.16 Security hardening | Audit TLS/proxy trust, cookies/origin/CSRF, public/private object access, bearer-path logs, secrets, admin/moderation routes and provider boundaries. |
| P7.17 Production smoke/E2E | Exercise app/static, API/health, login, public profile, feed, discussion, notifications and one worker path using dedicated synthetic data. |
| P7.18 Deployment/rollback | Coordinate frontend artifact, backend image, worker image and schema compatibility for first deploy, routine deploy and rollback. |

CI verifies release candidates but does not deploy production in P7.1. P7.19/P7.20 remain the
review/exit boundaries after these implementations.

## Non-goals and closure

P7.1 does not provision, deploy, benchmark, configure production environment files, choose a
provider/region/domain/proxy, add secrets, create a production database/bucket/email account, build
monitoring/backup infrastructure or change application behavior. It adds no migration; the single
Alembic head remains `20261003_0040`.

No Kubernetes, microservice, service mesh, Redis, RabbitMQ, SSR, public database UI, HA cluster,
multi-region system or new application service was introduced. P7.2 is the exact next package and
was not started.
