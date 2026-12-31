# Scale Model Collection — Deployment and Operations

## 1. Goal and Current Gate

Provide a simple, secure, recoverable MVP deployment for an early micro-SaaS without premature distributed infrastructure.

Phase 0 local Docker work is complete. Platform P7.1 approves the logical topology below. P7.2
approves a measured initial host/process budget and provider ordering. P7.3 approves the four
fail-closed configuration environments below. P7.4 selects OMA VERSTAS and the intended
`https://omaverstas.com` same-origin application/API contract. P7.5 adds an offline-verified,
version-pinned Nginx edge artifact; domain registration, live DNS/certificate/TLS activation,
providers, real credentials, provisioning, and public deployment remain later actions. P7.6 adds
the offline-verified private PostgreSQL unit and controlled migration/backup contract, not a live
DB. P7.9 now defines and tests file-backed secret delivery without injecting real provider keys.
P7.18A now supplies the activation-ready `compose.production.yaml` overlay, exact deployment and
rollback commands, immutable-image/protected-record contract, and a passed offline production-like
rollback rehearsal. No deployed-environment rehearsal or public activation exists.

## 2. Environments

### Local

Docker Compose provides persistent manual-development PostgreSQL/Garage state plus a loopback-only
Mailpit inbox. Frontend/backend/worker may run in containers or documented host development
commands. Local configuration is reproducible and uses no production secrets.

### Test / automation

Tests, E2E, visual review, and capacity benchmarks run only with `SMC_ENVIRONMENT=test`, in
separately named Compose projects with their own database/media volumes and resource-name guards.
Rebuilds and automated cleanup cannot target manual data. External production providers are not
required.

### Staging

Production-like static frontend/runtime behavior, explicit HTTPS public URL, private non-local
storage, a separate staging-marked database/bucket, secure cookies, debug disabled, and a dedicated
transactional-email sandbox/recipient policy. It contains only synthetic or sanitized data and
shares no mutable data or secrets with production. No staging infrastructure exists yet.

### Production

The only environment intended for real Closed-Alpha user data. Configuration is explicit and
rejects test databases, local Garage/Mailpit/File/SMTP adapters, localhost/HTTP public URLs,
placeholder secrets, debug behavior, and local/test/staging resource identities. The approved
VPS/topology still requires later-package TLS, private networking, object storage, email, secrets,
backups, monitoring, and controlled deployment/rollback. Nothing is deployed yet.

`SMC_ENVIRONMENT` is the one identity source and accepts exactly `local`, `test`, `staging`, or
`production`; unknown values fail. The complete matrix and actual setting inventory are in
`PLATFORM_P7_3_ENVIRONMENT_SEPARATION.md`.

## 3. Target Topology

This is the approved logical Closed-Alpha topology, not a deployed or provider-specific manifest.
See `PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md` for the decision record, trust boundaries, failure modes
and package handoffs.

```text
Internet
  -> reverse proxy / TLS
      -> Angular static application
      -> FastAPI API

private network
  FastAPI -> PostgreSQL
  worker  -> PostgreSQL
  FastAPI/worker -> private S3-compatible storage
  worker -> transactional email provider adapter
```

MVP is one modular monolith plus a separate worker process. PostgreSQL is both system of record and
durable queue. The proxy serves immutable localized Angular static assets directly and routes the
same-origin `/api`; no production Node/SSR service is required. Do not add Redis, RabbitMQ,
Kubernetes, or microservices.

## 4. Containers and Networking

Expected roles:

- reverse proxy;
- frontend/static build;
- backend API;
- worker;
- PostgreSQL where self-hosted;
- optional explicitly approved monitoring/backup helpers.

Only HTTP/HTTPS is public. PostgreSQL, backend administrative paths, and worker have no public listener. Use explicit internal networks, health checks, restart policy, resource limits where supported, non-root users where practical, and pinned immutable image versions.

## 5. Reverse Proxy and Request Limits

P7.5 selects a version-pinned Nginx edge and verifies its contract offline. It provides:

