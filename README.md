# OMA VERSTAS

**A digital catalogue for collectors of Soviet automobile scale models.**

OMA VERSTAS brings scattered information about scale models, manufacturers, series and variations into a structured, bilingual catalogue. The project combines catalogue research, consistent model illustrations and a familiar, responsive browsing experience.

[Explore the catalogue](https://omaverstas.com/en/catalogue) · [Russian version](https://omaverstas.com/ru/catalogue) · [Figma design](https://www.figma.com/design/cgS6fD0GW6z9ld7Rc9auFH/OMA-VERSTAS) · [Project board](https://github.com/users/oshaltaev-1995/projects/1)

## Product scope

The current MVP focuses on the public catalogue and personal favourites:

- Browse manufacturers, series and individual models without an account.
- Explore model details and catalogue illustrations.
- Find models through search.
- Register, sign in and manage personal favourites.
- Use the interface in English or Russian on desktop and mobile.

The repository also contains earlier platform work on personal collections, item history, media, import/export and analytics. These modules are not part of the current public MVP scope. Community features, public profiles and commerce are also outside this release scope.

The deployed website reflects the published version; repository features and planned MVP acceptance criteria should not be interpreted as proof that every feature is live.

## Catalogue and illustrations

Catalogue data is researched and organised by manufacturer, series and model. Uncertain historical information should remain distinguishable from confirmed facts. The illustration workflow uses model-specific visual references and a consistent image contract. Generated illustrations are visual aids, not independent historical evidence.

## Technology

| Layer | Technology |
| --- | --- |
| Frontend | Angular, TypeScript, HTML, SCSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Media | S3-compatible object storage |
| Local development | Docker Compose, Garage, Mailpit |
| Testing and automation | GitHub Actions, backend and frontend tests, Playwright |
| Deployment | Selectel; transactional email via Mailganer is part of the MVP plan |

The application follows a modular monolith architecture with separate frontend, backend and durable background jobs.

## OMA VERSTAS project handoff

The [public catalogue](https://omaverstas.com/en/catalogue) is the starting point for reviewing the product. For local setup, see [Quick start with Docker](#quick-start-with-docker).

### Contributors

- **Mila Shaltaeva** — UX/UI design, sitemap, user flows, Figma, HTML/SCSS contributions, responsive and accessibility review, and documentation. [Figma](https://www.figma.com/design/cgS6fD0GW6z9ld7Rc9auFH/OMA-VERSTAS) · [Commits](https://github.com/oshaltaev-1995/scale-model-collection/commits/main/?author=mila-1995) · [Course UI snapshot](https://github.com/mila-1995/lut-web-programming-1/tree/1d5deee91ba8aad40197ce210a47409b71776472/oma-verstas-ui)
- **Oleg Shaltaev** — application development, Angular integration, API, database, catalogue datasets, image factory, CI and deployment. [Commits](https://github.com/oshaltaev-1995/scale-model-collection/commits/main/?author=oshaltaev-1995)

### Planning and progress

The Project Plan (Projektisuunnitelma) and Product Backlog define the overall MVP scope and acceptance criteria. The [UX/UI & Frontend board](https://github.com/users/oshaltaev-1995/projects/1) primarily tracks Mila's contribution; its issues do not represent every task in the overall backlog.

Historical platform design and implementation records remain available in the repository documentation. The [Platform Master Roadmap](docs/PLATFORM_MASTER_ROADMAP.md) describes the earlier broader platform direction and should be read in the context of the current catalogue-first MVP.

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

Historical README and migration overview: [Legacy platform documentation](docs/README_LEGACY_PLATFORM.md).
