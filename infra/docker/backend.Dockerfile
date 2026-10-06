FROM python:3.14.8-slim-trixie

RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_SYNC=1

WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY backend/ .
COPY reference/catalogue/saratov-curated-v1.json /reference/catalogue/saratov-curated-v1.json
COPY reference/catalogue/saratov-curated-v2.json /reference/catalogue/saratov-curated-v2.json
COPY reference/catalogue/illustration-poc-v1.json /reference/catalogue/illustration-poc-v1.json
COPY reference/catalogue/illustration-factory-v1.json /reference/catalogue/illustration-factory-v1.json
COPY reference/catalogue/illustration-mvp-canary-v1.json /reference/catalogue/illustration-mvp-canary-v1.json
COPY reference/catalogue/illustration-production-evidence-v1.json /reference/catalogue/illustration-production-evidence-v1.json
RUN uv sync --locked --no-dev

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "scale_model_collection.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