- TLS termination with a runtime-mounted certificate (issuance/renewal is later deployment work);
- same-origin routing for Angular and `/api`;
- security headers;
- request IDs/correlation forwarding;
- rate/request/body/time limits;
- upload limits consistent with API and worker policy;
- safe client-IP handling from explicitly trusted proxies only;
- access logs that omit secrets and signed query strings.

The maximum accepted image and Phase 6 workbook input is 20 MiB, but both currently upload
directly by exact-key private object-storage grants; the edge does not receive those object
bodies. Its `/api` request-body limit is 2 MiB, and other edge requests are limited to 64 KiB.
If routing changes to proxy object uploads, this limit must be reconciled with API/worker bounds
before deployment. Import archive and export generation limits are listed in
`PHASE6_IMPORT_EXPORT.md` and `.env.example`. See `PLATFORM_P7_5_REVERSE_PROXY_TLS.md` for
the HTTPS/host/forwarding/logging/cache contract and the offline test command. This is not a
live production proxy or certificate deployment.

## 6. Frontend, Backend, and Worker

### Frontend

Build once into immutable static assets. Runtime public configuration must contain no secret. Cache fingerprinted assets aggressively; do not cache private API responses as public content.

### Backend

Expose versioned API routes plus liveness/readiness. Validate all required environment settings at startup. Apply exact session, CSRF, tenant, upload, and API controls from `SECURITY.md`.

### Worker

Run email, media processing, export generation, import parsing/preview/application/expiry, purge, and other durable background work. Worker failure must not take down the API. Phase 6 handlers stream object data through bounded temporary files, renew leases during long work, reject stale mapping/application generations, and keep database operations idempotent. The implemented collection-item purge handler locks the owner-scoped deletion generation, refuses early execution, and treats restored/stale/already-purged work as an idempotent no-op.

Jobs are claimed from PostgreSQL with `FOR UPDATE SKIP LOCKED`, short claim transactions, renewable
leases, fencing/ownership checks, bounded retries/backoff, terminal `dead` state, and idempotent
handlers. Each worker process derives a unique ID from `SMC_WORKER_ID`, heartbeats every 10 seconds,
and is stale after 45 seconds without a database-time heartbeat. Compose grants 70 seconds while the
application drains for at most 60 seconds. Inspect without mutation using:

```bash
docker compose exec worker uv run python -m scale_model_collection.worker_ops status
docker compose exec worker uv run python -m scale_model_collection.worker_ops failed --limit 20
```

The commands redact payloads and secrets. Succeeded/dead jobs are retained for 30/90 days and
gracefully stopped process rows for 7 days; active or stale-running work is not pruned. Safe audited
retry remains P7.15 work. See `PLATFORM_P7_10_WORKER_RELIABILITY.md`.

## 7. PostgreSQL and Migrations

- P7.6 approves an **offline-verified** PostgreSQL 18.6 private unit with no host-published DB
  port, a durable PG18 volume, SCRAM, distinct runtime/migration roles, API pool 5+5, worker pool
  3+2 and a 50-connection ceiling under a 1.5-GiB DB memory budget. This is not live deployment.
- The sole migration runner uses a separately supplied `SMC_DATABASE_MIGRATION_URL`; API/worker
  receive only `SMC_DATABASE_URL`. Never run Alembic in each process startup.
- P7.6 provides `pg_dump` custom-format backup and isolated restore verification. P7.13A now
  provides the encrypted coherent-set tool, daily timer template, 7/4/6 retention, full repository
  verification and an isolated DB/media/application restore drill. A real independent Cloud.ru
  recovery drill has passed; the live-production timer remains deferred until production PostgreSQL
  exists. See `PLATFORM_P7_6_PRODUCTION_POSTGRESQL.md` and
  `PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`.
- PostgreSQL is not public.
- Use durable storage and capacity monitoring.
- Run Alembic migrations as one controlled deployment step.
- Stop deployment on migration failure.
- Prefer backward-compatible expansion/contraction where rollback risk warrants it.
- Never rely on concurrent application replicas to race migrations.
- Important item/import/disposition/default-collection workflows are transactional.

