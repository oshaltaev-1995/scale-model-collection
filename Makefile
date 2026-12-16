AUTOMATION_COMPOSE = docker compose -f compose.automation.yaml
R1B_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R1B_REAL_CATALOGUE=1 backend uv run python scripts/r1b_guest_catalogue_fixture.py
R2B2A_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2B2A_REAL_REVIEWER=1 backend uv run python scripts/r2b2a_reviewer_fixture.py
R2B2B_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2B2B_REAL_OWNER=1 backend uv run python scripts/r2b2b_owner_fixture.py
R2B2C_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2B2C_REAL_OWNER=1 backend uv run python scripts/r2b2c_owner_fixture.py
R2C1_E2E_FIXTURE = $(R2B2C_E2E_FIXTURE)
R2D2A_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2a_merge_fixture.py:/app/scripts/r2d2a_merge_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2A_REAL_MERGE=1 backend uv run python scripts/r2d2a_merge_fixture.py
R2D2B_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2b_logo_fixture.py:/app/scripts/r2d2b_logo_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2B_REAL_LOGOS=1 backend uv run python scripts/r2d2b_logo_fixture.py
R2D2C_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2c_timeline_fixture.py:/app/scripts/r2d2c_timeline_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2C_REAL_TIMELINE=1 backend uv run python scripts/r2d2c_timeline_fixture.py
R2D2D_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2d_media_audit_fixture.py:/app/scripts/r2d2d_media_audit_fixture.py:ro -v ./artifacts:/artifacts -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2D_REAL_AUDIT=1 -e SMC_R2D2C_REAL_TIMELINE=1 -e SMC_R2D2D_EVIDENCE_DIR=/artifacts/renovation-2026/R2D2D-20261029-01 backend uv run python scripts/r2d2d_media_audit_fixture.py
R2D2D2_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2d_media_audit_fixture.py:/app/scripts/r2d2d_media_audit_fixture.py:ro -v ./artifacts:/artifacts -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2D_REAL_AUDIT=1 -e SMC_R2D2C_REAL_TIMELINE=1 -e SMC_R2D2D_EVIDENCE_DIR=/artifacts/renovation-2026/R2D2D2-20261029-01 backend uv run python scripts/r2d2d_media_audit_fixture.py
R2D2D3_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r2d2d_media_audit_fixture.py:/app/scripts/r2d2d_media_audit_fixture.py:ro -v ./artifacts:/artifacts -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R2D2D_REAL_AUDIT=1 -e SMC_R2D2C_REAL_TIMELINE=1 -e SMC_R2D2D_EVIDENCE_DIR=/artifacts/renovation-2026/R2D2D3-20261029-01 backend uv run python scripts/r2d2d_media_audit_fixture.py
R3B_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r3b_personal_image_fixture.py:/app/scripts/r3b_personal_image_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R3B_REAL_PERSONAL_IMAGE=1 backend uv run python scripts/r3b_personal_image_fixture.py
R4D_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r4d_public_exchange_fixture.py:/app/scripts/r4d_public_exchange_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R4D_REAL_EXCHANGE=1 backend uv run python scripts/r4d_public_exchange_fixture.py
R5B_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r5b_unified_saved_fixture.py:/app/scripts/r5b_unified_saved_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R5B_REAL_SAVED=1 backend uv run python scripts/r5b_unified_saved_fixture.py
R5C_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r5c_collector_directory_fixture.py:/app/scripts/r5c_collector_directory_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R5C_REAL_DIRECTORY=1 backend uv run python scripts/r5c_collector_directory_fixture.py
R5D_E2E_FIXTURE = $(AUTOMATION_COMPOSE) run --rm -v ./backend/scripts/r5d_followers_messaging_fixture.py:/app/scripts/r5d_followers_messaging_fixture.py:ro -e SMC_RUN_DATABASE_TESTS=1 -e SMC_R5D_REAL_SOCIAL=1 backend uv run python scripts/r5d_followers_messaging_fixture.py
HERMETIC_TEST_ENV = env -u SMC_PUBLIC_APP_LOCALE_PATH_EN -u SMC_PUBLIC_APP_LOCALE_PATH_RU -u SMC_SESSION_COOKIE_NAME -u SMC_CSRF_SIGNING_SECRET -u SMC_EMAIL_PROVIDER -u SMC_EMAIL_PAYLOAD_KEY -u SMC_EMAIL_SENDER_ADDRESS -u SMC_EMAIL_SENDER_NAME -u SMC_EMAIL_SMTP_HOST -u SMC_EMAIL_SMTP_PORT -u SMC_EMAIL_SMTP_TIMEOUT_SECONDS -u SMC_S3_MANAGE_BUCKET -u SMC_MESSAGING_EXCHANGE_ENABLED -u SMC_COMMUNITY_NETWORK_ENABLED
BACKEND_TEST_REPO_MOUNTS = -v ./backend:/backend:ro -v ./reference:/reference:ro -v ./artifacts:/artifacts:ro -v ./scripts:/scripts:ro -v ./infra:/infra:ro -v ./.env.production.example:/.env.production.example:ro -v ./compose.automation.yaml:/compose.automation.yaml:ro -v ./compose.postgres.contract.yaml:/compose.postgres.contract.yaml:ro -v ./compose.secrets.contract.yaml:/compose.secrets.contract.yaml:ro -v ./compose.production.yaml:/compose.production.yaml:ro -v ./compose.backup.contract.yaml:/compose.backup.contract.yaml:ro -v ./compose.backup-test.yaml:/compose.backup-test.yaml:ro
VISUAL_ENV = SMC_AUTOMATION_POSTGRES_DB=smc_visual_test SMC_AUTOMATION_S3_BUCKET=smc-visual-private-media-test SMC_AUTOMATION_POSTGRES_PORT=55433 SMC_AUTOMATION_GARAGE_PORT=23900 SMC_AUTOMATION_BACKEND_PORT=28100 SMC_AUTOMATION_MAILPIT_SMTP_PORT=21025 SMC_AUTOMATION_MAILPIT_UI_PORT=28025 SMC_AUTOMATION_PUBLIC_APP_URL=http://127.0.0.1:24300
VISUAL_COMPOSE = $(VISUAL_ENV) docker compose -p scale-model-collection-visual -f compose.automation.yaml

