FROM python:3.14.8-alpine3.23

ARG SMC_BACKEND_INCLUDE_DEV=false

RUN apk upgrade --no-cache && \
    if [ "$SMC_BACKEND_INCLUDE_DEV" = "true" ]; then apk add --no-cache bash; fi

COPY --from=ghcr.io/astral-sh/uv:0.12.24 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_SYNC=1

WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock ./
RUN if [ "$SMC_BACKEND_INCLUDE_DEV" = "true" ]; then \
        uv sync --locked --no-install-project; \
    else \
        uv sync --locked --no-dev --no-install-project; \
    fi

COPY backend/ .
COPY reference/catalogue/saratov-curated-v1.json /reference/catalogue/saratov-curated-v1.json
COPY reference/catalogue/saratov-curated-v2.json /reference/catalogue/saratov-curated-v2.json
COPY reference/catalogue/illustration-poc-v1.json /reference/catalogue/illustration-poc-v1.json
COPY reference/catalogue/illustration-factory-v1.json /reference/catalogue/illustration-factory-v1.json
COPY reference/catalogue/illustration-mvp-canary-v1.json /reference/catalogue/illustration-mvp-canary-v1.json
COPY reference/catalogue/illustration-production-evidence-v1.json /reference/catalogue/illustration-production-evidence-v1.json
COPY reference/catalogue/catalogue-search-aliases-v1.json /reference/catalogue/catalogue-search-aliases-v1.json
COPY reference/catalogue/saratov-complete-reviewed-cohort-v1.json /reference/catalogue/saratov-complete-reviewed-cohort-v1.json
COPY reference/catalogue/saratov-owner-approved-reconciliation-v1.json /reference/catalogue/saratov-owner-approved-reconciliation-v1.json
RUN if [ "$SMC_BACKEND_INCLUDE_DEV" = "true" ]; then \
        uv sync --locked; \
    else \
        uv sync --locked --no-dev; \
    fi && \
    rm -rf /usr/local/lib/python3.14/site-packages/pip \
        /usr/local/lib/python3.14/site-packages/pip-*.dist-info \
        /usr/local/bin/pip \
        /usr/local/bin/pip3 \
        /usr/local/bin/pip3.14

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "scale_model_collection.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
