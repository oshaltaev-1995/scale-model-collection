# Scale Model Collection — MVP Scope

**Status:** Draft v1

## 1. MVP Objective

Build a stable, secure, responsive web application that allows real collectors to move a personal collection from spreadsheets/manual records into a structured system and use it for everyday collection management.

MVP should be meaningfully more convenient than a spreadsheet for core workflows without depending on AI, marketplace or social features.

## 2. MVP Quality Bar

MVP is not a disposable prototype. It must already be:

- multi-user;
- secure by default;
- migration-based;
- backed up;
- responsive on desktop/mobile;
- RU + EN capable;
- testable;
- repeatably deployable;
- exportable;
- architected for later AI/catalogue/billing extensions.

## 3. Included

### Account

- registration;
- email verification;
- login/logout;
- logout all sessions;
- password reset;
- profile;
- locale/currency preference;
- account status handling.

### Collections

- create/edit collection;
- private by default;
- gallery view;
- table view;
- responsive mobile browsing.

### Collection Items

- create/edit/view;
- archive;
- controlled delete;
- lifecycle status;
- standard fields;
- custom characteristics;
- description/notes;
- approximate production periods.

### Acquisition

- purchase/gift/exchange/inheritance/other;
- date;
- seller;
- source;
- amount/currency;
- notes.

### Packaging

- none/original/replacement/unknown/other;
- description;
- optional separate acquisition date;
- optional seller;
- optional price/currency;
- notes.

### Photos

- up to 10 active photos per item;
- private cloud storage;
- desktop/mobile upload;
- select primary;
- reorder;
- delete;
- thumbnails;
- upload validation;
- optional photo type.

### Valuation

- add historical valuation;
- list history;
- current value derived from history;
- amount/currency/date/source/notes.

### Item History

- acquisition;
- packaging;
- valuation;
- custom note/event;
- sale;
- exchange;
- gift.
- lost.

### Disposition (Sale / Exchange / Gift / Lost)

- transactional workflow;
- canonical exit record is `Disposition` (sale/exchange/gift/lost/other), not a marketplace listing;
- lifecycle update;
- optional amount/currency/counterparty/channel;
- historical item remains accessible.

### Wishlist

- create/edit/dismiss;
- priority;
- optional target price;
- convert to CollectionItem after acquisition.

### Search / Filter / Sort

Search:

```text
name
model number
article number
manufacturer
colour
notes where practical
```

Filters:

```text
manufacturer
scale
vehicle type
colour
production period
condition
lifecycle
value category
packaging
```

### Table View

- dense spreadsheet-like view;
- pagination;
- sorting;
- filtering;
- search;
- selected columns.

### Gallery View

- primary photo;
- name;
- manufacturer;
- number;
- scale;
- status;
- responsive layout.

### Excel Import

- XLSX upload;
- column mapping;
- preview;
- validation;
- apply;
- report;
- safe approximate-date handling;
- Russian/English text;
- long notes.

Existing real collection spreadsheets are test datasets; personal financial data from them must not be exposed in demos/docs without explicit permission.

### Export

- CSV;
- XLSX.

Export must provide a practical route to leave the platform without losing collection data.

### Basic Analytics

- active item count;
- acquisitions by period;
- sales by period;
- manufacturer distribution;
- scale distribution;
- lifecycle distribution;
- valuation history/statistics where meaningful.

### Responsive Web

Critical mobile flows:

- auth;
- browse/search;
- item details;
- quick edit;
- photo upload;
- acquisition;
- valuation;
- sale;
- wishlist.

## 4. Infrastructure Included

- Angular frontend;
- FastAPI backend;
- PostgreSQL;
- Alembic;
- PostgreSQL-backed durable job queue;
- worker;
- private S3-compatible object storage;
- transactional email;
- Docker Compose;
- reverse proxy;
- HTTPS;
- local/staging/production config;
- CI/tests/build;
- versioned images;
- DB backups;
- restore procedure;
- basic monitoring;
- structured logs.

The MVP schema does not include global-catalogue tables or catalogue foreign
keys. Those are introduced later by an additive migration if the catalogue is
approved.

## 5. Explicitly Not MVP

Do not implement without explicit scope update:

- global catalogue;
- catalogue announcement ingestion;
- VK/Telegram parsing;
- AI photo identification;
- OCR/AI metadata extraction;
- billing/subscriptions;
- paid entitlement enforcement;
- marketplace;
- collector-to-collector payments;
- public collection profiles;
- comments/likes/follows;
- community chat/direct messages;
- native iOS/Android apps;
- full offline mode;
- local-only photo storage;
- visual drag-and-drop cabinet;
- automatic market-price scraping;
- advanced recommendation engine;
- public external API.

## 6. Post-MVP Candidates

Likely candidates, order not committed:

1. PWA installability / limited offline access.
2. Public collection showcase with explicit privacy controls.
3. Global catalogue / CatalogRelease.
4. Catalogue announcements/follows.
5. Billing/freemium entitlements.
6. Advanced analytics.
7. AI-assisted identification/OCR.
8. Local-only privacy media mode.
9. Marketplace.
10. Community.

## 7. MVP Core Workflows

### Registration

```text
Register -> verification email -> verify -> active account -> login
```

### Add item

```text
Collection -> Add item -> Identity -> Acquisition -> Packaging -> Photos -> Save
```

### Import

```text
Upload -> Map -> Preview -> Resolve validation -> Apply -> Report
```

### Add valuation

```text
Item -> Add valuation -> Save -> Timeline updated
```

### Sell

```text
Item -> Mark sold -> Sale details -> Confirm -> Sold lifecycle -> History preserved
```

### Wishlist conversion

```text
Wishlist -> Acquired -> Create CollectionItem + Acquisition -> Wishlist fulfilled/linked
```

## 8. Implementation Gates

### Gate A — Documentation

Before feature implementation:

- PRODUCT approved;
- DOMAIN_MODEL approved;
- MVP_SCOPE approved;
- ARCHITECTURE reviewed;
- SECURITY reviewed;
- DEPLOYMENT reviewed.

### Gate B — Foundation

Before collection features:

- backend/frontend skeleton;
- configuration pattern;
- database/migrations;
- tests;
- health endpoints;
- CI;
- local Docker.

### Gate C — Authentication

Before real multi-user collection data:

- secure sessions;
- password hashing;
- verification/reset;
- tenant-isolation test harness.

### Gate D — Media

Before photos:

- private object storage;
- validation;
- safe keys;
- thumbnail worker;
- deletion lifecycle.

### Gate E — Production

Before external users:

- HTTPS;
- DB private;
- backup automation;
- successful restore test;
- monitoring;
- secrets management;
- cross-user tests;
- staging smoke test.

## 9. MVP Acceptance Tests

1. Register, verify, login, reset password.
2. User A cannot access User B resources.
3. Create collection/item.
4. Upload/reorder/delete private photos.
5. Add acquisition/packaging.
6. Add multiple valuations preserving history.
7. Sell item without deleting history.
8. Sale rollback prevents partial state.
9. Wishlist converts to owned item.
10. XLSX preview/import fails safely.
11. CSV/XLSX export usable.
12. Desktop/mobile critical flows usable.
13. RU/EN UI works with stable stored codes.
14. Backup restored successfully.
15. Production DB not publicly reachable.

## 10. Scope Control Rule

If a task requires an Explicitly Not MVP feature, Codex must report the scope conflict instead of silently implementing it.
