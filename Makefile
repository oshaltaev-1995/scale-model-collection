.PHONY: up stop reset-local logs migrate worker-once backend-check frontend-check check

up:
	docker compose up --build --detach

stop:
	docker compose down

reset-local:
	@echo "Deleting local containers, PostgreSQL data, and private Garage media"
	docker compose down --volumes

logs:
	docker compose logs --follow

migrate:
	docker compose exec backend uv run alembic upgrade head

worker-once:
	docker compose exec worker uv run python -c "import asyncio; from scale_model_collection.config import get_settings; from scale_model_collection.database import Database; from scale_model_collection.email import build_email_service; from scale_model_collection.jobs import Worker; from scale_model_collection.storage import build_object_storage; s=get_settings(); d=Database(s.database_url.get_secret_value()); asyncio.run(Worker(d.sessions,s,build_email_service(s),build_object_storage(s)).run_once())"

backend-check:
	uv sync --directory backend --locked
	uv run --directory backend ruff format --check .
	uv run --directory backend ruff check .
	uv run --directory backend mypy
	uv run --directory backend pytest

frontend-check:
	npm --prefix frontend ci
	npm --prefix frontend run format:check
	npm --prefix frontend run lint
	npm --prefix frontend test
	npm --prefix frontend run build

check: backend-check frontend-check
