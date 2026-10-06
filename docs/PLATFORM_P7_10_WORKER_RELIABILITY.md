# P7.10 — Worker Reliability

Date: 2026-09-25
Status: **CLOSED**
Next package: **P7.11 — Health and readiness**

## 1. Purpose and authoritative requirement

P7.10 hardens the existing PostgreSQL-backed worker for the initial single-host closed alpha. It
does not replace the modular monolith, introduce a broker, or implement public health endpoints.

The authoritative roadmap says:

> P7.10 — Worker reliability
>
> Validate:
>
> - leasing;
> - retry/backoff;
> - fencing;
> - dead jobs;
> - idempotency;
> - graceful shutdown;
> - stuck-job detection;
> - heartbeat/health.
>
> Add operational visibility for failed/dead jobs.

## 2. Reconciliation

| Concern | Starting state | P7.10 result |
|---|---|---|
| PostgreSQL durable queue | Complete | Preserved |
| Atomic claim / concurrent workers | Complete | Reverified at 100-job scale |
| Lease expiry / reclaim | Complete | Reverified; late renewals now fail |
| Fencing | Complete | Reverified for completion and failure |
| Long-job lease renewal | Partial | Lease loss now cancels the local coroutine and discards its result |
| Retry / dead state | Partial | Per-row attempt limit is authoritative; retry jitter cannot approach zero |
| Unique worker identity | Missing | Process label plus random process suffix |
| Graceful shutdown | Missing | SIGTERM/SIGINT drain with bounded grace |
| Worker heartbeat / stale detection | Missing | Durable process state and database-time threshold |
| Operator visibility | Missing | Read-only status and failed-job commands |
| Retention | Partial | Bounded terminal-job and stopped-process retention |

The existing `BackgroundJob` table, encrypted reference payload, `FOR UPDATE SKIP LOCKED` claim,
short claim transaction, fencing token, and provider-neutral handlers remain authoritative.

## 3. Queue and execution model

One sequential worker process is the initial production recommendation. Multiple identical
processes are safe: each claims at most one eligible row in a short transaction; row locks are not
held while a handler performs database, S3, image, import/export, or email work. The queue remains
PostgreSQL. There is no Redis, RabbitMQ, Celery, Kafka, scheduler service, or Kubernetes controller.

The production defaults are:

- poll interval: 1 second;
- lease: 300 seconds;
- attempt limit for newly created jobs: 6, persisted on each job;
- heartbeat: 10 seconds;
- stale threshold: 45 seconds;
- application drain grace: 60 seconds;
- Compose stop grace: 70 seconds.

Database `clock_timestamp()` is the authority for leases, retry due times, heartbeats, and stale
classification. Host clock is not used for these decisions.

## 4. Claim, lease, renewal, and fencing

Eligible work is queued/retry work whose `run_after` is due, or running work whose lease has
expired. Selection is deterministic by due time, creation time, and ID and uses `FOR UPDATE SKIP
LOCKED`. Claim sets `running`, increments attempts, assigns the unique process ID and a fresh random
fencing token, and commits before execution.

Long image, Catalogue-media, import, Catalogue-ingestion, and export handlers renew at one third of
the lease interval. Renewal must match job ID, running status, process ID, fencing token, and an
unexpired current lease. Once ownership is lost, the local operation is cancelled where Python can
cancel it, its return value is discarded, and the stale process cannot complete or fail the row.
External calls and thread-backed work cannot be made exactly-once by cancellation; handler-level
idempotency and final database fencing therefore remain required.

An ungraceful process death leaves `running` work reclaimable after its lease expires—at most the
configured 300-second lease under defaults. This is recoverable medium-term downtime, not permanent
job loss.

## 5. Retry, dead state, and poison isolation

Transient failures use bounded exponential-style base delays of 60 seconds, 5 minutes, 30 minutes,
2 hours, and 8 hours. Application jitter is bounded to 75–100% of each delay, preventing a zero-delay
hot loop while spreading concurrent retries. A provider `Retry-After` is constrained to 1 second
through 24 hours. Each claim increments `attempts`; the job's persisted `max_attempts`, not a later
global configuration change, determines exhaustion. Permanent errors and exhausted work become
`dead`, preserve only a sanitised 500-character summary, and erase the encrypted payload.

