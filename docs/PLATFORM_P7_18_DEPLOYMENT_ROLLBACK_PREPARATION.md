# P7.18A — Deployment and Rollback Offline Preparation

**Evidence date:** 2026-09-25 (Europe/Helsinki)
**Status:** IMPLEMENTATION READY / PRODUCTION REHEARSAL PENDING

This record describes and verifies an offline production-like rehearsal. It is not evidence of a
public deployment, live provider activation, or a rollback performed on a production host.

## 1. Authoritative roadmap wording

> P7.18 — Deployment and rollback
>
> Document exact commands/procedure for:
>
> - first deploy;
> - normal deploy;
> - failed deploy;
> - rollback;
> - database restore;
> - media incident;
> - worker recovery.
>
> Run a real rollback rehearsal before inviting users.

The offline implementation and production-like rehearsal are complete. The final sentence remains
a deployed-environment gate: it is not reinterpreted as satisfied by local containers.

## 2. Reconciliation

| Requirement | Before P7.18 | Result |
| --- | --- | --- |
| Deploy policy, migration review, lock, gates | COMPLETE (P7.14) | Reused unchanged |
| Exact first/normal deploy commands | PARTIAL | COMPLETE as activation-ready runbook |
| Immutable artifact/provenance contract | PARTIAL | COMPLETE offline; registry publication pending |
| Failed-deploy decision paths | PARTIAL | COMPLETE and deterministic |
| Protected deployment record | MISSING | COMPLETE |
| Actual code rollback | MISSING | COMPLETE in disposable production-like stack |
| Schema-changing/failing migration | COMPLETE (P7.14) | Rehearsed again as consumed evidence |
| Encrypted DB/media restore | COMPLETE offline (P7.13) | Rehearsed again; real off-host remains pending |
| Media incident recovery | PARTIAL | Derivative regeneration and exact-original restore rehearsed |
| Worker recovery | COMPLETE (P7.10) | Integrated into deploy procedure and focused evidence |
| Deployed-production rehearsal | MISSING | PRODUCTION_ACTIVATION_PENDING |

There is no conflict with P7.14. P7.14 owns safety mechanics; P7.18 binds them to release artifacts,
host paths, commands, operator decisions, and rehearsal evidence.

## 3. Topology and release artifacts

The rehearsal uses the approved one-host Compose modular monolith: Nginx plus compiled EN/RU
Angular assets, FastAPI, one durable worker, PostgreSQL, private S3-compatible storage, and an
offline mail sink. Production replaces Garage/Mailpit with Yandex storage/Mailganer and uses an independent
off-host restic destination. No Kubernetes, registry, public host, domain, or provider was added.

A release is one exact lowercase 40-character Git commit plus:

- backend/worker image pinned as `registry/name@sha256:<digest>`;
- edge image containing the compiled frontend and Nginx configuration, also pinned by digest;
- Alembic source and the single expected repository head;
- `compose.postgres.contract.yaml`, `compose.secrets.contract.yaml`,
  `compose.production.yaml`, and, for backup operations, `compose.backup.contract.yaml`;
- the protected deployment record and reviewed non-secret configuration digest.

`main`, `latest`, a dirty checkout, and tag-only image references are not release identities. CI
currently builds but does not publish immutable images. Registry publication and digest capture are
activation work, not a reason to purchase a registry during this package.

## 4. Production host layout and permissions

```text
/opt/omaverstas/repository/                root:omaverstas 0750  operator Git mirror
/opt/omaverstas/releases/<40-char-sha>/    root:omaverstas 0750  immutable checkout/config
/etc/omaverstas/env/production.env         root:omaverstas 0640  non-secret configuration
/etc/omaverstas/tls/                       root:omaverstas 0750  certificate material
/etc/omaverstas/secrets/                   root:root       0700  P7.9 secret root; files 0600
/var/lib/omaverstas/deployments/            root:omaverstas 0700  records/reviews
/var/lib/omaverstas/backup/                 root:root       0700  backup status/work state
/run/lock/omaverstas/deploy.lock            root:omaverstas 0600  kernel-backed deploy lock
```

Docker named volumes remain authoritative for PostgreSQL application data. Losing a container does
not lose the volume; losing the volume requires restore. Application containers remain non-root
where their Dockerfiles support it. The Docker socket is host-operator-only and is never mounted
into backend, worker, edge, PostgreSQL, or backup containers.

The stable Compose project is `omaverstas-production`. Staging/test use different project, database,
bucket, credentials, and secrets. `compose.production.yaml` is activation-ready but no production
host exists.