.PHONY: help up stop low-memory-build low-memory-dev dev-reset logs migrate worker-once automation-infra automation-build automation-migrate automation-up automation-down automation-reset backend-test backend-check mail-test frontend-test frontend-check e2e e2e-web r2b2a-real-e2e r2b2b-real-e2e r2b2c-real-e2e r2c1-real-e2e r2c2-real-e2e r2d2a-real-e2e r2d2b-real-e2e r2d2b1-real-e2e r2d2c-real-e2e r2d2c1-real-e2e r2d2c2-real-e2e r2d2d-real-e2e r2d2d2-real-e2e r2d2d3-real-e2e r3b-real-e2e r4d-real-e2e r5b-real-e2e r5c-real-e2e r5d-real-e2e visual-review-up visual-review-check visual-review-down visual-review-reset check

help:
	@echo "Manual local development:"
	@echo "  make up                         Start persistent dev app + Mailpit"
	@echo "  make low-memory-dev             Sequential EN/RU build + static frontend server"
	@echo "  make low-memory-build           Rebuild EN/RU bundles without Angular watch"
	@echo "  make stop                       Stop dev containers; preserve data"
	@echo "  make dev-reset CONFIRM=delete-local-dev-data"
	@echo "                                  DESTRUCTIVE: delete only dev DB/media/mail"
	@echo "Automation (isolated from dev data):"
	@echo "  make backend-test               Backend tests on isolated DB/media"
	@echo "  make frontend-test              Frontend unit tests"
	@echo "  make e2e                        Full historical Playwright suite on isolated ports/services"
	@echo "  make e2e-web                    Current web release on the real Catalogue fixture"
	@echo "  make r2b2a-real-e2e              Real Reviewer role/API/browser regression"
	@echo "  make r2b2b-real-e2e              Real Owner guided media publication regression"
	@echo "  make r2b2c-real-e2e              Real Owner durable Quick Publish regression"
	@echo "  make r2c1-real-e2e               Real Catalogue media queue + batch preview regression"
	@echo "  make r2c2-real-e2e               Real durable selective publication regression"
	@echo "  make r2d2a-real-e2e              Real duplicate merge + stale preview regression"
	@echo "  make r2d2b-real-e2e              Real Catalogue logo activation/recovery regression"
	@echo "  make r2d2b1-real-e2e             Corrective logo stale/interruption recovery regression"
	@echo "  make r2d2c-real-e2e              Real protected Catalogue timeline regression"
	@echo "  make r2d2c1-real-e2e             Corrected real merge timeline/navigation regression"
	@echo "  make r2d2d-real-e2e              Real bounded Catalogue media audit regression"
	@echo "  make r2d2d3-real-e2e             Final publication-scope audit acceptance regression"
	@echo "  make r3b-real-e2e                Real personal image priority + Catalogue fallback regression"
	@echo "  make r4d-real-e2e                Real public Exchange action + eligibility regression"
	@echo "  make r5b-real-e2e                Real Unified Saved workspace + source parity regression"
	@echo "  make r5c-real-e2e                Real opt-in Collector Directory regression"
	@echo "  make mail-test                   Durable verification/reset -> Mailpit"
	@echo "  make visual-review-up            Start isolated visual-review stack"
	@echo "  make visual-review-check         Playwright against visual stack"

