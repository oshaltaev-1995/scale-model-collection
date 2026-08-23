# Scale Model Collection

> **Digitize your collection.**

A responsive RU/EN web application for collectors of scale transport models. The repository is a modular monolith with an Angular frontend, FastAPI backend, and PostgreSQL database.

## Status

Phases 0–7 are implemented. The application includes identity, tenant-safe collections/items, historical lifecycle and corrections, archive-first recoverable deletion, provider-neutral private photos, a separate Wishlist, safe XLSX import, portable ZIP export, and canonical tenant-scoped analytics. Phase 7 adds collection/state, acquisition, disposition, composition, Wishlist, and current/trending valuation views with strict historical-date semantics and currency-separated money. It also hardens responsive navigation/item states and validates bounded queries at 10,000 synthetic items. The final production S3 provider remains open.

## Quick start with Docker

Prerequisites: Docker with Compose and `make`.

```bash
cp .env.example .env
make up
```

Then open <http://localhost:4200>. The API endpoints are:

- liveness: <http://localhost:8000/health/live>
- readiness (includes PostgreSQL): <http://localhost:8000/health/ready>

Useful commands:

```bash
make logs       # follow all service logs
make migrate    # upgrade the local database to Alembic head
make worker-once # process one due durable job for diagnostics
make stop       # stop containers and preserve data
make reset-local # delete containers plus local PostgreSQL and Garage volumes
```

`reset-local` permanently removes local development database data and private local media objects. It does not remove source files.

The Compose network is private, and its PostgreSQL, Garage S3, API, and frontend ports bind only to host loopback. The checked-in credentials are conspicuous local placeholders; use independently managed secrets for any non-local environment. Garage is only the maintained local/CI S3-compatible validation target, not the selected production provider.

## Host development and checks

Pinned baseline tools are Python 3.14.7 with uv 0.12.5, Node.js 24.19.0 LTS with npm 11.17.0, and PostgreSQL 18.6. Dependency lockfiles are committed.

Backend:

```bash
uv sync --directory backend --locked
uv run --directory backend ruff format --check .
uv run --directory backend ruff check .
uv run --directory backend mypy
uv run --directory backend pytest
```

Database integration tests run automatically in CI. To require them locally, point to a disposable PostgreSQL database and set `SMC_RUN_DATABASE_TESTS=1`; the suite fails instead of silently skipping when that flag is set without a URL.

Frontend:

```bash
npm --prefix frontend ci
npm --prefix frontend run format:check
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
npx --prefix frontend playwright install chromium
npm --prefix frontend run test:e2e
```

For host-side frontend development, `npm --prefix frontend start` proxies `/api` and `/health` to `http://localhost:8000`. Compose overrides the proxy target with the internal backend service name.

Alembic:

```bash
docker compose exec backend uv run alembic current
docker compose exec backend uv run alembic upgrade head
```

Phase 0 deliberately had no schema revision. See [`docs/PHASE0_FOUNDATION.md`](docs/PHASE0_FOUNDATION.md) for its design and validation details.
Phase 1 migration `20260822_0001` creates only identity, onboarding collection, session,
token, audit, rate-limit, and background-job tables. The `worker` Compose service writes
local fake-email previews to `/tmp/smc-dev-emails` inside its container; it never logs raw
verification/reset links. See [`docs/PHASE1_IDENTITY.md`](docs/PHASE1_IDENTITY.md).
Phase 2 migration `20260823_0002` adds multiple-collection metadata and the personal-item
aggregate without history, archive, media, or catalogue persistence. See
[`docs/PHASE2_COLLECTIONS_ITEMS.md`](docs/PHASE2_COLLECTIONS_ITEMS.md).
Phase 3 migration `20260823_0003` adds valuations, dispositions, custom events, archive/delete
state, and the purge-job boundary without media or any later-phase persistence. See
[`docs/PHASE3_HISTORY_LIFECYCLE.md`](docs/PHASE3_HISTORY_LIFECYCLE.md).
Phase 4 migration `20260823_0004` adds private item media and derivative metadata. It uses
the existing PostgreSQL durable worker for quarantine processing, expiry, photo cleanup, and
item-purge integration. See [`docs/PHASE4_PRIVATE_MEDIA.md`](docs/PHASE4_PRIVATE_MEDIA.md).
Phase 5 migration `20260823_0005` adds the separate user-scoped Wishlist aggregate and
one-result fulfilment provenance. It adds daily home/personal search without analytics
aggregates or later-phase persistence. See
[`docs/PHASE5_DAILY_USE_WISHLIST.md`](docs/PHASE5_DAILY_USE_WISHLIST.md).
Phase 6 migration `20260823_0006` adds owner-scoped import jobs/frozen preview rows and export
jobs. Import/export execution reuses the fenced PostgreSQL worker and private object-storage
adapter; no broker or public object URL is introduced. See
[`docs/PHASE6_IMPORT_EXPORT.md`](docs/PHASE6_IMPORT_EXPORT.md).
Phase 7 migration `20260823_0007` adds only owner/date/state indexes justified by canonical
analytics query review. It adds no aggregate tables or cached analytics persistence. See
[`docs/PHASE7_ANALYTICS_HARDENING.md`](docs/PHASE7_ANALYTICS_HARDENING.md).

## Repository map

- `backend/` — FastAPI application, typed settings, SQLAlchemy/Alembic, and tests
- `frontend/` — Angular shell, native EN/RU localization, and tests
- `infra/docker/` — development container definitions
- `scripts/` — small repository checks
- `.github/workflows/` — pull-request and main-branch CI
- `docs/` — product, domain, architecture, security, deployment, and delivery sources of truth

Start documentation review with:

- [`docs/PRODUCT.md`](docs/PRODUCT.md)
- [`docs/DOMAIN_MODEL.md`](docs/DOMAIN_MODEL.md)
- [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/SECURITY.md`](docs/SECURITY.md)
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md)
- [`docs/TECHNICAL_DECISIONS_RESEARCH.md`](docs/TECHNICAL_DECISIONS_RESEARCH.md)
- [`docs/DATASET_OBSERVATIONS.md`](docs/DATASET_OBSERVATIONS.md)
- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
- [`docs/PHASE0_FOUNDATION.md`](docs/PHASE0_FOUNDATION.md)
- [`docs/PHASE1_IDENTITY.md`](docs/PHASE1_IDENTITY.md)
- [`docs/PHASE2_COLLECTIONS_ITEMS.md`](docs/PHASE2_COLLECTIONS_ITEMS.md)
- [`docs/PHASE3_HISTORY_LIFECYCLE.md`](docs/PHASE3_HISTORY_LIFECYCLE.md)
- [`docs/PHASE4_PRIVATE_MEDIA.md`](docs/PHASE4_PRIVATE_MEDIA.md)
- [`docs/PHASE5_DAILY_USE_WISHLIST.md`](docs/PHASE5_DAILY_USE_WISHLIST.md)
- [`docs/PHASE6_IMPORT_EXPORT.md`](docs/PHASE6_IMPORT_EXPORT.md)
- [`AGENTS.md`](AGENTS.md)

## Scope boundaries

MVP remains a modular monolith. AI, global catalogue implementation, billing, marketplace, community/social features, microservices, Kubernetes, Redis, and RabbitMQ are outside the MVP. The final commercial brand and `.com` domain remain open.
