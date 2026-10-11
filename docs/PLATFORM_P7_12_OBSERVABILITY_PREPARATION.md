# P7.12A — Observability preparation

Date: 2026-09-25
Status: **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING**
Next local package: **P7.13 — Backup / restore**

## Purpose and authoritative requirement

This package provides a small, offline-verified observability contract for one Linux Docker
Compose host. It does not claim a deployed monitor, public uptime checker, alert transport, live
Mailganer/Yandex storage observation, or production telemetry. The roadmap says:

> P7.12 — Observability
>
> Implement minimum viable production observability:
>
> - structured logs;
> - request IDs;
> - error logging;
> - worker failure monitoring;
> - disk/memory/CPU;
> - PostgreSQL health;
> - storage/email errors;
> - uptime checks;
> - alerting.
>
> Avoid building an enterprise observability stack for a small closed alpha.

## Reconciliation

| Requirement | Starting state | P7.12A result |
| --- | --- | --- |
| Structured logs | **Partial:** JSON existed but discarded contextual extras | Allowlisted API/worker event schema; production stays JSON/INFO |
| Request IDs | **Complete/partial:** validated UUID and edge response correlation | Preserved; route-template duration/error events and real edge/API proof added |
| Error logging | **Partial** | One safe request failure event; provider/job categories without payloads |
| Worker monitoring | **Partial:** durable P7.10 state/CLI | Reused queue, lease, retry, dead-job and heartbeat signals; structured lifecycle events |
| Disk/memory/CPU | **Missing** | Linux `/proc` + `statvfs` host checker and sustained-pressure policy |
| PostgreSQL health | **Partial:** P7.11 readiness/P7.6 tools | Safe size and connection-capacity aggregates added to operator status |
| Storage/email errors | **Partial** | Safe worker categories and explicit offline/activation-pending provider states |
| Uptime checks | **Missing** | Deterministic checker/debounce implementation; live endpoint polling pending |
| Alerting | **Missing** | Pure dedupe/escalation/recovery evaluator and rules; delivery transport pending |
| Log retention | **Missing** | Docker JSON-file rotation bounded by 10 MiB × five production files |

No conflict was found. P7.5 safe edge logging, P7.9 secret separation, P7.10 worker state, P7.11
health contracts, and durable audit/domain histories remain authoritative.

## Architecture decision

Initial observability is stdout/stderr structured logs, Docker host collection with bounded local
rotation, existing health/worker database state, a read-only operator CLI, and a Linux host resource
checker. Uptime and alert state machines are ready for a later small host process or external
checker. No Prometheus, Grafana, Loki, ELK, Sentry, Docker socket in an application container,
public dashboard, product analytics, or new database table was added.

## Structured application log contract

Deployed API and worker logs are one JSON object per line. Common fields are `timestamp`, `level`,
`component`, `event`, `message`, and `request_id`; allowlisted contextual fields are `job_id`,
`job_kind`, safe worker suffix, `attempt`, `max_attempts`, HTTP `method`, route template,
`status_code`, `duration_ms`, safe `error_category`, and operation class. Unexpected exceptions
record only their type in JSON. Arbitrary `extra` keys are discarded, newlines are JSON-escaped,
and worker topology is reduced to a random process suffix.

Passwords, database URLs, cookies, headers, tokens, signed URLs, provider keys/bodies, decrypted job
payloads, comments, media metadata, email bodies and arbitrary URLs are not schema fields.
Production defaults remain JSON at INFO; P7.3 continues to reject debug production settings.

The backend records one correlated completion event with route template and duration for ordinary
requests. Expected 4xx responses are INFO rather than ERROR. Unexpected failures are ERROR with a
neutral category and request ID. Successful liveness/readiness polls are suppressed in application
and edge access logs; failed probes remain visible. Raw Uvicorn access logging stays disabled, so
the edge is the safe access record and the backend event supplies route/duration correlation rather
than a duplicate raw URL.

## Request correlation and edge privacy

`X-Request-ID` remains the only correlation header. A canonical UUID is accepted; absent,
malformed, huge, newline/control-bearing, or otherwise non-UUID input is replaced by a random UUID.
The response returns the trusted value. It contains no user, IP, or timestamp semantics.

Nginx forwards the inbound header normally, the backend validates it, and the edge logs only the
backend response ID. The isolated real HTTPS edge/API smoke proves both logs contain the same ID.
Application logs use FastAPI's route template; unmatched requests become `unmatched`, never a raw
token-bearing path. P7.5's ShareLink/account-token path redaction and no-query log format remain.
Trusted raw client IP stays only in the edge access log, not routine application events. Local log
retention is deliberately bounded because even sanitized operational records can be personal data.

