# P7.9 — Production secrets

Status: **CLOSED**. Phase 7 remains active. P7.8 is **IMPLEMENTATION READY / EXTERNAL ACTIVATION PENDING**; no provider is active. P7.10 is **NEXT / NOT STARTED**.

## Roadmap requirement

> P7.9 — Secrets
>
> Move all production secrets out of repository and local defaults.
>
> Cover:
>
> - DB credentials;
> - session/security secrets where applicable;
> - production transactional-email provider credentials;
> - object-storage credentials;
> - admin recovery secrets;
> - monitoring credentials.
>
> Document rotation procedure.

Source: [Platform master roadmap](PLATFORM_MASTER_ROADMAP.md). The roadmap names future admin/monitoring categories, not an instruction to invent unused keys.

## Reconciliation and decision

The application previously loaded direct `SMC_DATABASE_URL`, CSRF/job keys and provider credentials from settings. Local/test Compose intentionally used local-only values. P7.6 already had separate runtime/migration/admin PostgreSQL password files, but its disposable smoke used 0644 host files so the postgres OS user could read them after privilege drop. P7.8A implemented Brevo behind `EmailService` without a live key. Sessions are opaque PostgreSQL records, not signed cookies. Verification/reset tokens are random and stored as SHA-256 digests; passwords use Argon2, with no pepper. The encrypted `BackgroundJob` payload key *is* an application secret and was previously single-key.

Decision for one host/one operator/Compose: owner-restricted files in `/etc/omaverstas/secrets/` (0700 directory; 0600 files), mounted by Docker Compose as read-only service-specific secrets under `/run/secrets/`, then consumed through `SMC_*_FILE`. No paid external secrets manager, Vault or Kubernetes is justified. File-backed Compose secrets are bind-mounted files, not Swarm/HSM isolation; a host root or Docker administrator can read them. The Docker daemon/host, backups of that host, and operator workstation remain trust boundaries. Neither this contract nor its offline tests provisions a production host or provider.

The official PostgreSQL container changes from root to `postgres`. Its [secret entrypoint](../infra/postgres/secret-entrypoint.sh) copies the three owner-only host files into a container-only tmpfs, owner `postgres`, mode 0400, before executing the official entrypoint. This avoids 0644 host secrets. Tmpfs copies disappear with the container; host originals remain read-only mounts. A later `docker exec -u postgres` does **not** inherit the entrypoint's exported paths; any operator rerun of bootstrap must explicitly use the postgres-owned tmpfs paths, not root-only `/run/secrets/` mounts. API/worker/migration images currently execute as root, so their 0600 mounts are readable without widening host permissions. Moving those images to a non-root UID later requires a deliberate mount/ownership redesign; do not chmod files world-readable.

## Current and future inventory — no values