Forward Alembic migration is the normal production schema path. Some historical downgrades remove
feature tables or columns and are inherently data-destructive, so application rollback must not
assume that an arbitrary schema downgrade is safe. Any recovery across a destructive schema change
requires an explicitly validated backup/restore plan. Platform Phase 7 owns production backup
retention, off-host storage, and restore drills.

## 8. Private Object Storage

Use a private S3-compatible provider through an application-owned adapter:

- internal storage keys in PostgreSQL;
- short-lived scoped upload/download grants where appropriate;
- separate quarantine/original/derivative/import/export namespaces;
- no permanent public media URL as canonical data;
- deliberate encryption/versioning/protection choices, with independent off-host recovery verified
  and live backup scheduling enabled only after production PostgreSQL exists;
- lifecycle rules only for temporary quarantine/import/export objects as explicitly documented;
- originals retained until explicit user deletion or future approved policy.

P7.7 selects Yandex Object Storage in Russia (`ru-central1`) as the **future** production target,
not an activated bucket or account. Initial versioning is OFF to preserve deterministic permanent
deletion; temporary-prefix lifecycle is an activation requirement and independent protection of
irreplaceable originals belongs to P7.13. Portable export includes original accepted photos.
See `PLATFORM_P7_7_PRODUCTION_OBJECT_STORAGE.md` for the private bucket, CORS, grants and
activation contract.

Local/CI runs Garage 2.3 on loopback as a maintained S3-compatibility target. It must not be copied into production configuration by implication. The application currently uses 300-second upload grants, 60-second read grants, and 24-hour stale-upload expiry. Processing writes the exact validated input buffer as the retained original plus versioned WebP derivatives; expiry always sweeps quarantine after the grant lifetime, including settled/deleted media, while durable deletion jobs and the existing item-purge generation own retained-artifact cleanup. Monitor `process_media`, `expire_media_upload`, and `delete_media_objects` retry/dead states before external beta.

Phase 6 adds `imports/{owner}/{job}/source.xlsx` and `exports/{owner}/{job}/collection-export.zip` namespaces. Import sources/frozen previews expire after 7 days; a completed import retains only its non-sensitive summary after cleanup. Generated exports expire 24 hours after becoming ready. Monitor `parse_import`, `preview_import`, `apply_import`, `generate_export`, and their expiry jobs. Capacity planning must include the configured 5 GiB maximum total original-photo input per export plus temporary worker disk headroom; this is an operational ceiling, not a promise that every VPS can safely generate that size without measurement.

## 9. Transactional Email

P7.8A established the provider-neutral EN/RU account/Notification contract. The final
2026-10-11 RELEASE-CLOSURE-2 amendment retires Brevo/Postbox and selects Mailganer's direct
transactional HTTPS API. The intended, not-yet-verified visible sender is OMA VERSTAS
`<noreply@omaverstas.com>`; `mail.omaverstas.com` is a possible technical return-path/branding
namespace, not a replacement for authenticating the From domain. The worker calls an
application-owned adapter; PostgreSQL job/idempotency state remains authoritative. No live
domain/DNS/account/key/send exists. SPF, DKIM, DMARC, tracking/return-path inspection, bounce
handling and safe staging recipients remain activation requirements. P7.9 supplies the file-backed
credential injection contract, but no live Mailganer key has been installed. See
`PLATFORM_P7_8_TRANSACTIONAL_EMAIL_PREPARATION.md` and
`RELEASE_CLOSURE_2_MAILGANER.md`.

Mailpit v1.31.0 is pinned only in local/automation Compose. Its UI and SMTP ports bind to host
loopback; non-local typed configuration rejects local SMTP/file providers. Mailpit is not part of
the production topology.

## 10. Configuration and Secrets

- Typed configuration validates required values and rejects unsafe staging/production defaults in
  both API and worker processes.
- Validate a prepared environment without network access using
  `cd backend && uv run python -m scale_model_collection.config validate`.
- `.env.example` is local-only. `.env.staging.example` and `.env.production.example` are
  non-runnable, non-secret policy templates; real environment files remain ignored.
- Environment-specific configuration is documented; secrets are never committed or embedded in
  Angular assets.
- Separate app, migration, backup, object-storage, and email privileges where practical.
- Production cookies require HTTPS and the documented `__Host-` attributes.
- Rotate credentials through a runbook and verify old credentials cease working.