## 5. Common operator setup

All commands run from the exact release checkout. Place only non-secret values in
`/etc/omaverstas/env/production.env`; image references in that file must be digest-pinned.

```bash
set -euo pipefail
umask 077
export RELEASE_SHA='<40-char-candidate-sha>'
export RELEASE_DIR="/opt/omaverstas/releases/$RELEASE_SHA"
export ENV_FILE=/etc/omaverstas/env/production.env
export DEPLOY_STATE=/var/lib/omaverstas/deployments
test "$(git -C "$RELEASE_DIR" rev-parse HEAD)" = "$RELEASE_SHA"
test -z "$(git -C "$RELEASE_DIR" status --porcelain)"
cd "$RELEASE_DIR"
set -a; . "$ENV_FILE"; set +a
case "$SMC_BACKEND_IMAGE:$SMC_EDGE_IMAGE" in
  *@sha256:*@sha256:*) ;;
  *) echo 'digest-pinned backend and edge images are required' >&2; exit 2 ;;
esac
compose() {
  docker compose --project-name omaverstas-production --env-file "$ENV_FILE" \
    -f compose.postgres.contract.yaml -f compose.secrets.contract.yaml \
    -f compose.production.yaml "$@"
}
backup_compose() {
  compose -f compose.backup.contract.yaml "$@"
}
exec 9>/run/lock/omaverstas/deploy.lock
flock -n 9 || { echo 'another deploy holds the lock' >&2; exit 2; }
```

Do not delete the lock file to bypass contention. Verify the holder/process; the kernel lock, not
the file's age, is authoritative.

Before mutation:

```bash
test -d /etc/omaverstas/secrets
test "$(stat -c %a /etc/omaverstas/secrets)" = 700
if find /etc/omaverstas/secrets -type f ! -perm 0600 -print -quit | grep -q .; then exit 2; fi
compose config --quiet
docker pull "$SMC_BACKEND_IMAGE"
docker pull "$SMC_EDGE_IMAGE"
docker image inspect "$SMC_BACKEND_IMAGE" "$SMC_EDGE_IMAGE" >/dev/null
compose run --rm --no-deps backend uv run python -m scale_model_collection.config validate
```

The exact immutable images must pass the approved current OS/package/image scan before cutover.
P7.16's local scanner-indexing limitation is not waived. Store sanitized scan evidence beside the
release record; do not record registry credentials.

## 6. First deployment — exact procedure

First deploy is blocked today by the activation list in section 18. Once those prerequisites exist:

1. Create the host operator with key-only SSH and a strong second factor for privileged access.
2. Install pinned Docker Engine/Compose, Git, `uv`, `flock`, curl, and certificate tooling.
3. Create the layout above; install the immutable checkout, env file, TLS files, and P7.9 secrets.
4. Pull and scan the digest-pinned images; run the common validation above.
5. Start only PostgreSQL and let P7.6 idempotent bootstrap create the dedicated database/roles.
6. Verify this is a genuinely empty first deployment. Do not apply this exception to an existing
   database. No pre-schema backup is required when no production/user data has ever existed.
7. Run exactly one migration container.
8. Start backend, verify readiness, then worker and its heartbeat, then edge.
9. Run the bounded synthetic smoke and validate backup/provider/observability activation.
10. Write the protected success record only after every gate passes.

```bash
compose up -d --no-build --wait postgres
compose --profile maintenance run --rm migration
compose up -d --no-build --wait backend
curl --fail --silent --show-error --max-time 5 https://omaverstas.com/health/ready >/dev/null
compose up -d --no-build --wait worker
compose exec -T worker uv run python -m scale_model_collection.worker_ops health
compose run --rm --no-deps edge nginx -t
compose up -d --no-build --wait edge
python3 scripts/p7_18_bounded_smoke.py \
  --base-url https://omaverstas.com \
  --email-file /etc/omaverstas/secrets/smoke_email \
  --password-file /etc/omaverstas/secrets/smoke_password
backup_compose --profile maintenance run --rm backup backup
backup_compose --profile maintenance run --rm backup status >"$DEPLOY_STATE/backup-latest.json"
python3 scripts/p7_12_host_status.py --strict
```

The first live procedure must additionally prove DNS/TLS, unknown Host/SNI rejection, Yandex
privacy/grants, Mailganer authentication/domain, independent backup, external uptime/alert delivery,
and P7.17. A successful offline Mailpit/Garage check cannot substitute.

## 7. Normal deployment — exact procedure

