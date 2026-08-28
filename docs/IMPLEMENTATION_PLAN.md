# Scale Model Collection — Implementation Plan

## 1. Status and Scope Guardrails

**The owner accepted the reconciled baseline. Phases 0 and 1 were implemented on 2026-08-22;
Phases 2 through 7 were implemented on 2026-08-23. This document preserves that historical
implementation plan. `PLATFORM_MASTER_ROADMAP.md` is the canonical forward execution plan;
legacy Phase 8 is no longer the immediate next phase.**

This plan contains no application implementation. When approved, work proceeds in small reviewable milestones. MVP excludes AI, billing, global catalogue implementation, marketplace, community/social features, microservices, Kubernetes, Redis, and RabbitMQ.

Document authority:

- `MVP_SCOPE.md` — delivery scope and gates;
- `DOMAIN_MODEL.md` — domain names and invariants;
- `SECURITY.md` — mandatory controls;
- `DEPLOYMENT.md` — operational requirements;
- `ARCHITECTURE.md` — integrated technical design;
- `OPEN_QUESTIONS.md` — only genuinely unresolved decisions;
- `TECHNICAL_DECISIONS_RESEARCH.md` — evidence and implementation detail;
- `DATASET_OBSERVATIONS.md` — real-world data-shape/import evidence, not a universal schema.
- `PLATFORM_MASTER_ROADMAP.md` — canonical forward roadmap and execution sequence.

## 2. Cross-Cutting Definition of Done

Every implemented milestone must:

- preserve tenant ownership in schema, query, API, job, and storage paths;
- include positive and cross-user negative tests;
- use stable codes with RU/EN UI labels;
- meet responsive/mobile acceptance for affected flows;
- add migrations and rollback/recovery notes for schema changes;
- keep money exact and totals separated by currency;
- keep authoritative history in specialised records plus `CustomEvent`;
- update API/documentation and operational runbooks as applicable;
- pass formatting, lint, type, unit, integration, security, and build checks in scope;
- introduce no excluded feature or unapproved provider coupling.

## 3. Dependency Map

```text
Owner accepts reconciliation
  -> Phase 0 foundation
      -> Phase 1 identity/tenant boundary
          + auth-required PostgreSQL queue/worker/email boundary
          -> Phase 2 collections/items
              -> Phase 3 history/lifecycle/archive
                  -> Phase 4 private media
                  -> Phase 5 daily collection UX
                      -> Phase 6 import/export
                          -> Phase 7 analytics/hardening
                              -> legacy Phase 8 plan (superseded as the immediate next step)
                                  -> forward sequencing in PLATFORM_MASTER_ROADMAP.md
```

The disposition/archive UX is resolved: disposition never auto-archives, and archive remains explicit. Final providers/topology do not block local development.

## 4. Phase 0 — Foundation Before Feature Coding

### Entry gate

Satisfied: the owner explicitly accepted the reconciled baseline and authorised the focused Phase 0 task.

### Goal

Create a reproducible, testable monorepo foundation without implementing product features.

### Work

1. Repository scaffolding
   - establish `frontend/`, `backend/`, shared docs/scripts, and ownership conventions;
   - pin current stable runtimes/dependencies after checking official documentation;
   - add formatter/linter/type-check commands and dependency lockfiles.
2. Backend test harness
   - FastAPI application factory/skeleton only;
   - pytest unit/integration split;
   - isolated PostgreSQL test database and transaction cleanup;
   - initial migration smoke test.
3. Frontend test harness
   - Angular workspace/shell only;
   - unit test and production build commands;
   - responsive viewport/E2E harness capable of RU/EN checks.
4. Environment/config strategy
   - typed configuration and startup validation;
   - checked-in example environment file without secrets;
   - local/test/staging/production separation and unsafe-default rejection.
5. Database/migrations
   - PostgreSQL connection plumbing;
   - Alembic setup and empty/baseline migration policy;
   - documented migration/rollback workflow.
6. Health checks
   - liveness and readiness contracts;
   - database dependency included only in readiness;
   - worker heartbeat contract.
7. CI
   - Markdown/whitespace/link checks where practical;
   - backend lint/type/test/migration smoke;
   - frontend lint/test/build;
   - container build and dependency/security scan baseline.
8. Local Docker development
   - Dockerfiles and Compose for foundation services;
   - private network, health ordering, persistent dev database volume;
   - documented one-command start/check/stop workflow.
9. Initial tenant-isolation/security test pattern
   - two synthetic users/resources;
   - owner-scoped repository/API fixture pattern;
   - one positive and one forbidden/not-found cross-user test;
   - CI must run it from the start.
