# R2D.2 Catalogue Administration Contract

**Status:** R2D.2B/B.1, R2D.2C/C.1/C.2 and R2D.2D implemented with repository/package `PASS`;
independent R2D.2D acceptance pending

**Date:** 2026-10-29

**Authority:** ADR-R1-001 and ADR-R2-001–005 remain normative. This document narrows future UI and
read-projection work; it does not change Catalogue governance, media publication, merge semantics,
or the public contract.

## 1. Purpose and boundaries

R2D.2 should finish the Owner/Reviewer administration experience through three separately
reviewable packages:

1. **R2D.2B — Logos Administration UX & Reliability** around the existing logo lifecycle;
2. **R2D.2C — Catalogue Provenance & Activity Timeline** as a bounded read-only projection over
   existing authoritative records;
3. **R2D.2D — Owner-wide Catalogue Media Audit** by extending the current media workspace rather
   than creating a competing administration system.

Every package follows **Simple Surface, Powerful Core**. Owner-only mutations stay Owner-only;
Reviewer receives protected reads only; Guest and Ordinary User receive no administrative access.
Catalogue logos remain distinct from `CatalogueMedia`, and both remain distinct from private
`CollectionItem` media.

R2D.2A implemented none of these three runtime surfaces. R2D.2B/B.1 implements the bounded logo
API/UI/recovery contract below, R2D.2C/C.1/C.2 implements the protected item Timeline, and R2D.2D
implements the bounded global media audit in the same media workspace.

## 2. Logos — pre-R2D.2B baseline

### 2.1 Lifecycle and API at the R2D.2A checkpoint

`CatalogueLogo` is an append-only, rights-documented asset with one of four states:
`awaiting_upload`, `active`, `disabled`, or `failed`. A partial unique PostgreSQL index allows at
most one `active` row for one `(target_kind, target_key)`. Target kinds are `manufacturer`, `series`,
and a fixed `manufacturer_group` key.

