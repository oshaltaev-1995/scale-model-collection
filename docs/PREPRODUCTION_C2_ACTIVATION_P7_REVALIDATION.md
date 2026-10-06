# C2 — Activation Gate and Bounded P7 Revalidation

**Decision date:** 2026-10-06  
**Status:** implementation complete; production activation pending

## 1. Scope and closure decision

C2 closes the local implementation of the pre-production Private Messaging & Exchange Fund
extension. It does not deploy or enable the capability in production, close P7.17/P7.19/P7.20,
or start Closed Alpha. The code/schema may be deployed with the interactive capability disabled;
real activation remains an explicit operator decision after the external P7 gates below.

The authoritative historical checkpoint remained read-only throughout this work:

- path: `/Users/olegshaltaev/Backups/oma-verstas/final-1042/checkpoint-20261004T181003Z`;
- backup ID: `20261004T181009Z-db66d3f6`;
- restic snapshot: `6202566934b573d19a09e3c4e3caded300909961aa7346b5e9a75ecf5be2fe37`.

No live PostgreSQL, Garage data, factory output or checkpoint content was changed.

## 2. Runtime activation contract

`SMC_MESSAGING_EXCHANGE_ENABLED` is the only gate. It is a typed boolean setting, defaults to
`false`, and accepts only an actual boolean or the case-insensitive, whitespace-trimmed strings
`true` and `false`. Values such as `1`, `0`, `yes`, `on`, empty text and null fail settings
validation. Changing it requires an application restart and never requires a migration.

One central FastAPI dependency returns the existing neutral `404 RESOURCE_NOT_FOUND` before the
interactive route executes. It is attached to the user-facing messaging routers, user report/block
state, owner ExchangeOffer router, and all public Exchange projection routers. It is not copied
through individual handlers.

When OFF, users cannot list/read/start/send messages, mutate read/block/report state, manage owner
Offers, or query public Exchange projections. This changes accessibility only: it does not delete
Conversations, Messages, unread state, contexts, Offers, Reports or export metadata.

Safety and data-lifecycle operations deliberately remain outside the gate:

- moderator DM report list/detail/resolution;
- 90-day evidence purge and other worker retention maintenance;
- Account Data Export and Collection exports;
- permanent account erasure;
- backup/restore, migrations, health/readiness and administrative recovery.

This is the required distinction between **feature availability** and **data lifecycle / safety
operations**. Turning the feature OFF during an incident cannot strand moderation or privacy work.

## 3. Runtime capability and frontend behavior

Anonymous `GET /api/v1/runtime-capabilities` returns only:

```json
{"messaging_exchange_enabled": false}
```

It contains no secret or arbitrary configuration. Angular loads and caches this response for the
application lifetime; network/error/malformed-state handling fails closed. Exchange service calls
also consult the capability, so a hidden component cannot accidentally issue an Exchange request.

When OFF, Messages navigation/badge, generic Message CTA, owner Exchange control, Catalogue and
PublicProfile Exchange sections, PublicItem Exchange state and every Propose exchange action are
absent. `/messages` and `/messages/:conversationId` are guarded before component activation and
redirect to the normal safe home route. Catalogue, Collections, PublicProfile identity, Transfers,
Account Data Export and other non-extension functions remain available.

Automation explicitly opts IN. Production-like examples explicitly set `false`; missing config is
also false. There is no static Angular build flag, per-user rollout or feature-flag platform.

## 4. OFF / ON / OFF-after-data evidence

Unit and integrated browser coverage prove OFF, ON, OFF after existing data, and ON again. The
final exact-image smoke additionally used the same disposable 0046 database:

| State | Capability | Interactive route | Durable row counts |
| --- | --- | --- | --- |
| OFF | `false` | public Exchange request `404` | 251 conversations / 10,252 messages / 1 Offer / 1,001 reports |
| ON | `true` | same anonymous authenticated route reaches auth and returns `401` | unchanged |

Backend, worker and edge stayed healthy; EN and RU applications returned 200 through TLS. OFF did
not alter data, and ON required no schema action or duplication. The Playwright matrix covers nav,
CTA/sections, guarded routes, mobile RU, serious/critical Axe and the existing Messaging/Exchange/
contextual-message workflows.

## 5. Angular and application dependency remediation

The starting frontend used Angular runtime 22.1.3, build/CLI 22.1.5 and `angular-eslint` 22.1.0.
The current audit identified the Angular Router advisory affecting `>=22 <22.2`. The smallest
coherent supported set is now:

- Angular common/compiler/core/forms/platform-browser/router: `22.2.1`;
- Angular build/CLI/compiler-cli/localize: `22.2.1`;
- `angular-eslint`: `22.2.0`.

`npm ls` has one valid coherent graph. Full `npm audit` reports 0 Critical, 0 High, 0 Medium,
0 Low and 0 Informational vulnerabilities; the previous Router advisory is gone.