P7.9 chooses `/etc/omaverstas/secrets/` (0700; 0600 files), service-specific read-only Compose
secret mounts, and deployed `SMC_*_FILE` settings. The [production-secrets contract](PLATFORM_P7_9_PRODUCTION_SECRETS.md)
documents inventory, operator-only generation, activation, rotation and compromise procedures.
`compose.secrets.contract.yaml` is an offline-verified service/mount contract, **not** a complete
deployable production stack by itself. Combine the P7.6/P7.9 contracts with
`compose.production.yaml` only under the P7.18 runbook; provider, TLS and digest variables fail
closed. Local/test direct fixtures remain separate. P7.8 still requires live domain/provider
activation; staging/production have not been deployed.

## 11. CI/CD and Deployment

CI must include:

- Markdown/link/whitespace checks where applicable;
- backend lint/type/test and migration checks;
- frontend lint/test/build;
- tenant-isolation/security tests;
- dependency and container scanning;
- Docker image build with immutable commit/version tags.

GitHub-hosted execution is not itself a security boundary or a mandatory provider dependency. The
approved [Selectel rootless release gate](SELECTEL_RELEASE_GATE.md) may satisfy the same green-gate
requirement when it records a passing result for the exact current `origin/main` commit. It runs in
a dedicated rootless Docker daemon without production secrets, networks, volumes or database
access, executes the backend/frontend/foundation suites sequentially, and binds SBOM, provenance
and zero-Critical/High scan evidence to each changed immutable GHCR digest. A local laptop result,
tests against the live production database, or an ordinary rootful self-hosted runner on the
production Docker socket cannot substitute.

Deployment sequence:

1. verify backup freshness and release prerequisites;
2. pull/build the immutable release;
3. run the controlled migration step;
4. restart/update backend and worker;
5. publish frontend assets/routing;
6. verify liveness/readiness and representative authenticated flow;
7. watch error, queue, capacity, and email/media signals;
8. record deployed commit and rollback boundary.

Rollback must distinguish application rollback from non-reversible schema/data rollback. Destructive migrations require a separately approved recovery plan.

P7.14 makes this sequence an offline-tested fail-closed contract. A candidate is a clean immutable
Git SHA. Code-only releases require a verified backup within 24 hours; schema releases require a
fresh verified backup within one hour, one migration runner, an upgrade-only risk review and the
P7.6 migration credential. The independent P7.13 Cloud.ru recovery evidence is verified, but strict
production remains non-ready until live backup scheduling and the other production gates are
active. Success is recorded only after API readiness, a fresh worker heartbeat when worker code
changed, edge reachability and bounded synthetic functional smoke. Downgrade is never automatic;
prefer code rollback only when the schema/readiness contract is explicitly compatible, otherwise
use the P7.13 restore decision.
See `PLATFORM_P7_14_MIGRATIONS_DEPLOY_SAFETY.md`. P7.18 still owns exact production commands.

## 12. Health, Logging, and Monitoring

- `/health/live` proves only that FastAPI responds. `/health/ready` uses the runtime pool and exact
  supported schema under a two-second total deadline. Both return minimal uncached JSON.
- Worker accepting availability is separate and consumes P7.10 database-time heartbeat state;
  each worker container checks its own process identity rather than another replica.
- `python -m scale_model_collection.health_ops --strict` is an explicit operator fan-out check;
  routine public readiness does not contact S3 or email. See `PLATFORM_P7_11_HEALTH_READINESS.md`.
- API/worker production logs are allowlisted JSON at INFO, edge access logs contain no query string,
  and successful health polls are suppressed. Compose bounds `json-file` logs at 10 MiB × five.
- `python -m scale_model_collection.ops` reports safe DB/queue/provider state; the Linux host runs
  `python3 scripts/p7_12_host_status.py`. Strict production readiness remains non-green until live
  providers, uptime checks and alert transport are activated. See
  `PLATFORM_P7_12_OBSERVABILITY_PREPARATION.md`.
