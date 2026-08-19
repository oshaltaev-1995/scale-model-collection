# Scale Model Collection — Implementation Plan

**Status:** Planning baseline; implementation starts only after owner review

**Architecture:** Angular + FastAPI modular monolith + PostgreSQL + separate worker

**Delivery rule:** Complete Phase 0 before feature coding. Complete each phase's
exit criteria before treating dependent work as ready.

## 1. Scope Guardrails

The MVP includes personal collection management only. Do not add:

- AI or OCR;
- billing, plans or entitlements;
- a global catalogue or `catalog_release_id` placeholder;
- marketplace/listing/payment behavior;
- public profiles, community, social or messaging features.

Post-MVP possibilities must not create MVP tables, endpoints, navigation items,
background job types or provider dependencies.

Document authority is:

1. `MVP_SCOPE.md` for delivery scope;
2. `DOMAIN_MODEL.md` for domain names and invariants;
3. `SECURITY.md` for security controls;
4. `DEPLOYMENT.md` for operational requirements;
5. `ARCHITECTURE.md` for their integrated technical shape;
6. `OPEN_QUESTIONS.md` for decisions awaiting owner approval.

Recommendations in `OPEN_QUESTIONS.md` are not implementation authority. Phase 0
may proceed after overall plan approval; later work is gated only by the decisions
listed for that phase.

## 2. Cross-Cutting Definition of Done

Every feature milestone must include:

- backend unit/service tests plus PostgreSQL integration tests for constraints and
  transactions;
- API tests for validation, authentication and ownership;
- a User A/User B negative-access test for every new private resource and nested
  route;
- frontend component tests and a critical-path browser test;
- RU and EN labels, validation messages and locale-aware presentation without
  translated persistence codes;
- usable narrow/mobile layout for the flows introduced in that milestone, tested
  at representative phone, tablet and desktop viewports;
- keyboard/focus/error-state checks for new forms;
- migration upgrade testing from the prior committed schema;
- structured, secret-safe logs and actionable failure states;
- documentation updates for any approved decision or architectural deviation.

Use real PostgreSQL in database integration tests; SQLite is not a substitute for
constraints, transactions, locking or query behavior used in production.

## 3. Milestone Dependencies

| Phase | Milestone | Depends on | Owner decisions required |
|---|---|---|---|
| 0 | Foundation | None | Plan approval only |
| 1 | Identity, sessions and tenant boundary | Phase 0 | OQ-11, OQ-11A, OQ-13 |
| 2 | Collections and personal items | Phase 1 | OQ-01, OQ-02, OQ-02A |
| 3 | History and ownership lifecycle | Phase 2 | OQ-03 through OQ-07 |
| 4 | Private media | Phases 1–2 | OQ-12 |
| 5 | Collection use: views, search and wishlist | Phases 2–4 | OQ-01 |
| 6 | Import and export | Phases 0, 2–4 | OQ-08, OQ-09 |
| 7 | Analytics and experience hardening | Phases 3, 5–6 | OQ-07, OQ-10 |
| 8 | Production readiness and launch | All prior phases | OQ-14 through OQ-16 |

Phases may overlap only when they do not bypass these data, security or decision
dependencies.

## 4. Phase 0 — Foundation Before Feature Coding

### Goal

Create the smallest repeatable development and verification platform. Do not add
collection, catalogue or other product behavior in this phase.

### Work

#### Repository scaffolding

- create `backend/`, `frontend/`, `infra/`, `scripts/` and `.github/workflows/`;
- establish formatter, linter and type-check commands behind documented repository
  scripts;
- select maintained framework/runtime versions from official sources at bootstrap
  time and lock dependencies reproducibly;
- add a root developer guide with one-command paths for setup, tests and local run;
- keep the API and worker in one backend codebase with separate process entrypoints.

#### Backend and frontend test harnesses

- backend unit, service, API and PostgreSQL integration test layers;
- isolated test database lifecycle and deterministic factories;
- Angular unit/component harness plus browser-level smoke harness;
- coverage reporting as a diagnostic, not a substitute for behavior assertions;
- failure output usable in local development and CI.

#### Environment and configuration strategy

- typed backend settings that fail fast for missing/invalid required values;
- documented `local`, `test`, `staging` and `production` configuration boundaries;
- committed `.env.example`, ignored real environment files and no secrets in
  frontend bundles;
- same-origin `/api/v1/` default with domain/provider values injected by config;
- explicit dev-only defaults; production refuses insecure cookie/debug/secret
  settings;
- decide and document how deploy-time frontend configuration is supplied without
  hardcoding the final brand/domain.

#### Database and migrations