1. Select SHA and digest-pinned images; require a green approved gate and exact-image security
   evidence. The approved gate may be GitHub-hosted CI or the isolated Selectel rootless gate, but
   its evidence must name the exact current `origin/main` SHA and every changed immutable digest.
2. Acquire the lock and run common validation.
3. Read the current database revision using the migration role; do not use API/worker credentials.
4. Produce fresh P7.13 backup evidence. Migration deploys require age <=1 hour; code-only deploys
   require <=24 hours. Strict production additionally requires independent off-host evidence.
5. Run the P7.14 preflight. Inspect its migration path/risk/rollback class before proceeding.
6. Drain worker when backend/worker/schema changes. Never edit job rows.
7. Run the one migrator only if the preflight reports migrations.
8. Replace backend; require readiness. Replace worker; require its heartbeat. Validate/replace edge.
9. Run the bounded synthetic smoke. Only then write `committed` evidence and release the lock.

```bash
CURRENT_REVISION="$(compose --profile maintenance run --rm --no-deps migration \
  uv run alembic current | sed -n 's/ .*//p')"
backup_compose --profile maintenance run --rm backup backup
backup_compose --profile maintenance run --rm backup status >"$DEPLOY_STATE/backup-latest.json"
cd backend
uv sync --locked --frozen
uv run python -m scale_model_collection.deploy_ops \
  --release "$RELEASE_SHA" \
  --current-revision "$CURRENT_REVISION" \
  --backup-status "$DEPLOY_STATE/backup-latest.json" \
  --strict-production \
  --output "$DEPLOY_STATE/$RELEASE_SHA.preflight.json"
cd ..
compose exec -T worker uv run python -m scale_model_collection.worker_ops status
compose stop -t 70 worker
compose --profile maintenance run --rm migration
compose up -d --no-build --wait --force-recreate backend
curl --fail --silent --show-error --max-time 5 https://omaverstas.com/health/ready >/dev/null
compose up -d --no-build --wait --force-recreate worker
compose exec -T worker uv run python -m scale_model_collection.worker_ops health
compose run --rm --no-deps edge nginx -t
compose up -d --no-build --wait --force-recreate edge
python3 scripts/p7_18_bounded_smoke.py \
  --base-url https://omaverstas.com \
  --email-file /etc/omaverstas/secrets/smoke_email \
  --password-file /etc/omaverstas/secrets/smoke_password
```

For a proven code-only release, preflight reports zero migrations and the migration invocation may
be omitted. It must never be guessed from a changelog. The frontend/edge is replaced only after its
compatible API is ready. A single backend replacement may cause a short controlled outage; this
runbook does not claim zero downtime.

Prepare a JSON record containing only the allowlisted fields described by `release_ops`, then:

```bash
cd backend
uv run python -m scale_model_collection.release_ops record \
  --input "$DEPLOY_STATE/$RELEASE_SHA.input.json" \
  --output "$DEPLOY_STATE/$RELEASE_SHA.json"
```

The mode-0600 record contains release/previous release, immutable images, schema before/after,
backup reference, migration risk, readiness/worker/smoke results, timestamps, and outcome. It
contains no credentials, URLs with credentials, private data, or provider responses.

## 8. Failure decision tree

The operator can render the tested decision with:

```bash
cd backend
uv run python -m scale_model_collection.release_ops decision --failure readiness
```

| Failure | Mandatory action |
| --- | --- |
| Preflight/config/image scan | Abort before mutation; retain old release |
| Backup/freshness/independence | Abort; no schema-risking deploy |
| Transactional migration failure | Stop; verify transaction/revision/data; retain old release; no restore by default |
| Nontransactional/destructive/incompatible migration | Stop writes; use reviewed recovery plan and coherent restore; never blind rerun/downgrade |
| Backend startup/readiness | Candidate failed; restore previous compatible code; do not restore a healthy DB |
| Worker heartbeat | Candidate failed; restore prior compatible worker; preserve queue/leases |
| Functional smoke | Candidate failed even if health is green; code rollback when schema-compatible |
| Edge validation/routing | Restore prior edge image/config; do not restore DB |
| Yandex storage/Mailganer outage | Provider incident; retain healthy DB/code unless the release caused the configuration fault |
| Secret compromise | Rotate/revoke through P7.9; restart affected consumers; code rollback is not the default |
| DB unavailable | Restore service/connectivity first |
| DB corruption/volume loss | Stop writes and perform coherent P7.13 restore |
| Media-only incident | Follow section 11; never make a private bucket public |