Unsupported kinds, malformed payloads, decryption failures, and unexpected handler exceptions
settle only their own row through the same dead/retry policy. A poison job cannot terminate the
polling loop or block later eligible jobs.

## 6. Worker identity, heartbeat, and shutdown

`SMC_WORKER_ID` is a human-readable deployment/process label (maximum 96 characters), not a shared
lease identity. Each process appends a random 12-hex suffix and stores that unique value in leases
and `worker_instances`.

The additive `worker_instances` table records:

- unique process ID;
- start time;
- last heartbeat time;
- state: `running`, `draining`, or `stopped`;
- graceful stop time.

SIGTERM and SIGINT set a process-local stop event. Polling stops, the heartbeat changes promptly to
`draining`, the active job is allowed to finish, and the process records `stopped`. If the 60-second
application grace expires, the task is cancelled and the lease later expires for safe reclaim. A
hard kill leaves a `running` heartbeat that becomes stale after 45 seconds. A database/heartbeat
failure is logged and does not abort the active handler; queue and heartbeat DB recovery are
independent retries on subsequent loops.

## 7. Operational visibility

No public endpoint or frontend page was added. Operators run read-only commands inside an existing
application container:

```bash
docker compose exec worker uv run python -m scale_model_collection.worker_ops status
docker compose exec worker uv run python -m scale_model_collection.worker_ops failed --limit 20
```

`status` reports counts by job state, oldest pending age, expired leases, overdue retries, and
healthy/stale/stopped process counts. `failed` returns bounded dead-job metadata: ID, kind, attempts,
completion time, and sanitised summary. Neither command returns encrypted payloads, fencing tokens,
provider messages, user content, email addresses, storage keys, or secrets. Database failure exits
non-zero with a generic safe message.

There is intentionally no retry/requeue mutation command in P7.10. P7.15 must add an authenticated,
audited, idempotency-aware recovery action rather than encouraging direct SQL.

## 8. Retention

At worker startup and every 24 hours while it remains running, terminal operational history is
pruned transactionally:

- succeeded jobs: 30 days;
- dead jobs: 90 days;
- gracefully stopped worker-instance rows: 7 days.

Queued, retrying, running, and stale-running jobs are never removed by this policy. Successful and
dead jobs already erase encrypted payload bytes. Stale process rows remain available until an
operator resolves the incident; they are not silently classified as stopped. P7.12 owns alerting,
and P7.15 owns audited recovery.

## 9. Handler idempotency inventory

Every registered dispatch kind is accounted for below. Unless a producer overrides it deliberately,
new jobs persist the six-attempt default. Durations are P7.2 measured classes or bounded operational
expectations, not SLOs.