up:
	docker compose up --build --detach

low-memory-build:
	docker compose run --build --rm --no-deps frontend npm run build:low-memory

low-memory-dev: low-memory-build
	docker compose up --build --detach --wait postgres garage mailpit backend worker
	SMC_LOCALIZED_WATCH=false docker compose up --build --detach --wait frontend

stop:
	docker compose down

dev-reset:
	python3 scripts/dev_reset.py --confirm "$(CONFIRM)"

logs:
	docker compose logs --follow

migrate:
	docker compose exec backend uv run alembic upgrade head

worker-once:
	docker compose exec worker uv run python -c "import asyncio; from scale_model_collection.config import get_settings; from scale_model_collection.database import Database; from scale_model_collection.email import build_email_service; from scale_model_collection.jobs import Worker; from scale_model_collection.storage import build_object_storage; s=get_settings(); d=Database(s.database_url.get_secret_value()); asyncio.run(Worker(d.sessions,s,build_email_service(s),build_object_storage(s)).run_once())"

automation-infra:
	$(AUTOMATION_COMPOSE) up --detach --wait postgres garage mailpit

automation-build:
	$(AUTOMATION_COMPOSE) build backend

automation-migrate: automation-infra automation-build
	$(AUTOMATION_COMPOSE) run --rm backend uv run alembic upgrade head

automation-up: automation-migrate
	$(AUTOMATION_COMPOSE) up --detach --wait backend worker

automation-down:
	$(AUTOMATION_COMPOSE) down

automation-reset:
	@test "$(CONFIRM)" = "delete-automation-data" || (echo "Refusing: rerun with CONFIRM=delete-automation-data" && exit 2)
	$(AUTOMATION_COMPOSE) down --volumes

backend-test: automation-migrate
	$(AUTOMATION_COMPOSE) stop backend worker
	$(AUTOMATION_COMPOSE) run --rm $(BACKEND_TEST_REPO_MOUNTS) -e SMC_RUN_DATABASE_TESTS=1 -e SMC_RUN_S3_TESTS=1 -e SMC_S3_PUBLIC_ENDPOINT_URL=http://garage:3900 backend $(HERMETIC_TEST_ENV) uv run pytest