Every required command exits non-zero on failure. Operators stop at that phase; there is no
`|| true`, `eval`, automatic repair, or opaque deploy-and-fix script.

## 9. Code rollback

Code rollback is allowed only when the previous release is compatible with the actual database
revision and is not forbidden by a known Critical/High security issue. Secrets remain at their
current valid values; they are not rolled back with code.

```bash
export RELEASE_SHA='<previous-known-good-40-char-sha>'
export SMC_BACKEND_IMAGE='registry/name@sha256:<previous-backend-digest>'
export SMC_EDGE_IMAGE='registry/name@sha256:<previous-edge-digest>'
compose config --quiet
docker image inspect "$SMC_BACKEND_IMAGE" "$SMC_EDGE_IMAGE" >/dev/null
compose stop -t 70 worker
compose up -d --no-build --wait --force-recreate backend
curl --fail --silent --show-error --max-time 5 https://omaverstas.com/health/ready >/dev/null
compose up -d --no-build --wait --force-recreate worker
compose exec -T worker uv run python -m scale_model_collection.worker_ops health
compose run --rm --no-deps edge nginx -t
compose up -d --no-build --wait --force-recreate edge
python3 scripts/p7_18_bounded_smoke.py \
  --base-url https://omaverstas.com \
  --email-file /etc/omaverstas/secrets/smoke_email \
  --password-file /etc/omaverstas/secrets/smoke_password
```

Rollback is not successful until readiness, worker heartbeat, edge, and functional smoke pass.

## 10. Schema downgrade and restore-based rollback

Schema downgrade is **not automatic**. It is permitted only when the reviewed migration-specific
plan proves data-preserving downgrade safety. No generic production `alembic downgrade` command is
published. The default for incompatible/destructive changes is coherent restore.

1. Announce maintenance out-of-band; stop edge/backend writes and worker.
2. Protect the incident/source snapshot from retention pruning.
3. Select a verified P7.13 snapshot and the matching application release.
4. Run P7.13 restore preflight against an empty, explicitly named replacement DB/bucket.
5. Supply the exact high-friction `RESTORE:<database>:<bucket>` confirmation.
6. Restore DB plus all manifest objects and verify checksums/reconciliation.
7. Deploy the compatible digest-pinned release, then readiness/worker/smoke.
8. Only after stability and resumed writes, create a new verified backup. Do not overwrite or prune
   the incident source during investigation.

```bash
compose stop -t 70 worker
compose stop edge backend
backup_compose --profile maintenance run --rm backup snapshots
backup_compose --profile maintenance run --rm backup repository-check
# Set SMC_RESTORE_* to empty replacement targets and SMC_RESTORE_CONFIRM exactly as documented.
backup_compose --profile maintenance run --rm backup restore '<snapshot-id>'
```

The restore command itself revalidates empty target identity, encryption key, manifest, DB revision,
object checksums, and DB/media reconciliation. PostgreSQL superuser is not given to API/worker.

## 11. Media incident runbook

- **One derivative missing/corrupt:** stop serving that derivative, verify the retained original
  checksum, and run the existing idempotent media processor to regenerate it. No DB restore.
- **Retained original missing:** restore the exact key/content/checksum from a verified P7.13 set;
  preserve DB authorization and metadata. Never substitute a derivative silently.
- **Provider outage:** keep DB state. Upload/read may degrade; do not mark media deleted.
- **Accidental deletion or broad bucket loss:** stop media writes, restore the coherent media set,
  run reconciliation, then resume. Restore DB too only when its state is also damaged/mismatched.
- **DB/media mismatch:** use manifest and exact-key checks; missing referenced bytes fail recovery.
- **Corruption:** do not serve checksum-mismatched bytes. Restore irreplaceable originals; regenerate
  reproducible derivatives.

Never make a bucket public, bypass object authorization, log signed URLs, or expose private
originals during an incident.

## 12. Worker and database recovery

- Stopped worker: replace with the same compatible image/secrets; require a fresh heartbeat.
- Stale heartbeat: inspect process/container and safe logs; restart/replace. Never update heartbeat
  rows manually.
- Expired lease: let P7.10 reclaim/fence it. Never set job status directly.
- Retry backlog: inspect `worker_ops status` and `failed`; fix dependency/root cause.
- Dead job: P7.15 may reconstruct only supported email-intent classes. Poison/corrupt jobs remain
  dead and visible; no generic replay.