| API                                               | Role  | Current behavior                                                                                                                                                                                                   |
| ------------------------------------------------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /api/v1/catalogue/logos`                     | Owner | Returns every historical row ordered by target and creation time; active rows receive a temporary display grant.                                                                                                   |
| `POST /api/v1/catalogue/logos/upload-intent`      | Owner | Validates target and conditional rights evidence, creates an `awaiting_upload` row, and returns a bounded quarantine upload grant.                                                                                 |
| `POST /api/v1/catalogue/logos/{logo_id}/finalize` | Owner | Reads and validates untrusted bytes, creates a normalized 3:2 display derivative, stores original/display objects, then locks and activates the row while disabling the previous active row for that exact target. |
| `POST /api/v1/catalogue/logos/{logo_id}/disable`  | Owner | Locks and disables an active row; history and objects remain.                                                                                                                                                      |

The public Catalogue does not expose this administrative list. Navigation projections request only
the active display derivative and allowed attribution. If no active row exists, the row is disabled,
or object-storage grants fail, the public surface retains localized text instead of failing the
Catalogue route.

### 2.2 Rights and provenance

Allowed rights bases are `own_work`, `generated`, `licensed`, `rights_holder_permission`,
`public_domain`, and `statutory_exception`.

- every submission requires a meaningful `usage_context` and `legal_note`;
- external bases require an original `source_url`;
- `licensed` and `rights_holder_permission` require `rights_holder`;
- `own_work` requires `author`;
- `statutory_exception` requires `author` and public attribution;
- public attribution is projected only where the existing public presentation permits it;
- originals, storage keys, legal notes, actor IDs, and non-public evidence stay protected.

An official manufacturer mark and OMA VERSTAS-created presentation art use the same storage safety
pipeline but must keep truthful rights bases, author/source data, and clear labels. The interface
must not imply that generated or own-work art is an official manufacturer logo.

### 2.3 Confirmed safety and reliability properties

The previous active logo is not disabled until the replacement bytes have passed image processing,
both object writes have completed, and the activation transaction runs. A processing or storage
failure before that transaction therefore leaves the previous active logo in place. The unique
active-target index closes concurrent double activation at the database boundary. Historical rows
are retained.

The following gaps were present at the accepted R2D.2A checkpoint and are closed by R2D.2B:

1. image rejection and storage failure currently return an error while the row can remain
   `awaiting_upload`; the model has `failed`, but finalize does not record a bounded failure code;
2. object writes precede the activation transaction, so a transaction failure can leave unreferenced
   stored objects even though the previous active row remains safe;
3. a read-grant failure after activation commit can make finalize appear unsuccessful although the
   database change committed; the public projection fails safely to text, but the Owner needs an
   authoritative postcondition/status read;
4. finalize has neither an idempotency key nor an expected-active-version token, so retries and a
   replacement racing another activation are not expressed as an exact optimistic command;
5. the list endpoint returns the entire history and creates active display grants row by row; this
   is not an acceptable unbounded future history/audit API.

### 2.4 Frontend gaps at the R2D.2A checkpoint

Before R2D.2B, `/catalogue/logos` loaded all target options and exposed a select rather than a
bounded search. It shows one large form with rights fields regardless of basis, then a flat history
whose primary identifiers are raw target kind/key, status, checksum, and URL. It does not group
current and previous versions by a human target label, distinguish pending/failure recovery well,
or preserve a durable guided status after browser interruption.

The flow is functionally Owner-only and the backend remains authoritative, but it is not yet the
target experience: **choose target → see active logo → upload replacement → provide relevant rights
evidence → preview → save and activate → see verified result**.

## 3. R2D.2B — implemented Logos UX and reliability slice

### 3.1 Simple surface

Use the existing Catalogue administration shell and one logo editor, not a second logo system.

1. A compact, server-bounded target search covers manufacturer, series, and the existing named
   `PUBLIC_MANUFACTURER_GROUPS` keys. It does not add `CataloguePresentationGroup` as a logo target.
   Results show type and parent context, not UUID as the primary label.
2. The selected target shows one active logo or a truthful **No logo** state.
3. **Replace** reveals file selection, preview, rights basis, and only the conditional evidence
   fields required by that basis. Optional explanations use accessible `(i)` disclosures; legal
   confirmation, errors, and activation consequences remain visible.
4. One primary action, **Save and activate**, submits an exact replacement command. **Disable** is a
   separate secondary/destructive action for the current active logo.
5. A collapsed history shows pending, active, disabled, and failed versions with human target labels,
   dates, permitted actor labels, rights summary, and technical details on demand.

The screen must retain selected target and return context in the URL, work in RU/EN and Light/Dark,
fit 320/390/768/1440 px without horizontal scrolling, and preserve keyboard focus across upload,
error, retry, activation, and disclosure actions.

### 3.2 Implemented bounded API and operation contract

R2D.2B adds narrow protected projections without changing public DTO semantics:

- `GET /api/v1/catalogue/logos/targets` accepts `q`, optional `target_kind`, opaque filter-bound
  cursor and limit (default 20, maximum 50);
- `GET /api/v1/catalogue/logos/targets/{kind}/{key}` returns human target context, current active
  row, history (default 10, maximum 25), opaque cursor and latest Owner operation;
- protected operation status and per-logo evidence reads separate bounded history from legal/private
  evidence and do not require a signed image grant to report success;
- upload intent persists an operation before returning a grant and requires an idempotency key,
  exact expected checksum and explicitly present `expected_active_logo_id`; `null` means the Owner
  observed no active logo;
- finalize verifies the uploaded bytes, creates deterministic operation-specific original/display
  keys and compares the exact expected active version under target-level PostgreSQL advisory lock;
- disable is an exact idempotent command over one observed active logo under the same target lock;
- retry verification can recover a committed result without repeating activation. Bounded
  operation states distinguish stale, failed, retryable, successful and successful-with-preview-
  unavailable outcomes.

Processing remains synchronous, but the exact command and result are durable. A short execution
lease/token prevents concurrent duplicate finalize work, while owner-scoped idempotency makes an
exact retry return the same operation and changed payload conflict. The prior active logo remains
until successful cutover. No Quick Publish credential or vehicle `CatalogueMedia` path is reused.

Quarantine is owned by the append-only `CatalogueLogo` row and remains referenced for history even
when processing fails or becomes stale. Original/display objects are deterministically owned by the
operation and become referenced by that row only on successful processing. Reconciliation is
repeatable and limited to those exact operation keys after an uncommitted/partial storage outcome;
it never scans by filename and never deletes active/historical logo objects, vehicle media or
private personal media.

### 3.3 R2D.2B acceptance result

- Owner can search each target kind, activate first logo, replace it, disable it, and inspect history;
- Reviewer, Ordinary, and Guest cannot list protected evidence or mutate a logo;
- each conditional rights basis is validated on the server and represented truthfully in the UI;
- malformed/oversized/spoofed bytes, derivative failure, upload expiry, and storage outage fail
  without hiding the previous active logo;
- same-key retry is idempotent, changed payload conflicts, and concurrent replacement detects stale
  `expected_active_logo_id`;
- a committed activation remains discoverable after a response/read-grant failure or browser reload;
- public navigation shows the new display only after verified activation and falls back to text for
  no/disabled/unavailable logo;
- history is append-only, paginated, and contains no storage keys or closed evidence;
- RU/EN, Light/Dark, keyboard/focus, 1440/768/390/320, and no-overflow evidence is inspected.

The R2D.2B package originally reported all items above as locally passed. Independent review later
classified that evidence `NEEDS FIX`; the implementation remained the correction base. R2D.2B.1
then added the missing fresh-session, pagination, fencing, race and interruption coverage described
below. Production remains `NOT TESTED`.

### 3.4 R2D.2B.1 corrective recovery contract

- Recovery decisions use immutable IDs across rollback/commit and reload fresh locked state; a
  committed activation or preview-unavailable result cannot repeat activation/audit work.
- Target label emission, database order and cursor use the same requested-locale effective label,
  collation and UUID tie-break. A limited SQL page is not reordered by a different Python key.
- Latest-operation history enrichment is one ranked SQL row per paged logo.
- Execution-lease takeover compares freshly locked persisted token/status and fences the old actor.
- `POST /api/v1/catalogue/logos/operations/{id}/resume-upload` is Owner-only and CSRF protected. It
  may issue a fresh grant only for the exact existing awaiting/retryable intent and returns the
  persisted checksum; it cannot change bytes identity, target, rights or expected active version.
- The browser freezes one reviewed command before asynchronous hashing/upload, fences obsolete
  responses, invalidates confirmation when reviewed facts change, keeps exact retry distinct from
  an explicit post-stale new attempt, and reconciles a lost response from persisted status.
- Default, editing, completed and recovery UI states use one compact Owner flow; legal confirmation,
  error causes and publication consequences remain visible while optional diagnostics are collapsed.

R2D.2B.1 passed fresh Guest public derivative/private-sentinel checks and direct protected role
denials, including the new resume grant. Reviewer and Ordinary receive `403`; Guest receives `401`.
No migration or public DTO change was required.

## 4. Provenance & Activity — authoritative sources

There is no single authoritative Catalogue timeline, and none should be invented. The projection
must read and correlate existing domain records:

| Event family                  | Authoritative records                                                        |
| ----------------------------- | ---------------------------------------------------------------------------- |
| Canonical record              | `CatalogueItem` plus authoring `AuditEvent` where an actor/action exists     |
| Source and facts              | `CatalogueSourceRecord`, `CatalogueItemSourceLink`, `CatalogueFactAssertion` |
| Media submission/review       | `CatalogueMedia` and its existing audit evidence                             |
| Active choice and suitability | `CatalogueItemMediaSelection`, `CatalogueItemMediaDecision`                  |
| Independent publication       | `CatalogueMediaItemPublication` publish/revoke stream                        |
| Historical cohort publication | `CatalogueMediaCohortPublication` and item snapshots                         |
| Quick Publish                 | `CatalogueMediaQuickPublishIntent` and append-only step records              |
| Selective batch               | `CatalogueMediaBatchPublication` and per-item results                        |
| Duplicate merge               | `CatalogueMerge`, including survivor and duplicate identities                |
| Actor/request context         | permitted fields from `AuditEvent`                                           |

`AuditEvent` is supporting evidence, not the sole source: its resource identity varies by action and
some domain changes have stronger foreign-keyed records. Conversely, the projection must not infer
an actor or action when the authoritative row does not prove one.

Historical cohort publication, per-item publication, Quick Publish orchestration, technical
approval, selection, and suitability retain different meanings. The timeline may group related
events visually, but it must not collapse them into a fictional single approval or publication.

## 5. R2D.2C — implemented read-only Timeline projection

### 5.1 API shape

Implemented protected endpoint:

`GET /api/v1/catalogue/review/items/{catalogue_item_id}/timeline`

Inputs are a hard-capped `limit` (default 25, maximum 50), opaque `cursor`, and bounded repeatable
`family` filters (`record`, `provenance`, `media`, `publication`, `automation`, `merge`). The response
contains `items` and `next_cursor`; no unbounded total count is required.

Each projected event contains:

- stable `event_id` derived from authoritative source kind and row identity, plus a sub-event key
  only where one source row proves more than one event;
- exact `catalogue_item_id`, stable `event_type`, `occurred_at`, and `family`;
- localization code plus bounded parameters, not a prelocalized persistence string;
- permitted actor label from an active display-safe public profile, never email/session identity,
  a present-day role, or an invented system actor;
- source descriptor and related media/publication/merge identity where role policy permits it;
- a small allowlisted technical-detail object for the disclosure.

Order is deterministic descending `(occurred_at, source_rank, event_id)`. The opaque cursor carries
that validated tuple. Stable source ranking resolves timestamp ties without pretending semantic
causality. A merge event belongs to both the survivor and original duplicate history; a duplicate
tombstone may link to the survivor view while preserving its original identity.

### 5.2 Query and privacy contract

Implement the projection as bounded `UNION ALL`/CTE reads over authoritative tables, page before
enrichment, then batch-load permitted actor labels and derivative previews. Do not add a second
event table or copy all old audit data. Query count must stay constant as history grows; the test
plan includes small and large synthetic histories, query-count assertions, deterministic cursor
ties, and explain/index review.

Owner and Reviewer can read the protected projection; both receive only evidence allowed by
ADR-R1-001, and Reviewer remains non-mutating. Guest/Ordinary/public Catalogue receive no endpoint.
Omit private originals, object keys, legal/evidence notes, permission references, worker payloads,
tokens, collector identities, private `CollectionItem` data, and personal media. A rights event may
show basis/completeness without exposing closed evidence.

### 5.3 Timeline UI and acceptance

Add a compact **History** section to the exact item workspace. Human event name, date/time, permitted
actor label, and relevant image/record link are primary. Families can be filtered; technical IDs and
source evidence remain under disclosure. URL state and focus survive item navigation.

Tests must cover every event family, equal timestamps, pagination without duplicates/gaps, merged
items, missing/deleted actors, historical cohort versus per-item events, Quick/batch parent-child
relationships, role denial, privacy omissions, query budgets, RU/EN, responsive layouts, and
keyboard disclosure behavior.

### 5.4 R2D.2C acceptance result

- all six families are projected from the mapped domain/audit sources without a new event table or
  backfill;
- opaque cursors bind the exact item and family context and use the same descending
  `(occurred_at, source_rank, event_id)` tuple as SQL ordering/comparison;
- Owner and Reviewer read; Ordinary receives `403` and Guest `401`; Reviewer gains no mutation or
  Owner evidence endpoint;
- DTO allowlists exclude raw payloads and private data. Thumbnail previews use a separate
  ReviewerAuth exact-item/media proxy with `private, no-store`; no object key or presigned URL is
  emitted;
- original duplicate and survivor histories retain their own item identities and share only the
  explicit merge event/context;
- the compact lazy workspace History supports family filters, keyset Load more, URL state,
  technical disclosure, RU/EN, Light/Dark, keyboard/focus and responsive layouts;
- measured plans justified the additive audit-resource index at sole Alembic head
  `20261029_0066`; no history data was migrated or rewritten.

Package acceptance is repository-local. Production remains unchanged and `NOT TESTED`.

## 6. Owner-wide Media Audit — pre-R2D.2D projections

The current item-oriented endpoint
`GET /api/v1/catalogue/review/illustrations/items` already provides Reviewer/Owner protected reads,
server pagination (`page_size <= 24`), search and manufacturer/series/presentation/review/queue/source
filters. It returns latest-candidate, active-selection, current decision, public state, readiness,
blockers, candidate count/source/status, and bounded summary data. Its bulk readiness path has a
regression proving query count does not grow materially with Catalogue size.

The older media-oriented `GET /api/v1/catalogue/review/media/queue` is bounded (`page_size <= 50`)
and can show review/approved/hidden subsets with QA filters, but it is not a complete all-media audit
projection and its per-row enrichment is not the proven item-list query contract.

At the pre-R2D.2D checkpoint, one coherent Owner-wide audit was missing:

- every current and historical `CatalogueMedia` state, including awaiting, processing, failed,
  rejected, withdrawn, duplicate, and superseded candidates;
- rights completeness categories without revealing evidence bodies;
- selected/unselected, current/stale suitability, and exact media-publication association;
- pending/failed Quick Publish and batch membership linkage;
- date ranges, exact item/media lookup, stable source lineage, and explicit attention reason codes;
- keyset pagination stable enough for changing queues and a separate completed-history view.

R2D.2D closes these read-projection gaps without new audit/queue state. Attention/readiness codes
are derived from authoritative rows; the only schema change is the measured bounded-read index.

## 7. R2D.2D — implemented Owner-wide Media Audit

### 7.1 One workspace, three views

Extend `/catalogue/media-review`; do not add a competing administration route.

- **Images:** current and historical Catalogue candidates with preview, model, source, technical
  state, selection, suitability, and publication summary.
- **Needs attention:** the same records filtered by explicit server-derived reasons such as process
  failure, missing rights evidence, review required, no selection, stale suitability, rejected
  replacement, stale publication, or failed/pending orchestration.
- **History:** completed approvals, decisions, publication/revocation, replacement, rejection, and
  failure events. It is not mixed with unfinished work.

Each row links to the exact item workspace. URL filters, cursor/return key, and scroll context survive
the round trip. Existing R2C selection and publication remain available only in their current
authorized workflow; the audit does not silently approve, select, decide suitability, or publish.

### 7.2 Read API contract

The implemented protected read projections are:

- `GET /api/v1/catalogue/review/media/audit` for Images and Needs attention;
- `GET /api/v1/catalogue/review/media/audit/history` for recorded outcomes.

Server filters are enumerated and combinable only within measured budgets: target/manufacturer/
series, exact item/media, source (`manual_upload`, `factory`, `migration`, `unknown`),
processing/technical state, rights completeness, selected state, suitability/currentness,
publication state, attention code, Quick/batch state, and date range. Maximum page size is 50.
Opaque filter-bound cursors use `(created_at DESC, media_id DESC)` for Images,
`(attention_rank ASC, created_at DESC, media_id DESC)` for Needs attention and
`(occurred_at DESC, source_rank DESC, event_id DESC)` for History. They document live rather than
snapshot queue semantics.

The implementation pages before enrichment and batch-loads items, derivative existence,
selections, decisions, publication and orchestration summaries. It returns the accepted protected
exact item/media proxy path instead of creating grants or storage calls in the list. Static cursor
ties, changing membership and malformed/context-mismatched cursors are covered. A 10,000-row run
demonstrates fixed query counts and bounded response sizes; its plan justified additive index
`(catalogue_item_id, created_at, id)` at sole Alembic head `20261029_0067`.

Owner and Reviewer can read; only Owner retains current mutation endpoints. The projection contains
global `CatalogueMedia` only. It must never join or expose private `Media`/`CollectionItem` photos,
private originals, object keys, closed rights evidence, worker payloads, or collector data.

Exact predicates, source qualification, live-cursor semantics and measured results are recorded in
`R2D2D-media-audit-source-filter-map.md` and the R2D.2D package/report. Models with no media remain in
the preserved R2C Models view; the audit never fabricates a media row.

## 8. Shared UI contract

All three runtime packages use existing OMA VERSTAS tokens and components:

- calm, airy hierarchy and one obvious primary action where a mutation exists;
- short labels understandable without opening help;
- accessible click/touch/keyboard `(i)` disclosures for optional explanations;
- visible legal confirmations, blocker reasons, errors, and material consequences;
- technical UUID/SHA/fingerprint/audit evidence under explicit disclosure;
- honest pending/active/disabled/failed and empty states;
- no unnecessary confirmation dialog or fabricated linear progress;
- persistent URL/context, focus restoration, Escape behavior, RU/EN, Light/Dark, and
  1440/768/390/320 support without horizontal overflow.

## 9. Release build hygiene recorded by R2D.2A

The production contract is `npm run build` (`ng build --localize`) plus the separate
`npm run build:native` production/native target. `angular.json` remains unchanged at 4 kB warning
and 8 kB error for any component style.

| Metric                                            |                R2D.1 baseline |         R2D.2A result |
| ------------------------------------------------- | ----------------------------: | --------------------: |
| `catalogue-item-workspace-page.scss` compiled CSS |     8.19 kB; 189 B over error | 8.00 kB; warning only |
| `media-review-page.scss` compiled CSS             |  16.18 kB; 8.18 kB over error | 7.68 kB; warning only |
| Initial bundle                                    |                     667.13 kB |             667.85 kB |
| Optimized localized web build                     |                        exit 1 |                exit 0 |
| Optimized localized native build                  | blocked by same source budget |                exit 0 |

The media review page contained several independent areas with a single 16 kB scoped stylesheet.
R2D.2A extracted its existing batch panel, card grid, summary, and alternatives into small cohesive
Angular components with scoped styles. The workspace stylesheet removed a bounded duplication while
keeping its existing page scope. No CSS moved wholesale to global scope, no `!important` workaround
was added, and no budget/configuration was raised.

The initial-bundle warning (500 kB budget versus 667.85 kB) and existing component warning-budget
entries remain visible. They do not breach the configured error limit and were not hidden. The
0.72 kB initial increase reflects component boundaries and is accepted for the bounded architecture
improvement; the release-blocking style errors are removed. Future bundle reduction is a separate
performance task, not a reason to weaken this package's gate.

## 10. Sequencing and stop boundary

1. R2D.2B may implement only the logo workflow/reliability contract after separate Owner approval.
2. R2D.2C implemented only the protected item Timeline after its projection/query/privacy contract
   was mapped and tested against the real source tables; the package is now stopped.
3. R2D.2D implements the authorized extension of the existing media workspace and is stopped for
   independent acceptance. Later optimization or visual work does not start automatically.

No package starts automatically, and none authorizes production access, a production migration,
real logo/media mutation, factory work, Reviewer mutation, or R3.