10. Production measurement plan
    - capture VDSina CPU/RAM/disk/network/workload baseline;
    - define Argon2id, image, PostgreSQL, queue, backup, and restore benchmarks;
    - do not decide topology yet.

### Suggested tests

- clean checkout can bootstrap and run all checks;
- configuration fails fast on missing/unsafe production values;
- migration upgrade from empty database succeeds;
- liveness works without dependencies and readiness fails when PostgreSQL is unavailable;
- frontend production build and representative phone viewport harness run;
- cross-user fixture test proves the tenant-scoped pattern;
- containers are non-public except intended local ports and no secret is committed.

### Exit criteria

- reproducible local foundation documented and green in CI;
- backend/frontend test harnesses both execute;
- PostgreSQL/Alembic and health contracts work;
- initial tenant-isolation test is mandatory in CI;
- Docker development works from a clean checkout;
- provider-neutral configuration seams exist;
- VPS measurement procedure is ready;
- no product feature, domain migration, or feature UI has been implemented.

## 5. Phase 1 — Identity, Sessions, and Tenant Boundary

**Status: complete.** See `PHASE1_IDENTITY.md` for the implementation record and validation evidence.

### Dependencies

Phase 0 complete.

### Work

- user, session, verification/reset token, and audit persistence;
- the minimum PostgreSQL durable queue, separate worker, and provider-neutral email adapter
  required by verification and password reset;
- auth email jobs inserted atomically with token state and processed outside request paths;
- `FOR UPDATE SKIP LOCKED`, renewable leases, fencing, bounded retry/backoff, dead state,
  and idempotent verification/reset handlers;
- registration creates exactly one default `My Collection` as part of onboarding;
- Argon2id RFC 9106 memory-constrained baseline, benchmarked/tuned without silent weakening;
- 15–128 character password policy without composition/periodic rotation;
- opaque PostgreSQL sessions, `__Host-` Secure HttpOnly SameSite=Lax Path=/ cookie, no Domain;
- 14-day idle and 30-day absolute lifetime; renewal capped by absolute expiry;
- session-bound CSRF header, exact Origin/Referer validation, no state-changing GET;
- 24-hour verification and 1-hour reset tokens, hashed/single-use/unambiguous resend;
- disable/revoke operations and rate limits;
- same-origin Angular auth shell and RU/EN messages.

### Suggested tests

- password boundaries and Argon2id verification/rehash path;
- cookie attributes, idle renewal cap, absolute expiry, logout/revocation;
- CSRF missing/mismatch/cross-origin rejection for every unsafe method;
- verification/reset expiry, replay, resend invalidation, enumeration resistance;
- two-user access suite and onboarding/default-collection concurrency.
- competing-worker claim, expired-lease recovery, stale-fence rejection, retry/dead state,
  and auth-email idempotency.

### Exit criteria

- all approved security parameters are explicit configuration/tests;
- exactly one default collection exists after onboarding;
- server-side tenant boundary pattern is used throughout;
- secrets/tokens are absent from logs;
- responsive RU/EN auth flow passes.
- verification/reset delivery uses the durable worker boundary; API requests never send email
  synchronously or through in-process background tasks.

## 6. Phase 2 — Multiple Collections and Personal Items

### Dependencies

Phase 1 complete; condition/category policy approved.

### Work

- create/rename/list/select collections and atomically change default;
- collection item persistence with only target collection/name explicit;
- lifecycle default `owned`, `holding_role` default `collection`;
- owned-item `holding_role` transitions between `collection` and `duplicate` without changing lifecycle or acquisition;
- optional identity fields, `description`, and `private_notes`;
- shared historical-date representation and money value handling;
- acquisition, historical packaging semantics (superseding the original singleton delivery), and custom characteristics;
- stable optional condition codes and collection-scoped user-defined categories;
- practical search, filters, pagination, sorting, and table/gallery foundations;
- Quick Add optimised for mobile and default target behaviour;
- no future catalogue field/table/API requirement beyond documenting the later optional relation.

### Suggested tests

- exactly-one default under concurrent change;
- collection/item owner consistency and cross-user nested-ID attacks;
- save with only collection/name; all optional fields absent;
- description/private notes import/API separation;
- packaging absent/no-record/unknown distinctions;
- date precision/range validation and currency exactness;
- mobile Quick Add and collection picker at representative widths.
- role change preserves item/acquisition/lifecycle/collection.

### Exit criteria

