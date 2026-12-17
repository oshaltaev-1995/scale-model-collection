# Scale Model Collection

> **Digitize your collection.**

A responsive RU/EN web application for collectors of scale transport models. The repository is a modular monolith with an Angular frontend, FastAPI backend, and PostgreSQL database.

## OMA VERSTAS project handoff

Open the [public catalogue](https://omaverstas.com/en/catalogue), choose a manufacturer or series,
and open a model to see its illustration and details. A signed-in visitor can save models to
Favourites. The language switch is in the header.

This repository contains the complete application. To run it locally, follow [Quick start with Docker](#quick-start-with-docker).
The public website reflects the deployed version.

- **Mila Shaltaeva** designed the interface in Figma and contributed HTML, SCSS and visual review.
  [Figma design](https://www.figma.com/design/cgS6fD0GW6z9ld7Rc9auFH/OMA-VERSTAS) ·
  [Mila’s commits](https://github.com/oshaltaev-1995/scale-model-collection/commits/main/?author=mila-1995) ·
  [Course UI snapshot](https://github.com/mila-1995/lut-web-programming-1/tree/1d5deee91ba8aad40197ce210a47409b71776472/oma-verstas-ui)
- **Oleg Shaltaev** led application development, catalogue data, integration and release.
  [Oleg’s commits](https://github.com/oshaltaev-1995/scale-model-collection/commits/main/?author=oshaltaev-1995)

## Status

The legacy MVP foundation (Phases 0–7) and Platform Phase 2 Collection Core (P2.1–P2.14) are
complete. The private application now includes tenant-safe multi-Collection management,
history-preserving physical Item records, private media, personal Tags, XLSX and CSV import,
portable export `1.2`, personal Analytics, synchronized RU/EN localization, and a verified
responsive/accessibility baseline. Platform P3.1 adds the global Catalogue foundation and P3.2
adds reviewed ingestion, six initial factual source adapters, and repeatable operator population;
matching/suggestions, public/social, and production-infrastructure work remain later packages.

See the [Platform Master Roadmap](docs/PLATFORM_MASTER_ROADMAP.md) — the canonical
forward-looking product roadmap. Phase records remain the historical implementation record.

## Quick start with Docker

Prerequisites: Docker with Compose and `make`.

```bash
cp .env.example .env
make up
```

Then open:

- application (locale chooser): <http://localhost:4200>
- English: <http://localhost:4200/en/>
- Russian: <http://localhost:4200/ru/>
- local transactional-mail inbox: <http://localhost:8025>

The API endpoints are:

- liveness: <http://localhost:8000/health/live>
- readiness (includes PostgreSQL): <http://localhost:8000/health/ready>

Useful commands:

```bash
make logs       # follow all service logs
make migrate    # upgrade the local database to Alembic head
make worker-once # process one due durable job for diagnostics
make stop       # stop containers and preserve data
make dev-reset CONFIRM=delete-local-dev-data # explicit destructive local reset
```

P3.2 Catalogue ingestion/review is an internal host/process operation. Run
`docker compose exec backend uv run smc-catalogue --help` for the JSON CLI, then use its source,
ingestion, batch, record, approve/reject/ignore, and apply commands with an explicit `--operator`
reference on every mutation. `source-bootstrap`, `batch-summary`, and
`bulk-approve-clean-creates` provide the repeatable initial-source workflow; bulk approval requires
an explicit `--yes`, and apply remains per record. This is not a collector-facing admin API. See
[`docs/PLATFORM_P3_2A_CATALOGUE_INGESTION_FOUNDATION.md`](docs/PLATFORM_P3_2A_CATALOGUE_INGESTION_FOUNDATION.md)
and [`docs/PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md`](docs/PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md).

`dev-reset` is the only normal command that deletes manual-development PostgreSQL, Garage, and Mailpit volumes. It validates `.env` and requires the exact confirmation value. Normal startup, rebuilds, tests, E2E, and visual review do not reset manual data.

The Compose network is private, and its PostgreSQL, Garage S3, Mailpit SMTP/UI, API, and frontend ports bind only to host loopback. The checked-in credentials are conspicuous local placeholders; use independently managed secrets for any non-local environment. Garage and Mailpit are local/CI development tools, not selected production providers.

Registration and password-reset jobs are sent by the worker through the provider-neutral SMTP adapter to Mailpit. Open the inbox and click the verification/reset link; terminal JSON extraction is not part of the normal local workflow. The file adapter remains available only for specialised automated tests. Staging/production reject both local adapters.

## Host development and checks

Pinned baseline tools are Python 3.14.7 with uv 0.12.24, Node.js 24.19.0 LTS with npm 11.17.0, and PostgreSQL 18.6. Dependency lockfiles are committed.

Backend formatting/type checks may run on the host, but destructive integration tests must use the isolated automation stack:

```bash
uv sync --directory backend --locked
uv run --directory backend ruff format --check .
uv run --directory backend ruff check .
uv run --directory backend mypy
make backend-test
```

The integration-test guard requires all three conditions before broad cleanup: `SMC_RUN_DATABASE_TESTS=1`, `SMC_ENVIRONMENT=test`, and a database name ending in `_test`. Real S3 tests additionally require `SMC_RUN_S3_TESTS=1` and a bucket ending in `-test`/`_test`. `make backend-test` supplies these only inside `compose.automation.yaml`.

Frontend:

```bash
npm --prefix frontend ci
npm --prefix frontend run format:check
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run i18n:check
npm --prefix frontend run build
npx --prefix frontend playwright install chromium
make e2e
```

For host-side frontend development, `npm --prefix frontend start` builds both locale trees in
watch mode, serves `/en/` and `/ru/` on port 4200, and proxies `/api` and `/health` to
`http://localhost:8000`. Compose overrides the proxy target with the internal backend service
name. On an 8 GB Mac or another memory-constrained Docker host, use `make low-memory-dev` to
build the EN and RU bundles sequentially and serve the completed bundles without Angular watch;
rerun `make low-memory-build` after frontend changes. The locale chooser at `/` prefers an authenticated account preference, then the
`smc-locale` cookie, then the browser language, with EN as the final fallback. Playwright uses the same
locale paths on its dedicated loopback origin `http://127.0.0.1:14300`, never reuses the manual
app on `4200`, and points unmocked API requests at the isolated automation backend on `18100`.
The normal Playwright gate also includes a bounded `@axe-core/playwright` smoke for serious and
critical findings on the principal Collection Core surfaces; it supplements, rather than replaces,
keyboard, responsive, and manual accessibility review.

Isolation-focused commands:

```bash
make backend-test        # disposable test DB + test Garage project
make frontend-test       # frontend unit tests
make e2e                 # isolated backend/media + Playwright ports
make mail-test           # durable verification/reset jobs through isolated Mailpit
make visual-review-up    # separate visual DB/media project
make visual-review-check # browser checks against the visual project
```

See [`docs/LOCAL_DEV_ISOLATION_MAIL.md`](docs/LOCAL_DEV_ISOLATION_MAIL.md) for resource identities, safety guards, visual-review rules, and troubleshooting.

Alembic:

```bash
docker compose exec backend uv run alembic current
docker compose exec backend uv run alembic upgrade head
```

Phase 0 deliberately had no schema revision. See [`docs/PHASE0_FOUNDATION.md`](docs/PHASE0_FOUNDATION.md) for its design and validation details.
Phase 1 migration `20260822_0001` creates only identity, onboarding collection, session,
token, audit, rate-limit, and background-job tables. The local `worker` sends verification/reset
messages through SMTP to the browser inbox at <http://localhost:8025>; it never logs raw links.
See [`docs/PHASE1_IDENTITY.md`](docs/PHASE1_IDENTITY.md).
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
The collector-facing UX package migration `20260827_0008` adds only export output-kind and locale
metadata so the existing durable export job can produce either the complete portable backup or a
readable EN/RU workbook. See
[`docs/PRODUCT_UX_SIMPLIFICATION.md`](docs/PRODUCT_UX_SIMPLIFICATION.md).
Platform P2.1 migration `20260828_0009` completes the reconciled Collection-domain constraints.
Platform P2.3a migration `20260828_0010` preserves fulfilled Wishlist provenance through final item
purge and database-enforces the existing historical-date and Acquisition/Packaging currency
shapes. See [`docs/PLATFORM_P2_3A_ITEM_PERSISTENCE.md`](docs/PLATFORM_P2_3A_ITEM_PERSISTENCE.md).
Platform P2.3b migration `20260828_0011` converts packaging to multi-row, voidable historical
events with orthogonal presence/kind/condition and adds the `disposed`/`other` disposition
taxonomy. See
[`docs/PLATFORM_P2_3B_HISTORICAL_SEMANTICS.md`](docs/PLATFORM_P2_3B_HISTORICAL_SEMANTICS.md).
Platform P2.9 migration `20260829_0012` adds private user-owned Tags and owner-safe many-to-many
Item assignments. See
[`docs/PLATFORM_P2_9_PRIVATE_USER_TAGS.md`](docs/PLATFORM_P2_9_PRIVATE_USER_TAGS.md).
Platform P3.1 migration `20260831_0014` adds the normalized global Catalogue and optional personal
Item reference. Platform P3.2a migration `20260831_0015` additively adds Source, Batch, SourceRecord,
and item-level SourceLink provenance without importing real datasets or changing canonical fields.
Platform P3.2c migration `20260901_0016` additively adds Saratov factory Variants, many-to-many
article assignments, historical price evidence, and production/manufacturer history. See
[`docs/PLATFORM_P3_2C_SARATOV_CATALOGUE.md`](docs/PLATFORM_P3_2C_SARATOV_CATALOGUE.md).

## Repository map

- `backend/` — FastAPI application, typed settings, SQLAlchemy/Alembic, and tests
- `frontend/` — Angular shell, native EN/RU localization, and tests
- `infra/docker/` — development container definitions
- `scripts/` — small repository checks
- `.github/workflows/` — pull-request and main-branch CI
- `docs/` — product, domain, architecture, security, deployment, and delivery sources of truth

Start documentation review with:

- [`docs/PLATFORM_MASTER_ROADMAP.md`](docs/PLATFORM_MASTER_ROADMAP.md) — canonical forward-looking product roadmap
- [`docs/PLATFORM_P3_2A_CATALOGUE_INGESTION_FOUNDATION.md`](docs/PLATFORM_P3_2A_CATALOGUE_INGESTION_FOUNDATION.md)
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
- [`docs/PRODUCT_UX_SIMPLIFICATION.md`](docs/PRODUCT_UX_SIMPLIFICATION.md)
- [`docs/COLLECTOR_CABINET_VISUAL_SYSTEM.md`](docs/COLLECTOR_CABINET_VISUAL_SYSTEM.md)
- [`docs/LOCAL_DEV_ISOLATION_MAIL.md`](docs/LOCAL_DEV_ISOLATION_MAIL.md)
- [`AGENTS.md`](AGENTS.md)

## Scope boundaries

MVP remains a modular monolith. AI, global catalogue implementation, billing, marketplace, community/social features, microservices, Kubernetes, Redis, and RabbitMQ are outside the MVP. The final commercial brand and `.com` domain remain open.
