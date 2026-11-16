# Scale Model Collection — MVP Scope

## 1. Objective and Quality Bar

Deliver a secure, private-by-default, responsive RU/EN web application that lets collectors replace spreadsheets with trustworthy records for physical transport models.

MVP quality means:

- tenant isolation is enforced and tested;
- important history is not silently lost;
- mobile Quick Add and daily collection use are practical;
- imports are previewed and exactly-once;
- original photos and portable export are protected;
- production operation, backup, restore, and narrow admin recovery are defined;
- unresolved policy is not hidden in code.

## 2. Included Product Scope

### Accounts and access

- registration, email verification, login, logout, password reset;
- server-managed PostgreSQL sessions in Secure HttpOnly cookies;
- session-bound CSRF protection for unsafe methods;
- RU/EN preference;
- account export, soft deletion/recovery, and asynchronous purge;
- invite-only private-beta controls.

### Multiple collections

- multiple collections per user from the first schema;
- exactly one default collection;
- onboarding-created `My Collection` (EN) or `Моя коллекция` (RU), persisted from the selected registration locale and editable thereafter;
- create, rename, select, and change default collection;
- Quick Add, import, and wishlist conversion defaulting to the default collection unless another is chosen.

### Physical collection items

- one item per physical collectible/ownership episode;
- explicit creation inputs limited to target collection and item name;
- lifecycle default `owned`;
- optional manufacturer, arbitrary scale, vehicle type, year, colour, article number, stable condition code, collection-scoped user-defined category, description, and private notes;
- distinct `description` and `private_notes`, both private in MVP;
- shared precise/approximate/range date representation where relevant;
- extensible custom characteristics;
- no dependency on a global catalogue.

### Holding role, lifecycle, archive, and deletion

- `holding_role = collection | duplicate` for owned items;
- move owned items between curated and duplicate without new ownership/acquisition;
- lifecycle `owned | sold | exchanged | gifted | lost | disposed`;
- explicit void/correction for erroneous disposition;
- `archived_at` independent of lifecycle and holding role;
- archive/restore views, archive-first real-outcome deletion, and explicit recoverable
  `mistaken_entry` correction for owned records;
- provisional soft delete, 30-day recovery, then asynchronous purge;
- disposition never auto-archives: terminal records stay in Former Items until explicit archive;
- only terminal items can be archived; unarchive changes visibility only;
- disposition void restores `owned`, the recorded prior holding role, and clears archive;
- no automatic deletion.

### Acquisition and packaging

- optional acquisition date with precision/display text, seller/source, amount, currency, and notes;
- multi-row, voidable historical `PackagingRecord` events;
- orthogonal packaging presence, kind, and condition with constrained non-present dimensions;
- separate packaging description, acquisition date, seller/source, amount, currency, and notes;
- no general component model.

### Valuations and timeline

- valuation history with source and notes;
- void/supersede rather than silent deletion;
- deterministic current valuation per currency from the latest non-void, non-superseded record;
- authoritative timeline assembled from `Acquisition`, `PackagingRecord`, `Valuation`, `Disposition`, and `CustomEvent`;
- custom restoration, repair, defect, replaced-part, provenance, and historical notes;
- no authoritative duplicate derived `ItemEvent` rows.

### Photos

- desired inputs JPEG, PNG, WebP, HEIC, and HEIF;
- HEIC/HEIF only with a maintained decoder and passing security/integration tests; otherwise clear temporary rejection;
- 20 MiB maximum input, 50 MP decoded maximum, 12,000 px maximum dimension, 10 active photos per item;
- quarantined validation/decode/re-encode pipeline;
- EXIF orientation normalisation and metadata-stripped derivatives;
- retained private original plus thumbnail, gallery, and item-detail derivatives;
- ordering, viewing, and explicit deletion;
- private S3-compatible storage with internal keys and short-lived grants.

### Wishlist

- separate user-scoped desired-item aggregate, never a `CollectionItem` lifecycle state;
- name-only creation; optional identity, desired variant/condition, private notes, low/normal/high priority, exact maximum price/currency, and preferred target collection;
- active, fulfilled, and dismissed views plus dismissal/reactivation;
- atomic/idempotent conversion to a selected, still-valid preferred, or default owned collection;
- curated/duplicate role selection and optional user-confirmed actual acquisition;
- fulfilment provenance retained; desired price/condition/variant are not silently copied as actual facts.

### Search, filter, sort, table, and gallery

- search across useful standard fields and private notes as safely supported;
- filter/sort by collection, manufacturer, scale, vehicle type, lifecycle, holding role, value category, and archive state;
- explicit inclusion/exclusion of duplicates, disposed items, and archived items;
- responsive table and gallery with collection switching.

