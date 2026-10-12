# RELEASE-CLOSURE-3 First Production Deployment

Status: **PASS — EXECUTED 2026-10-11; CATALOGUE TAIL CLOSED 2026-10-12**.

This runbook was the exact handoff from RELEASE-CLOSURE-2 and is retained as the reproducible
operator procedure. RELEASE-CLOSURE-3 was explicitly authorized and executed on 2026-10-11. The
actual sanitized result is recorded in section 13; root-only provider, backup, restore, smoke and
rollback evidence remains on the production host.

## 1. Fixed release inputs

- canonical origin: `https://omaverstas.com`;
- PostgreSQL schema target: `20261010_0051`;
- backend/worker:
  `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d`;
- edge:
  `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847`;
- `SMC_COMMUNITY_NETWORK_ENABLED=false`;
- `SMC_MESSAGING_EXCHANGE_ENABLED=false`;
- trusted edge peer `172.29.77.2` on the private `172.29.77.0/28` application network;
- current independent Cloud.ru pre-production snapshot remains protected;
- free UptimeRobot HEAD liveness/readiness monitors are enabled only after post-deploy smoke;
- Better Stack host heartbeat stays active throughout.

The production Compose override starts the API through `scripts/run_behind_proxy.py`; its exact
trusted peer must equal the static edge address. PostgreSQL, API and worker publish no host ports.
Backend and worker attach to a dedicated unprivileged `provider-egress` bridge for Yandex Object
Storage and Mailganer access; the internal database/application networks remain non-routable. The
application subnet reserves `.2` for the trusted edge, `.3` for backend and `.4` for worker so
Docker cannot allocate the future edge address to an earlier-started application service.

## 2. Stop conditions

Stop before mutation if Git/registry identity differs, the worktree is dirty, production env or
secret permissions fail, either feature flag is not exactly `false`, DNS is proxied, TLS is invalid,
the Cloud.ru recovery repository is unreachable, the Yandex smoke fails, the host monitor is not
healthy, an unexpected container/listener exists, or any Critical/High exact-image gate is open.

Never use `docker compose down -v`, automatic Alembic downgrade, blind restore, mutable image tags,
or a public database/backend port.

## 3. Install the immutable checkout

From the local reviewed checkout:

```bash
set -euo pipefail
cd ~/Code/scale-model-collection
release='<reviewed-full-40-character-sha>'
test "$(git branch --show-current)" = main
test "$(git rev-parse HEAD)" = "$release"
test "$(git rev-parse origin/main)" = "$release"
test -z "$(git status --porcelain)"
git archive --format=tar "$release" |
  ssh omaverstas-prod "install -d -m 0700 \"\$HOME/release-$release\" && tar -xf - -C \"\$HOME/release-$release\""
ssh omaverstas-prod
```

On the VPS, after verifying the staged files:

```bash
set -euo pipefail
release='<reviewed-full-40-character-sha>'
stage="$HOME/release-$release"
target="/opt/omaverstas/releases/$release"
test -d "$stage"
sudo test ! -e "$target"
sudo install -d -o root -g omaverstas -m 0750 "$target"
sudo tar -C "$stage" -cf - . | sudo tar -C "$target" --no-same-owner -xf -
sudo chown -R root:omaverstas "$target"
sudo find "$target" -type d -exec chmod 0750 {} +
sudo find "$target" -type f -perm /111 -exec chmod 0750 {} +
sudo find "$target" -type f ! -perm /111 -exec chmod 0640 {} +

# These repository-owned files are bind-mounted into PostgreSQL/dbtools containers whose
# unprivileged postgres user is intentionally not a member of the host omaverstas group. The
# containing release remains non-traversable to unrelated host users; only these non-secret
# container contract files need their Git-equivalent read/execute bits inside the bind mount.
sudo chmod 0755 "$target/infra/postgres"
sudo chmod 0755 \
  "$target/infra/postgres/010-bootstrap.sh" \
  "$target/infra/postgres/backup.sh" \
  "$target/infra/postgres/restore-smoke.sh"
sudo chmod 0644 \
  "$target/infra/postgres/pg_hba.conf" \
  "$target/infra/postgres/secret-entrypoint.sh" \
  "$target/infra/postgres/size.sql"
```

Do not change `/opt/omaverstas/current` yet.

## 4. Pre-mutation validation