## Worker and provider events

Each claimed job emits `job.claimed` and `job.started`; completion emits `job.succeeded` with
duration. Retry is WARNING, terminal/dead is ERROR, and fencing loss is WARNING. Events include only
job ID/kind, attempt bounds, safe worker suffix and category. They never contain encrypted or
decrypted payloads. Worker start, drain, shutdown request/expiry, and stop are structured; successful
10-second heartbeats do not log at INFO.

P7.10 remains the monitoring source for accepting/stale/stopped workers, expired leases, overdue
retries, oldest pending age, and dead jobs. `recent_dead_jobs` is a rolling 24-hour signal so an old
acknowledged limitation does not reopen every poll. There is no recovery or requeue action.

Storage failures are categorized as storage unavailable; email is categorized as transient,
permanent, or ambiguous. Provider exception bodies and credentials are not logged. Repeated retry
and terminal state are observable through both logs and durable queue state. A successful Garage or
provider fixture means only offline implementation works: Yandex storage and Mailganer production remain
`activation_pending`, never healthy.

## Operator status and PostgreSQL signals

Run inside the appropriately credentialed worker/operator context:

```bash
python -m scale_model_collection.ops
python -m scale_model_collection.ops --strict-production-ready
python -m scale_model_collection.worker_ops failed --limit 20
```

Default output contains only aggregate database size, used/max connections and percentage; schema
readiness; aggregate worker/queue state; and provider truth states. It exposes no DB identity,
credentials, URLs, object keys, email addresses, job payloads or worker IDs. It uses runtime DB
credentials, not migration/admin roles and not `pg_monitor`. Connection warning/critical thresholds
are 70%/90% of configured PostgreSQL maximum, matching P7.2's 70% review trigger.

Exit codes are 0 healthy, 1 degraded/warning, 2 critical/unavailable, and 3 check/configuration
unavailable. Worker absence or expired lease is critical; oldest pending age warns at five minutes
and becomes critical at 30 minutes; overdue retry or a new dead job in 24 hours warns. These are
generous initial closed-alpha triggers, not SLOs. Strict mode additionally invokes P7.11's read-only
storage/email checks and requires an actual production environment. It is correctly non-green now.

## Linux host resource checker and thresholds

On the future host:

```bash
python3 scripts/p7_12_host_status.py --path / --path /var/lib/docker
```

The standard-library-only checker uses `/proc/meminfo`, `/proc/loadavg`, `statvfs`, and filesystem
device IDs; duplicate paths on the same filesystem are reported once. It never needs the Docker
socket or root inside API/worker containers. Add the actual PostgreSQL volume/temp mount paths at
activation if they are separate filesystems.

- Disk warning is 70% and critical is 85%. The warning deliberately implements P7.2's 70% capacity
  review trigger; disk is immediate because exhaustion is destructive.
- Memory warning/critical is 70%/90% used and CPU warning/critical is 70%/90% normalized one-minute
  load. They require all three default five-second samples to cross the threshold; one spike does
  not alert.
- Any active swap is warning evidence per P7.2; repeated swap/OOM requires capacity action.

Exit codes match the operator command. This is point-in-time/small-window evidence, not historical
metrics. The initial response remains vertical scaling, not Kubernetes.

## Log rotation and retention

Compose uses Docker `json-file` with 10 MiB `max-size`; production-contract services retain five
files (approximately 50 MiB each), while disposable/local edge automation retains three where
configured. This bounds disk use without an agent. Operational review targets no more than 14 days
of routine logs for closed alpha; size rotation is the enforced limit and low-volume segments may
age longer until rotated. At activation the operator must confirm Docker's effective configuration
and delete obsolete rotated logs through supported Docker lifecycle operations. No off-host log
archive or core dump is required. Logs are telemetry, not business backup data.

## Uptime contract

The future external checker targets `https://omaverstas.com/health/live` and `/health/ready` every
60 seconds with a three-second timeout, exact HTTP 200 expectation, three consecutive failures to
open an incident, and two consecutive successes to recover. Liveness represents edge/API process;
readiness represents runtime PostgreSQL/schema. One transient failure does not page. Redirects or
SPA HTML are failures. The pure checker is deterministic for 200, 503/500, timeout and network
failure; its offline fixture proves failure debounce and recovery. No public checker is active.

## Alert rules, dedupe and transport