- PostgreSQL service for local/test use;
- SQLAlchemy session/transaction boundary and Alembic setup;
- initial migration and repeatable upgrade command;
- naming conventions for constraints and indexes;
- CI verifies a clean database can upgrade to head and that the ORM metadata does
  not drift from migrations;
- money, UUID and timestamp conventions documented before domain tables arrive.

#### Health and process model

- API `/health/live` checks process liveness only;
- `/health/ready` verifies only dependencies required to serve normal requests,
  with bounded timeouts and no secret/config disclosure;
- worker process starts, reports health/heartbeat and shuts down gracefully;
- correlation IDs and structured log fields work in API and worker skeletons.

#### CI

- backend lint/type/test/migration jobs;
- frontend lint/test/build jobs;
- dependency lock consistency and secret scanning;
- Docker image builds for backend/worker/frontend;
- branch protection can require the resulting checks;
- no deployment from untrusted pull-request code.

#### Local Docker development

- Docker Compose for frontend, backend, worker and PostgreSQL, with optional
  local S3-compatible test storage only if media contract tests require it;
- health-based startup ordering, named development volumes and documented reset;
- PostgreSQL is reachable from the host only for local development and never by
  copying that port exposure into production configuration;
- local email uses a safe capture/fake transport, not a real provider account.

#### Initial tenant-isolation/security test pattern

- standard fixtures for User A, User B and their ownership roots;
- reusable assertions for unauthenticated and cross-user read/update/delete/list
  attempts, including nested IDs;
- repository/query APIs require an explicit owner/tenant context rather than an
  optional filter;
- demonstrate the pattern with a minimal canary protected resource or test-only
  ownership adapter, and prove the test fails when scoping is removed;
- define the response policy (consistent 404 or 403) before Phase 1 endpoints.

#### PostgreSQL durable queue primitive

- create the queue/worker foundation before registration email depends on it;
- use at-least-once delivery with `pending`, `running`, `completed`, and `dead`
  terminal semantics;
- persist `attempts`, `max_attempts`, `run_after`, `locked_by`, `locked_at`,
  `lock_expires_at`, sanitised `last_error`, and an optional stable
  `deduplication_key`;
- enqueue a job in the same transaction as the domain state that requires it;
- claim a bounded due batch in a short transaction ordered by `run_after` and ID,
  using `FOR UPDATE SKIP LOCKED`; update lease/attempt fields and commit before
  executing external work;
- complete or reschedule only with a conditional update matching the job and lease
  owner;
- reclaim expired leases; renew leases for long imports/exports; use configurable
  exponential backoff with jitter and a maximum attempt count;
- make every handler idempotent at its business boundary. Use stable provider
  idempotency keys where supported and unique operation records for import/export;
- bound worker concurrency in configuration and expose queue depth, oldest due
  age, retry and dead-job metrics.

PostgreSQL is sufficient for MVP: expected volume is modest, transactional enqueue
is valuable, and PostgreSQL is already operated. Do not add Redis. Re-evaluate only
from measured evidence such as sustained database lock contention, unacceptable
queue latency/throughput, or routing/fan-out needs that cannot be met safely.

### Suggested tests

- clean setup from a fresh clone and empty database;
- migration upgrade to head, repeated no-op upgrade and schema-drift check;
- invalid production configuration fails before accepting requests;
- liveness succeeds without touching dependencies; readiness fails safely when
  PostgreSQL is unavailable and recovers afterward;
- two workers race for the same jobs and each job has only one active lease;
- worker crash after claim causes lease-expiry recovery;
- crash after an external side effect demonstrates handler/provider idempotency;
- retry backoff, maximum attempts and dead-job inspection;
- transactional rollback proves neither state nor its required job is committed;
- the tenant canary denies User B and does not reveal resource data;
- local Compose and all CI jobs pass on the documented commands.

### Exit criteria

- a new developer can run the stack and all checks from documented commands;
- backend/frontend test harnesses are green locally and in CI;
- migrations create a clean schema without manual edits;
- health endpoints and structured logs meet the documented contract;
- Docker Compose provides repeatable local development;
- tenant-isolation test helpers and a failing-when-unscoped canary exist;
- queue concurrency, lease recovery and idempotency tests pass with at least two
  worker processes;
- no product feature, future catalogue, AI, billing or social code exists.

## 5. Phase 1 — Identity, Sessions and Tenant Boundary

### Work

- User, session, verification/reset-token and audit persistence;
- registration, verification, login/logout, logout-all and password reset;
- Argon2id configuration, generic reset responses and disabled-account behavior;
- approved cookie/CSRF/session policy from OQ-11;
- transactional email abstraction using durable jobs and a fake test transport;
- explicit user/admin authorization boundary per OQ-13;
- rate-limit hooks for registration, login, resend and reset;
- RU/EN responsive auth and profile flows.