- Worker heartbeat and queue age/dead-job counts are monitored separately.
- Structured logs include timestamp, service, severity, request/job correlation, route/job kind, and safe error summary.
- Alerts cover application error rate, latency, resource saturation, database availability/storage, queue age/dead jobs, backup failure/staleness, object-storage/email failures, TLS expiry, and disk pressure.
- Logs never include credentials, session/CSRF/reset tokens, signed URLs, full private notes, or unnecessary financial/provenance payloads.

## 13. Backup and Restore

Approved MVP/private-beta baseline:

- daily encrypted off-server PostgreSQL backups;
- automated backup-result verification and alerting;
- object-storage versioning/protection where supported;
- isolated restore testing at least monthly;
- internal RPO target ≤ 24 hours;
- internal RTO target ≤ 8 hours.

A restore test must:

1. use an isolated target with no production clients;
2. restore a selected backup and required configuration safely;
3. run integrity and migration-compatibility checks;
4. verify representative tenant boundaries and media references;
5. measure recovery-point and elapsed recovery time;
6. record evidence, failures, and remediation.

These targets are internal, not public SLA promises. Backup retention and deletion handling must be finalised through legal/privacy review before public/commercial launch. Individual deletion does not rewrite existing backups immediately; backups expire by policy.

INFRA-2B selects Cloud.ru Evolution Object Storage as the independent encrypted restic destination.
Its endpoint/region contract, host-only secret installation, historical `final-1042` import and real
isolated restore procedure are documented in
[`INFRA2_INDEPENDENT_OFFHOST_BACKUP.md`](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md). The real drill
passed on 2026-10-09. Until live PostgreSQL exists and the production schedule is enabled, this
section remains a required contract rather than activated production scheduling.

## 14. VPS Capacity Assessment

P7.2 used isolated synthetic data and real API, image, import, export, queue and PostgreSQL paths.
The approved initial planning class is a **dedicated 4-vCPU/8-GB/80-GB NVMe host**, one FastAPI
process, one separate worker with heavy-job concurrency one, and initially colocated PostgreSQL.
Normal operation must retain 30–40% RAM headroom. Use a 50-connection PostgreSQL cap/budget, 10-GB
temporary-work area, 1.25-GB worker budget and 512-MB backend budget as implementation inputs.

The December 2026 web rollout increases Uvicorn processes to two in the behind-proxy
launcher only. Each process can hold 5 pooled and 5 overflow connections. With one
sequential media worker (3 pooled and 2 overflow), this budgets 25 of the 50
PostgreSQL connections. Only the production web API may wait up to ten seconds for
a connection during a burst. This change does not add database slots, alter SQL
timeouts or affect the sequential worker. Keep the remaining capacity for backups, health
checks and maintenance. Check both API children, pool timeouts, worker queue age and
memory after rollout. To roll back, restore the previous image and launcher together.
No database migration is needed for this change.

During the isolated full restore, the tool checks all restored plaintext files before
uploading them. Each temporary blob is released after its final successful transfer
to the scratch bucket. All restored objects are read back and checked. Use the
verified release version of `infra/backup/backup_tool.py` in the drill container.
Budget for the full payload, the largest object, database expansion, storage overhead
and temporary files. Continue to budget for two full copies on older tool versions.

Hetzner CAX21 Helsinki is the primary candidate and UpCloud Helsinki 4-CPU/8-GB is the fallback;
confirm price/availability at implementation time. No provider resource exists yet. A 2-vCPU/4-GB
host is only the constrained minimum and the already-shared reference server is not selected.
Detailed measurements, growth assumptions and triggers are in
`PLATFORM_P7_2_CAPACITY_PLANNING.md`.

## 15. Admin and Operational Runbooks

Before external beta, documented narrow operations must support:

- disable account;
- revoke sessions;
- inspect failed/dead jobs with redaction;
- retry eligible jobs with idempotency/fencing protection;
- restore soft-deleted data during the recovery window;
- execute explicitly approved support/recovery procedures;
- perform and verify backup restore;
- rotate secrets and respond to suspected compromise.

Important operations are audited. Admin MFA is mandatory. A broad dashboard and normal direct production-database editing are not required or accepted operational dependencies.

