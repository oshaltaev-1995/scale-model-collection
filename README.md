# Scale Model Collection

A planned web application for collectors of scale models of transport.

> **Digitize your collection.**

## Status

**Architecture/specification phase. Product implementation has not started.**

The project is intentionally documenting the product, domain, security and deployment model before Codex begins feature implementation.

## Planned stack

- Angular
- FastAPI
- PostgreSQL
- SQLAlchemy
- Alembic
- Docker / Docker Compose
- private S3-compatible media storage
- transactional email provider
- RU + EN
- responsive desktop/mobile web

Architecture style: **modular monolith** for MVP.

## Documentation

Start here:

- [`docs/PRODUCT.md`](docs/PRODUCT.md)
- [`docs/DOMAIN_MODEL.md`](docs/DOMAIN_MODEL.md)
- [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md)
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/SECURITY.md`](docs/SECURITY.md)
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md)
- [`docs/TECHNICAL_DECISIONS_RESEARCH.md`](docs/TECHNICAL_DECISIONS_RESEARCH.md)
- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
- [`AGENTS.md`](AGENTS.md)

## Core idea

The primary object is one physical item in a collector's personal collection.

A future shared catalogue may help identify releases, but it must never prevent the user from creating and managing a personal item manually.

## MVP boundaries

Included:

- secure user accounts;
- collections and collection items;
- photos;
- acquisition/packaging data;
- valuations/history;
- sale/exchange lifecycle;
- wishlist;
- search/filter;
- gallery/table;
- Excel import;
- CSV/XLSX export;
- basic analytics;
- RU/EN;
- responsive mobile web.

Not MVP:

- AI identification;
- global catalogue;
- billing;
- marketplace;
- social network/chat;
- native mobile apps;
- full offline/local-only media.

See `docs/MVP_SCOPE.md` for the source of truth.

## Repository working name

`scale-model-collection`

The final commercial brand and `.com` domain are still TBD.