### Suggested tests

- password/token hashes never expose raw values; tokens expire and are single-use;
- session rotation/revocation/expiry and password-reset revocation;
- CSRF, Origin, cookie flag and account-enumeration tests;
- concurrent verification and reset requests are idempotent;
- email job survives API/worker restart;
- mobile keyboard, focus, validation and RU/EN layout tests.

### Exit criteria

- all identity workflows pass through real API/browser tests;
- security tests demonstrate rejected CSRF and revoked/disabled sessions;
- logs, audit rows and job errors contain no credentials or raw tokens;
- no private product resource can be added without using the tenant test pattern.

## 6. Phase 2 — Collections and Personal Items

### Work

- apply approved collection cardinality/default behavior;
- Collection and `CollectionItem` migrations, repositories, services and APIs;
- approved required fields, scale/date constraints and stable taxonomies;
- custom characteristic definitions/typed values scoped to one collection;
- create/view/edit/archive and controlled-delete request path;
- responsive RU/EN item create, detail and edit flows;
- no catalogue table, foreign key, API client or placeholder.

### Suggested tests

- duplicate-looking physical items are allowed;
- positive/canonical scale and valid production ranges;
- definition/value collection mismatch is rejected by application and database;
- one-primary ownership query path denies User B for collections, items and custom
  values, including mixed parent/child IDs;
- archive is independent from ownership lifecycle and delete;
- fast mobile add works with the approved minimum fields.

### Exit criteria

- a user can manage independent personal items without catalogue data;
- database constraints and service tests enforce approved invariants;
- cross-user and responsive/RU/EN tests pass for every delivered route/screen.

## 7. Phase 3 — History and Ownership Lifecycle

### Work

- Acquisition, `PackagingRecord`, Valuation, `Disposition` and `ItemEvent` using
  approved OQ-03 through OQ-07 decisions;
- explicit application commands for add valuation, packaging update, sale,
  exchange, gift/lost disposition and correction where approved;
- atomic source-record, lifecycle and derived-timeline updates;
- current-valuation selection without implicit currency conversion;
- responsive acquisition, packaging, valuation, timeline and disposition flows.

### Suggested tests

- illegal lifecycle transitions and duplicate dispositions are rejected;
- injected event failure rolls back disposition and lifecycle completely;
- packaging absence/none/unknown semantics and cardinality;
- valuation history/correction/tie ordering and per-currency current values;
- derived timeline/source uniqueness and custom-event behavior;
- approximate dates round-trip without losing the user's display text;
- cross-user tests cover every nested history resource and command.

### Exit criteria

- `PackagingRecord`, `Disposition` and `ItemEvent` each have one documented role;
- no mutation can produce a partial lifecycle/history state;
- historical items remain accessible outside the active-owned view;
- phone-sized critical acquisition/valuation/disposition flows pass.

## 8. Phase 4 — Private Media

### Work

- private S3-compatible adapter and local fake/test implementation;
- quarantined upload flow, decoded-format validation, metadata and thumbnails;
- Media persistence, ten-active-photo limit, ordering and one active primary photo;
- signed/controlled reads, safe generated keys and deletion lifecycle;
- responsive camera/library upload, progress, retry, reorder and error UI.

### Suggested tests

- mismatched MIME/extension, corruption, oversized bytes/pixels and decompression
  bombs are rejected before media becomes active;
- concurrent uploads cannot exceed ten active photos;
- a partial unique constraint or equivalent prevents two active primaries;
- User B cannot upload/read/reorder/delete User A media or exploit mixed item IDs;
- processing retry is idempotent and orphan cleanup is safe;
- private objects have no uncontrolled permanent public URL;
- representative mobile photos and approved formats work end to end.

### Exit criteria

- originals and thumbnails stay private and recover from worker restarts;
- media invariants hold under concurrency;
- desktop and mobile media flows pass security and usability checks.

## 9. Phase 5 — Collection Use: Views, Search and Wishlist

### Work

- paginated gallery and dense table views with selected columns;
- allowlisted search/filter/sort scoped to the active owner/collection;
- responsive browse, search, quick edit and item-detail experience;
- Wishlist CRUD/dismiss and transactional conversion into a selected/default
  collection plus Acquisition and timeline event;
- indexes justified by query plans for delivered filters, not speculative fields.

### Suggested tests

- pagination bounds, stable sorting and filter combinations;
- notes search behavior and custom-characteristic limits are explicit;
- all list counts/search results exclude other users and deleted/archived records
  according to the approved view rules;
- wishlist conversion rollback and double-submit idempotency;
- gallery/table usability at phone, tablet and desktop widths;
- RU/EN labels do not change stored stable codes.

### Exit criteria