The same-day Python audit found three new advisories in transitive `urllib3 2.7.0`. The lock was
advanced to `2.8.0`, the published fixed version. `pip-audit` then reported no known third-party
vulnerabilities (the local unpublished project is expectedly skipped). Exact-image rehearsal also
found that the worker's `defusedxml` import had been accidentally supplied only by the dev audit
tree. It is now an explicit `0.7.1` runtime dependency; production sync excludes the dev group and
is frozen at runtime.

Application/dependency verdict: **0 Critical / 0 High / 0 Medium / 0 Low / 0 Informational**.

## 6. Fresh production images and scan verdict

Fresh arm64 images built from current C2 source, without publishing or deployment:

| Role | Exact local image ID | Size | Scout result |
| --- | --- | ---: | --- |
| backend | `sha256:58e6f1b003a6d5d8d28aa998f24a7751f755fcf0ab33a3191c5fc6b26363ad38` | 193,440,215 bytes | 0C / 8H / 6M / 26L / 5 unspecified |
| worker | same backend image | 193,440,215 bytes | same result |
| edge | `sha256:65e036c92cba2454150da13d908565f9a6714dfce83d763613f4fd07a1d6b372` | 10,987,195 bytes | 0C / 0H / 0M / 0L / 0 unspecified |

The backend moved to Python `3.14.8-slim-trixie`, applies current Debian upgrades, installs only
runtime dependencies, and cannot sync at container startup. Edge remains Nginx 1.30.5 but uses the
smaller current Alpine slim runtime and applies available APK security updates.

Of the eight backend High reports, five are inherited base-attestation Python-package records for
`urllib3 2.7.0`, `msgpack 1.1.2` and `setuptools 70.3.0`; those packages are not importable from the
base interpreter and the application venv contains fixed `urllib3 2.8.0`, fixed `msgpack 1.2.1`
when present, and no setuptools. `docker scout --ignore-base` reports no application-layer
Critical/High. Three real Debian source-package High reports remain without a fixed package:
`gcc-14` (`CVE-2026-95619`, `CVE-2026-102010`) and `zlib` (`CVE-2026-85091`). The six Medium,
26 Low and five unspecified reports are likewise inherited/upstream inventory; none is silently
treated as a clean exact-image scan.

Container verdict: **BLOCKED BEFORE FUTURE CUTOVER**. The edge image is clean, but the backend/
worker digest cannot pass the zero-open-High production policy until a fixed compatible base is
available and a newly rebuilt exact digest is rescanned. This is an external/time-dependent release
gate, not an application dependency vulnerability and not a reason to misstate C2 as production
ready.

## 7. Historical migration rehearsal

The checkpoint PostgreSQL dump was independently restored into disposable
`smc_c2_rehearsal_test`. Before migration it reported:

- Alembic `20261004_0041`;
- 3 Users, 5 Collections, 162 CollectionItems;
- 1,042 CatalogueItems;
- 1,042/1,042 covered illustration plans;
- 798 active approved prototype illustrations;
- 1,271 CatalogueMedia and 3,393 derivatives.

Restore took 2.02 seconds. The real sequence `0041 -> 0042 -> 0043 -> 0044 -> 0045 -> 0046`
completed in 1.71 seconds on PostgreSQL 18 with transactional DDL and no observed blocking session.
`alembic current` returned `20261006_0046 (head)` and `alembic check` reported no new operations.
All counts above were unchanged, and the new Messaging/Exchange/C1 tables were empty as expected.

The changes create new tables/indexes and add the reviewed I1/C1 nullable/check/FK columns and
constraints. At current scale no maintenance window is indicated by measured duration, but the
future deploy still drains writers, takes a verified backup and runs exactly one migrator. Old code
compatibility is not assumed; deploy starts the current release with the feature OFF.

## 8. Current-schema backup/restore delta

A separate 0046 disposable dataset contained a Conversation, two Messages including contextual
history, UserBlock, DM Report/Resolution, ExchangeOffer and expired Account Data Export metadata.
A custom-format PostgreSQL dump had SHA-256
`4637e1003b07af9b1d7b1adfd5eccdfe28f85d510a3f22b71cc1a5de19a0897c` and restored into a new
empty database with identical counts and Alembic 0046. The application ORM read the restored rows;
the DirectMessage context/report checks and `ON DELETE SET NULL` Offer FK were present. This proves
the current durable schema delta, not real off-host activation.

P7.13 object inventory intentionally covers referenced durable private/Catalogue originals and
derivatives. `exports/...` Account Data Export bundles are ephemeral/regenerable and are excluded;
their job metadata remains in PostgreSQL. A restored byte cannot become downloadable by itself:
owner authorization, READY state, non-null storage key and unexpired `expires_at` remain mandatory,
and cleanup clears expired keys. Durable Collection/Catalogue/private Media policy is unchanged.

## 9. Erasure-aware rollback and recovery

Ordinary code rollback never restores an older database and never routinely downgrades 0046. Before
real feature data exists, abort cutover or run a previously proven code image while retaining the
forward schema. After activation, the first safety action is setting the capability OFF, then fix
forward or use only a code image proven compatible with 0046. Extension tables are not deleted.