| Kind | Producer / handler | Side effects and failure classification | Idempotency / crash / cleanup | Duration / external state |
|---|---|---|---|---|
| `purge_collection_item` | History API / collection purge handler | DB delete + S3 deletes; storage/transient state retries, malformed generation is permanent | Locks exact owner/deletion generation; restore/stale/already absent is no-op; repeats object deletion | Medium; PostgreSQL + S3 |
| `process_media` | Private-media finalize / image processor | S3 read/write/delete + DB media state; storage retries, invalid image settles safely | Deterministic original/derivative keys; ready/failed/deleted states are replay-safe; partial output is cleaned | Heavy; measured 1.33–1.85 s and 235.8–529 MiB; S3 |
| `expire_media_upload` | Private-media upload grant / expiry handler | Quarantine/partial S3 cleanup + DB failure state; premature/recoverable processing retries | Exact expiry generation and current state; repeated cleanup tolerates absence | Light–medium; S3 |
| `delete_media_objects` | Private-media delete / deletion handler | S3 delete + deletion timestamp; storage errors retry | Owner/deletion generation; missing objects and prior purge are safe | Light; S3 |
| `process_catalogue_media` | Catalogue-media finalize/factory / Catalogue processor | S3 originals/derivatives + moderated DB state; storage retries, invalid media permanent | Submitter scope, current state, deterministic keys, incomplete publication blocked | Heavy; same image envelope; S3 |
| `expire_catalogue_media_upload` | Catalogue-media grant / expiry handler | Quarantine cleanup + DB state; not-due/recoverable processing retries | Exact upload expiry and Catalogue-media identity; repeated absence safe | Light–medium; S3 |
| `delete_catalogue_media_objects` | Catalogue-media deletion/moderation / delete handler | S3 delete + DB cleanup; storage retry | Submitter/media identity and idempotent delete; publication/rights rows remain authoritative | Light; S3 |
| `parse_import` | Import upload finalize / parser | S3 read + bounded parsed DB state; storage/transient OS retries, invalid archive/input permanent | Owner/import state lock; matching stage only; terminal failure generation-aware | Medium; up to 171.2 MiB measured; S3 + DB |
| `preview_import` | Import mapping submission / preview builder | DB snapshot/summary; transient infrastructure retries, invalid mapping permanent | Mapping revision binds result; stale revision cannot overwrite newer preview | Medium; 5,000 rows measured at 0.10–0.14 s preview |
| `apply_import` | Approved import / atomic apply | Creates collection domain rows in one DB transaction; conflicts/invalid snapshot permanent | Owner lock + frozen SHA-256 snapshot; committed retry is no-op | Medium; 1,000 rows measured at 0.906 s; DB only |
| `expire_import` | Import creation / expiry handler | S3 source cleanup + DB expiry; transient storage retries | Exact import/owner/expiry generation; repeated cleanup safe | Light; S3 + DB |
| `catalogue_ingest_batch` | Catalogue ingestion service / batch processor | Creates bounded candidate records; transient DB failure retries, invalid source state permanent | Batch row locking/status controls repeat; terminal failure updates matching batch only | Medium; DB only |
| `catalogue_apply_record` | Catalogue review/apply / record applier | Canonical Catalogue mutation + provenance/audit; transient DB retries, stale hash permanent | Record lock + candidate hash + terminal state prevent duplicate/stale apply | Medium; DB only |
| `generate_export` | Export request / portable export generator | Repeatable-read DB snapshot + S3 reads/write; storage/OS retry, invalid state permanent | Owner/export state + deterministic artifact; READY replay no-op; failed unpublished artifact cleaned | Medium; 1,000 rows/one photo measured at 0.25 s and 170.8 MiB; DB + S3 |
| `expire_export` | Export creation/completion / expiry handler | Private artifact delete + DB expiry; storage retries | Exact owner/export/expiry generation; absent artifact safe | Light; S3 + DB |
| `send_verification_email` | Account verification issuance / EmailService | Transactional provider send; transient/rate/5xx retries, expired/malformed/config failure permanent | Stable job intent ID; 25-minute ambiguity bound; encrypted payload erased terminally | Light; Mailpit/Brevo boundary |
| `send_password_reset_email` | Password-reset issuance / EmailService | Same as verification | Stable intent + expiring single-use DB token; known provider-acceptance crash window | Light; Mailpit/Brevo boundary |
| `send_notification_email` | Notification transaction / notification email processor | Preference/account lookup + provider send + delivery state; transient provider retry | Unique Notification delivery, current privacy recheck, stable intent; ambiguity remains at-least-once | Light; Mailpit/Brevo boundary |

All rows have a bounded persisted `max_attempts`; six is the current producer default. Permanent
validation/business errors do not consume the remaining retry budget. Long handlers are precisely
the image, Catalogue-media, import, Catalogue-ingestion, and export paths wrapped by lease renewal.