- users can reliably determine whether an item is owned from a phone;
- gallery/table/search/wishlist critical paths pass browser and tenant tests;
- query performance is measured against a representative collection dataset.

## 10. Phase 6 — Import and Export

### Work

- untrusted XLSX upload to quarantine, mapping, preview and validation;
- approved exactly-once/resumable apply behavior with a row result ledger;
- background import/export jobs using the Phase 0 queue contract;
- CSV/XLSX export with formula-injection mitigation and approved media portability;
- authenticated expiring result downloads and cleanup;
- responsive status/report screens; mapping may remain desktop-optimized but must
  be readable and recoverable on mobile.

### Suggested tests

- malformed/oversized workbooks, formula-like cells, huge strings and invalid
  dates fail safely;
- Russian/English text, long notes, missing values and multiple currencies;
- intentional identical physical items are not silently deduplicated;
- double apply/retry/crash creates no unintended rows;
- failed import leaves existing collection data unchanged;
- export round-trip preserves documented fields and safely escapes cells;
- User B cannot inspect source files, status, reports or export downloads.

### Exit criteria

- a representative real spreadsheet completes preview/apply/report safely;
- retry/crash/idempotency tests pass with multiple workers;
- exported data meets the owner-approved portability promise.

## 11. Phase 7 — Analytics and Experience Hardening

### Work

- owner-approved basic metrics derived from canonical records;
- explicit lifecycle and currency semantics; no implicit exchange-rate conversion;
- complete RU/EN coverage and locale/currency/date presentation review;
- responsive audit of every critical mobile flow named in `MVP_SCOPE.md`;
- accessibility, loading/empty/error states and realistic performance tuning.

### Suggested tests

- analytics fixtures reconcile exactly with source rows and tenant boundaries;
- per-currency valuation behavior and archived/deleted inclusion rules;
- translation-key completeness and stable-code API contracts;
- browser matrix at representative phone/tablet/desktop widths, including touch
  targets, focus, long Russian strings and mobile photo inputs;
- performance budgets measured with representative collection/photo volumes.

### Exit criteria

- approved analytics reconcile with canonical data;
- auth, browse/search, details, quick edit, photo upload, acquisition, valuation,
  disposition and wishlist are usable on mobile in both locales;
- no unresolved high-severity accessibility or responsive defects remain.

## 12. Phase 8 — Production Readiness and Launch

### Work

- complete VPS capacity/isolation audit and approve the production topology;
- configure reverse proxy, HTTPS, private PostgreSQL network and production secrets;
- select and verify object storage, transactional email, registry, backup and
  monitoring providers without leaking provider concepts into domain models;
- versioned images, controlled migration/deploy, known-good rollback and smoke tests;
- automated off-server database backups plus media-protection policy;
- isolated restore rehearsal with recorded recovery result;
- monitor API/site, host resources, PostgreSQL, queue age/dead jobs, backups and TLS;
- finish approved deletion/retention and legal/privacy launch requirements;
- staging RU/EN/mobile/security/import/export smoke suite.

### Suggested tests

- production DB is unreachable from the public internet;
- secure cookies, CSRF, headers, upload limits and safe production errors;
- backup restore into isolation followed by integrity and application smoke checks;
- failed migration/deploy rollback rehearsal using immutable prior images;
- worker/email/storage failure and recovery drills;
- dependency/container vulnerability review and repository secret scan;
- full User A/User B suite against the release candidate.

### Exit criteria

- every `SECURITY.md` release gate and `DEPLOYMENT.md` readiness item has evidence;
- restore and rollback rehearsals have succeeded and are documented;
- monitoring alerts reach the operator and dead jobs are inspectable/recoverable;
- owner has approved OQ-14 through OQ-16;
- no explicitly excluded MVP feature or infrastructure dependency has entered the
  release.

## 13. Recommended Task Sequence After Owner Review

1. Record owner answers in the source documents and remove resolved entries from
   `OPEN_QUESTIONS.md`.
2. Execute Phase 0 as one or more focused, reviewable scaffolding commits.
3. Stop at each owner-decision gate rather than embedding a recommendation in code.
4. Keep migrations and feature slices small enough to review and roll back safely.

## 14. Primary Technical References

- [PostgreSQL `SELECT` locking clause](https://www.postgresql.org/docs/current/sql-select.html)
  documents `SKIP LOCKED` as suitable for avoiding contention among consumers of
  a queue-like table.
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
  covers synchronizer tokens/custom headers, Origin/Referer checks and SameSite as
  defense in depth rather than a universal replacement for CSRF protection.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
  and [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
  are the security baselines to re-check when Phase 1 selects concrete settings.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
  is the baseline for reset-token generation, expiry, storage and response behavior.