P7.15 implements the bounded subset currently justified through
`python -m scale_model_collection.admin_recovery`: exact account/job inspection, session revoke,
normal verification/reset issuance, dead-email recovery, active restriction revoke and independent
reviewer/moderator role repair. Use the runtime DB secret only; inspect and `--dry-run` first, record
a bounded incident reason/operator label, then use exact `RECOVER:<target-uuid>:<action>`
confirmation. Exit codes are 0 success/eligible, 1 refused, 2 target/state/confirmation error and 3
system/configuration failure. No provider email is sent synchronously. See
`PLATFORM_P7_15_ADMIN_RECOVERY.md` for commands and activation procedure. Production use remains
blocked until named host access and MFA/strong second factor are activated before external alpha.

## 16. Provider and Domain Independence

Application persistence uses provider-neutral internal keys and adapters for object storage and email. URLs, sending domains, and provider IDs are configuration, not personal-item domain fields. Final provider selection must capture geography, processor terms, durability, exit/export, pricing, and incident/support obligations.

The selected public brand is **OMA VERSTAS**. `omaverstas.com` is the intended primary domain,
`www` is a future redirect-only alias, and `mail.omaverstas.com` is the future transactional
sending namespace. The domain is not registered/controlled here, and no DNS or TLS is active.
Production/staging templates deliberately retain non-runnable `.invalid` placeholder origins;
P7.5/P7.8/later deployment must replace them only after the relevant resources are ready. See
`PLATFORM_P7_4_DOMAIN_DNS.md`.

## 17. Production Readiness Checklist

Before invite-only private beta:

- exact session/CSRF/password/token controls are configured;
- admin MFA and narrow audited operations work;
- private media limits/quarantine/original retention work;
- tenant-isolation and job concurrency/recovery tests pass;
- daily encrypted off-server backup verification is live;
- an isolated monthly-style restore has met RPO/RTO targets;
- TLS, firewall, secrets, monitoring, email authentication, and incident runbooks pass review;
- capacity measurements support the chosen host.

Before public/commercial launch:

- qualified legal/privacy review is complete;
- P3.6 user-submitted Catalogue-media terms, declaration wording, rights-evidence retention,
  account-deletion/withdrawal policy, attribution display, and takedown workflow are approved;
- providers, geography, topology, reverse proxy, brand/domain, and sending domain are approved;
- retention/subprocessor/transfer disclosures are complete;
- recovery targets and any public commitments are re-evaluated.

## 18. Open Deployment Decisions

The remaining choices are listed in `OPEN_QUESTIONS.md`: actual compute provisioning/order-time
availability, activation of the selected S3 target, backup provider, Mailganer sender/domain
authentication and live bounce handling, reverse-proxy activation, and domain registration/live
DNS. These do not justify adding distributed
infrastructure or changing the approved logical topology.

## 19. P7.16 release security gate

Before exposing an alpha release, rebuild and pin the exact backend/edge/frontend image digests,
rerun production dependency and container scans, and require zero unresolved Critical/High
findings. Verify the P7.16 CSP against both localized builds and the activated object-storage
endpoint; do not broaden it to wildcard `https:`. Production must keep interactive API docs/schema
disabled, exact Host/proxy/origin controls enabled, and service-specific P7.9 secret mounts.

This gate does not activate a host or provider. Named production operator access with a strong
second factor, P7.8/P7.12 external activation, P7.13 live scheduling, deployed-environment P7.17
smoke and P7.18 rollback rehearsal remain required. See
[`PLATFORM_P7_16_SECURITY_HARDENING.md`](PLATFORM_P7_16_SECURITY_HARDENING.md) and the exact
RELEASE-CLOSURE-1 evidence in [`RELEASE_SECURITY_GATES.md`](RELEASE_SECURITY_GATES.md).

## C2 messaging/exchange activation sequence