- multiple collections and deterministic default flows work;
- personal items never require catalogue data;
- optional/specialist data remains extensible;
- tenant and responsive acceptance passes.
- collection and duplicate views are distinct and role transitions work for owned items.

## 7. Phase 3 — Valuations, Timeline, Lifecycle, and Archive

**Status: complete.** See `PHASE3_HISTORY_LIFECYCLE.md` for the implementation record and validation evidence.

### Dependencies

Phase 2 complete; disposition/archive UX approved before final workflow.

### Work

- valuation append, void, supersede, and deterministic current query;
- disposition sale/exchange/gift/lost/disposed/other and explicit void/correction;
- archive/restore independent of lifecycle/role;
- archive-first soft delete, 30-day recovery, and idempotent purge job;
- `CustomEvent` for non-specialised history;
- timeline read model from acquisition, packaging, valuations, disposition, and custom events only;
- durable purge job records created atomically with soft deletion;
- responsive history, disposition, archive, and correction UI; existing role changes remain visible where the history design requires it.

### Suggested tests

- every disposition kind changes lifecycle atomically and retry does not duplicate;
- correction preserves the erroneous record and restores `owned`, prior holding role, and active visibility;
- archive never mutates lifecycle/role or dependent data;
- delete requires archive, recovery works before deadline, purge is idempotent;
- current valuation per-currency tie-breaker and void/supersede behaviour;
- timeline contains one authoritative projection per source and cannot be edited as business truth;
- all flows reject cross-user IDs and work at phone widths.

### Exit criteria

- lifecycle, role, archive, and deletion are demonstrably independent;
- historical corrections do not silently destroy facts;
- no authoritative derived `ItemEvent` storage exists;
- disposition leaves the item in Former Items and archive is always explicit.

## 8. Phase 4 — Private Media

**Status: complete on 2026-08-23.** Implementation details and validation boundaries are in `PHASE4_PRIVATE_MEDIA.md`.

### Dependencies

Phases 1–3 complete; S3 adapter contract ready (final provider may remain configuration).

### Work

- private storage keys and short-lived grants;
- quarantine → validate/decode/orient → re-encode derivatives → activate pipeline;
- JPEG/PNG/WebP; conditional HEIC/HEIF decoder gate;
- proxy/API/worker enforcement of 20 MiB, 50 MP, 12,000 px, and 10 active photos/item;
- original retention plus thumbnail/gallery/detail derivatives;
- explicit deletion and cleanup jobs;
- private responsive upload/gallery/item-detail UX.

### Suggested tests

- magic-byte/MIME mismatch, malformed/polyglot, decompression bomb, dimension/pixel/size/count limits;
- EXIF orientation output and derivative metadata stripping;
- HEIC/HEIF security/integration corpus or clear disabled response;
- quarantine failure cleanup/retry;
- expired/cross-user signed grants rejected;
- original survives derivative regeneration and is selected for export.

### Exit criteria

- unprocessed uploads are never visible as active media;
- original and derivatives are distinct/private;
- limits are consistent across all enforcement layers;
- HEIC/HEIF ships only if its gate passes;
- responsive photo workflow passes.

## 9. Phase 5 — Daily Collection Use and Wishlist

**Status: complete on 2026-08-23.** Implementation details, field mapping, correction boundary, and validation are in `PHASE5_DAILY_USE_WISHLIST.md`.

### Dependencies

Phases 2–4 complete; taxonomy policy resolved.

### Work

- owner-scoped search, filters, stable sorting, cursor/page strategy;
- table/gallery views with collection, holding-role, lifecycle, and archive controls;
- include/exclude duplicates, disposed, and archived records;
- wishlist CRUD and selected/default collection conversion;
- responsive RU/EN navigation and accessibility.

### Suggested tests

- filters distinguish curated/duplicate/disposed/archived states;
- stable pagination and special-character/long-text search;
- atomic idempotent wishlist conversion;
- cross-user list/count leakage tests;
- phone/tablet/desktop gallery/table/filters and keyboard accessibility.

### Exit criteria

- collector can complete normal mobile/desktop workflows;
- views/counts consistently use documented state semantics;
- no future catalogue dependency leaks into the wishlist/item flow.

## 10. Phase 6 — XLSX Import and Portable Export

**Status: implemented on 2026-08-23.** Detailed boundaries, selected libraries, retention, state machines, and acceptance evidence are in `PHASE6_IMPORT_EXPORT.md`.

### Dependencies

Canonical item/media models and durable queue complete.

### Work

