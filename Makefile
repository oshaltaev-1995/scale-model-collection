.PHONY: up stop reset-local logs migrate backend-check frontend-check check

up:
	docker compose up --build --detach

stop:
	docker compose down

reset-local:
	@echo "Deleting local containers and the local PostgreSQL volume"
	docker compose down --volumes

logs:
	docker compose logs --follow

migrate:
	docker compose exec backend uv run alembic upgrade head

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