backend-check: automation-migrate
	$(AUTOMATION_COMPOSE) run --rm backend uv run ruff format --check .
	$(AUTOMATION_COMPOSE) run --rm backend uv run ruff check .
	$(AUTOMATION_COMPOSE) run --rm backend uv run mypy
	$(AUTOMATION_COMPOSE) stop backend worker
	$(AUTOMATION_COMPOSE) run --rm $(BACKEND_TEST_REPO_MOUNTS) -e SMC_RUN_DATABASE_TESTS=1 -e SMC_RUN_S3_TESTS=1 -e SMC_S3_PUBLIC_ENDPOINT_URL=http://garage:3900 backend $(HERMETIC_TEST_ENV) uv run pytest

mail-test: automation-migrate
	$(AUTOMATION_COMPOSE) stop backend worker
	$(AUTOMATION_COMPOSE) run --rm -e SMC_RUN_DATABASE_TESTS=1 -e SMC_RUN_MAIL_TESTS=1 -e SMC_MAILPIT_API_URL=http://mailpit:8025 backend uv run pytest tests/integration/test_identity.py tests/integration/test_notification_email.py -k 'local_smtp_verification_and_reset_reach_mailpit or notification_email_reaches_mailpit'

frontend-test:
	npm --prefix frontend test

frontend-check:
	npm --prefix frontend ci
	npm --prefix frontend run format:check
	npm --prefix frontend run lint
	npm --prefix frontend test
	npm --prefix frontend run build

# Preserve the full historical runner; the public release uses tagged active workflows.
e2e-web: E2E_PLAYWRIGHT_ARGS = --grep @web-release
e2e-web: e2e

