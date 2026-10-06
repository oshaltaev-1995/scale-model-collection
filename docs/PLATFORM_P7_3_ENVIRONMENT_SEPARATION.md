# Platform P7.3 — Environment Separation

**Status:** **CLOSED**.

## Purpose and authoritative requirement

P7.3 makes runtime identity explicit and applies one fail-closed configuration policy to the API
and worker. It preserves the persistent local environment and disposable automation environments,
defines production-like staging, and prevents deployed modes from accepting repository test/local
resources. It does not deploy an environment or select a domain, storage provider, email provider,
secret manager, proxy, or database service.

The authoritative roadmap wording is:

> ## P7.3 — Environment separation
>
> Finalize:
>
> - local;
> - automation/test;
> - staging;
> - production.
>
> Ensure:
>
> - no development providers in production;
> - no test database names;
> - no Mailpit/file mail adapter;
> - no local Garage assumptions;
> - no debug configuration.

No approved amendment conflicts with this requirement.

## Reconciliation

P7.3 extends the existing typed `Settings`; it does not add a second configuration system.

| Concern | Starting classification | Reconciled result |
| --- | --- | --- |
| Environment identity | **PARTIAL** | `SMC_ENVIRONMENT` already used exact `local`, `test`, `staging`, `production`; unknown values already failed Pydantic parsing. Policy is now fully tested. |
| Database | **PARTIAL** | PostgreSQL driver and production loopback checks existed; staging/production now reject repository test naming, loopback, local/test credentials, and cross-environment staging names. |
| Object storage | **PARTIAL** | Provider-neutral S3 and deployed HTTPS/external provisioning existed; deployed modes now reject Garage/loopback, local/test bucket/region/credentials, and staging/production bucket crossover. |
| Email | **PARTIAL** | Provider-neutral File/SMTP/Brevo adapters existed and local adapters were rejected non-locally; explicit SMTP/Mailpit residue is now rejected too. |
| Public URL/origin | **PARTIAL** | Deployed HTTPS and locale paths existed; deployed localhost values are now rejected. |
| Sessions/CSRF | **COMPLETE** | Deployed `__Host-` cookie, Secure/HttpOnly/SameSite behavior, exact-origin CSRF, and non-placeholder secret policy are retained and tested. |
| Debug/runtime | **PARTIAL** | Typed debug prohibition and non-reload automation/runtime existed; production policy tests and environment templates now make it explicit. |
| Worker | **PARTIAL** | Worker loaded the same Settings but parity was implicit; direct tests now prove the same deployed validation is applied before jobs start. |
| Destructive automation | **COMPLETE** | Tests require `SMC_ENVIRONMENT=test`, a PostgreSQL `*_test` name, and a test-suffixed bucket; local reset has its own exact confirmation/resource guards. |
| Frontend | **COMPLETE** | All application clients use relative `/api/v1`; the production build embeds no backend endpoint or server secret. |

No conflict was found.

## Authoritative vocabulary and identity source

`SMC_ENVIRONMENT` is the sole runtime identity source and accepts exactly:

- `local` — persistent manual developer environment;
- `test` — disposable automation, CI, E2E, visual-review, and benchmark environment;
- `staging` — production-like environment containing only synthetic/sanitized data;
- `production` — the only environment intended to contain real Closed-Alpha user data.

Database names, hostnames, adapters, Compose project names, frontend builds, and bucket names do
not infer the environment. They are checked against `SMC_ENVIRONMENT`. Values such as `prod`,
`prodction`, `live`, and `development` are invalid and do not fall back to local.

The `local` default is retained for direct developer construction and existing local tooling.
Every repository Compose service sets the identity explicitly (`local` or `test`), while any future
staging/production deployment must set it explicitly through its configuration injection path.

## Environment matrix