```bash
sudo python3 "$target/scripts/infra1_compose_preflight.py" \
  --env-file /etc/omaverstas/env/production.env

sudo grep -qx 'SMC_COMMUNITY_NETWORK_ENABLED=false' /etc/omaverstas/env/production.env
sudo grep -qx 'SMC_MESSAGING_EXCHANGE_ENABLED=false' /etc/omaverstas/env/production.env
sudo grep -qx "SMC_APPLICATION_COMMIT=$release" /etc/omaverstas/env/production.env

sudo docker pull 'ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d'
sudo docker pull 'ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847'

sudo docker image inspect \
  'ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:85b2e28d80c7c4d9e7208a885c6aa701ff7a95ea6a8b4605c3969cbced78644d' \
  'ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847' \
  --format 'arch={{.Architecture}} os={{.Os}} id={{.Id}} digests={{json .RepoDigests}}'

sudo systemctl is-active omaverstas-host-monitor.timer
sudo grep -q '"status":"healthy"' /var/lib/omaverstas/monitoring/latest.json
sudo openssl x509 -checkend 1209600 -noout -in /etc/omaverstas/tls/fullchain.pem
```

The exact accepted images must still have zero Critical and zero High findings. Preserve sanitized
scan evidence; do not put GHCR credentials in it.

## 5. Select the release and define commands

```bash
sudo ln -s "$target" /opt/omaverstas/.current-new
sudo mv -Tf /opt/omaverstas/.current-new /opt/omaverstas/current
cd /opt/omaverstas/current

compose=(
  sudo docker compose
  --project-name omaverstas-production
  --env-file /etc/omaverstas/env/production.env
  --file compose.postgres.contract.yaml
  --file compose.secrets.contract.yaml
  --file compose.production.yaml
)
backup_compose=("${compose[@]}" --file compose.backup.contract.yaml)

"${compose[@]}" --profile '*' config --quiet
"${backup_compose[@]}" --profile '*' config --quiet
```

## 6. First database and migration

This exception applies only while there has never been production/user data. Confirm the named
volume is absent before starting PostgreSQL. If it exists unexpectedly, stop; do not initialize or
delete it.

```bash
if sudo docker volume inspect omaverstas-production_postgres-data >/dev/null 2>&1; then
  echo 'unexpected production PostgreSQL volume exists; stop' >&2
  exit 1
fi

"${compose[@]}" up -d --no-build --wait postgres

tables="$("${compose[@]}" exec -T -u postgres postgres \
  psql -U postgres -d omaverstas_production -Atqc \
  "select count(*) from pg_catalog.pg_tables where schemaname='public'")"
test "$tables" = 0

"${compose[@]}" --profile maintenance run --rm migration

revision="$("${compose[@]}" --profile maintenance run --rm --no-deps migration \
  uv run alembic current | sed -n 's/ .*//p')"
test "$revision" = 20261010_0051
```

## 7. API and worker before public edge

```bash
"${compose[@]}" up -d --no-build --wait backend
"${compose[@]}" up -d --no-build --wait worker
"${compose[@]}" exec -T worker uv run python -m scale_model_collection.worker_ops health

"${compose[@]}" ps
sudo ss -ltnp
```

Only SSH and loopback DNS may be public at this point. PostgreSQL and backend must have no published
host port.

## 8. Edge, TLS and public smoke

```bash
"${compose[@]}" --profile public run --rm --no-deps edge nginx -t
"${compose[@]}" --profile public up -d --no-build --wait edge

curl --fail --silent --show-error --max-time 10 https://omaverstas.com/health/live
curl --fail --silent --show-error --max-time 10 https://omaverstas.com/health/ready
curl --fail --silent --show-error --max-time 10 https://omaverstas.com/en/ >/dev/null
curl --fail --silent --show-error --max-time 10 https://omaverstas.com/ru/ >/dev/null
curl --fail --silent --show-error --max-time 10 \
  --resolve www.omaverstas.com:443:161.104.32.136 \
  -o /dev/null -w '%{http_code} %{redirect_url}\n' \
  https://www.omaverstas.com/
```

Verify unknown Host/SNI rejection, real client-IP behavior, security headers, rate limits and that
Cloudflare remains DNS-only. Run P7.17 with dedicated synthetic accounts only. A health-only pass
does not close functional smoke.

## 9. Privacy recovery and feature-OFF proof