e2e: automation-up
	$(R1B_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R1B_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R1B_REAL_CATALOGUE=1 SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- $(E2E_PLAYWRIGHT_ARGS)

r2b2a-real-e2e: automation-up
	$(R2B2A_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2B2A_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2B2A_REAL_REVIEWER=1 SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2b2a-reviewer-real-api.spec.ts

r2b2b-real-e2e: automation-up
	$(R2B2B_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2B2B_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2B2B_REAL_OWNER=1 SMC_R2B2B_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2B2B-20261028-01/browser/real SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2b2b-owner-real-api.spec.ts

r2b2c-real-e2e: automation-up
	$(R2B2C_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2B2C_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2B2C_REAL_OWNER=1 SMC_R2B2C_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2B2C-20261028-01/browser/real SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2b2c-owner-quick-publish-real-api.spec.ts

r2c1-real-e2e: automation-up
	npm --prefix frontend run build:low-memory
	$(R2C1_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2C1_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2C1_REAL_QUEUE=1 SMC_R2C1_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2C1-20261028-01/browser/real SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2c1-media-review-queue-real-api.spec.ts

r2c2-real-e2e: automation-up
	npm --prefix frontend run build:low-memory
	$(R2C1_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2C1_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2C2_REAL_BATCH=1 SMC_R2C2_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2C2-20261028-01/browser/real SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2c2-selective-batch-publication-real-api.spec.ts

r2d2a-real-e2e: automation-up
	npm --prefix frontend run build:low-memory
	$(R2D2A_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2A_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		SMC_R2D2A_REAL_MERGE=1 SMC_R2D2A_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2A-20261028-01/browser/real SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2a-duplicate-merge-real-api.spec.ts; \
		$(R2D2A_E2E_FIXTURE) verify

r2d2b-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2B_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2B_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2B-20261028-01/metadata; \
		SMC_R2D2B_REAL_LOGOS=1 SMC_R2D2B_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2B-20261028-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2B-20261028-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2b-logo-administration-real-api.spec.ts --reporter=line,json; \
		$(R2D2B_E2E_FIXTURE) verify

r2d2b1-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2B_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2B_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2B1-20261028-01/metadata; \
		SMC_R2D2B_REAL_LOGOS=1 SMC_R2D2B_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2B1-20261028-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2B1-20261028-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2b-logo-administration-real-api.spec.ts --reporter=line,json; \
		$(R2D2B_E2E_FIXTURE) verify

r2d2c-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2C_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2C_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2C-20261029-01/metadata; \
		SMC_R2D2C_REAL_TIMELINE=1 SMC_R2D2C_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2C-20261029-01/browser/timeline PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2C-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2c-catalogue-timeline-real-api.spec.ts --reporter=line,json; \
		$(R2D2C_E2E_FIXTURE) verify

r2d2c1-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2C_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2C_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2C1-20261029-01/metadata; \
		SMC_R2D2C_REAL_TIMELINE=1 SMC_R2D2C1_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2C1-20261029-01/browser/timeline PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2C1-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2c-catalogue-timeline-real-api.spec.ts --reporter=line,json; \
		$(R2D2C_E2E_FIXTURE) verify

r2d2c2-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2C_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2C_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2C2-20261029-01/metadata; \
		SMC_R2D2C_REAL_TIMELINE=1 SMC_R2D2C2_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2C2-20261029-01/browser/timeline PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2C2-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2c-catalogue-timeline-real-api.spec.ts --reporter=line,json; \
		$(R2D2C_E2E_FIXTURE) verify

r2d2d-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2D_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2D_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2D-20261029-01/metadata; \
		$(R2D2D_E2E_FIXTURE) performance; \
		SMC_R2D2D_REAL_AUDIT=1 SMC_R2D2D_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2D-20261029-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2D-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2d-media-audit-real-api.spec.ts --reporter=line,json; \
		$(R2D2D_E2E_FIXTURE) verify

r2d2d2-real-e2e: automation-up
	npm --prefix frontend run build
	$(R2D2D2_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2D2_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2D2-20261029-01/metadata; \
		$(R2D2D2_E2E_FIXTURE) performance; \
		SMC_R2D2D_REAL_AUDIT=1 SMC_R2D2D_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2D2-20261029-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2D2-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2d-media-audit-real-api.spec.ts --reporter=line,json; \
		$(R2D2D2_E2E_FIXTURE) verify

r2d2d3-real-e2e: automation-up
	$(R2D2D3_E2E_FIXTURE) seed
	@set -eu; \
		cleanup() { $(R2D2D3_E2E_FIXTURE) cleanup; }; \
		trap cleanup EXIT HUP INT TERM; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R2D2D3-20261029-01/metadata; \
		$(R2D2D3_E2E_FIXTURE) performance; \
		SMC_R2D2D_REAL_AUDIT=1 SMC_R2D2D_CAPTURE_SCREENSHOTS=0 SMC_R2D2D_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R2D2D3-20261029-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R2D2D3-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r2d2d-media-audit-real-api.spec.ts --reporter=line,json; \
		$(R2D2D3_E2E_FIXTURE) verify

r3b-real-e2e: automation-up
	npm --prefix frontend run build
	@set -eu; \
		cleanup() { status=$$?; trap - EXIT HUP INT TERM; if ! $(R3B_E2E_FIXTURE) cleanup; then echo "R3B fixture cleanup failed" >&2; status=1; fi; exit $$status; }; \
		trap cleanup EXIT HUP INT TERM; \
		$(R3B_E2E_FIXTURE) seed; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R3B1-20261029-01/metadata; \
		SMC_R3B_REAL_PERSONAL_IMAGE=1 SMC_R3B_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R3B1-20261029-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R3B1-20261029-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r3b-personal-image-priority-real-api.spec.ts --reporter=line,json; \
		$(R3B_E2E_FIXTURE) verify

r4d-real-e2e: automation-up
	npm --prefix frontend run build
	@set -eu; \
		cleanup() { status=$$?; trap - EXIT HUP INT TERM; if ! $(R4D_E2E_FIXTURE) cleanup; then echo "R4D fixture cleanup failed" >&2; status=1; fi; exit $$status; }; \
		trap cleanup EXIT HUP INT TERM; \
		$(R4D_E2E_FIXTURE) seed; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R4D-20261031-01/metadata; \
		SMC_R4D_REAL_EXCHANGE=1 SMC_R4D_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R4D-20261031-01/browser/final PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R4D-20261031-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r4d-public-exchange-action-real-api.spec.ts --reporter=line,json; \
		$(R4D_E2E_FIXTURE) verify

r5b-real-e2e: automation-up
	npm --prefix frontend run build
	@set -eu; \
		cleanup() { status=$$?; trap - EXIT HUP INT TERM; if ! $(R5B_E2E_FIXTURE) cleanup; then echo "R5B fixture cleanup failed" >&2; status=1; fi; exit $$status; }; \
		trap cleanup EXIT HUP INT TERM; \
		$(R5B_E2E_FIXTURE) seed; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R5B-20261031-01/metadata; \
		SMC_R5B_REAL_SAVED=1 SMC_R5B_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R5B-20261031-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R5B-20261031-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r5b-unified-saved-real-api.spec.ts --reporter=line,json; \
		$(R5B_E2E_FIXTURE) verify

r5c-real-e2e: automation-up
	npm --prefix frontend run build
	@set -eu; \
		cleanup() { status=$$?; trap - EXIT HUP INT TERM; if ! $(R5C_E2E_FIXTURE) cleanup; then echo "R5C fixture cleanup failed" >&2; status=1; fi; exit $$status; }; \
		trap cleanup EXIT HUP INT TERM; \
		$(R5C_E2E_FIXTURE) seed; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R5C-20261031-01/metadata; \
		SMC_R5C_REAL_DIRECTORY=1 SMC_R5C_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R5C-20261031-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R5C-20261031-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r5c-collector-directory-real-api.spec.ts --reporter=line,json; \
		$(R5C_E2E_FIXTURE) verify

r5d-real-e2e: automation-up
	npm --prefix frontend run build
	@set -eu; \
		cleanup() { status=$$?; trap - EXIT HUP INT TERM; if ! $(R5D_E2E_FIXTURE) cleanup; then echo "R5D fixture cleanup failed" >&2; status=1; fi; exit $$status; }; \
		trap cleanup EXIT HUP INT TERM; \
		$(R5D_E2E_FIXTURE) seed; \
		mkdir -p $(CURDIR)/artifacts/renovation-2026/R5D-20261031-01/metadata; \
		SMC_R5D_REAL_SOCIAL=1 SMC_R5D_EVIDENCE_DIR=$(CURDIR)/artifacts/renovation-2026/R5D-20261031-01/browser/real PLAYWRIGHT_JSON_OUTPUT_FILE=$(CURDIR)/artifacts/renovation-2026/R5D-20261031-01/metadata/playwright-results.json SMC_E2E_ORIGIN=http://127.0.0.1:14300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:14300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:18100 npm --prefix frontend run test:e2e -- e2e/r5d-followers-messaging-real-api.spec.ts --reporter=line,json; \
		$(R5D_E2E_FIXTURE) verify

visual-review-up:
	$(VISUAL_COMPOSE) up --detach --wait postgres garage mailpit
	$(VISUAL_COMPOSE) build backend
	$(VISUAL_COMPOSE) run --rm backend uv run alembic upgrade head
	$(VISUAL_COMPOSE) up --detach --wait backend worker

visual-review-check: visual-review-up
	SMC_E2E_ORIGIN=http://127.0.0.1:24300/en SMC_E2E_RU_ORIGIN=http://127.0.0.1:24300/ru SMC_E2E_BACKEND_PROXY_TARGET=http://127.0.0.1:28100 npm --prefix frontend run test:e2e

visual-review-down:
	$(VISUAL_COMPOSE) down

visual-review-reset:
	@test "$(CONFIRM)" = "delete-visual-data" || (echo "Refusing: rerun with CONFIRM=delete-visual-data" && exit 2)
	$(VISUAL_COMPOSE) down --volumes

check: backend-check frontend-check