| Policy | Local | Test / automation | Staging | Production |
| --- | --- | --- | --- | --- |
| Real user data | Manual developer data only | Never | Never; synthetic/sanitized only | Allowed for Closed Alpha |
| Database | Persistent `smc_local` | Disposable known `*_test` | Separate DB whose name includes a `staging` token | Separate non-test, non-staging DB |
| Destructive reset | Only explicit `dev-reset` confirmation | Allowed only with environment + resource-name guards | Forbidden | Forbidden |
| Object storage | Local private Garage bucket | Isolated Garage test bucket/volumes | Separate private HTTPS S3 bucket marked staging | Separate private HTTPS S3 bucket, never staging/test/local |
| Email | Mailpit SMTP; file adapter for narrow tests | Mailpit/deterministic isolated sink | Production-capable adapter with staging-only credentials/sender/sandbox policy | Production-capable adapter with production-only credentials/sender |
| Public URL | Explicit local HTTP allowed | Isolated HTTP loopback allowed | Explicit non-local HTTPS | Explicit non-local HTTPS |
| Cookies / CSRF | Non-Secure local cookie permitted; exact local origin | Isolated test cookie/origin | Secure `__Host-`, exact HTTPS origin | Secure `__Host-`, exact HTTPS origin |
| Debug/reload | Debug flag may be enabled explicitly; local Compose uses reload | Debug instrumentation may be explicit; automation server has no reload | `debug=false`; no reload | `debug=false`; no reload |
| Frontend | Angular development server permitted | localized test gateway/build | localized production static build | localized production static build |
| Secret policy | Local-only values | deterministic/ephemeral test-only values | explicit strong staging-only secrets | explicit strong production-only secrets |

Staging and production do not share a database, bucket, credentials, mutable prefix, email identity,
or secret. A schema or prefix inside production infrastructure is not accepted as staging
isolation.

## Shared startup validation

`Settings.validate_runtime_safety` is the single validation boundary. Constructing Settings is the
first configuration action in both FastAPI application creation and `scale_model_collection.worker`;
unsafe configuration therefore fails before requests are served or jobs are claimed. The worker
also requires `SMC_PROCESS_ROLE=worker`.

For staging and production, validation requires:

- PostgreSQL through the explicit psycopg driver, non-loopback host, credential, and non-test name;
- staging-marked DB/bucket resources for staging and no staging-marked resources in production;
- explicit non-local HTTPS public URL and EN/RU locale paths;
- `__Host-` session cookie and non-repository CSRF/email-payload secrets;
- a non-local email adapter and no SMTP/Mailpit host residue;
- complete private S3-compatible configuration with HTTPS endpoints;
- externally provisioned bucket (`SMC_S3_MANAGE_BUCKET=false`);
- no Garage region/host, local/test bucket, or repository local/test object credential;
- `SMC_DEBUG=false`.

Validation errors identify the unsafe variable category or adapter, but Pydantic input hiding and
the validator messages never echo a password, URL credential, access key, or payload key.

## Safe validation command

The same Settings constructor can be checked without starting FastAPI, opening a database
connection, contacting S3, or contacting email:

```bash
cd backend
uv run python -m scale_model_collection.config validate
```

On success it prints only allowlisted metadata: environment, process role, debug state, JSON-log
state, public URL scheme, adapter name, and whether S3 is configured. It never prints endpoints,
resource names, user identities, or secrets. CI runs this command with a reserved `.invalid`
synthetic production configuration, so future unsafe default drift fails independently of provider
availability.

The API role deliberately does not require the email provider key because only the worker sends
mail. The worker role requires the current production-capable adapter's key, sender, and EN/RU
account-email templates. P7.8 may add or replace concrete adapters without changing the domain
service boundary.

## Database and destructive-operation separation

`SMC_DATABASE_URL` remains required. Deployed modes reject database names equal to `smc_test`,
starting with `test_`, or ending `_test`; this covers CI, automation, visual review, migration
fixtures, and P7.2 capacity databases without rejecting unrelated words that merely contain the
letters “test”. Known repository local/test passwords and loopback DB hosts are also rejected.

