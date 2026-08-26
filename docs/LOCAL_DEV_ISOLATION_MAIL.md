# Local Development Isolation and Mail

## Purpose

This record defines the safety boundary between persistent manual development and disposable automation. It does not change product, authentication, media, queue, or production-provider semantics.

## Root cause of the lost local data

The previous manual account and collection data disappeared because the backend integration fixtures accepted any `SMC_DATABASE_URL`. Their setup performs broad `TRUNCATE ... RESTART IDENTITY CASCADE` operations over users and dependent application tables.

The test command was run inside the normal `backend` Compose service with `SMC_RUN_DATABASE_TESTS=1`. That service inherited the manual-development URL for `smc_local`, so the test fixtures truncated the persistent dev database. Supplying `SMC_ENVIRONMENT=test` to the process did not change the inherited database target.

Two related risks also existed:

- real S3 contract tests accepted the normal configured Garage endpoint/bucket and could modify its CORS/objects;
- Playwright used ports 4200/4201 with `reuseExistingServer`, so a local run could reuse the manual application, while ad-hoc visual seeding had no enforced isolated target.

Container rebuilds and `docker compose up` were not the cause: the dev PostgreSQL and Garage named volumes were persistent. The unsafe cross-environment test target was the cause.

## Resource boundaries

| Purpose | Compose project/file | Database | Media bucket/volume | Primary ports |
|---|---|---|---|---|
| Manual development | `compose.yaml` / `scale-model-collection` | `smc_local` | `smc-private-media`; dev Garage volume | app 4200, API 8000, S3 3900 |
| Automated backend/E2E | `compose.automation.yaml` / `scale-model-collection-automation` | `smc_automation_test` | `smc-automation-private-media-test`; automation Garage volume | UI 14300 (`/en`, `/ru`), API 18100, S3 13900 |
| Visual review | `compose.automation.yaml` / `scale-model-collection-visual` | `smc_visual_test` | `smc-visual-private-media-test`; visual Garage volume | UI 24300 (`/en`, `/ru`), API 28100, S3 23900 |
| CI | ephemeral GitHub runner services | `smc_test` | ephemeral `smc-private-media-test` | runner-local only |

Compose project names give PostgreSQL, Garage, and Mailpit distinct named volumes. Normal `make up`, `make stop`, container recreation, and `docker compose up -d --build` preserve the manual volumes. Automation can reset its own project without addressing a dev volume.

## Destructive guards

Integration cleanup is disabled unless `SMC_RUN_DATABASE_TESTS=1`. Before returning a database URL, the shared guard additionally requires:

1. `SMC_ENVIRONMENT=test`;
2. a `postgresql+psycopg` URL;
3. a database name ending in `_test`.

Real S3 tests separately require `SMC_RUN_S3_TESTS=1` and a bucket ending in `-test` or `_test`. Unsafe targets fail before `TRUNCATE`, temporary-table teardown, bucket CORS changes, or object mutation.

The only manual-development reset is:

```bash
make dev-reset CONFIRM=delete-local-dev-data
```

The reset helper re-reads `.env`, requires `local`, `smc_local`, and `smc-private-media`, then removes only the dev Compose volumes. It is never called by a test. Automation and visual resets have different project names, different confirmation values, and different targets.

## Normal commands

```bash
make up                  # persistent manual app and local inbox
make stop                # stop dev; preserve all dev data
make backend-test        # isolated PostgreSQL and Garage
make frontend-test       # frontend unit tests
make e2e                 # isolated services and ports; no reuse of port 4200
make mail-test           # verification + reset jobs through isolated Mailpit
make visual-review-up    # persistent synthetic visual-only stack
make visual-review-check # browser checks against the visual-only stack
make visual-review-down  # stop visual stack; preserve its synthetic data
```

Screenshot scripts under `artifacts/ui-review/` must target `http://127.0.0.1:24300/en`
or `http://127.0.0.1:24300/ru` after `make visual-review-up`. They must never seed through
`localhost:4200` or use the dev database/bucket.

## Local mail architecture

```text
auth transaction
  -> encrypted durable PostgreSQL email job
  -> worker
  -> application-owned EmailService
  -> local-only SMTP adapter
  -> Mailpit SMTP :1025
  -> browser inbox http://localhost:8025
```

[Mailpit v1.31.0](https://github.com/axllent/mailpit/releases/tag/v1.31.0) was the current maintained release when selected on 2026-08-26. Its [official Docker documentation](https://mailpit.axllent.org/docs/install/docker/) defines ports 1025/8025, and its [integration API](https://mailpit.axllent.org/docs/integration/) supports automated message assertions.

Mailpit is local development only. Both exposed ports bind to `127.0.0.1`. The worker requires no Brevo key in local mode. Staging/production reject `smtp` and `file`; Brevo stays behind the same adapter and remains the preferred, not final, production provider.

The file adapter remains only for deterministic low-level tests that assert encrypted-payload erasure and link shape without a network service. It is no longer the normal interactive local workflow.

## Local verification and reset flow

1. Start with `make up` and migrate if required.
2. Register at <http://localhost:4200/register>.
3. Open <http://localhost:8025> and select the verification email. EN links open under `/en/`;
   RU links open under `/ru/` on the same local application origin.
4. Click the verification link and sign in.
5. Use Forgot password; open the reset message in the same inbox and click its link.

Raw tokens are not printed to application logs. Mailpit stores only local developer messages in its dev-only volume.

## Isolation acceptance sequence

Use a synthetic marker, never owner data:

1. Record a privacy-safe dev fingerprint (counts/IDs or a dedicated synthetic marker user/item).
2. Run `make backend-test`.
3. Run `make e2e`.
4. Start/seed/check only the visual project with `make visual-review-up` and `make visual-review-check`.
5. Rebuild dev with `docker compose up -d --build`.
6. Verify the original dev fingerprint/marker and dev media references are unchanged.

Also inspect `docker volume ls`: dev, automation, and visual PostgreSQL/Garage volumes must have different Compose-project prefixes.

## Troubleshooting

- **Mail inbox is empty:** check `docker compose ps mailpit worker`, confirm `.env` uses `SMC_EMAIL_PROVIDER=smtp` and `SMC_EMAIL_SMTP_HOST=mailpit`, then inspect redacted worker status/logs. Do not print job payloads.
- **Existing `.env` still uses `file`:** update only the local provider/SMTP values from `.env.example`, then recreate the worker with `docker compose up -d --force-recreate worker mailpit`.
- **A test says “unsafe destructive test target”:** use `make backend-test`; do not bypass the guard or rename the dev database.
- **Automation port conflict:** override the documented `SMC_AUTOMATION_*_PORT` values while preserving the automation Compose project and `*_test`/`*-test` names.
- **Visual screenshots show manual data:** stop immediately. Verify the capture origin is
  `24300/en` or `24300/ru` and the API target is `28100` before seeding again.