### Tabular import (XLSX and CSV)

- XLSX plus UTF-8 and UTF-8 BOM CSV with comma, semicolon, or tab delimiter handling;
- pasted lists and UTF-8 TXT can suggest a model name, colour and an explicit purchase amount /
  currency from a single line. The browser prepares a bounded tabular source for the same private
  import workflow. Original text is visible for review, unknown prose is preserved as a name,
  conflicting details stay editable, and no amount or currency is guessed from a model number;
- explicit map-or-ignore decisions, conservative normalization, frozen paginated preview,
  validation/warnings, and hash-bound approval;
- preservation of long text, Unicode/special characters, and source date display text;
- explicit mappings for physical Item identity, Tags, Category/Characteristics, Acquisition, and
  Packaging without inference between those concepts;
- immutable import-operation identifier, same-job idempotency, and atomic application;
- import creates new physical Items and does not heuristically merge or update existing Items;
- portable restore is a separate capability and is not implemented.

### Portable export

- asynchronous export job supporting all or selected collections;
- portable format `1.3` with the established archive structure plus stored Exchange intent; formats
  `1.0`–`1.2` remain historical and interpretable:

  ```text
  collection-export.zip
  ├── manifest.json
  ├── data.json
  ├── collection.xlsx
  └── photos/...
  ```

- canonical lossless structured `data.json`, including Tags and ItemTag assignments;
- convenience/tabular `collection.xlsx` generated from the same frozen snapshot;
- original ready photos under `photos/` and manifest integrity metadata for archived artifacts;
- long text remains lossless in canonical JSON even when spreadsheet display limits require a
  bounded convenience preview;
- generated package expiry after a configurable period;
- no expiry or deletion of source records/photos caused by export cleanup;
- portable restore is not implemented; CSV export remains deferred.

### Human-readable XLSX export

- asynchronous all-collections or selected-collection workbook;
- one physical item per row with readable current/former/Wishlist sheets;
- EN/RU labels, frozen/filterable headers, wrapped long text and explicit currencies;
- no internal identifiers or photos; the portable ZIP remains the complete backup.

### Analytics

- current curated count and duplicate count;
- sold, exchanged, gifted, lost, disposed, and archived counts;
- acquisitions and spending by month/year and seller/source distribution/counts;
- sales, exchanges, gifts where useful, and recorded sale proceeds by period;
- composition by manufacturer, scale, vehicle type, value/rarity category, lifecycle, holding role, and collection;
- current estimated values and valuation trends;
- monetary totals separated by currency;
- derivation from canonical records, with no manually maintained aggregate tables initially.

### Responsive and internationalised web

- RU/EN UI from first implementation;
- phone, tablet, and desktop layouts;
- touch-friendly controls;
- core flows usable without horizontal scrolling;
- mobile acceptance for Quick Add, item edit/view, photo upload, search/filter, duplicate management, and lifecycle/archive actions.

## 3. Included Technical and Operational Scope

- private monorepo;
- Angular frontend and FastAPI modular-monolith backend;
- PostgreSQL, SQLAlchemy, and Alembic;
- separate worker with PostgreSQL durable at-least-once queue;
- `FOR UPDATE SKIP LOCKED`, renewable leases, fencing, bounded retries/backoff, dead state, and idempotent handlers;
- same-origin frontend/API;
- private S3-compatible media abstraction;
- application-owned email adapter, with Brevo preferred but not final;
- Docker Compose local development;
- health/readiness checks, structured logging, request correlation, CI, migrations, and tested backups;
- narrow audited admin/recovery capabilities without a broad dashboard;
- admin MFA before external beta.

## 4. Explicitly Not MVP

This section records the closed historical Collection MVP boundary. Platform P3.1 now adds the
separately approved post-MVP Catalogue foundation and optional physical-item link without changing
what belonged to MVP; ingestion, matching, contributions, public browsing, and shared Catalogue
media remain later Phase 3 work.

The 2026-10-05 owner decision also approves a separately sequenced pre-production extension for
bounded private one-to-one messaging and explicit exchange intent. It does not rewrite this
historical MVP boundary. Its scope and gates are canonical in
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).

- AI or image recognition;
- billing/subscriptions;
- global catalogue implementation or ingestion (historical MVP exclusion; P3.1 foundation is now
  post-MVP platform scope);
- marketplace, transactional trading platform, or sale/settlement workflow;
- community, social feed, following, chat, or public profiles (historical MVP exclusion; the
  bounded one-to-one messaging extension is separate pre-production scope);