Staging database names must contain a delimiter-separated `staging` marker. Production rejects that
marker. This is a bounded resource-identity safeguard, not automatic provisioning or a final DB
name. P7.6 still owns credentials, memory, pools, connection limits, private networking, and
operations.

Destructive backend tests independently require all of:

- `SMC_RUN_DATABASE_TESTS=1`;
- `SMC_ENVIRONMENT=test`;
- PostgreSQL with a DB ending `_test`;
- for storage mutation, `SMC_RUN_S3_TESTS=1` and a bucket ending `-test` or `_test`.

The P7.2 benchmark additionally requires its exact confirmation string, database, bucket, project,
ports, and output directory. The manual reset remains a separate command requiring the exact
`local` environment, `smc_local`, `smc-private-media`, and explicit confirmation. P7.3 weakens none
of these controls.

## Object-storage separation

Business code continues to depend only on `ObjectStorage`; boto3 endpoint behavior remains in
`S3ObjectStorage`. Garage appears only in configuration and Compose infrastructure.

- local: `garage`, region `garage`, bucket `smc-private-media`, local credentials;
- test: isolated Garage project/volumes and test-suffixed bucket;
- staging: external/private HTTPS S3 resource with a staging-marked bucket;
- production: external/private HTTPS S3 resource with no local, test, or staging identity.

Deployed bucket creation/CORS management remains disabled. Browser access continues only through
application-authorized presigned grants, and Angular never receives storage credentials. P7.7 owns
provider, region, actual bucket, CORS, lifecycle, versioning, and protection.

## Email separation

All verification, reset, and notification-email jobs use `EmailService` selected once by Settings.
Local/test may use File or SMTP/Mailpit. Staging/production reject both adapters and any configured
SMTP host, including `mailpit`; the currently implemented provider adapter remains behind the same
application interface.

Staging must later receive its own sender, provider credential/sandbox, and explicit safe-recipient
policy. It may not send to imported/copied production-user data, and production data is never
copied into staging. P7.8 owns the final adapter/provider, sender/domain, SPF/DKIM/DMARC, bounce
handling, staging delivery policy, and notification-email provider reconciliation. P6.10 delivery,
privacy, default-off preference, job, and idempotency semantics are unchanged.

## Public URL, origin, cookies, and frontend

Local/test HTTP loopback URLs remain valid. Staging/production require a configured HTTPS URL and
reject `localhost`, `127.0.0.1`, `::1`, and `.localhost`. Reserved `.invalid` hosts are used only in
policy tests/templates; P7.4 chooses real names.

The configured public URL is the one source for:

- exact Origin/Referer CSRF comparison;
- verification and password-reset links;
- notification-email routes;
- object-storage CORS setup where local/test management is explicitly enabled.

There is no permissive CORS middleware. Same-origin remains authoritative and wildcard credentialed
CORS is absent. Deployed cookies are Secure, HttpOnly where applicable, SameSite=Lax, Path `/`, no
Domain, and require an `__Host-` session name. Proxy/trusted-forwarded-header behavior is not
enabled here; P7.5 owns it.

Angular injects the compile-time relative base `/api/v1`. Only the local development proxy reads
`SMC_BACKEND_PROXY_TARGET`; production artifacts contain no server endpoint or secret. Local/test
may use the Node development/localized servers, while staging/production use localized production
static builds approved by P7.1.

## Debug and route audit

Staging/production reject `SMC_DEBUG=true`. The local Compose backend alone invokes Uvicorn with
`--reload`; automation and the backend image default do not. Logging remains independently
configurable and defaults to structured JSON outside local/test; debug=false does not suppress
operational logs.

The application exposes no test reset, fixture-seed, bypass-token, or synthetic-login HTTP route.
Test data/fixtures are invoked through isolated test modules/scripts, not runtime route registration.
FastAPI API documentation remains normal framework functionality rather than a test/destructive
feature; its final production exposure is deferred to P7.16.

## Actual configuration inventory