| Canonical setting / file | Classification and purpose | Consumer | Origin; startup; rotation impact |
| --- | --- | --- | --- |
| `SMC_DB_RUNTIME_PASSWORD_FILE` / `runtime_password` | CURRENT_REQUIRED; `smc_runtime` role | API, worker, PostgreSQL bootstrap | Operator-generated; required; coordinated DB role change and process restart. No dual password for one role. |
| `SMC_DB_MIGRATION_PASSWORD_FILE` / `migration_password` | CURRENT_REQUIRED; `smc_migration` role | migration runner, PostgreSQL bootstrap, bounded DB tools | Operator-generated; required for migration; independent from runtime role; migration/tool restart. Never API/worker. |
| Host `SMC_HOST_DB_ADMIN_PASSWORD_FILE` → container `POSTGRES_PASSWORD_FILE` / `postgres_admin_password` | CURRENT_REQUIRED at new DB bootstrap; PostgreSQL superuser | PostgreSQL entrypoint only | Operator-generated; no API/worker/tool mount; rotate separately in maintenance. |
| `SMC_CSRF_SIGNING_SECRET_FILE` / `csrf_signing_secret` | CURRENT_REQUIRED; anonymous CSRF HMAC | API only | Operator-generated 32+ characters; API restart invalidates outstanding anonymous CSRF tokens (≤1 hour); does **not** invalidate DB-backed sessions. No old-key fallback. |
| `SMC_EMAIL_PAYLOAD_KEY_FILE` / `email_payload_key` | CURRENT_REQUIRED; AES-256-GCM write/read of durable job payload | API, worker | Operator-generated 32 random bytes, base64url; both processes restart together; old ciphertext needs old key. |
| `SMC_EMAIL_PAYLOAD_PREVIOUS_KEY_FILE` / `email_payload_previous_key` | CURRENT_OPTIONAL during controlled job-key rotation; read-only old AES key | API/worker if mounted during rotation | Operator-managed; one previous read key supported, active key writes. Never remove while old encrypted rows remain. |
| `SMC_S3_ACCESS_KEY_FILE` / `s3_access_key` | CURRENT_REQUIRED configuration contract; production key absent until Yandex activation | API, worker | Provider-issued scoped ID, treated as credential material; restart both; overlap only if provider permits. |
| `SMC_S3_SECRET_KEY_FILE` / `s3_secret_key` | CURRENT_REQUIRED configuration contract; production key absent until activation | API, worker | Provider-issued paired secret; restart both; validate Head/Get and signed PUT/GET before revocation. |
| `SMC_EMAIL_POSTBOX_ACCESS_KEY_ID_FILE` / `yandex_postbox_access_key_id` | CURRENT_REQUIRED for deployed worker; live key absent | worker only | Dedicated Postbox service-account static key; rotate as a pair. API never receives it. |
| `SMC_EMAIL_POSTBOX_SECRET_ACCESS_KEY_FILE` / `yandex_postbox_secret_access_key` | CURRENT_REQUIRED for deployed worker; live key absent | worker only | Provider-issued secret; worker restart and controlled send before old-pair revocation. |
| Future Brevo webhook authentication token | FUTURE_P7_REQUIRED only if authenticated bounce webhook is activated | future narrow webhook handler | Provider/operator-issued then; not generated or mounted now. |
| TLS private key and ACME account state | FUTURE_P7_REQUIRED at P7.5 live TLS activation | edge/ACME only | Outside Git, restricted host state; never API/worker/DB. No certificate issued now. |
| Restic backup repository password | CURRENT_REQUIRED at P7.13 activation; absent until then | backup/restore process only | Locally generated; independently escrowed; rotate with verified restic key transition. |
| Backup source S3 read key pair | CURRENT_REQUIRED at P7.13 activation; absent until then | backup process only | Provider-issued read scope; independent of application write/delete key. |
| Backup destination S3 key pair | CURRENT_REQUIRED at P7.13 activation; absent until then | backup/restore process only | Provider-issued repository-prefix scope in an independent failure domain. |
| Monitoring tokens | FUTURE_P7_REQUIRED only if P7.12 selects a credentialed sink | selected observer only | No invented Grafana/Prometheus token. |
| Admin recovery credential | NOT_A_SECRET / none added by P7.15 | host-only recovery CLI | P7.15 uses named OS/SSH operator access plus the existing runtime DB secret; production strong access/MFA activation remains required. |
| Public URL, DB host/name, S3 endpoint/region/bucket, sender address/domain | NOT_A_SECRET | relevant process | Nonsecret configuration, though still environment-specific; no credential in these fields. |
| Direct deployed `SMC_DATABASE_URL`, `SMC_CSRF_SIGNING_SECRET`, `SMC_EMAIL_PAYLOAD_KEY`, `SMC_S3_ACCESS_KEY`, `SMC_S3_SECRET_KEY`, `SMC_EMAIL_POSTBOX_ACCESS_KEY_ID`, `SMC_EMAIL_POSTBOX_SECRET_ACCESS_KEY` | REMOVE/REPLACE for staging/production | none | Rejected by deployed validation; local/test direct fixtures remain deliberately allowed. |

The real production provider-issued values do **not** exist in this repository. The S3 access ID is less sensitive than its secret but follows the same operational path. Job payloads contain no provider key. `SMC_EMAIL_PAYLOAD_PREVIOUS_KEY_FILE` is an opt-in rotation mount, not a default Compose mount. There is no session-signing key, password pepper, reset/verification pepper, or standalone CSRF key beyond the anonymous HMAC above. Password hashes and token digests are database data, not secret files.

## Resolution, validation and redaction

`Settings` is the shared API/worker gate. In staging/production, explicit secret files are mandatory
for runtime DB, job key and S3 pair; API additionally needs the CSRF file, while the Postbox worker
needs both static-key files. A direct value or simultaneous direct + `_FILE` setting fails. Alembic
uses **only** the migration file and constructs a role-specific URL from nonsecret
`SMC_DB_HOST`/`SMC_POSTGRES_DB`; API/worker cannot receive the migration password through the
service-specific Compose contract. `python -m scale_model_collection.config validate` performs
offline policy validation without a provider call and emits only allowlisted, nonsecret metadata.
Unknown environment still fails closed.