No independent off-host post-snapshot erasure journal exists today. Therefore permanent erasure in
a real environment has a hard production-activation gate: provision a separate append-only,
integrity-authenticated journal in a different failure domain containing only erased User UUID,
`occurred_at` and operation/audit ID; test operator read/replay access. A disaster-restored service
must remain non-public/quarantined with the feature OFF, email/jobs/public traffic disabled until:

1. DB/object restore and checks pass;
2. every journaled erasure newer than the snapshot is reapplied idempotently;
3. expired export objects/jobs are made unavailable and cleaned;
4. account/session/public-profile/Exchange privacy checks pass; and
5. a named operator approves cutover.

A pre-erasure backup is never an ordinary deployment rollback. P7.13 off-host activation and this
journal/reconciliation drill remain mandatory external work.

## 10. Capacity and storage delta

The bounded PostgreSQL 18 fixture held 251 Conversations, 10,252 Messages and 1,001 DM Reports.
Measured warm `EXPLAIN ANALYZE` results on the developer Docker host:

| Path | Result |
| --- | ---: |
| inbox page (51 rows, all 251 matching) | 0.210 ms |
| unread count | 0.053 ms |
| history page (51 of 10,002) | 0.564 ms |
| report queue (50 of 1,001) | 0.357 ms |
| send lock/idempotency/update/insert DB primitives | about 1.8 ms total |
| Account Data Export read/sort of 10,002 messages | 14.319 ms, about 3.0 MB sort memory |

History and idempotency use their composite indexes. For the deliberately small inbox/unread table
where every row matched, PostgreSQL rationally chose a 5-page sequential scan. No N+1 Exchange
context load is introduced, X2's existing 4,000-Offer evidence remains valid, and no index/migration
is justified.

At this fixture, Messages including indexes occupied 5,176 KiB (~0.51 KiB/message) and reports
400 KiB (~0.40 KiB/report, mostly already purged evidence). Planning for 100,000 ordinary messages
is therefore tens of MiB before normal PostgreSQL overhead, not a new media class. ExchangeOffer is
small relational intent. Export bundles are bounded temporary private objects with 24-hour expiry;
they are not durable growth. Catalogue illustration storage is not counted again.

## 11. Observability, health and security surface

No body, preview, report evidence, reporter detail, moderator note or export content is added to
logs. Existing structured request status/route aggregates surface send and projection failures;
existing worker events surface evidence-purge and export failures; C1 audit/worker paths surface
erasure failure without personal payload. The flag adds no Redis, broker, WebSocket or readiness
dependency. `/health/live` and `/health/ready` are unchanged and stay healthy while OFF.

Exact-image edge smoke revalidated EN/RU delivery, HSTS, CSP, `X-Frame-Options: DENY`, health,
capability and the OFF 404 boundary. The Angular update introduced no CSP/script/framing relaxation.
OpenAPI follows the existing environment policy; the feature dependency is authorization at
runtime, not documentation hiding.

## 12. P7.17 and P7.18 additions

P7.17 remains **NOT STARTED / DEPLOYED ENVIRONMENT REQUIRED**. Its prepared first-deploy/OFF cases
now include capability false, absent UI, neutral endpoints, unaffected core app, moderation,
retention, export and erasure. Activation/ON cases include two-user DM/unread/read, Block, Report/
moderation, owner Exchange intent, explicit privacy/public projections, contextual proposal,
privacy suppression, withdrawal, Account Data Export and a controlled erasure account where safe.

P7.18 remains **IMPLEMENTATION READY / PRODUCTION REHEARSAL PENDING**. Offline evidence now adds
the 0041-to-0046 rehearsal, feature OFF as first safety brake, forward-schema preservation,
non-destructive OFF/ON toggling, erasure journal gate and restore privacy quarantine. The deployed
rollback rehearsal is not claimed complete.

Future sequence is: fresh fixed/scanned digests -> verified source backup -> migrate to 0046 ->
start current release OFF -> core/OFF smoke -> activate external backup/monitoring/email/storage ->
deployed rollback/P7.17 -> readiness approval -> explicitly enable -> ON smoke -> bounded alpha.

## 13. Verification summary and remaining gates

Completed locally: focused/full backend and frontend tests, strict static checks, localized builds,
OFF/ON browser coverage, production-like exact-image backend/worker/edge smoke, restored-checkpoint
migration, current-schema dump/restore, dependency audits, image scans, Markdown/secret/diff checks.
The detailed final execution counts are recorded in the C2 commit report.

Remaining external or time-dependent work:

- a fixed backend base and clean exact-digest rescan;
- production VPS, named operator/MFA and P7.9 secrets;
- DNS/TLS, Yandex private bucket and Brevo activation;
- independent off-host restic destination, escrow, timer and real restore drill;
- external monitoring/alert delivery;
- independent append-only erasure journal plus reconciliation drill;
- real deploy with feature OFF, P7.17, deployed P7.18 rollback, P7.19 and P7.20;
- explicit owner approval before enabling the capability and starting Closed Alpha.

Final extension status: **CLOSED / IMPLEMENTATION COMPLETE / PRODUCTION ACTIVATION PENDING**.
Wishlist matching, global Exchange, marketplace/transactions, donations, notifications/email,
realtime, attachments and media-bot work were not started.