| Actual setting(s) | Classification and environment policy | Later owner |
| --- | --- | --- |
| `SMC_ENVIRONMENT` | Public operational identity; explicit exact enum; staging/production required | P7.3 authority |
| `SMC_PROCESS_ROLE` | Public role selector (`api`/`worker`); worker must be explicit | Deployment/P7.10 |
| `SMC_DATABASE_URL` | Secret; required everywhere; deployed resource/credential/name policy | P7.6/P7.9 |
| `SMC_PUBLIC_APP_URL` | Public; local/test HTTP allowed; deployed explicit non-local HTTPS | P7.4/P7.5 |
| `SMC_PUBLIC_APP_LOCALE_PATH_EN/RU` | Public; deployed explicit localized mount paths | P7.4/P7.5 |
| `SMC_DEBUG` | Public boolean; only local/test may enable | P7.3 |
| `SMC_LOG_LEVEL`, `SMC_LOG_JSON` | Public operational settings; JSON defaults true when deployed | P7.12 |
| `SMC_SESSION_COOKIE_NAME` | Public name; deployed `__Host-` requirement | P7.4/P7.5/P7.16 |
| session lifetime/throttle settings | Public security policy values; same semantics in all environments | P7.16 |
| `SMC_CSRF_HEADER_NAME`, `SMC_CSRF_COOKIE_NAME` | Public names; exact-origin model unchanged | P7.16 |
| `SMC_CSRF_SIGNING_SECRET` | Secret; local/test-only default forbidden when deployed | P7.9 |
| Argon2/rate-limit/token lifetime settings | Public security tuning; current approved bounds | P7.16 |
| `SMC_EMAIL_PROVIDER` | Public adapter selection; File/SMTP only local/test | P7.8 |
| `SMC_EMAIL_API_KEY` | Secret; worker-only provider credential | P7.8/P7.9 |
| sender/template settings | Sender/template identifiers; worker requires current adapter values | P7.8 |
| `SMC_EMAIL_PAYLOAD_KEY` | Secret; repository local/test default forbidden when deployed | P7.9 |
| SMTP/file settings | Local/test-only; explicit SMTP host forbidden when deployed | P7.3 |
| worker ID/poll/lease/retry settings | Public operational settings | P7.10 |
| S3 endpoint/public endpoint/region/bucket | Resource identity; complete and HTTPS when deployed | P7.7 |
| `SMC_S3_ACCESS_KEY`, `SMC_S3_SECRET_KEY` | Secrets; local/test identities forbidden when deployed | P7.7/P7.9 |
| `SMC_S3_MANAGE_BUCKET` | Public boolean; true only local/test | P7.7 |
| S3 grant/media limits | Public bounded behavior; existing values retained | P7.7/P7.16 |
| import/export limits and retention | Public bounded behavior; existing values retained | P7.10/P7.12 |

Frontend port/proxy variables, host-published Compose ports, PostgreSQL container bootstrap values,
and automation overrides are local/test infrastructure inputs—not application production Settings.

## Templates, secrets, and configuration files

- `.env.example` is explicitly local-only and remains the reproducible manual workflow.
- `.env.staging.example` and `.env.production.example` are non-runnable policy templates containing
  only variable names, reserved `.invalid` examples, and angle-bracket placeholders.
- real `.env`, `.env.staging`, `.env.production`, and other `.env.*` files remain ignored;
  only the three reviewed `*.example` files are versioned.
- templates and Angular artifacts contain no real password, provider key, DB/S3 credential, session
  secret, or production hostname.

P7.9 still owns injection, storage, access control, and rotation. P7.3 introduces no Vault, SOPS,
Docker Secrets, cloud secret manager, or credential lifecycle.