- Key rotation: retain the bounded previous read key until pending encrypted jobs are resolved.
- Provider outage: preserve durable jobs and bounded retry semantics.
- PostgreSQL container loss: recreate against the existing named volume.
- DB service unavailable: restore connectivity/service first. Volume corruption/loss invokes the
  P7.13 coherent restore, not a fresh database initialization.

Useful read-only commands:

```bash
compose exec -T worker uv run python -m scale_model_collection.worker_ops status
compose exec -T worker uv run python -m scale_model_collection.worker_ops failed --limit 20
python3 scripts/p7_12_host_status.py --strict
backup_compose --profile maintenance run --rm backup status
```

P7.15 remains narrow account/moderation/email-intent recovery, not a host-deployment repair engine.

## 13. Offline production-like rehearsal

`python3 scripts/p7_18_deployment_rollback_smoke.py` creates unique disposable PostgreSQL, Garage,
Mailpit, API, worker, edge, TLS, and volume resources. It exports two different commits without
changing the authoritative checkout, builds and labels two backend images, starts the previous
release with persistent synthetic data, attempts a controlled candidate startup failure, deploys
the candidate after draining the previous worker and migrating the isolated database with the
candidate image, injects functional-smoke and worker failures, restores the previous release
without a schema downgrade, and requires readiness/heartbeat/authenticated data reads after
rollback. It also rejects an invalid edge candidate and writes a protected sanitized record with
the measured schema transition. All resources are removed by exact project name; manual
development data is not a target.

P7.14's isolated drill supplies clean first deployment, actual `0040 -> 0041` migration,
transactional migration failure, readiness/edge/worker failures, and recovery. P7.13 supplies the
encrypted coherent DB/media disaster restore, corruption/wrong-key detection, exact-original and
derivative restore, and reconciliation. The existing media-worker integration proves deterministic
derivative creation and idempotent recovery after a partial derivative write. Focused P7.10
integration supplies real SIGTERM/hard-kill, expired-lease reclaim and replacement-heartbeat
evidence.

The combined result is named **OFFLINE PRODUCTION-LIKE ROLLBACK REHEARSAL PASSED**. It is not a
production-host rehearsal and fixture timings are not production RTO guarantees. P7.13's planning
target remains RPO <=24h and RTO <=8h pending real evidence.

The 2026-09-25 local rehearsal measured 26.806 seconds for the clean first deploy, 16.937 seconds
for the code-only candidate cutover, 14.998 seconds for code rollback, and 80.112 seconds for the
complete two-release failure/rollback fixture. The separately rehearsed encrypted DB/media
restore took 2.323 seconds inside its disposable fixture (68.531 seconds for the complete backup,
negative-test, restore, reconciliation, and cleanup drill). These measurements describe this
Mac/Docker fixture only; they are neither production SLOs nor evidence for the <=8-hour planning
target on a future deployed host.

## 14. Release/config retention and hotfixes

Retain the current known-good and immediate previous compatible backend/edge digests, their exact
Compose/config artifacts, preflight, deployment record, and migration source. Keep at least two
known-good releases; review older images after the next successful verified backup/deploy. Never
delete the only rollback target immediately after cutover.

A hotfix still requires a clean immutable commit, change-appropriate tests, secret/security checks,
the deploy lock, backup policy, readiness, heartbeat when affected, and smoke. Reduced regression
requires an explicit incident record. Do not deploy a dirty tree or bypass an unresolved
Critical/High finding.

## 15. Maintenance, startup, and success semantics

Closed-alpha maintenance can be announced out-of-band; no status page or elaborate maintenance UI
is added. API does not wait on worker, avoiding circular startup. PostgreSQL/bootstrap precedes the
single migrator; backend readiness precedes worker and edge. A normally draining worker does not
restart the API. Docker health status is evidence only; no automatic repair controller was added.

A deployment is successful only after the protected record says `committed` and all applicable
preflight, backup, migration, readiness, worker, edge, and functional-smoke gates passed. Preserve
release, phase, duration, revision, backup reference, and outcome; never log credentials or private
payloads.

## 16. Security gates

Deployment retains P7.16's zero-open-Critical/High requirement, production dependency audits, CSP,
API-doc suppression, secret hygiene, proxy/Host controls, and exact-image scan. P7.9 secrets stay in
current restricted files and are never embedded in images, argv, records, or rollback artifacts.
Production configuration rejects local/test DB, Garage, Mailpit/file SMTP, HTTP/localhost identity,
debug mode, placeholder secrets, and wrong environment identity.

