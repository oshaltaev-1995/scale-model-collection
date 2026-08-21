# Scale Model Collection

A planned web application for collectors of scale models of transport.

> **Digitize your collection.**

## Status

**Reconciled architecture/specification phase. Product implementation has not started.**

The owner decisions and real-world dataset observations have been reconciled into the product, domain, security, deployment, and implementation documents. Phase 0 remains blocked until owner review of this baseline.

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
- [`docs/DATASET_OBSERVATIONS.md`](docs/DATASET_OBSERVATIONS.md)
- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
- [`AGENTS.md`](AGENTS.md)

## Core idea

The primary object is one physical item in a collector's personal collection. A user may have multiple collections, with one required default. An owned item's holding role distinguishes a curated item from duplicate/reserve stock; archive is an independent visibility state, not an ownership lifecycle.

A future shared catalogue may help identify releases, but it must never prevent the user from creating and managing a personal item manually.

## MVP boundaries

Included:

- secure user accounts;
- multiple collections, a default collection, and physical items;
- curated and duplicate/reserve holding roles;
- orthogonal archive and ownership lifecycle;
- photos;
- acquisition/packaging data;
- historical valuations and an authoritative assembled timeline;
- sale/exchange lifecycle;
- wishlist;
- search/filter;
- gallery/table;
- Excel import;
- complete portable ZIP export with workbook, manifest, and original photos;
- collection, acquisition, disposition, composition, and valuation analytics separated by currency;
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