Critical classes are repeated liveness/readiness failure, PostgreSQL unavailable/schema mismatch,
no accepting worker, expired lease, disk critical, 30-minute oldest work, and persistent processing
failure. Warning classes are disk/memory/CPU pressure, swap, stale replaced worker, five-minute
backlog, overdue retry/new dead job, and repeated provider failures after activation. A storage or
email outage can warn without changing core API readiness.

The evaluator emits one `opened`, one `severity_changed` on escalation/de-escalation, and one
`recovered`; unchanged state emits nothing. An activated long-running checker may send a bounded
hourly reminder, but no transport or persisted incident store exists today. A restart may therefore
reopen an active problem once. This explicit limitation is preferable to inventing an incident DB.
Email, Telegram, or generic webhook selection remains owner-controlled; any credential later enters
through P7.9. Transactional email must not be the sole way to report its own outage. No operational
event becomes a P6 user Notification.

## Security and package boundaries

No observer receives PostgreSQL superuser, S3 admin, Mailganer API key, migration, or unrelated secrets.
No API accepts diagnostic targets, and no Docker socket is mounted. Durable moderation/security
audits and domain histories are not replaced by logs. P7.13 later adds backup success/freshness;
P7.14 consumes deploy logs/health; P7.15 owns recovery; P7.16 performs the broader security review.
No backup, deploy controller, admin UI, dashboard, alert delivery, analytics, or P7.13 code is here.

## RELEASE-CLOSURE-2 activation delta (2026-10-11)

UptimeRobot was selected for external public health checks, while Better Stack supplies the host
heartbeat because UptimeRobot's current free plan does not include cron/heartbeat monitoring. The
providers receive only public health URLs or one opaque heartbeat URL; they receive no user content,
identifiers, credentials, logs or application payloads. The host activation wrapper reuses this
document's resource collector, verifies Docker/containerd, failed systemd units and TLS lifetime,
then sends a success heartbeat only when required host checks pass. It retains root-only structured
evidence with no heartbeat URL. A small incidental swap allocation below 256 MiB stays recorded but
does not create a permanent false outage.

The five-minute host unit/timer is activation-ready. Application readiness and production-backup
freshness remain explicit waiting states until RELEASE-CLOSURE-3 starts the accepted stack and
creates the first live backup. External liveness/readiness monitors are created paused and activated
only after public deployment. Email alerts from the independent monitoring provider are the initial
non-circular operator channel.

## External activation checklist

1. Deploy the production host/domain and activate Yandex storage/Mailganer through their gates.
2. Install the Linux host checker and confirm all distinct filesystem paths.
3. Verify effective Docker log rotation and the privacy retention target.
4. Configure both exact HTTPS health URLs in UptimeRobot and keep them paused until deployment.
5. Configure the Better Stack heartbeat for a five-minute period and five-minute grace window, then
   prove provider-side outage/recovery delivery.
6. Confirm the operator email alert contact and host-heartbeat outage/recovery delivery.
7. Run warning, critical, dedupe, escalation and recovery test alerts.
8. Verify worker/DB/disk rules and provider errors reach the selected transport.
9. Consume P7.13's protected `status` result and alert when the last fully verified backup exceeds
   24 hours; also observe command/check failures and destination capacity after real activation.

Blocked today: a public production origin, live provider errors, an active uptime checker, selected
alert transport/credential, delivered alert and recovery proof, and sustained production resource
history. These are external activation requirements, not fabricated successes.

## Verification and non-goals

Focused tests cover JSON schema and injection resistance; exception/provider-secret redaction;
request ID generation/replacement/response and route-template correlation; health-log suppression;
worker retry/dead/fencing/drain events; safe DB aggregates; storage/email truth states; synthetic
disk/memory/CPU thresholds; uptime success/503/timeout/debounce/recovery; alert open/dedupe/change/
recovery; rotation configuration; and the real isolated Nginx→API correlation path. Sanitized smoke
evidence is written under ignored `.artifacts/`. Full regression remains the repository closure
gate. There is no migration; Alembic remains `20261004_0041`.

## C2 observability delta (2026-10-06)

Messaging send/projection failures remain visible through aggregate route/status telemetry;
rate-limit events keep the existing bounded abuse vocabulary; worker maintenance surfaces evidence
purge/export failures; C1 operational paths surface erasure failure. Message bodies/previews, report
evidence/details, moderator notes and export content remain prohibited from logs. The runtime flag
adds no dependency and does not change liveness/readiness. External transport and delivery proof
remain activation pending.