Run the reviewed privacy-recovery reconciliation before allowing users, retain root-only evidence,
and require the quarantine marker to be released only after verification. Then prove both capability
responses and EN/RU UI omit Community and Messaging/Exchange while both flags remain false. Do not
toggle either feature in this deployment. The production maintenance service receives the same
explicit `/en` and `/ru` locale-path contract required by production settings; Compose preflight
must reject a recovery service missing either path before the quarantine workflow starts.

## 10. First live backup and monitoring activation

```bash
"${backup_compose[@]}" --profile maintenance run --rm backup backup
"${backup_compose[@]}" --profile maintenance run --rm backup status | \
  sudo tee /var/lib/omaverstas/backup/state/first-live-status.json >/dev/null

sudo install -d -o root -g root -m 0755 /etc/omaverstas/monitoring
sudo touch /etc/omaverstas/monitoring/application-enabled
sudo touch /etc/omaverstas/monitoring/backup-enabled
sudo chmod 0644 \
  /etc/omaverstas/monitoring/application-enabled \
  /etc/omaverstas/monitoring/backup-enabled
sudo systemctl enable --now omaverstas-backup.timer
sudo systemctl start omaverstas-host-monitor.service
sudo grep -q '"status":"healthy"' /var/lib/omaverstas/monitoring/latest.json
```

Perform an isolated restore and exact database/object manifest reconciliation for the first live
snapshot before relying on the schedule. For a snapshot already written to the configured Cloud.ru
repository, run `scripts/infra2b_cloud_restore_drill.py` with `--existing-cloud-snapshot` and the
full 64-character restic snapshot ID. The drill remains isolated: it restores to disposable
PostgreSQL and object-storage containers, verifies the declared object scope/count/bytes, migrates
to the current Alembic head, optionally verifies a controlled synthetic CollectionItem sentinel
through `--expected-collection-item-id`, and never imports into or writes to live production. The
historical checkpoint path remains available through the mutually exclusive `--checkpoint` plus
`--source-snapshot` arguments.

Only after that restore succeeds should the backup timer be enabled. Then unpause the two
UptimeRobot monitors, verify liveness/readiness externally, and retain outage/recovery alert
evidence.

## 11. Protected deployment record and rollback rehearsal

Write the P7.18 allowlisted root-only deployment record only after schema, readiness, worker,
functional smoke, privacy reconciliation, first backup/restore, monitoring and feature-OFF evidence
all pass. Record exact Git SHA, image digests, schema, backup snapshot, checks and timestamps—never
credentials or private payloads.

Before invitations, perform the real deployed rollback rehearsal using
`PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md`. Do not downgrade schema automatically or restore
a healthy database to respond to a code/edge failure.

## 12. Failure handling

- Before PostgreSQL start: abort without state mutation.
- Migration failure: stop application startup, inspect revision/transaction; never blind rerun.
- Backend/worker/edge failure: do not invite users; follow the component-specific P7.18 decision.
- Yandex/Mailganer/Cloud.ru failure: preserve database and queued jobs; fix provider reachability.
- Backup/restore mismatch: keep backup monitoring unactivated and block release acceptance.
- Privacy reconciliation failure: retain quarantine and keep edge unavailable.
- Any feature unexpectedly ON: stop the candidate and correct configuration before further smoke.

RELEASE-CLOSURE-3 ends only after P7.17, the first live backup/restore, external checks, protected
deployment evidence and the real rollback rehearsal pass. Closed Alpha invitations remain a later
explicit decision.

## 13. Execution record — 2026-10-11

The first production deployment completed against the DNS-only Cloudflare origin. The final
deployed application release, including the health-probe edge correction, is
`2d4aa4fdec501c967c12215a8d980d8eb1cada2f`; backend and worker use
the accepted immutable backend digest above, while the edge uses the CSP-safe immutable digest
listed in section 1. Exact-image CI retained SBOM/provenance evidence and reported zero Critical
and zero High findings for the deployed edge.

Production PostgreSQL is healthy on its private Docker network with no published host port. The
initial empty cluster was migrated to the single Alembic head `20261010_0051`; `alembic check`
reported no drift, 89 public tables survived a PostgreSQL restart, and no automatic downgrade was
used. Backend and worker are healthy on internal port 8000 only. The public edge alone publishes
80/443. Runtime settings are `SMC_ENVIRONMENT=production`, `SMC_DEBUG=false`,
`SMC_COMMUNITY_NETWORK_ENABLED=false` and `SMC_MESSAGING_EXCHANGE_ENABLED=false`.