The deployed two-wave Catalogue schema is `20261021_0056`; the bounded Catalogue completion
candidate advances through additive `0057` (manufacturer-scoped reviewed cohorts) and `0058`
(rights-documented Catalogue logos). Closed Alpha, Community and Messaging/Exchange are already enabled for the controlled
production cohort and must remain enabled through this package. Their safe defaults remain `false`
for a new environment. At that checkpoint `SMC_CLOSED_ALPHA_ENFORCED=true` restricted registration
and protected social operations together. Migrations 0047–0052 are the additive Community Post,
interaction, Interest Graph, recommendation-feedback, and trust-safety foundation and did not by
themselves activate Community. The historical Messaging/Exchange activation sequence was: verify a
fresh fixed/scanned backend and edge digest; create a verified DB/media backup; run one migrator
through 0042–0046; start backend/worker/edge with the feature OFF; verify health, core product,
runtime capability false and neutral Messaging/Exchange routes; activate the independent backup,
monitoring and provider gates; rehearse rollback and run P7.17; then obtain explicit approval,
change the Messaging/Exchange setting to `true`, restart, and run the bounded ON smoke. Community
activation was a separate gate; neither toggle runs a migration.

### Open-registration activation boundary

The open-registration candidate keeps `SMC_CLOSED_ALPHA_ENFORCED=true` and makes admission a
separate `SMC_REGISTRATION_INVITE_ONLY` setting. Production Compose defaults to `true`.
Preparing or deploying the candidate with that default keeps current admissions closed.
After the Owner authorizes activation, the operator sets `SMC_REGISTRATION_INVITE_ONLY=false` in
the protected environment and recreates API and worker according to P7.18. Read
`GET /api/v1/legal/configuration` to confirm the active setting and verify delivery through the
production transactional email provider with a dedicated account. Confirm it must verify email
before sign-in and starts with a private collection and no privileged roles. A local Mailpit
verification proves the application flow only.

To close admissions again, set `SMC_REGISTRATION_INVITE_ONLY=true`, recreate API/worker and
verify the public configuration and generic response for an uninvited address. Existing
accounts and their access remain intact. Keep the existing Community and Messaging/Exchange
switches and protected social enforcement in place throughout.

The completed Wave B production record is release
`40878b661efbb6144de5443150c5c847f650a2d7`, schema `20261021_0056`, backend
`sha256:5e34e8ce030f8e19f887e10f2b2236d7006e96b08ee42b3429f9431a70955e6a`, edge
`sha256:a3afa5db9a33b64ad664d9eec9f26aa2a169a53b0c5aa937dedf3e76b3d2bcd8`, and independent rollback
boundary `20261021T054117Z-f2a53e2d/2c58b83e35c61cdcf03e10b751a4ef27618886902799a54e2229e5a5229ce515`.
The protected deployment record lives under
`/var/lib/omaverstas/deployments/release-40878b661efbb6144de5443150c5c847f650a2d7/20261021T060152Z`.

The follow-up count-only hotfix is release
`a7e9f59426f569698146c7688078d0d33a047a0c`, backend
`sha256:0cc984962401527f792778c6e23a28df827a06c41b28fccafa9aad07cc6c90d8`.
It retained edge digest
`sha256:a3afa5db9a33b64ad664d9eec9f26aa2a169a53b0c5aa937dedf3e76b3d2bcd8`,
schema `20261021_0056` and the Wave B backup boundary above. Its protected
deployment record is
`/var/lib/omaverstas/deployments/release-a7e9f59426f569698146c7688078d0d33a047a0c/20261021T080744Z`.
The production browser smoke verified non-zero manufacturer-series totals.
Compose recreated PostgreSQL due to the immutable release-path config hash,
but retained the named volume; the pre/post schema and bounded data counts were
identical and the service was healthy before application smoke.

The current Catalogue completion release is
`49a768351c862372c0e69c24b9ba96b135f207d6`, backend
`sha256:e37f30631c411d52c70302fd04d2f6afc153095c945aae960e4bae85f05d5afa`,
edge `sha256:9dc61169db417849f58b5f17e5210293cf23c0be82eb02ebc540a4d8ec45e74a`
and schema `20261021_0058`. Its fresh independent recovery boundary is backup
`20261021T164355Z-ba5cafed` / restic snapshot
`e5128ce05a801d9d3cca7f637f1777d4c9013fa6d6ed1fa3f76dd77313c6956f`.
The protected deployment record is under
`/var/lib/omaverstas/deployments/release-49a768351c862372c0e69c24b9ba96b135f207d6/20261021T164235Z/`.
Pre/post cutover evidence retains all Catalogue identities, media rows, review
decisions and the active publication with matching checksums. Ordinary rollback
keeps forward schema/data and uses the preceding digest-pinned application only
after compatibility verification; it does not restore the older database.