The shared reader requires an absolute, regular, owner-readable file with no group/world bits, at most 4096 bytes, UTF-8, one nonempty line. It refuses a final symlink, blank/placeholder values, internal newline/NUL and surrounding whitespace. Exactly one terminal LF or CRLF is removed; other whitespace is not silently changed. Errors identify the setting, never its value or filesystem path. Crypto-key format/length is checked. `SecretStr`, Pydantic hidden inputs, and allowlisted summaries prevent routine repr/startup disclosure. Production files are not build arguments, image inputs, normal environment values or command arguments. Local/test direct defaults remain isolated and are rejected in deployed mode.

The [Compose contract](../compose.secrets.contract.yaml) is intentionally not a complete public
deployment. Compose reads host-only `SMC_HOST_*_FILE` path variables pointing to
`/etc/omaverstas/secrets/...`; container `SMC_*_FILE` values point instead to `/run/secrets/...`.
Never feed a container path to a host-side Compose `file:` source. API mounts runtime/CSRF/job/S3;
worker mounts runtime/job/S3/Postbox; migration mounts migration only; PostgreSQL mounts
admin/runtime/migration; edge mounts none of these. P7.13's backup unit alone mounts migration,
source-read, independent destination and restic-password files; its PostgreSQL commands use a
temporary mode-0600 passfile. TLS state belongs solely to the edge. The P7.6 `db-client` verify
profile has both DB role files only for the isolated test harness and is **not** a deployed
application service. The `p7_6_db_exec.py` URL-to-environment compatibility wrapper is limited to
`SMC_ENVIRONMENT=test` and `smc_p76_*_test` databases; deployed migration and API never use it.

## Host initialization and activation — NOT executed

1. Prepare a trusted Linux host and create `/etc/omaverstas/secrets/` as root/operator with mode 0700; do not use a repository or home checkout as the authority.
2. Use `python3 scripts/p7_9_secret_file.py generate NAME` for locally owned DB passwords, CSRF and active 32-byte AES job key. It writes mode 0600 atomically, never prints a value, and refuses overwrite. The script's root defaults to `/etc/omaverstas/secrets`; `--root` exists for isolated fixtures.
3. After authorized provider activation, supply Yandex storage and Postbox keys through the
   dedicated hidden-prompt installer or `install NAME --root ...` on stdin, never argv. Never
   generate imaginary provider keys. Do not place values in Compose, `.env`, shell history, images
   or CI.
4. Set nonsecret host-side `SMC_HOST_*_FILE` Compose path variables to protected `/etc/omaverstas/secrets/...` files; container `SMC_*_FILE` values resolve to `/run/secrets/...`. File paths are absolute. Supply separate runtime/migration/admin files.
5. Check owner/mode and service mount sets; run offline configuration validation and then
   controlled DB/S3/mail smoke as each real provider becomes available. Do not run a worker with a
   fake Postbox key. Domain/DNS and P7.8 live activation still require owner authorization.

## Rotation and compromise

All loaded settings are process-cached. Ordinary rotation means protected new temp file in the same directory → validate mode/content → atomic rename → restart affected process(es) → smoke → revoke old provider credential when safe. Do not leave plaintext `.bak` copies. Record key *name*, timestamp, operator and outcome, never value. Rotate on suspected compromise, operator access change, provider instruction or planned maintenance; no arbitrary automatic cadence is claimed.

- **Runtime DB:** maintenance window. Change `smc_runtime` password using a privileged operator path, atomically replace file, restart API/worker, verify new connections, then verify old password is unusable. PostgreSQL allows only one password per role, so a brief coordinated interruption is possible. Migration password rotates independently; restart/reinvoke migration tools only. Admin password is operator-only, changed and verified separately. P7.6 role grants remain unchanged.
- **S3:** if Yandex supports overlapping scoped keys at activation, create a second key, replace both files together in maintenance, restart API/worker, test exact-key Head/Get and presigned PUT/GET, then revoke old key. If no overlap, plan a bounded upload/media interruption. An emergency revoke can temporarily break media; do not leave a compromised key active for availability.
- **Postbox:** create a replacement static key pair for the dedicated service account, atomically
  replace both worker-only files in maintenance, restart and pass readiness plus one controlled
  send, then revoke the old pair. Durable queued jobs remain in PostgreSQL; never regenerate them
  merely because provider credentials change.