- native mobile applications;
- Redis, RabbitMQ, Kafka, Kubernetes, or microservices;
- automatic FX conversion;
- arbitrary multi-component item model;
- multi-episode ownership graph;
- public collection showcase;
- normalised global seller/source directory;
- manually maintained analytics aggregate tables without measured need.

## 5. Core Workflows

1. Register → pending account and default collection created atomically → verify email → login session.
2. Quick Add → selected/default collection + name → owned curated item.
3. Import → map → preview → approve immutable operation → exactly-once atomic apply.
4. Add documentation → acquisition/packaging/photos/valuation/custom history.
5. Move owned item between curated and duplicate without lifecycle change.
6. Dispose → authoritative disposition + lifecycle change in one transaction → remain in Former Items → explicit archive if chosen.
7. Real outcome → optional archive → explicit soft delete, or owned item → explicit
   `mistaken_entry` correction; recover within 30 days → asynchronous purge.
8. Wishlist conversion → one item in selected/default collection.
9. Export → background ZIP → time-limited private download with originals.

## 6. Implementation Gates

### Gate A — Owner acceptance of reconciliation

Before Phase 0 begins:

- the owner reviews this reconciled documentation set;
- remaining open questions are acknowledged and assigned to their feature/launch gates;
- no application code is created by the reconciliation task.

**Current status: SATISFIED.** Phase 0 was approved and completed on 2026-08-22.

### Gate B — Phase 0 foundation

- repo scaffolding only;
- backend/frontend test harnesses;
- environment/config validation;
- PostgreSQL and Alembic baseline;
- health/readiness checks;
- CI;
- local Docker development;
- initial tenant-isolation/security test pattern;
- production-VPS measurement plan.

No product feature coding belongs in Gate B.

### Gate C — Identity/security

- exact session, cookie, CSRF, password, token, rate-limit, and tenant-boundary controls pass tests;
- security-sensitive revocation works;
- no secrets or credential material are logged.

**Current status: SATISFIED.** Phase 1 implements and tests this gate; private-beta
deployment still depends on the later operational gates.

### Gate D — Private media

- format/size/pixel/count limits are consistently enforced;
- quarantine and derivative pipeline passes adversarial tests;
- original retention/private access/export behaviour is verified;
- HEIC/HEIF is enabled only if its decoder gate passes.

### Gate E — Private beta

- minimum audited admin operations exist;
- admin MFA is enforced;
- daily encrypted off-server backups and automated result verification operate;
- an isolated restore test succeeds within internal RPO/RTO targets;
- failed/dead jobs can be inspected and eligible jobs retried safely;
- invite-only access and operational runbooks are ready.

### Gate F — Public/commercial launch

- qualified legal/privacy review is complete;
- production providers, geography, brand/domain, sending domain, and topology are approved;
- public-launch security and capacity checks pass;
- recovery targets are re-evaluated and external promises, if any, are approved.

## 7. Acceptance Tests

At minimum, automated or documented acceptance verifies:

1. two users cannot read or mutate each other's private records, media, exports, jobs, or identifiers;
2. onboarding produces exactly one default collection, and changing default remains atomic;
3. Quick Add works at a representative phone viewport with only collection and name;
4. two identical-looking rows/items remain distinct;
5. curated ↔ duplicate role change preserves item, ownership, acquisition, and collection;
6. lifecycle, holding role, archive, and deletion behave independently;
7. disposition/correction and valuation/supersession preserve authoritative history;
8. the timeline is derived from specialised records plus custom events without duplicate authority;
9. import approval is exactly-once under retry/concurrency;
10. export includes selected/multiple collections, manifest, and original photos;
11. monetary analytics never combine currencies;
12. proxy/API/worker image limits agree and malicious/oversized inputs fail closed;
13. expired job leases recover without stale workers finalising work;
14. session idle renewal never crosses absolute expiry and CSRF/origin checks reject invalid requests;
15. soft-deleted records are recoverable during the window and purged idempotently afterward;
16. RU/EN and responsive table/gallery/item workflows pass representative checks.

## 8. Scope Control

Any request to add an excluded capability requires an explicit owner-approved scope/document
change. Legacy Phases 0–7 are complete. Legacy Phase 8 is no longer the immediate execution plan;
forward packages follow `PLATFORM_MASTER_ROADMAP.md` and each still requires explicit review and
approval.

The separately approved pre-production Messaging & Exchange extension is now locally complete
through C2 but remains OFF by default and production-activation pending. It does not alter the
historical Collection MVP acceptance boundary and does not authorize marketplace, Wishlist matching
or other excluded product scope. See `PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`.