For the `0056 -> 0058` Catalogue completion release, ordinary application
rollback must not restore an older database or erase review decisions recorded
during the release window. Both migrations are additive and the previous image
may be used only after its schema compatibility is proven by preflight; the
preferred rollback is a digest-pinned application rollback that leaves the
forward schema and all new Catalogue/user history intact. Capture current
active decision/publication counts and their latest timestamps immediately
before cutover and compare them after migration. Historical reconciliation is
not a cutover step and must not be used to recreate or replace production
review data. A fresh independent backup remains mandatory as disaster-recovery
evidence, not as routine frontend/code rollback.

Incident response starts by setting the flag OFF while retaining forward schema/data. Do not use a
migration downgrade or older database restore as ordinary code rollback. After any permanent
erasure, a disaster-restored environment remains quarantined until the independent append-only
erasure journal has been replayed and expired exports/privacy state have been reconciled. The
journal-first erasure path, maintenance-only replay service and quarantine release check are now
implemented, and the isolated live provider drill passed on 2026-10-10. Never start edge or a
worker against restored state before completing the ordered procedure in
[`ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md`](ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md). See also
[`PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`](PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md).

## INFRA-1 host bootstrap

The repository now contains the official-Docker-repository bootstrap, read-only host preflight,
canonical Compose wrapper, topology validator and one focused operator runbook in
[`INFRA1_PRODUCTION_HOST_BOOTSTRAP.md`](INFRA1_PRODUCTION_HOST_BOOTSTRAP.md). The established P7.18
layout remains authoritative; no competing `/srv` tree is introduced. Edge is behind an explicit
`public` Compose profile, and Messaging/Exchange is explicitly false in backend and worker.

INFRA-1 is closed. The operator completed the password-protected privileged bootstrap without
weakening sudo or granting Docker-group access. After a full reboot, Docker/containerd, swap and
UFW were active; SSH remained key-only/root-disabled; canonical permissions survived; and only SSH
plus loopback resolver listeners existed. Edge and all application services remained stopped. See
[`INFRA1_PRODUCTION_HOST_BOOTSTRAP.md`](INFRA1_PRODUCTION_HOST_BOOTSTRAP.md).

## INFRA-2 object-storage migration

Production media targets the already provisioned private Yandex Object Storage bucket through the
existing provider-neutral S3 adapter. Nonsecret endpoint/region/bucket values are tracked; runtime
keys remain root-owned mode-0600 files mounted read-only into backend/worker. The deterministic
migration tool inventories actual Garage bytes, copies without overwriting conflicts, independently
re-reads every target object and compares exact key/size/SHA-256/content-type sets. It also verifies
private access, KMS encryption, signed POST/GET and copy/delete compatibility in a temporary prefix.

The live migration is verified: source and target each contain 5,978 objects / 4,504,476,548 bytes,
the full manifest comparison has zero missing/extra/mismatched keys, and an idempotent second run
verified all objects without copying any. The temporary Garage tunnel was removed after acceptance.

Garage stays intact as rollback protection. A loopback-only SSH reverse tunnel is the approved
temporary source path; no public Garage listener or firewall rule is permitted. This package does
not start edge or application services. The primary Yandex bucket is not an independent backup;
P7.13's independent Cloud.ru recovery drill has passed, while live scheduling awaits production
PostgreSQL. See
[`INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md`](INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md).

## INFRA-2B independent off-host backup

Cloud.ru Evolution Object Storage is the verified independent P7.13 destination. Activation reused
the existing provider-neutral backup tool and proved private S3 access, encrypted restic import,
wrong-key rejection, full isolated database/media restore, current-schema migration, application and
worker smoke, retention dry-run and corruption detection. See
[`INFRA2_INDEPENDENT_OFFHOST_BACKUP.md`](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md).