| Work class / job kinds | Idempotency and terminal rule |
|---|---|
| Account email: `send_verification_email`, `send_password_reset_email` | Stable internal job ID is the provider idempotency key; expiry is permanent. A send-success/process-crash ambiguity remains at-least-once. |
| Notification email: `send_notification_email` | One durable delivery per Notification; current account, verification, preference, locale, and safe public content are rechecked. Provider outcome is not application truth. |
| Private media: `process_media`, `expire_media_upload`, `delete_media_objects` | Owner/generation checks, deterministic keys, current state checks, and idempotent object delete. |
| Catalogue media: `process_catalogue_media`, `expire_catalogue_media_upload`, `delete_catalogue_media_objects` | Submitter scope, moderated state, deterministic derivatives, and idempotent cleanup preserve private/Catalogue separation. |
| Collection lifecycle: `purge_collection_item` | Locks the exact owner/deletion generation; early, restored, stale, or already-purged work is safe/no-op. |
| Imports: `parse_import`, `preview_import`, `apply_import`, `expire_import` | Owner scope plus mapping revision/snapshot hash; apply is one transaction and committed retry is no-op. |
| Exports: `generate_export`, `expire_export` | Owner scope, stable job state, deterministic private artifact, and generation/expiry guards. |
| Catalogue ingestion: `catalogue_ingest_batch`, `catalogue_apply_record` | Batch/record locks and candidate hash prevent stale apply; terminal state is generation-aware. |

## 10. External side-effect limits

PostgreSQL can guarantee one current claimant and reject stale finalisation, but it cannot atomically
commit with an external email or S3 service. The design is therefore at-least-once. S3 operations use
deterministic object keys and repeatable deletion; relational publication happens only after required
bytes exist. Email uses a stable application intent key, but a provider success followed by worker
death before database commit can still duplicate delivery. P7.10 does not claim exactly once.

## 11. Schema and indexes

Migration `20261004_0041` adds only `worker_instances`, its state/heartbeat index, and
`ix_background_jobs_status_completed` for terminal visibility and retention. Existing job rows and
the unique `(kind, idempotency_key)` constraint are preserved. Upgrade/downgrade/re-upgrade was
verified in an isolated PostgreSQL database.

## 12. Verification and safety

Isolated tests cover two concurrent workers and 100 jobs, poison isolation, reclaim after expiry,
stale completion/failure rejection, late-renewal rejection, persisted attempt limits, retry delay,
dead transition, durable heartbeat, bounded drain, real subprocess SIGTERM, hard-kill stale
detection, redacted operator output, and migration preservation. Existing media, Catalogue-media,
import/export, email, S3/Garage, and Mailpit suites provide handler regression coverage.

The manual development database and storage are not reset or used for stress. Established aggregate
counts are checked before and after closure.

## 13. Handoffs

- **P7.11:** decide whether readiness consumes the internal heartbeat state; do not expose queue
  internals or secrets.
- **P7.12:** alert on stale workers, expired leases, overdue retries, dead jobs, oldest pending age,
  and provider/storage failure trends.
- **P7.13:** ensure queued work and worker state follow PostgreSQL backup/restore decisions; media
  protection remains separate.
- **P7.14:** now closes the deploy gate: migration `0041` precedes this worker release and changed
  workers use the existing bounded drain plus a fresh exact-process heartbeat before success.
- **P7.15:** now provides host-only audited recovery for dead eligible email intent. It preserves
  the dead row, refuses running/expired-lease and corrupt jobs, reconstructs a new bounded job from
  authoritative state and records lineage in `AuditEvent`; no generic retry mutation was added.
- **P7.16:** review worker runtime user, database privileges, log redaction, and dependency posture.
- **P7.17:** add production smoke for heartbeat, one controlled job, and safe termination.
- **P7.18:** stop the worker with the 70-second container grace and rely on lease reclaim after hard
  termination.

P7.8 remains implementation-ready but externally blocked by domain/provider activation. No live
email, object-storage, domain, DNS, secret, or production infrastructure was activated.

## 14. Non-goals

No broker, scheduler, distributed lock service, generic workflow engine, public health endpoint,
admin UI, dead-job mutation command, monitoring stack, provider activation, or P7.11 work is part of
P7.10.

## C2 delta

The activation flag does not stop worker retention, evidence purge, export cleanup or erasure-
related maintenance. Exact production-image smoke found and fixed the worker's undeclared
`defusedxml` runtime dependency; the image now installs runtime dependencies only and refuses
startup-time dependency synchronization.