The mandatory Yandex production-bucket gate passed three consecutive authenticated
write/read/checksum/delete cycles with anonymous access denied and KMS-backed private behavior.
The production browser matrix passed EN/RU at 320, 390, 768, 1440 and 1920 pixels in light, dark
and system themes, with no horizontal overflow, no CSP violations, and zero serious/critical Axe
findings. HTTP redirects to HTTPS, `www` redirects to the apex, unknown SNI is rejected, the
certificate covers the apex and `www`, directory listing is absent, and external probes found only
22, 80 and 443 reachable; 5432 and 8000 were closed or filtered.

The controlled production account smoke verified registration, verification, login, password
reset, logout/re-login, default collection access, manual item create/read/edit, media upload and
derivatives, Account Data Export, privacy transitions and cleanup. Mailganer verification and
password-reset delivery reached the controlled recipient with SPF, DKIM and DMARC all passing.
The production Catalogue contained zero rows, so its empty browse state passed but no real
Catalogue detail or Catalogue-linked quick-add path existed to exercise. No synthetic Catalogue
row was inserted merely to hide that content-state gap.

The first live Cloud.ru backup is `20261011T135309Z-44e76383`, restic snapshot
`75f133e912bd0638701b491018808601d4c8b1c53767c120331a7ae644d7cfbc`, covering the full 5,983-object,
4,504,524,462-byte bucket plus the production database at schema `20261010_0051`. An isolated
restore reconciled that exact count and byte total, verified the controlled private sentinel,
rejected a wrong key, detected a disposable corruption probe, preserved all three Cloud.ru
snapshots, and did not touch live production. The daily timer is enabled and active with the
existing `7 daily / 4 weekly / 6 monthly` retention contract. Host monitoring reports application,
backup, TLS, Docker and containerd healthy and delivers the Better Stack heartbeat.

The two existing free UptimeRobot monitors exposed an edge-only compatibility defect after the
first deployment: real five-minute checks sent `HEAD` to `/health/live` and `/health/ready`, while
ordinary GETs returned 200, and edge logs recorded HEAD 405 with zero response bytes. Release
`2d4aa4fdec501c967c12215a8d980d8eb1cada2f` replaced only the edge with immutable digest
`sha256:8875bdf20db85ff8ce2fc850b4524c37022bff27439a56657561062d84289847`. Exact health routes now
use the same authoritative status semantics for GET and HEAD; HEAD returns no body. External GET
and HEAD probes both returned 200 for liveness and readiness, redirects and security headers were
unchanged, and both existing monitors recovered to Up without a paid GET check. PostgreSQL,
backend and worker container identities did not change. Root-only evidence is retained as
`health-head-hotfix-2d4aa4fdec501c967c12215a8d980d8eb1cada2f.json`; CI run `38156521395` passed
and exact-image workflow run `38156278944` reported zero Critical/High findings.

The real P7.18 rehearsal switched only the edge to release
`53b634c153ff11bb5ba4394ff08366305ba75c84` in seven seconds, verified liveness/readiness, then
restored the current edge in six seconds. PostgreSQL, backend and worker container identities did
not change, the database was not restored, and the schema was not downgraded. The protected
allowlisted deployment record and rollback timings are retained mode 0600 under
`/var/lib/omaverstas/deployments/release-closure-3/`.

P7.18 is complete and the P7.13 live schedule is active. The canonical prepared Catalogue was then
imported through the bounded data-only path documented below: 1,042 Catalogue items, 1,271 media
rows and 3,393 derivatives reconciled at schema `20261010_0051`, while unrelated production state
remained unchanged. The current Yandex corpus was reused without mutation. A fresh full Cloud.ru
backup and repository verification passed after import.

P7.17 live acceptance is complete. EN/RU browse, pagination, filter/search, representative detail,
approved illustration delivery, Catalogue-linked Quick Add/backlink, the manual-item path and
mobile/desktop rendering all passed against the real corpus. The relevant browser console and
edge/backend log window contained no unexpected failures. P7.19, P7.20, RELEASE-LEGAL, external
invitations and both Community and Messaging/Exchange activation remain explicitly outside this
package.

The bounded procedure and sanitized execution record for importing the verified prepared Catalogue
without replacing unrelated production data are in
[`RELEASE_CLOSURE_3_CATALOGUE_IMPORT.md`](RELEASE_CLOSURE_3_CATALOGUE_IMPORT.md). RELEASE-CLOSURE-3
is **PASS**; this does not start P7.19, P7.20 or RELEASE-LEGAL.
