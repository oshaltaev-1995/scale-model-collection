# Phase 0 Foundation Record

## Status

Implemented on 2026-08-22 as infrastructure and application scaffolding only. This record makes Phase 0 choices discoverable without changing approved product or domain policy.

## Selected baseline

| Area | Selected version |
|---|---:|
| Python | 3.14.7 |
| uv | 0.12.24 |
| FastAPI | 0.141.1 |
| SQLAlchemy | 2.0.52 |
| Alembic | 1.19.1 |
| psycopg | 3.3.4 |
| PostgreSQL | 18.6 |
| Node.js | 24.19.0 LTS |
| npm | 11.17.0 |
| Angular framework | 22.1.3 |
| Angular CLI/build | 22.1.5 |
| TypeScript | 6.0.3 |
| Vitest | 4.1.11 |
| Playwright | 1.62.1 |

The lockfiles, container base-image tags, and CI runtime inputs record these choices. Angular 22's supported Node range includes Node 24.19.0; Node 24 was selected over the non-LTS current line. SQLAlchemy 2.0 was selected because 2.1 remained a beta line at selection time.

## Structure and boundaries

- `backend/src/scale_model_collection/` contains the FastAPI factory, typed settings, database lifecycle, health routes, safe structured logging, correlation IDs, and the reusable owner-scope query primitive.
- `backend/tests/unit/` isolates application contracts; `backend/tests/integration/` uses real PostgreSQL and contains the mandatory two-owner positive/cross-owner API regression pattern.
- `frontend/src/app/` contains only the responsive smoke shell and health-client boundary.
- Angular's built-in localization produces English and Russian bundles from stable source messages. No business-state translations exist yet.
- `compose.yaml` initially ran `frontend`, `backend`, and `postgres` on a private Docker network with persistent database data. Phase 1 adds the separately approved auth-email worker and queue boundary.
- `.github/workflows/ci.yml` reproduces formatting, lint, type, unit, integration, migration, localized production-build, responsive EN/RU browser-smoke, dependency-audit, link, Compose, and container-build checks.

No application user, session, collection, item, business table, provider integration, job, or product screen is part of this phase.

## Configuration strategy

Backend settings use the `SMC_` environment prefix and explicitly distinguish `local`, `test`, `staging`, and `production`. A PostgreSQL/psycopg database URL is mandatory. Staging/production reject debug mode, non-HTTPS public URLs, and the documented placeholder password; production also rejects loopback database hosts. Validation errors hide input values.

Phase 1-approved session/CSRF values and future provider-neutral S3/email settings are typed boundaries only. They do not implement auth, CSRF, storage, or email behavior. Secrets belong in environment/secret-management facilities; `.env` is ignored.

## Health and future worker contract

- `GET /health/live` proves only that the API process can answer.
- `GET /health/ready` checks the PostgreSQL connection and returns a non-sensitive 503 response when unavailable.
- The Phase 1 worker is a separate process built from the backend codebase and PostgreSQL queue infrastructure because verification and password reset require durable email delivery. Bounded heartbeat publication, stale-heartbeat detection, and queue-age/dead-job monitoring remain mandatory Phase 8 private-beta readiness work; API liveness must not be treated as worker readiness.

## Tests and tenant-isolation pattern

Unit tests inject a controlled database boundary so liveness and error behavior remain deterministic. Integration tests require real PostgreSQL in CI and exercise connectivity plus owner-scoped retrieval with two synthetic owners. The cross-owner request returns 404, establishing the pattern future private-resource repositories and APIs must repeat.

The Playwright smoke suite uses a representative phone profile and serves both Angular locale
trees through one isolated same-origin gateway under `/en` and `/ru`. It checks translated
content, document locale, locale-route behaviour, and horizontal viewport fit.

## Database and migrations

Alembic imports the same typed database URL as the API and discovers future SQLAlchemy metadata through the shared declarative base. `current` and `upgrade head` are valid against an empty database. There is no artificial baseline migration: Phase 1 must add the first reviewed business revision and its downgrade/recovery notes.

## Local operation

Copy `.env.example` to `.env`, then use `make up`, `make logs`, `make migrate`, and `make stop`. Manual-development PostgreSQL and Garage volumes are persistent and separate from the automation and visual-review projects. `make dev-reset CONFIRM=delete-local-dev-data` is the guarded, explicitly destructive local reset. Host ports bind to `127.0.0.1`; production database exposure remains prohibited. See [`LOCAL_DEV_ISOLATION_MAIL.md`](LOCAL_DEV_ISOLATION_MAIL.md).

## Production measurement plan

Before choosing shared versus dedicated VDSina compute, capture the actual candidate VPS CPU model/steal, usable RAM/swap behavior, storage latency/IOPS, filesystem capacity, and network throughput/latency. Run repeatable representative measurements for:

1. Argon2id latency and concurrent memory pressure using the approved profile;
2. PostgreSQL connection/concurrency, representative tenant-scoped queries, migrations, and backup/restore throughput;
3. image decode/re-encode memory, time, and failure behavior at approved size/pixel limits;
4. PostgreSQL queue claim/lease/retry throughput after the queue exists;
5. encrypted off-server backup duration and an isolated restore against the internal RPO/RTO targets;
6. combined API/worker load with operating-system and database headroom.

Record commands, dataset shape, concurrency, p50/p95/p99 latency, peak memory, disk growth, errors, and date. Do not use Phase 0 smoke traffic to decide production topology.

## Deliberately deferred

At Phase 0 completion, authentication, CSRF, persistence/domain models, migrations, collection features, media, external providers, worker/queue, import/export, analytics, admin operations, deployment, and all explicitly non-MVP capabilities were deferred. Phase 1 was subsequently approved and added only its identity persistence plus the minimum auth-email queue/worker boundary; the remaining capabilities stay deferred to their documented phases.