Subsequent P7.9 implementation now uses `SMC_DB_HOST` + `SMC_POSTGRES_DB` and file-backed
`SMC_DB_RUNTIME_PASSWORD_FILE`, `SMC_CSRF_SIGNING_SECRET_FILE`,
`SMC_EMAIL_PAYLOAD_KEY_FILE`, `SMC_S3_ACCESS_KEY_FILE`, `SMC_S3_SECRET_KEY_FILE`, and worker-only
`SMC_EMAIL_API_KEY_FILE` in staging/production. Deployed direct values shown in the historical
inventory above are rejected; local/test direct fixtures remain permitted. See
[P7.9](PLATFORM_P7_9_PRODUCTION_SECRETS.md) for the current authoritative secret inventory and
rotation contract.

## Cross-talk audit

Runtime hardcoded local values were classified as follows:

- `compose.yaml`, `.env.example`, and `frontend/proxy.conf.cjs`: correct local-only usage;
- `compose.automation.yaml`, CI, Playwright, test factories, and P7.2 harness: correct guarded test
  usage;
- `FileEmailService`/`SMTPEmailService`: infrastructure adapters selectable only local/test;
- `BrevoEmailService` endpoint: contained provider adapter, deferred for P7.8 reconciliation;
- Garage hostname/region and test credentials: infrastructure/config only, not domain code;
- public email links: all derive from `SMC_PUBLIC_APP_URL` and locale paths;
- media URLs: generated through the configured S3-compatible adapter, never Garage-specific domain
  code;
- Angular: relative `/api/v1`; localhost exists only in development proxy and test tooling.

No unsafe hardcoded production dependency or public environment-disclosure endpoint was found.

## Handoffs and non-goals

- **P7.4:** choose real public/staging hostnames and DNS; placeholders here are not decisions.
- **P7.5:** proxy, TLS, HSTS, forwarded headers, sensitive-path logging, compression and limits.
- **P7.6:** actual PostgreSQL credentials, 50-connection/pool policy, memory/WAL/disk, operations.
- **P7.7:** provider, region, bucket, CORS, lifecycle, versioning and protection.
- **P7.8:** actual provider, sender/domain, templates, authentication records and staging safety.
- **P7.9:** secret injection, storage, privilege, rotation and incident procedures.
- **P7.10+**: worker hardening, readiness, monitoring, backups and deployment remain untouched.

P7.3 creates no production resource, account, domain, certificate, DNS record, database, bucket,
mail sender, proxy, monitoring service, backup, or deployment manifest. It adds no migration and
does not change application domain behavior. The Alembic head remains `20261003_0040`.

## Verification and data integrity

Closure passed:

- 43 focused configuration/security/destructive-safety tests;
- the complete backend suite: 505 passed, with the two opt-in Mailpit tests skipped there and then
  passed separately (2/2);
- Ruff format/check and strict MyPy (89 source files);
- frontend formatting, lint, 249 unit tests, 1,804/1,804 EN/RU message parity, and localized
  production builds;
- the full 106-case Playwright suite, including established responsive, keyboard, and Axe smoke;
- both local and automation Compose parsing, Markdown links, and diff whitespace;
- one Alembic head at `20261003_0040` and `alembic check` with no pending operation;
- `pip-audit` with no known third-party vulnerability and production `npm audit` with zero
  vulnerability.

The full npm development tree reports three transitive build/test-tool findings: `fast-uri` (high),
`hono` (moderate), and `qs` (moderate). None is shipped in the Angular production dependency set;
P7.3 does not upgrade the unrelated toolchain. Existing two SCSS build-budget warnings are also
unchanged.

The manual database remained 31,504,063 bytes. Before/after counts were identical: 990 Catalogue
Items, 990 source links, 161 Collection Items, 260 Catalogue media rows, 750 derivatives, 4,829
fact assertions, three Collections, two Users, and zero PublicProfiles, Comments, Notifications,
NotificationPreferences, Mentions, or Reports. The isolated automation stack was stopped without
deleting or mutating the persistent manual environment.

## C2 delta

Production/staging examples explicitly set `SMC_MESSAGING_EXCHANGE_ENABLED=false`; missing values
also resolve false and invalid boolean spellings fail validation. Isolated automation explicitly
sets true where extension tests require it. The value is runtime-only and never compiled into the
Angular environment.