- secure XLSX upload/parser limits, sheet/table detection, mapping, preview, warnings;
- conservative parsing of blank/placeholders, special characters, long text, formulas, approximate dates, packaging, and custom characteristics;
- immutable preview/operation and exactly-once atomic apply;
- preserve duplicate-looking physical rows;
- background ZIP export for all/selected collections;
- versioned manifest, workbook, original photos, private expiring download;
- application cleanup only of generated artifacts.

### Suggested tests

- representative synthetic workbook variants based on `DATASET_OBSERVATIONS.md`, never copied private data;
- duplicate-looking rows stay distinct;
- repeated/concurrent apply creates records once;
- rollback leaves no partial item set on failure;
- formula/summary cells are not silently imported as facts;
- export round-trip preserves descriptions/private notes/date precision/custom fields and includes originals across collections;
- expired download denied while source data remains.

### Exit criteria

- user approves exactly what will be imported;
- approved operation is at-most-once applied despite at-least-once jobs;
- no personal reference-dataset values enter fixtures/logs;
- portable export fulfils the documented data promise.

## 11. Phase 7 — Analytics and Experience Hardening

**Status: COMPLETE.** See `PHASE7_ANALYTICS_HARDENING.md` for the implemented contract, date/money semantics, UI hardening, synthetic 10,000-item evidence, query plans, and validation record.

### Dependencies

Canonical collection, lifecycle, valuation, and import data complete.

### Work

- curated/duplicate/disposed/archived counts;
- acquisition/spending/source analytics;
- disposition/proceeds analytics;
- composition by approved dimensions;
- current valuation and trends;
- currency-separated presentation without automatic FX;
- query measurement/index tuning only from evidence;
- responsive charts/tables and accessible textual equivalents.

### Suggested tests

- lifecycle/role/archive combinations counted in correct buckets;
- currency groups never merge;
- void valuations/dispositions handled correctly;
- deterministic current valuation tie-break;
- no cross-user aggregate leakage;
- results derive from canonical records and match fixture-level queries;
- responsive/a11y checks.

### Exit criteria

- all approved analytics are present and semantically documented;
- no manually maintained aggregate tables exist without measured/approved need;
- query performance meets measured MVP budgets.

## 12. Legacy Phase 8 — Private-Beta Readiness (Superseded as Immediate Plan)

This section is retained as historical planning context. It is not the immediate execution plan.
The useful operational work is scheduled under Platform Phase 7 — Production Hardening in
`PLATFORM_MASTER_ROADMAP.md`, after the preceding master-roadmap packages and their reconciliation
gates.

### Dependencies

All previous phases complete; production providers/topology selected where required.

### Work

- harden and capacity-test the Phase 1 PostgreSQL queue across all subsequently added job kinds;
- add audited admin inspection and eligible retry for failed/dead jobs;
- narrow audited admin operations and enforced admin MFA;
- daily encrypted off-server database backups and automatic result verification;
- object-storage protection/versioning where supported;
- isolated monthly restore procedure and evidence;
- monitoring, alerting, incident/recovery/runbooks, secrets rotation;
- measured Argon2id/image/database/worker/VPS capacity;
- security, accessibility, responsive, RU/EN, and portability regression pass;
- invite-only beta controls.

### Suggested tests

- concurrent workers do not claim the same lease; stale workers cannot finalise;
- expired lease recovers; retries stop at dead; handler side effects remain idempotent;
- account disable/session revoke/job inspect-retry actions require MFA/role and are audited;
- restored environment meets internal RPO ≤24h/RTO ≤8h and preserves tenant/media integrity;
- deployment/rollback/health/secret and external-exposure drills;
- full critical-flow E2E at phone and desktop widths.

### Exit criteria

- invite-only private-beta security/operations gates in `SECURITY.md` and `DEPLOYMENT.md` pass;
- recovery evidence meets internal targets;
- no broad admin dashboard or direct-database operational dependency exists;
- unresolved public-launch legal/provider decisions remain explicitly gated.

## 13. Public/Commercial Launch Gate

This is not an automatic implementation phase. Before public/commercial launch, obtain qualified legal/privacy review, approve final providers/geography/domain/topology, document retention/subprocessors/transfers, and re-evaluate recovery/security/capacity targets. Generic templates are insufficient.

## 14. Recommended Next Codex Task

Use the recommended immediate sequence in `PLATFORM_MASTER_ROADMAP.md`. Reconcile every requested
roadmap package against the current repository before implementation, and stop at each reviewed
package boundary. Do not begin legacy Phase 8 or any master-roadmap package automatically.