The 2026-09-25 point-in-time Docker Scout check successfully indexed commit-labelled local images
but did **not** clear them for production: the backend reported 0 Critical / 5 High findings and the
edge reported 0 Critical / 2 High findings. Several are newly published 2026 base-image advisories,
including upstream packages without a fixed version; one edge package has a fixed version. These
are release blockers, not a P7.16 regression claim or a reason to bypass the gate. Before any real
cutover, rebuild the exact intended digests from refreshed pinned bases/dependencies, run the
approved scanner again, review any remaining findings, and require the zero-open-Critical/High
policy (or an explicit later security decision) to pass. The offline rehearsal images are not
production release candidates.

## 17. Rehearsal scenarios and evidence

| Scenario | Offline evidence |
| --- | --- |
| A clean first deploy | Actual isolated bootstrap/migrate/readiness/worker/smoke |
| B code-only A -> B | Distinct immutable commit-labelled images; persistent-data smoke |
| C `0040 -> 0041` | Actual isolated P7.14 migration and preservation check |
| D startup failure | Candidate process exits non-zero; old release remains serving |
| E smoke failure | Ready candidate gets intentional functional failure; no commit |
| F migration failure | Transactional DDL fixture rolls back; no success state |
| G destructive decision | Unit-reviewed destructive fixture selects restore, no blind downgrade |
| H worker failure | Stopped/stale worker blocks candidate; previous worker recovers |
| I edge failure | Invalid candidate edge fails; prior edge/backend remain healthy |
| J media incident | Media-worker derivative retry/regeneration plus P7.13 retained-original restore |
| K worker crash/lease | P7.10 real process kill and expired-lease replacement |
| L disaster recovery | Encrypted DB/media restore to empty replacement plus app/worker smoke |

Sanitized JSON goes under ignored `.artifacts/`. Dumps, restic data, generated secrets,
certificates, Git exports, provider fixtures, and image layers are not committed.

## 18. Production activation blockers and checklist

Not executed in P7.18A:

1. production VPS and named operator/MFA;
2. controlled `omaverstas.com`, DNS, public TLS, and Host/SNI validation;
3. real P7.9 secrets and PostgreSQL initialization;
4. Yandex private bucket/credentials/lifecycle/CORS and provider smoke;
5. Mailganer account/domain/SPF/DKIM/DMARC/API key/sender and live send;
6. independent off-host repository, timer, escrow, and real restore proof;
7. external uptime checker and alert transport/delivery drill;
8. bind the deployment record to the published RELEASE-CLOSURE-1 digests (the exact backend/worker
   and edge image security gate now passes; any rebuild requires a new scan);
9. first-deploy procedure against the real host;
10. P7.17 production smoke;
11. rollback rehearsal against the deployed environment;
12. P7.19 review and P7.20 closure.

The first deployed environment must activate monitoring and independent backup before external
alpha. P7.17/P7.19 were not started here.

## 19. Handoff and non-goals

P7.8 and P7.12 remain **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING**. P7.13 remains
**IMPLEMENTATION READY / OFF-HOST ACTIVATION PENDING**. P7.17 remains **NOT STARTED / DEPLOYED
ENVIRONMENT REQUIRED**. P7.18 becomes **IMPLEMENTATION READY / PRODUCTION REHEARSAL PENDING**.
Phase 7 pauses for external infrastructure activation.

No public deployment, domain purchase, DNS/TLS/provider/alert/off-host activation, production
credential, staging host, status page, Kubernetes, registry purchase, automatic repair, schema
migration, product feature, or P7.17/P7.19/P7.20 work was introduced.

## 20. C2 activation and erasure-aware rollback delta (2026-10-06)

Initial deployment now starts current code/schema with `SMC_MESSAGING_EXCHANGE_ENABLED=false`.
Feature OFF is the first incident brake and preserves Conversations, Messages, unread state,
contexts, Offers, Reports and exports. Code rollback keeps schema 0046; no routine downgrade or
older-DB restore is allowed after activation. A local OFF -> ON exact-image rehearsal preserved
251 Conversations, 10,252 Messages, one Offer and 1,001 reports without migration or duplication.

After permanent erasure, pre-erasure backup restore is disaster recovery only. Production
activation requires the independent append-only erasure journal, tested replay and restore privacy
quarantine implemented by RELEASE-CLOSURE-1. Public traffic, feature surfaces, jobs and email stay
disabled until replay/expired-export/privacy checks and the separate release command pass. Follow
[`ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md`](ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md); the real
deployed rollback rehearsal and P7.17 remain pending.