- **CSRF:** replacing the API key and restarting invalidates already-issued anonymous CSRF tokens (up to one hour); existing opaque sessions and their DB-backed tokens remain valid.
- **Encrypted jobs:** one active AES key encrypts; an optional previous key decrypts old payloads. Stop API/worker; mount old active key as the previous read key, install new active key, restart both, then verify old pending jobs decrypt and new jobs use the active key. The current `BackgroundJob` wire format has no key ID, so decryption tries active then one previous key. Old encrypted rows may persist after completion; **do not discard the previous key or perform a second rotation until all rows encrypted under it have been safely re-encrypted or purged under an approved data-retention procedure**. Wrong key fails authentication, never yields plaintext. P7.10 job reliability does not remove this crypto-retention constraint. A suspected key compromise requires incident handling and possible payload/token invalidation, not a blind replacement.
- **Emergency:** revoke compromised provider credential if possible; install replacement; restart its consumers; validate; inspect logs/jobs and any abuse; handle anonymous CSRF or encrypted job consequences as above. A host/Docker-admin compromise requires broader host and credential recovery, not just one file replacement.

The opt-in previous-key mount is intentionally absent from the ordinary Compose contract; a reviewed temporary override can mount it read-only into both API and worker. Do not put both active and previous values into one file.

## Hygiene and verification

`.gitignore` and `.dockerignore` exclude real env files, local secret trees, private-key/certificate formats and build contexts; example env files now contain file *paths* and deliberately non-runnable nonsecret placeholders only. [Secret hygiene check](../scripts/check_secret_hygiene.py) rejects tracked `.env`, private-key artifacts and several high-confidence credential patterns in CI; it is a tripwire, not proof that all possible secrets are absent. A bounded `git log -G` history screen for PEM private keys, AKIA keys and Brevo-like tokens found no known live credential; historical local/test fixture strings are synthetic and not production credentials. No history rewrite or rotation of a discovered live key was needed.

Reproduce offline: `cd backend && uv run pytest tests/unit/test_secret_files.py tests/unit/test_secret_file_cli.py tests/unit/test_config.py tests/unit/test_brevo_email.py`; from repository root run `python3 scripts/check_secret_hygiene.py`, `python3 scripts/p7_9_secrets_smoke.py`, and `python3 scripts/p7_6_postgres_smoke.py`. The P7.9 smoke builds the current image, creates a unique disposable Compose project/secret tree, verifies synthetic deployed API/worker startup, service mount sets, 0600 host/readonly mounts, image/history and `docker inspect` sentinel absence, migration/runtime database connectivity, no startup/log exposure, then removes only its own containers/volume. Unit tests cover missing, blank, placeholder, symlink, oversized, permission and direct-value failures, plus job-key and provider-credential rotation. CI needs no production key. Manual development DB/media are never targeted.

No Alembic migration is needed; expected head remains `20261003_0040`. The work does not register a domain, activate Brevo/Yandex, issue TLS certificates, deploy monitoring/backups/admin recovery, or start P7.10.

## Closure verification

The isolated P7.9 Compose smoke and the P7.6 PostgreSQL regression passed. The full backend
checkout regression passed **585 tests** with **2 expected Mailpit opt-in skips**; the dedicated
isolated Compose Mailpit run passed **2 tests**. Frontend unit tests passed **249**, Playwright
passed **108/108** including responsive/accessibility cases, EN/RU parity was **1804/1804**, and
both localized production builds passed. Ruff format/check, strict MyPy, one Alembic head,
`alembic check`, Markdown links, `git diff --check`, production npm/Python audits and Compose
parsing passed. The local manual baseline remained 311 BackgroundJobs, 0 email deliveries,
2 Users, 9 private Media and 260 CatalogueMedia. No real provider or domain was activated.

## C2 delta

`SMC_MESSAGING_EXCHANGE_ENABLED` is a non-secret typed boolean and belongs in ordinary environment
configuration, explicitly false for first deployment. The anonymous capability returns only that
boolean; it never exposes secret/config inventory. An erasure journal is operational protected
state, not a place for erased email/profile snapshots.
