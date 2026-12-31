# Scale Model Collection — Architecture

## 1. Purpose and Authority

This document integrates the approved MVP design. Authority is `MVP_SCOPE.md` for delivery scope, `DOMAIN_MODEL.md` for domain terms and invariants, `SECURITY.md` for controls, and `DEPLOYMENT.md` for operations. `TECHNICAL_DECISIONS_RESEARCH.md` supplies evidence; `DATASET_OBSERVATIONS.md` supplies real-world data-shape evidence but is not a universal schema. `OPEN_QUESTIONS.md` contains only unresolved decisions.

Legacy Collection MVP Phases 0 through 7 are complete. Legacy Phase 8 remains historical planning
but is no longer the immediate implementation boundary. `PLATFORM_MASTER_ROADMAP.md` governs
forward sequencing and schedules production hardening at Platform Phase 7.

## 2. Boundaries and Style

MVP includes private accounts, multiple collections, physical items, acquisition/packaging, photos, valuations/history, disposition, holding roles, archive/deletion, wishlist, search/views, XLSX/CSV tabular import, full portable backup plus human-readable XLSX export, expanded analytics, RU/EN, responsive web, and production operations.

MVP excludes AI, billing, marketplace, private chat, native apps, automatic FX, and premature
distributed infrastructure. Platform Phases 3–6 add the approved global Catalogue, public/social
and community-management layers without changing the modular-monolith boundary. A separately
approved 2026-10-05 pre-production extension adds bounded one-to-one messaging and exchange intent
after the closed MVP; it preserves the same modular-monolith, PostgreSQL, HTTP, and worker topology.

Use a FastAPI modular monolith, Angular frontend, PostgreSQL, and a separate worker. PostgreSQL is both record store and durable MVP queue. Do not add Redis, RabbitMQ, Kubernetes, or microservices without measured requirements and an approved architecture change.

## 3. High-Level System

Platform P7.1 approves this as the initial **logical** Closed-Alpha production topology. Physical
placement, capacity, providers, domain, proxy implementation, production configuration and secrets
were resolved in later Platform Phase 7 contracts; the diagram does not claim that production is
deployed or that real provider credentials have been activated.

```text
Browser (Angular, RU/EN, responsive)
        | same-origin HTTPS
        v
Reverse proxy
  ├── Angular static assets
  └── /api -> FastAPI modular monolith
                   ├── PostgreSQL (domain, sessions, jobs, audit)
                   ├── private S3-compatible storage adapter
                   └── durable jobs
                          v
                       Worker
                         ├── images/import/export/purge
                         └── transactional email adapter
```

Only the proxy is public. The proxy directly serves immutable localized Angular static assets and
routes same-origin `/api` requests to internal FastAPI; Angular SSR or a production Node server is
not required. The frontend never accesses PostgreSQL. Private storage access uses short-lived,
server-authorised grants; permanent public media URLs are not canonical data. See
`PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md`.

## 4. Repository and Modules

The approved Phase 0 may scaffold:

```text
frontend/                 Angular shell and tests
backend/
  app/
    identity/
    collections/
    items/
    history/
    media/
    wishlist/
    imports/
    exports/
    analytics/
    jobs/
    admin/
    audit/
  migrations/
  tests/
docs/
deploy/
scripts/
```

Modules expose application services and owned persistence boundaries inside one process/database. They may transact together and do not call one another through network services. Provider-specific object storage and email sit behind application-owned adapters.

## 5. Frontend and Mobile

Angular owns auth/account flows, collection switching/default indication, mobile Quick Add, table/gallery/search/filter views, item details, media, history, wishlist, import/export status, analytics, and RU/EN presentation.

The frontend sends stable codes and never supplies authoritative permission decisions. Credentials are not stored in local storage. Unsafe same-origin requests send the session-bound CSRF token in a custom header.

Representative phone, tablet, and desktop widths are acceptance targets. Quick Add, collection switching, item view/edit, photo upload, search/filter, duplicate management, lifecycle/archive, and import/export status must be touch-friendly and usable without horizontal dependence.

## 6. Core Domain Integration

### Collections and items

A user may have multiple collections and exactly one active default. Onboarding persists `My Collection` for EN registration or `Моя коллекция` for RU registration. The name is ordinary editable data thereafter. Each collection also has a persistent owner-scoped Unicode-safe slug generated at creation and unchanged by rename. Changing default is serialized by a locked owner row and protected by a partial unique database index; `User.default_collection_id` is authoritative and the compatibility flag is updated in the same transaction. Collection archive is non-destructive and owner-readable, cannot include the default, and removes the collection from Quick Add, import, Wishlist conversion, and other inbound-target choices until restore.

One `CollectionItem` represents one physical item/ownership episode. Creation explicitly requires only collection and name, defaults lifecycle to `owned` and holding role to `collection`, and never requires catalogue data. Similar items remain distinct.

Phase 2 uses an optional stable condition code (`mint`, `excellent`, `good`, `fair`, `poor`, `damaged`, `unknown`, `other`). Collector rarity/value classification is a user-defined category scoped to a collection. Custom characteristic definitions and values are also collection-scoped and type-validated; composite foreign keys prevent cross-collection assignments.

### Independent item state

```text
lifecycle:    owned | sold | exchanged | gifted | lost | disposed
holding_role: collection | duplicate
visibility:   active | archived_at set
deletion:     active | soft-deleted/recoverable | purged
```

`archived` is not lifecycle. A duplicate is owned stock in an ordinary collection. Owned items move between holding roles without a new item, acquisition, or disposition. Disposition preserves the prior role, transitions lifecycle, and never auto-archives. Only terminal items may be explicitly archived. Void restores `owned`, the prior role, and clears archive. Archive does not destroy history/media. Real-outcome removal remains archive-first. The sole owned-state exception is an explicit `mistaken_entry` correction using the same recoverable-deletion pipeline without a false disposition/archive; nothing is automatically selected for deletion.

### Dates, money, notes, and packaging

Historical dates use `start`, `end`, `precision`, and `display_text` where appropriate. Precision codes are `exact_day`, `month`, `year`, `range`, `approximate`, and `unknown`. Imports preserve source meaning and never invent precision.

The API and PostgreSQL enforce the same canonical shape for exact-day, month, year, range,
approximate, unknown, and wholly absent optional dates. Migration preflight rejects unexpected
stored shapes instead of normalising imported history.

Money is decimal plus currency. Queries and analytics group currencies separately; MVP has no automatic FX conversion. Acquisition and Packaging currency values are database-constrained to nullable or three uppercase ASCII letters, matching their API contract.

`description` describes the item; `private_notes` contains private working history/provenance. Both are private in MVP and remain distinct in import/export.

Packaging is multi-row, append-oriented history: no row means unrecorded, `none` explicitly absent,
and `unknown` unknown. Each event can have its own presence/kind/condition, description,
acquisition date, seller/source, money, and notes. Real state changes append, corrections edit the
same event, and wrong events are voided rather than deleted. General item components are deferred.

### Timeline authority and corrections

```text
Acquisition -----+
PackagingRecord -+
Valuation[] -----+--> assembled timeline read model
Disposition -----+
CustomEvent[] ---+
```

Specialised records are authoritative. `CustomEvent` is only for restoration, repair, defect, replaced-part, provenance, or other history without a specialised entity. No authoritative derived `ItemEvent` table exists, and lifecycle operations never insert duplicate history rows.

Valuation errors are voided/superseded. Current valuation is selected per currency from the latest non-void, non-superseded row by valuation date then deterministic creation order. Packaging likewise has multiple authoritative events: a state change appends, a correction edits the same event, and void replaces hard delete. Current packaging is the latest non-void row by historical end/start boundary, then creation time and ID, so unknown dates do not outrank known dates. Disposition and lifecycle change atomically; correction is an explicit history-preserving operation, not arbitrary lifecycle editing. `disposed` and `other` dispositions both map to lifecycle `disposed`, while preserving exact kind.

The private Item detail page consumes that assembled timeline in backend order. Current fact cards
answer what is true now, while the timeline explains what happened over time. Voided CustomEvents
remain absent from the active editable list but visible as read-only `voided` entries in owner
history. Future public Item views require a separate projection and cannot reuse this private DTO.

### Global Catalogue foundation

Platform P3.1 adds shared `CatalogueManufacturer`, `CatalogueBrand`, `CatalogueSeries`,
`CatalogueScale`, `CatalogueItem`, and `CatalogueAlias` tables to the modular monolith. They carry no
owner key. `CollectionItem.catalogue_item_id` is nullable, indexed, removable, and uses safe
`ON DELETE SET NULL`; personal fields remain authoritative. Authenticated bounded read endpoints are
separate from owner-private Item DTOs and search. Global mutation is service-only until a reviewed
ingestion/admin package exists; ordinary collectors have no Catalogue CRUD endpoint.

Collection lists expose only the nullable ID and add no Catalogue join/N+1 behavior. Item detail may
fetch its single linked reference. Portable `1.2` retains the ID plus only linked reference snapshots;
tabular import and personal search remain Catalogue-independent. P3.1 adds no scraper, source schema,
matching, suggestion engine, public browser, Prototype graph, shared media, or new infrastructure.

Recovery 3A keeps those entities unchanged while making their UI meanings explicit: Manufacturer
is the scale-model maker or publisher, Brand is the real prototype marque, and Series is the
publisher series or maker product line. Catalogue Browse exposes exact UUID filters for all three
dimensions. Free-text search applies the existing Unicode/whitespace normalization to canonical
names and `CatalogueAlias.normalized_value`; punctuation alternatives are admitted only through a
reviewed alias manifest, not fuzzy matching or globally rewritten identity keys. The bounded alias
reconciler locks and verifies each exact Catalogue identity, appends only missing aliases in one
transaction, and is idempotent.

Recovery 3B established the 52-record Saratov historical lineage. The source-controlled registry
and parity test preserve that initial reviewed cohort. The current browse projection reads
persisted ordered membership. Owner authoring can explicitly add, remove or reorder a record in
that membership. Series ownership, manufacturer identity, provenance and publication evidence
remain independent of group membership.

### Catalogue ingestion and staging

Platform P3.2a keeps external parsing behind a typed adapter: source configuration produces a
bounded `SourceSnapshot`, then deterministic source-record inputs. Parsers never hold database IDs
and never write canonical Catalogue tables. The service stores Source → Batch → SourceRecord,
normalizes exact factual candidates, and exposes review/apply only through the internal
`smc-catalogue` CLI. Candidate approval is hash-bound; each approved record applies in its own
transaction through `CatalogueMutationService` and records a stable item-level SourceLink plus
before/after change summary.

The existing PostgreSQL queue adds `catalogue_ingest_batch` and `catalogue_apply_record`; encrypted
job payloads contain IDs/hashes rather than snapshots. Existing lease renewal, fencing, retry, and
dead-job behavior remains authoritative. P3.2b adds fixed-host/path live adapters, canonical
multi-page manifests, idempotent Source bootstrap, data-quality summaries, and explicit bounded
clean-create bulk review; per-record apply semantics do not change. Normal tests use minimal saved
fixtures and never require live sites. Collector APIs retain their P3.1 read/link boundary and do
not expose SourceRecord provenance or global mutation. P3.3—not ingestion—owns private-item
matching. See `PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md`.

P3.2c extends the same typed candidate and per-record transaction to nested Saratov facts. Apply
orders Item, Variant, ArticleCode, ArticleAssignment, ProductionAssignment, and PriceEvidence before
provenance/audit completion. Composite Item/Variant and Item/ArticleAssignment keys enforce graph
consistency in PostgreSQL. `CatalogueItem.manufacturer_id` and `article_number` remain unchanged for
the existing 990 simple catalogue records; relational history is additive. The private workbook is
only a verified snapshot input. Deterministic staging is reconstructed from the sanitized manifest,
which excludes all Collection acquisition, seller, valuation, condition, restoration, and private
notes. Incomplete-source semantics prohibit absence deletion. See
`PLATFORM_P3_2C_SARATOV_CATALOGUE.md`.

### Advisory Catalogue matching

P3.3 adds an owner-scoped read service over the existing relational Catalogue rather than a search
index or background normalization subsystem. It loads the bounded current Catalogue graph, applies
documented exact rules, emits structured reasons and a deterministic shortlist, and never writes a
link. Routes only resolve ownership and serialize the domain result. The existing Catalogue link
command remains the explicit, repeat-safe mutation and changes only the nullable FK.

Only pair-specific dismissals are persisted. Their evidence digest makes unchanged rejections
durable while allowing changed Item/Catalogue facts to be reconsidered. The item-detail frontend
uses this API and the existing Catalogue search endpoint; no provenance/staging internals or private
ownership data cross the projection boundary. Import/export and personal search do not invoke the
matcher. See `PLATFORM_P3_3_CATALOGUE_MATCHING.md`.

### Catalogue contribution history and review

P3.4 added one dedicated `CatalogueContribution` aggregate rather than coupling collector proposals
to trusted bulk ingestion. ADR-R1-001 closes new ordinary-user and Reviewer submissions: the create
route is Owner/Admin-only as a compatibility path, while normal administrative creation uses the
canonical authoring API. Historical contributor reads and pending withdrawal remain owner-scoped.
Reviewer queue inspection and rejection require the server-side `User.is_catalogue_reviewer`
capability; frontend visibility is never authorization. Approval into canonical data requires
Owner/Admin.

Typed request schemas remain bounded persisted JSON plus a correction snapshot. Owner approval
opens one transaction, locks the proposal and target, revalidates the stored payload, checks an exact
duplicate or the relevant submission snapshot, and invokes `CatalogueMutationService`. The same
transaction records outcome, resulting CatalogueItem, and audit event. Repeated approval returns the
same result, while stale correction state fails with an explicit conflict. Evidence URLs remain
untrusted strings and are not fetched. No contribution action writes CollectionItem linkage or
personal metadata.

The Angular route is retained as an authenticated historical/review surface: it provides private
contribution history and a compact review queue without any creation form. It displays
current-to-proposed values and likely Catalogue candidates without exposing ingestion batches or
historical-evidence internals. Reviewer mutation controls are limited to rejection; approval is
Owner-only. There is no generic admin console, notification platform, or community subsystem.

### Catalogue duplicate review and canonical resolution

P3.5 adds a small `catalogue_merges` domain/service and review API to the modular monolith. Exact
candidate discovery only narrows review. A Reviewer or Owner/Admin may inspect candidates and build
a preview over the full known CatalogueItem dependency graph, hashing Item snapshots, references,
actions, conflicts, media/derivatives, selections, suitability, item/cohort publications, Quick
Publish intents and selective batch membership. Owner-only execution locks the pair in ascending
UUID order, recomputes the plan, requires the exact reviewed hash, defers only the four Item-local
composite evidence constraints,
then rewires all active relationships and records the tombstone, merge decision, and audit in one
transaction.

Historical ingestion SourceRecord and P3.4 Contribution references remain immutable in meaning;
active SourceLinks and evidence move. Active Catalogue reads and P3.3 matching filter tombstones.
The shared canonical resolver is used at personal link and narrowly at ingestion targets so an old
ID resolves to its active survivor without turning ingestion into automatic deduplication. The
Angular review route is capability-gated for navigation but server authorization remains decisive.
There is no background merge worker, search index, generic admin framework, or physical delete.

ADR-R2-005 keeps publication evidence bound to its original CatalogueItem UUID. Moving a media row
does not move selection, suitability or publication authorization; a duplicate checkpoint never
becomes a survivor checkpoint. The survivor's unchanged valid public checkpoint remains eligible.
Active Quick Publish or unfinished active batch membership makes preview non-executable. Batch
command admission now locks requested CatalogueItems in ascending UUID order and rejects tombstones,
so merge and batch creation cannot admit conflicting work. Merge reads workflow state without
locking workflow rows, avoiding an inverse item/workflow lock cycle and any global Catalogue lock.

### Catalogue media

P3.6 adds a dedicated `CatalogueMedia` aggregate and API rather than making private `Media`
polymorphic. Both domains reuse the low-level object-storage adapter, image decoder, derivative
generator, durable background-job queue, and signed-grant primitives, but authorization, database
rows, object namespaces, DTOs, lifecycle, cleanup, and export boundaries remain separate.

Owner/Admin creates a bounded Catalogue upload intent and uploads directly to a Catalogue quarantine
key. Finalization captures a validated versioned rights declaration and queues processing. The
worker promotes the exact validated bytes into a private Catalogue original, creates deterministic
metadata-free derivatives, computes SHA-256, and leaves the result pending review or exact-duplicate.
Owner/Admin approves, rejects, hides/restores, selects the primary/active candidate, records
suitability and publishes/revokes using row locks, exact fingerprints, audit events, and database
constraints. A Catalogue Reviewer may inspect global-media evidence, readiness and history only.

Normal compact downstream projections and P3.3 suggestions batch-load the exact eligible public
selection, never approval alone. Catalogue Browse loads the 960-pixel gallery derivative for
high-DPI cards, while Catalogue Detail loads the non-upscaled 1600-pixel detail derivative. The
bounded projector first resolves the latest per-item publication event, then a historical cohort
snapshot only when the item has no item event. It verifies item/parent eligibility, exact checkpoint
selection and suitability, checksum, current rights/moderation fingerprints and requested
derivative before issuing short-lived read grants. An item revoke or invalid item checkpoint cannot
fall back to a cohort. It does not recompute an entire cohort on every public read.
Originals, logical keys, uploader identity, and internal rights evidence never enter these DTOs.
P3.5's dependency fingerprint and atomic rewire include the new aggregate. No remote fetcher,
public gallery application, media CDN, search index, or new job platform is introduced.

P3.6B adds a narrow production-planning layer above this publication boundary. A deterministic
manifest maps reviewed release-name patterns to reusable `CatalogueIllustrationJob` targets;
`CatalogueIllustrationItemPlan` checkpoints both mapped and unresolved Items. References and up to
three generated attempts preserve rights, QA, and provider provenance. Accepted P3.6A/R1 candidates
are imported with deterministic identities into object storage and the existing PostgreSQL media
worker; processing-state reconciliation makes deployment interruption recoverable. No Redis,
parallel publication system, broad Prototype graph, private-photo promotion, or live-network CI is
introduced.

The post-closure MVP research gate keeps licence-qualified generation images in
`CatalogueIllustrationReference` and stores only bounded URL/title/factual-note metadata for
ordinary visual-verification pages in `CatalogueIllustrationJob.search_plan_json`. Generation has
two explicit modes: licensed visual conditioning when a selected input passed reference QA, and a
pixel-free research-grounded text packet when no such input exists. Both require a complete factual
dossier covering the target-view geometry with no unresolved variant conflict. Verification-page
URLs remain provenance metadata and their pixels never enter the text-only prompt or generator.
This supports either a licensed opposite-angle input plus separate factual verification, or a
fully text-only packet, without copying ordinary web images into storage or conditioning.

Normal projections continue to query P3.6 only. Explicit active selection is authoritative; before
one exists, a published illustration job and then an approved legacy primary may provide the
resolution fallback. Owner technical approval, selection, suitability and item/cohort publication
are separate gates. Reviewer is read-only for global media.
P3.5 merge planning includes the
Item-to-illustration mapping. Future factory automation is not another Catalogue or publication
system. It may create/assess candidates and append campaign/rule/model provenance only through
narrow Owner-authorized operational capabilities; it cannot autonomously publish. Manual and
factory candidates use the same P3.6 processing, rights, selection, suitability and checkpoint
boundary, and Owner may replace either without rerunning the factory.
Those events and current job state provide replay-safe checkpoints and a separate deep-research
queue without changing normal reads.

R7 makes this integration provider-neutral and release-required without coupling the production
backend to a generator. A versioned sanitized packet crosses an explicit external/interactive
handoff; an exact checksummed result returns through a durable registration operation and enters
the existing CatalogueMedia quarantine/worker boundary. Database and object storage are coordinated
through prepare/commit/compensate state plus exact-key orphan cleanup, not a claimed distributed
transaction. The R7 service identity is non-user and deny-by-default; its allowlist ends before
Owner moderation, selection, suitability and publication. Reviewer can append a recommendation but
cannot perform those mutations. Provider outage therefore pauses only affected R7 jobs and never
blocks manual upload, current media processing or public Catalogue reads.

R7B implements the additive foundation for that design in `r7_*` tables: versioned subject/source/
rights/packet evidence, typed handoff/attempt/result/QA/correction/registration/recommendation/
cleanup records, exact FSM transitions and immutable transition audit. It complements rather than
rewrites retained illustration and CatalogueMedia history. R7B exposes no execution endpoint and
does not read/write raster storage, enqueue media processing or call a provider; those boundaries
remain R7C and later.

R7G uses an internal operator CLI and the existing ordinary worker, not a participant endpoint or
second queue. One strict canonical manifest feeds a PostgreSQL read-only dry-run and, after a fresh
explicit Owner authorization, additive durable exact-target rows. Worker execution requires the
current background-job lease and exact event/authorization/manifest fingerprint; it performs only
recorded-key object reads/deletes and checks cancellation, processor compatibility, ownership and
product effects before each target. Retry resumes from the durable target boundary. No prefix/list
discovery, provider runtime, moderation, selection, suitability or publication operation exists.

ADR-R2-002 adds `CatalogueMediaItemPublication`, an append-only per-item publish/revoke event stream.
The Owner publishes the exact preview token in a transaction locked with the CatalogueItem. A
different replacement selection may be staged while the frozen prior checkpoint remains valid; a
change to the published candidate's own suitability, rights, checksum, derivatives or item facts
fails closed. Existing ADR-R2-001 cohort snapshots remain immutable compatibility history.

ADR-R2-003 adds a narrow durable orchestration above those same operations, not another publication
path. One Owner request creates an exact `CatalogueMediaQuickPublishIntent` before upload and the
ordinary media-processing transaction binds its accepted checksum/review fingerprint and queues a
fenced `catalogue_media_quick_publish` job. The worker receives only the intent identity, resumes
idempotent step transactions, and rechecks the frozen item/selection/publication/rights state before
technical approval, explicit selection, Owner suitability, optional draft-record publication and
the ADR-R2-002 item checkpoint. Success additionally requires the normal public projector and a
real derivative storage grant/head check. The Angular route polls sanitized durable state but never
replays the privileged Owner endpoints. A verification-only retry cannot append another
publication. The ordinary candidate path bypasses this intent and remains deferred/manual.

ADR-R2-004 adds a separate narrow orchestration for an ordered selection of already prepared
items. One Owner POST stores `CatalogueMediaBatchPublication` plus 1–20 exact per-item fingerprints
and queues a stable `catalogue_media_batch_publication` job whose encrypted payload contains only
the batch UUID. The worker uses short independent transactions and the existing item/publication
locks; it revalidates readiness immediately before each normal `publish_item` call. A member can
finish without waiting for failed/stale/blocked siblings. Durable `verifying` state separates a
committed checkpoint from confirmed public DTO/derivative availability and makes restart
idempotent. Angular only polls sanitized status and never executes a browser-side item loop.

The pending reviewer projection correlates generated media back to the selected QA-pass attempt and
at least one current targeted Item plan. Superseded candidate media remains in the evidence graph
but is absent from the normal queue. The same relationship is checked under locks at decision time,
so a plan change after rendering the page fails closed instead of publishing stale work.

### Catalogue fact provenance

P3.7 adds one narrow `CatalogueFactAssertion` ledger for ordinary canonical CatalogueItem fields.
It reuses reviewed ingestion SourceRecords and approved contributions rather than introducing a
second source repository. Assertions store a value snapshot/fingerprint; the read service compares
it with the live projection and derives supported, stale, conflicting, and unsupported states.
Deterministic backfill and future trusted mutations use the same idempotent service.

The authenticated bounded endpoint resolves merge tombstones, exposes safe source metadata and
specialized historical-evidence counts, and never returns raw source payloads or private Collection
data. P3.5 moves the active assertion target while retaining its original target. P3.2c historical
facts, P3.6 rights provenance, and P3.6B generation provenance remain separate authorities. The
existing Item-linked Catalogue card uses progressive disclosure; no public Catalogue browser or
remote-source fetcher is introduced.

### Wishlist and daily read models

`WishlistItem` is a separate user-scoped aggregate with active/fulfilled/dismissed state derived from timestamps and a unique same-owner one-result fulfilment link while that item exists. Its optional target collection is a conversion preference. Maximum desired price is an exact amount/currency pair and never actual acquisition data. The locked conversion transaction resolves an explicit/preferred/default owned collection, creates one owned item with confirmed curated/duplicate role, optionally creates a confirmed acquisition, links fulfilment, and commits once. Repeat/concurrent requests return the same linked item. Final physical-item purge sets only the link to `NULL`; the fulfilment timestamp and fulfilled state remain, and conversion returns a conflict rather than creating another item.

The daily home uses existing collection counts and bounded owner-scoped PostgreSQL item search ordered from canonical timestamps. The Collection and daily personal read models share one escaped, case-insensitive private text predicate across existing item identity, description, and private-note fields. Collection scalar filters are normalized, case-insensitive exact comparisons; all filters compose with `AND`. Search returns explicit collection/state context and joins the Phase 4 primary thumbnail in the same query. Allowlisted sorts use explicit direction, `NULLS LAST`, and item ID as the deterministic secondary key. Collection model-number sorting is additionally server-side and natural: a trimmed prefix/integer/suffix shape sorts by case-normalized prefix, arbitrary-precision integer, suffix, full value, and stable item ID; parsed values precede unparseable nonblank text and missing values remain last in either direction. Latin and Cyrillic are never transliterated or merged. No recent-item table, global event log, analytics aggregate, external index, Wishlist media, or catalogue dependency is introduced. See `PHASE5_DAILY_USE_WISHLIST.md`, `PLATFORM_P2_8_SEARCH_FILTER_SORT.md`, and `POST_P2_COLLECTION_COLOR_SORT.md`.

`CollectionItem.colour_hex` is a nullable canonical uppercase `#RRGGBB` presentation hint, checked
by PostgreSQL and validated by the API. It is deliberately independent of free-text `colour`.
Angular resolves swatches in the order explicit shade, conservative known-name mapping, neutral
fallback. No catalogue colour entity, inference, or separate mutable rendering authority exists.

## 7. Authoritative Transactions

Use one database transaction and row locks/constraints as needed for:

- onboarding user plus default collection;
- changing default collection;
- item creation in selected/default collection;
- holding-role change;
- disposition plus lifecycle plus audit/outbox;
- disposition correction plus lifecycle repair;
- valuation supersession/void;
- wishlist conversion and conversion link;
- immutable import exactly-once application;
- archive/delete/recovery scheduling;
- job claim/lease/fence transitions.

External network work does not run inside long business transactions. Insert an idempotent durable job/outbox record atomically, then let the worker perform the side effect.

## 8. Persistence and Query Design

Use PostgreSQL, SQLAlchemy, and Alembic. Database/application constraints enforce canonical email, exactly one default collection, owner-scoped collection slugs, tenant consistency, private user-Tag normalized uniqueness and composite owner-safe Item assignments, stable enum codes, coherent historical dates, zero-or-one acquisition, coherent multi-row packaging dimensions/void state, one active disposition, immutable import application, media count, and stable job idempotency. Import/export references restrict collection deletion so operation history is not cascade-deleted.

All private queries include owner context, including nested IDs, lists/counts, analytics, jobs, exports, imports, and media grants. UUIDs are not authorisation. Foreign-resource failures do not disclose existence.

Initial indexes should cover owner with collection/lifecycle/holding/archive/stable sort, common item filters, private Tag assignment lookup, timeline dates, valuation selection, job eligibility/lease, and import/export status. Tag filters use correlated owner-qualified `EXISTS` predicates for AND semantics without duplicating item rows or totals. Add full-text/trigram, read caches, or aggregate tables only after measurement.

## 9. Sessions, CSRF, Passwords, and Tokens

- App-managed identity with Argon2id RFC 9106 memory-constrained baseline, benchmarked on real production hardware without silent weakening.
- Password input 15–128 characters; no composition or periodic-rotation rules.
- Opaque PostgreSQL sessions; only token hashes stored.
- Cookie has `__Host-` prefix, Secure, HttpOnly, SameSite=Lax, Path=/, and no Domain.
- Idle lifetime 14 days, absolute lifetime 30 days; renewal never crosses absolute expiry.
- Session-bound CSRF custom header plus exact Origin/Referer validation; no state-changing GET.
- Verification token lifetime 24 hours; reset 1 hour; high entropy, hashed, single-use.
- Resend/reset is rate-limited and older live tokens cannot create ambiguous state.
- Sensitive actions can revoke sessions and are audited.

## 10. Private Media

Desired inputs are JPEG, PNG, WebP, HEIC, and HEIF. HEIC/HEIF is enabled only with a maintained decoder that passes security/integration tests; otherwise it is temporarily rejected with a clear message.

Limits are 20 MiB input, 50 megapixels decoded, 12,000 px per dimension, and 10 active photos/item. Proxy, API, and worker enforce compatible limits.

```text
authorised upload intent
  -> private quarantine
  -> byte/type/size validation
  -> resource-limited decode
  -> EXIF orientation applied
  -> retained private original
  -> thumbnail + gallery + detail derivatives (metadata stripped)
  -> active media
```

Failed processing never activates media and cleanup is idempotent. Derivatives never replace the only original. Originals persist until explicit deletion/future approved policy and are used in portable export.

The worker retains the exact byte buffer that passed decode and validation: it uploads those bytes
to the deterministic original key rather than provider-copying the mutable quarantine object after
validation. The 24-hour upload-expiry handler always removes the quarantine key after its grant can
no longer be used, including for ready, failed, or logically deleted media. Ready originals and
derivatives remain untouched by that settled-state sweep.

The implemented adapter uses internal keys and 5-minute exact-key signed POST grants plus 60-second authorised read grants. Uploads expire after 24 hours. Active quota states are awaiting, quarantined, processing, and ready; failed/expired/deleted records do not count. Processing produces non-upscaled WebP boxes at 320, 960, and 1600 pixels. Local/CI uses Garage 2.3 as a real private S3-compatible contract target only. P7.7 selects Yandex Object Storage in Russia (`ru-central1`) for future activation; no production storage is active. See `PHASE4_PRIVATE_MEDIA.md` and `PLATFORM_P7_7_PRODUCTION_OBJECT_STORAGE.md`.

R3B adds one owner-private display-image projection to the existing paged Collection list,
personal search and physical-item detail reads. It pages authorized physical Items first, then
batch-loads private Media/derivatives and the authoritative Catalogue publication projection for
only that bounded set. The fixed query shape does not issue per-item SQL; delivery grants are
deduplicated for the exact selected derivatives. Ready private primary/ordered media wins over an
eligible Catalogue photograph or prototype illustration. Source identity, delivery state and
private processing counts remain independent, and an expected storage failure affects only the
selected image rather than the Item metadata or unrelated rows. Personal cards do not repeat source
captions; detail gives a quiet Catalogue indication and optional accessible explanation. The owner
projection exposes only an explicitly required public credit, never internal illustration sources,
prompts, rights evidence or authoring workflow. Public/profile/share projections, local/offline
collections and Catalogue publication policy remain unchanged.

## 11. Import and Export

Import authorises an exact-key private quarantine upload, validates the object size, and parses XLSX or UTF-8 CSV in a leased background job. XLSX sheets and CSV's synthetic sheet retain bounded header context. CSV uses strict record parsing and a frozen comma/semicolon/tab decision; Auto proceeds only with one coherent winner. Both formats require every source column to be mapped or explicitly ignored and feed the same normalization and persisted `ImportRow` preview. Approval binds to a SHA-256 snapshot over the source digest, format/sheet/header, mapping, and normalized rows. Application reads only that persisted snapshot, locks the operation, and creates all physical rows in one PostgreSQL transaction; a committed retry is a no-op and any failure rolls the operation back. XLSX formulas are displayed as untrusted cells and are not imported; formula-like CSV text stays literal. Advisory exact-row/source-hash warnings never merge physical items. The 10,000-record limit keeps atomic apply practical; future larger/resumable imports require an explicit row ledger before adoption.

Preview rows are paged while complete bounded decision summaries, including distinct Category source
values and explicit personal-Tag reuse/creation plans, live on the owner-scoped import summary. Tag
cells use one display name per line and the authoritative Tag normalizer; preview freezes existing
Tag ID plus identity or planned display plus identity without mutating definitions. Atomic apply
locks and verifies reviewed existing Tags, creates each planned owner Tag at most once, safely reuses
a concurrent normalized-identity winner, and assigns the resolved set to each new Item. Exhausted parse/preview/apply background work moves
the matching import stage/revision/hash to a sanitized failed state; stale workers cannot fail a newer
mapping or approval.

Export uses a PostgreSQL `REPEATABLE READ READ ONLY` snapshot in a leased background job for all collections plus Wishlist or one selected collection without Wishlist. Portable format `1.3` serializes canonical lossless `data.json` and a formula-safe convenience `collection.xlsx` from that same frozen table set, includes byte-for-byte original accepted photos, and records exact size/SHA-256 integrity for both structured files and every photo. It additively records stored Exchange intent without derived eligibility. XLSX cell overflow is explicit and never substitutes for the complete JSON value. Historical formats `1.0`–`1.2` remain documented rather than rewritten. Publication still occurs only after every expected original is present and stable. Exhausted generation retries settle the matching non-terminal ExportJob with a sanitized code and clean an unpublished deterministic artifact best-effort. A fresh short-lived signed read grant is issued on each authorised download. The generated ZIP expires 24 hours after it becomes ready; cleanup removes only that artifact. See `PHASE6_IMPORT_EXPORT.md` and `PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`.

## 12. Analytics

Derive analytics from canonical records for curated/duplicate current items; sold/exchanged/gifted/lost/disposed/archived counts; acquisitions/spending/source distribution; dispositions/proceeds; composition by manufacturer/scale/type/value category/lifecycle/holding role/collection; and current/trending valuations.

Disposed and archived dimensions remain explicit. Soft-deleted items are excluded; archived former items remain in both their lifecycle and archive counts. Monetary totals are separated by currency. Purchase spending includes only purchase acquisitions with amount/currency, sale proceeds include only active sale dispositions with amount/currency, and Wishlist desired prices are not spending.

The Phase 7 coarse tenant-scoped summary supports all collections or one owned collection. Strict month series accept exact-day/month precision; strict year series additionally accept year precision. Ranged, approximate, and unknown dates remain visible outside strict time buckets. Current valuation selects the latest active, non-superseded value per item/currency and defaults to currently owned curated items. Matching category labels from different collections never merge. No manually maintained aggregate table, analytics cache, or event-sourced duplicate authority exists. See `PHASE7_ANALYTICS_HARDENING.md`.

P2.12 completes that read model additively. Recent additions are the eight newest non-deleted,
currently owned physical Items by `CollectionItem.created_at` with ID as deterministic tie-break;
they are not Acquisition chronology, update activity, or a second recent-item table. Missing-metadata
counts use that same current-owned population, include curated and duplicate holding roles, and report
independent omissions rather than a score. A usable photo is an owner-matching `Media` row whose
status is `ready` and whose `deleted_at` is null, evaluated with `EXISTS` so multiple historical or
processing Media rows cannot inflate Item counts. Prototype brand and series reuse the bounded raw
personal-text distribution rules: trim outer whitespace, count blanks as unknown, and do not merge
spelling variants before P3 Catalogue. The Angular report clears stale data on refresh and only the
latest request generation may publish success, failure, or loading completion.

## 13. PostgreSQL Durable Queue

MVP processing is at-least-once:

1. In a short transaction, select eligible jobs deterministically with `FOR UPDATE SKIP LOCKED`.
2. Set `running`, lease owner, new fencing token, lease expiry, and attempt count; commit.
3. Do work outside the claim transaction and renew before lease expiry.
4. Complete/fail only when job ID plus owner/fence still match.
5. Recover expired leases; retry transient failures with bounded backoff/jitter.
6. Move permanent/exhausted work to `dead` with a sanitised summary.

Handlers and external side effects use stable idempotency keys. Stale workers cannot finalise after
losing a lease. Each process has a unique runtime identity and durable running/draining/stopped
heartbeat; the initial 10-second heartbeat and 45-second stale threshold use PostgreSQL time.
SIGTERM/SIGINT stop new claims, allow the active job to finish within a bounded grace, and leave hard
crashes recoverable through lease expiry. Read-only operator tooling exposes aggregate queue state
and sanitised dead-job metadata without payloads. Audited recovery/retry remains P7.15 work. Add
another broker only if measurement proves PostgreSQL insufficient. See
`PLATFORM_P7_10_WORKER_RELIABILITY.md`.

Owner Quick Publish reuses this queue with one stable job per intent. The encrypted payload carries
only the intent ID and a bounded verification-only flag; Owner cookies/tokens and rights evidence
are never worker payload. Transactional intent steps make a process restart recoverable, and final
job exhaustion settles the protected intent to a sanitized failure state without deleting prior
domain evidence or the still-valid old public image.

Selective batch publication also reuses the queue with one stable job per batch. Its payload is
only a batch UUID; the stored Owner authorization contains exact item fingerprints and each member
has independent durable state. A retry skips completed rows, resumes checkpoint verification
without republishing, and continues later members even when one storage operation needs another
bounded attempt. Exhaustion fails only unfinished rows and preserves completed item events.

## 14. Email, Admin, and Audit

The worker sends transactional email through an application-owned adapter. The final
RELEASE-CLOSURE-2 decision retired the never-activated Brevo and Postbox candidates. Production
uses Mailganer's direct transactional HTTPS API with one worker-only API key; generic SMTP remains
local/test-only. Application job/idempotency state is authoritative, not provider acceptance. See
`PLATFORM_P7_8_TRANSACTIONAL_EMAIL_PREPARATION.md` and
`RELEASE_CLOSURE_2_MAILGANER.md`.

MVP has narrow admin operations for account disable, session revocation, failed/dead job inspection and eligible retry, and documented recovery/support. Admin MFA is mandatory before external beta. Important actions are audited. A broad admin dashboard and routine direct production-database editing are excluded.

## 15. Delete and Retention

Item archive is non-destructive and independent, accepts only terminal items, and is never an automatic result of disposition. A real-outcome delete requires an archived terminal item. An explicit owned `mistaken_entry` correction enters deletion without archive or disposition. Both use provisional soft delete → 30-day recovery → asynchronous idempotent purge. Restore cancels only the matching deletion generation: terminal items remain archived, while mistaken entries return owned and unarchived with their prior holding role. Stored visibility/share/Exchange intent is retained, but each projection rechecks its own current gates. Backups expire under retention policy instead of per-user rewriting. Final legal handling is required before public/commercial launch.

## 16. Deployment, Observability, and Recovery

The approved initial production topology is a containerized modular monolith. Only the reverse
proxy exposes HTTP(S); it serves Angular static assets and routes the same-origin API. FastAPI,
PostgreSQL and the distinct worker process are private. Configuration is typed and fails on unsafe
production defaults. Backend and worker use the same application release, and migrations run once
as a controlled deployment step before compatible processes start. Logs are structured/correlated
and exclude secrets and unnecessary private content.

Monitor errors, latency, capacity, database, queue age/dead jobs, media/email failures, disk, TLS, and backup freshness. Approved recovery baseline is daily encrypted off-server PostgreSQL backup, automated result verification, object-storage protection/versioning where supported, isolated restore at least monthly, internal RPO ≤24h and RTO ≤8h. These are not public SLA promises.

P7.2 measurements approve one dedicated 4-vCPU/8-GB/80-GB application host for proxy, static
frontend, initially one backend process, one sequential worker and colocated PostgreSQL.
The December 2026 web rollout runs two API processes behind the edge, with independent
connection pools and the same single background worker (see DEPLOYMENT section 14). External
private S3, 30–40% normal memory headroom and off-host backup bound that decision; image processing
sets worker concurrency one. Provider ordering remains a recommendation until provisioned. S3,
backup and email providers, sending domain, reverse-proxy implementation, brand and domain remain
open. See `PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md` and
`PLATFORM_P7_2_CAPACITY_PLANNING.md`.

## 17. Testing Strategy

Required coverage includes:

- domain invariants, correction logic, date/money, and transaction concurrency;
- two-user tenant isolation for every private resource and nested ID;
- session expiry/revocation, CSRF/origin, token replay/resend, and rate limits;
- image spoofing/malformed/decompression/size/pixel/count/quarantine and conditional HEIC/HEIF;
- queue claim, concurrent workers, renewal, lease expiry, fencing, retry/dead, and idempotency;
- import preview/exactly-once/duplicate preservation and export originals/multiple collections;
- analytics state and currency separation;
- RU/EN and responsive mobile/tablet/desktop critical flows;
- clean bootstrap, migration, health/readiness, deployment/rollback, backup verification, and isolated restore.

## 18. Sequence and Gates

`IMPLEMENTATION_PLAN.md` records the completed legacy sequence through Phase 7.
`PLATFORM_MASTER_ROADMAP.md` is the canonical forward plan. Legacy Phase 8 is superseded as the
immediate next step; production hardening is scheduled at Platform Phase 7 after the earlier
master-roadmap packages and reconciliation gates.

Public/commercial launch additionally requires qualified legal/privacy review and final
provider/topology/geography/domain decisions.

## 18.1 Public identity boundary (Platform P4.1)

Public identity is a separate optional aggregate, not a projection of the private `User` row.
Authenticated owner endpoints create and mutate `PublicProfile` under the existing session,
origin/CSRF and audit controls. An unauthenticated exact-handle endpoint returns a dedicated DTO
allowlisting only handle, display name, bio, coarse location, explicit interests/links and profile
creation date. It never joins to or serializes private Collection Core resources.

The global normalized handle is immutable in P4.1. A profile-level active/inactive state provides
reversible publication without implementing P4.2's generic visibility model. The Angular routes are
`/profile` for owner management and `/u/:handle` for public identity. Avatar is deferred until a
dedicated public-profile media/quarantine/derivative path exists; private `Media` and shared
`CatalogueMedia` remain separate sources of truth. See `PLATFORM_P4_1_PUBLIC_PROFILE_IDENTITY.md`.

## 18.2 Resource visibility policy (Platform P4.2)

Collection, CollectionItem and the owner-level Wishlist aggregate persist only `private | public`,
defaulting to private at both ORM and PostgreSQL boundaries. A small central policy combines that
stored intent with account status, PublicProfile status and archive/delete state to produce an
effective eligibility result and bounded reason. Profile/account deactivation suppresses access
without bulk updates. Collection and Item visibility are independent.

Owner-only `/api/v1/privacy/...` operations use existing session/origin/CSRF protection,
tenant-scoped row locks and optimistic timestamps. No anonymous Collection/Item/Wishlist route is
introduced. P4.3 must call this policy before applying a dedicated public allowlist. Private Media
read grants remain owner-only; shared Catalogue media remains structurally separate. Portable 1.2
adds the stored preferences without exposing another user's identity. See
`PLATFORM_P4_2_PRIVACY_MODEL.md`.

## 18.3 Public Collection/Item query boundary (Platform P4.3)

Anonymous reads use a dedicated query/API boundary under
`/api/v1/public-profiles/{handle}/collections/{slug}` and
`/api/v1/public-profiles/{handle}/items/{uuid}`. It resolves the active public identity, evaluates
P4.2 policy server-side, selects explicit safe columns and returns bounded DTOs. It never invokes an
owner API and strips nothing from a private aggregate after serialization. Collection lists filter
and count only explicit public active Items with deterministic pagination. Standalone Item parent
projection is conditional on an independently public Collection.

The query boundary may reuse the approved Catalogue primary-media projector. It never queries
personal `Media`; no approved shared image means a placeholder. Angular exposes direct anonymous
routes and compact owner controls, but does not add profile discovery (P4.5) or secret/token access
(P4.4). Visibility changes are read immediately; P4.3 introduces no public cache layer. See
`PLATFORM_P4_3_PUBLIC_COLLECTION_VIEWS.md`.

## 18.4 Bearer share-link boundary (Platform P4.4)

Owner-only operations under `/api/v1/share-links` create, inspect, revoke and regenerate one active
Collection or Item capability. Unsafe mutations retain normal authentication, origin/CSRF,
tenant-row and audit protections. A 32-byte random URL-safe secret is returned once; PostgreSQL
stores only its SHA-256 digest and a short hint. Regeneration revokes the prior row atomically.

The anonymous indexed resolver `/api/v1/shared/{token}` verifies account/resource lifecycle and
returns a dedicated P4.3-compatible allowlist. A Collection capability intentionally projects its
live active membership regardless of each Item's stored visibility; an Item capability never
inherits access to its parent. Personal `Media` is never queried. Active PublicProfile identity is
optional, and absent identity has no account-data fallback. Angular `/s/:token` is unlisted,
non-indexable and read-only. See `PLATFORM_P4_4_SHAREABLE_LINKS.md`.

## 18.5 Public-profile content query boundary (Platform P4.5)

The additive `/api/v1/public-profiles/{handle}/content` endpoint keeps P4.1 identity reads small
while composing P4.2 eligibility and P4.3 safe projections. It queries public Collections and Items
directly with bounded, deterministic pagination; it does not construct owner DTOs or load private
ownership aggregates before filtering.

Collection summaries expose only public-Item counts and optionally derive a hero from approved
Catalogue media on a public Item. Public Item cards may carry parent context only when that parent
is independently public. The query does not join `ShareLink` or personal `Media`, so unlisted
capabilities cannot become profile discovery. Angular `/u/:handle` composes identity and content
without changing the canonical Collection and Item route shapes. See
`PLATFORM_P4_5_PUBLIC_PROFILE_COLLECTIONS.md`.

## 18.6 Owner privacy overview boundary (Platform P4.6)

The authenticated, bounded `/api/v1/privacy/overview` query composes existing P4.1 profile state,
P4.2 effective decisions, stored-public Collections/Items, active P4.4 ShareLinks and Wishlist
preference. It queries only exposure-management rows and never constructs a complete owner
inventory, loads personal Media or projects raw/digested bearer credentials. Collections, Items and
links paginate independently with deterministic ordering.

Angular `/privacy` is an overview and exposure-reduction workspace. It calls the existing stale-safe
visibility and ShareLink commands for make-private, revoke and regenerate; no presentation state is
durable. Visibility and link access remain independent, and one-time regenerated URLs live only in
component memory. See `PLATFORM_P4_6_PRIVACY_CONTROLS_UX.md`.

## 18.7 Integrated privacy/security audit boundary (Platform P4.7)

P4.7 adds no runtime component or persistence. It verifies the P4.1–P4.6 boundaries as one attack
surface: anonymous reads remain limited to five dedicated allowlisted endpoint shapes, owner APIs
retain session/CSRF/origin and tenant predicates, ShareLink possession authorizes only its safe
projection, and private Media grants remain independently owner-scoped.

The automated two-user matrix exercises direct identifiers and cross-tenant owner operations in
addition to the existing mixed-visibility, lifecycle, media, profile-content and bearer-capability
tests. Production reverse-proxy/access-log handling for token-bearing paths remains Platform Phase
7 deployment hardening because that infrastructure is not selected in Phase 4. See
`PLATFORM_P4_7_PRIVACY_SECURITY_AUDIT.md`.

## 18.8 Profiles, Privacy & Sharing closure boundary (Platform P4.8)

P4.8 adds no runtime component or persistence. It closes the integrated P4.1–P4.7 architecture
after verifying public identity, private authentication identity, explicit stored/effective
visibility, canonical public Collection/Item projections, sensitive-field exclusion, server-side
authorization and comprehensive privacy coverage as one system.

The closure preserves the Phase 5 boundary: no Follow, audience, Activity, feed or reaction model
exists yet. PublicProfile avatar media and public Wishlist rendering remain separate enhancements;
production bearer-path log redaction remains Platform Phase 7 deployment hardening. See
`PLATFORM_P4_8_PROFILES_PRIVACY_CLOSURE.md`.

## 18.8.1 Authenticated Collector Directory boundary (R5C)

Migration `20261031_0070` adds one default-false owner preference to `PublicProfile`; it does not
activate profiles or backfill discoverability. The owner profile PATCH keeps its existing
stale-safe, tenant and unsafe-request boundary and audits only an actual preference transition.

`GET /api/v1/collectors` is a dedicated Participant-authenticated read model. PostgreSQL applies
active account/profile, correlated current publication consent, explicit opt-in, both block
directions, normalized handle/display-name search, keyset boundary, deterministic ordering and
limit before projection. The DTO allowlists only handle, display name and canonical profile path.
There is no User/profile-ID lookup, full-profile enrichment, avatar/media grant, popularity count or
unfiltered list. A versioned query-bound cursor is pagination state, never authority.

Angular `/collectors` is a small URL-driven search surface. Bounded account-scoped session context
records only query/cursor predecessor and return focus/scroll state; it cannot authorize a profile
or redirect arbitrarily. Direct `/u/:handle` eligibility remains the existing P4.1 policy and does
not consult Directory opt-in. R5C adds no Follow, message, Exchange or private-content permission.

## 18.9 Follow relationship boundary (Platform P5.1)

The additive `public_profile_follows` relation connects an authenticated follower User to a target
PublicProfile. A narrow follow service owns idempotent follow/unfollow, self-follow rejection,
viewer state, bounded owner listing and an effective-target query that evaluates both accounts and
target-profile lifecycle. Database uniqueness makes concurrent creation safe; cascading foreign
keys prevent permanent-deletion orphans.

Authenticated `/api/v1/follows` endpoints never accept follower/target-owner identity from the
client. The anonymous PublicProfile projection remains viewer-invariant; Angular requests
personalized state separately and exposes authenticated `/following` and `/followers` management
views. The incoming projection uses target/created keyset ordering, SQL limit before set-wise safe
identity enrichment and an exact private retained-row count. An unavailable or pair-blocked edge
uses a neutral removable placeholder without projecting identity or suppression reason.

Follow, Unfollow, target-owner removal and Block serialize on the same canonical User pair. Either
block direction prevents new Follow and suppresses `effective_followed_profile_ids()` for legacy
Feed; Community and Directory retain their matching block-aware predicates. Stored rows are not
mass-deleted. This boundary deliberately produces no Activity, notification, public graph/count or
private-content entitlement, and Block remains outside canonical public Collection/Item ACLs.
P5.2/P5.3 still apply their own public-content policy. See
`PLATFORM_P5_1_FOLLOW_MODEL.md`.

## 18.10 Social Activity boundary (Platform P5.2)

The additive `social_activities` table stores one canonical event per trusted publication
transition, not one copy per follower. Its actor is a PublicProfile, and explicit nullable subject
foreign keys are guarded by a type/shape constraint. The immutable snapshot is limited to a display
title and safe contribution kind; it is never an owner DTO, arbitrary JSON, Media URL, audit payload
or Feed projection.

Existing visibility and contribution transactions invoke a narrow Activity service. Unique source
keys make emission repeat-safe. A `public -> private` transition retires the current publication
epoch atomically; later re-publication appends a new row, preventing stale Activity resurrection.
Account/profile state and subject visibility/archive/delete/currentness remain derived query gates.

The bounded chronological effective-Activity query is an internal P5.3 input only. It provides no
viewer/follow composition, ranking, fan-out, cache, endpoint or UI. P5.3 must combine it with P5.1;
P5.6 must audit integrated Feed privacy. See `PLATFORM_P5_2_ACTIVITY_MODEL.md`.

## 18.11 Personalized Feed boundary (Platform P5.3)

The authenticated `/api/v1/feed` read composes `effective_followed_profile_ids()` with the bounded
P5.2 effective-Activity query. It applies no recommendation/ranking input and persists no Feed row
or per-follower copy. Reverse-chronological timestamp/UUID cursor pages are capped at 50.

The controller bulk-loads currently active public actors and eligible Collection, Item or Catalogue
subjects, then projects an explicit Feed DTO. Canonical P4 routes remain authorization boundaries;
the snapshot is display context only. Approved current CatalogueMedia may be projected in one
batched pass, while private Media and owner DTOs are never queried. Angular `/feed` is authenticated
and separate from Home and `/following`. See `PLATFORM_P5_3_FEED.md`.

## 18.12 Activity Like boundary (Platform P5.4)

The additive `social_activity_likes` table stores one database-unique authenticated User reaction
to one `SocialActivity`. The reaction service accepts no User ID, reuses P5.1 effective follows and
P5.2 effective Activity policy at mutation time, and exposes only idempotent Like/Unlike commands.
There is no generic polymorphic reaction target or public reactor query.

Feed selects and projects Activities exactly as in P5.3, then performs one bounded set-based
aggregate for count and current-viewer state. Like rows never authorize subjects, change Activity
timestamps/cursors, rank Feed, create Activity/notification jobs or persist Feed entries. Privacy
withdrawal hides the Activity and reaction summary together; the Like stays on its retired epoch
and cannot migrate to a new publication Activity. Angular adds one accessible server-authoritative
toggle per Feed card. See `PLATFORM_P5_4_REACTIONS.md`.

## 18.13 Saved public-content boundary (Platform P5.5)

The additive `saved_public_content` relation stores one authenticated User edge to either a
Collection or CollectionItem. A narrow service owns canonical-route resolution, P4 effective-public
validation, self-save rejection, conflict-safe creation, owner-scoped removal, batched Feed state
and bounded owner listing. It is not a generic favourites engine and stores no snapshot.

`GET /api/v1/saved` bulk-loads one page of relations and resolves live public-safe summaries;
ineligible targets retain only relation ID/time for neutral removal. Feed batch-loads state for
Collection/Item Activity subjects after its existing eligibility query. Public DTOs remain
viewer-independent and share-token routes never participate. Angular `/saved` is authenticated and
separate from Wishlist, Feed, Following and Privacy. See
`PLATFORM_P5_5_SAVED_PUBLIC_CONTENT.md`.

## 18.14 Integrated social privacy boundary (Platform P5.6)

P5.6 adds no persistence or endpoint. Feed composition first obtains P5.1 effective target profiles,
then P5.2 effective Activities, and only then batch-enriches that authorized page with P5.4 Like and
P5.5 Saved state. Neither enrichment can add a candidate Activity or authorize its subject.

Every cursor page repeats the effective-policy query. Unfollow, actor profile/account suppression,
subject privacy withdrawal, archive and delete therefore affect the next request without fan-out or
cache invalidation. Public-to-private transitions retire the current Activity epoch; re-publication
creates a new epoch whose Like state is independent. Saved targets resolve live through P4 policy and
use a detail-free unavailable projection while suppressed. Angular keeps Feed/Saved data only in
component memory and now refetches Feed immediately when a Save mutation reports a stale unavailable
target. See `PLATFORM_P5_6_FEED_PRIVACY_ENFORCEMENT.md`.

## 18.15 Social layer closure boundary (Platform P5.7)

P5.7 adds no runtime component or persistence. It closes the integrated P5.1–P5.6 architecture
after verifying one-way effective Follow, trusted publication Activity, live chronological Feed,
Activity-scoped Like and private canonical Saved relationships as one system.

The architecture remains a modular monolith with no FeedEntry/fan-out store, message broker,
recommendation/ranking subsystem or public social graph. Phase 4 effective visibility and lifecycle
remain the only content authority; Feed and interaction enrichment cannot widen access. Phase 6
discussion, notification, reporting, blocking and moderation domains were not started by P5.7. See
`PLATFORM_P5_7_SOCIAL_LAYER_CLOSURE.md`.

## 18.16 Public Item discussion boundary (Platform P6.1)

The additive `public_item_comments` table stores bounded plain-text discussion against a canonical
`CollectionItem` and an author `PublicProfile`. A narrow service owns live P4 public-target
resolution, active public-author validation, bounded chronological listing and author-only soft
deletion. It is not a generic polymorphic discussion engine.

Anonymous GET and authenticated POST share the canonical public Item route identity. DELETE derives
the author User from the session. Listing joins author profiles/accounts in one bounded query and
filters inactive identities; Item/profile/account/privacy lifecycle is resolved on every request.
The Angular public Item page uses safe interpolation and component memory only. ShareLink and owner
private Item pages do not embed discussion.

P6.2 extends the same table/service with a nullable same-Item root reference and edit timestamp.
Only roots may be reply targets. Root pages use set-based visible-reply counts plus a three-reply
windowed preview; one root's reply endpoint is separately bounded. Both levels retain chronological
creation ordering. Edit mutates only current plain text and `edited_at`; it never changes ordering.

Soft-deleted/unavailable roots become minimal tombstones only where visible replies require thread
continuity. The author FK is nullable `ON DELETE SET NULL`, preventing permanent root-author
erasure from cascading foreign replies; unavailable replies are omitted and Item deletion still
cascades the full discussion. The component adds no deep tree, edit history, Activity, reaction,
report, moderation or abuse subsystem. P6.3 integrates trusted root/reply creation with the
separate private Notification service, and P6.5 adds bounded Mention metadata without changing the
plain-text authority. See
`PLATFORM_P6_1_COMMENTS_DISCUSSIONS.md` and `PLATFORM_P6_2_DISCUSSION_STRUCTURE.md`.

## 18.17 Private notification boundary (Platform P6.3)

The additive `notifications` table stores recipient User, one constrained discussion-event type,
nullable actor PublicProfile, explicit Item/comment sources, idempotency key, creation time and
optional read time. The comment application service emits synchronously inside the root/reply
transaction through a narrow Notification service; there is no client create API, event bus,
email/push job or worker integration.

Owner list projection outer-joins the bounded page's actor, source and target lifecycle context and
applies the existing P4 public Item policy. Unavailable sources become detail-free discriminated
cards; one set-based effective predicate provides unread count and mark-all semantics. Normal cards
contain only safe actor identity, current public Item name and canonical route. Notification rows
never authorize that route or widen discussion access.

Angular `/notifications` is authenticated private owner UI. It loads server-owned read state and a
restrained unread badge without polling, realtime transport or durable browser storage. See
`PLATFORM_P6_3_NOTIFICATIONS_DOMAIN.md`.

## 18.18 Notification preference boundary (Platform P6.4)

The additive `notification_preferences` table stores one explicit allowlisted in-app creation
choice per User/type; absence is the default-enabled state. A narrow preference service owns
effective resolution and conflict-safe updates. The Notification service consults it after
self-suppression and before its existing idempotent insert, inside the discussion transaction.

List, unread, read-state and lifecycle projection remain wholly independent from preferences, so
historical rows never disappear when a setting changes. Angular
`/notifications/preferences` uses a dedicated service and server-authoritative switches without
polling or local persistence. No email/push channel, worker, digest or generic settings engine was
introduced. P6.5 extends the explicit allowlist with one real Mention type. See
`PLATFORM_P6_4_NOTIFICATION_PREFERENCES.md` and `PLATFORM_P6_5_MENTIONS.md`.

P6.10 adds one separate default-off email-copy channel preference; it does not change these
prospective type controls or filter historical inbox state.

## 18.19 Discussion Mention boundary (Platform P6.5)

The additive `comment_mentions` table stores one durable relation per Comment/PublicProfile with an
optional removal timestamp. One shared service parses the P4.1 handle grammar, resolves only active
public profiles/accounts and reconciles create/reply/edit in the existing discussion transaction.
Unknown identities remain text; no public directory, autocomplete, client target IDs or historical
backfill exists.

Notification orchestration processes the bounded resolved targets, applies self suppression and
recipient preferences, and gives an enabled ordinary comment/reply event precedence for the same
recipient/source. A first-time third-party Mention can create the constrained `mention_created`
row; remove/re-add restores the same relation/notification state. The Notification FK binds the
Mention to its source Comment, with no arbitrary JSON or body snapshot.

Public Comment projection batch-loads only active Mention handles. Angular turns the authoritative
plain text into text nodes and approved router links without `innerHTML`; lifecycle withdrawal
falls back to raw text. No new discussion target, Activity, Feed, email/push job, polling, report or
moderation path is introduced. See `PLATFORM_P6_5_MENTIONS.md`.

## 18.20 Discussion reporting boundary (Platform P6.6)

The additive `discussion_reports` table is a separate private moderation-input domain for active,
currently renderable public Item roots/replies. A narrow Reporting service reuses the P4/P6 live
target and author predicates, derives the authenticated reporter and target context server-side,
rejects self-reporting, normalizes bounded private details, and conflict-safely creates at most one
row per reporter/Comment. Controllers do not manipulate Report rows directly.

Each Report stores a constrained reason and the exact normalized Comment body at submission time as
immutable evidence. This intentional snapshot differs from Notification: it preserves what was
reported after edit, privacy withdrawal or erasure, while excluding Item private fields, Media,
account data and broad identity snapshots. Nullable `SET NULL` references anonymize deleted
reporters/authors and preserve evidence across permanent Comment/Item deletion.

The only reader surface is a bounded authenticated batch endpoint returning the current User's own
reported Comment IDs for already rendered cards. Public Comment DTOs remain viewer-independent and
there is no Report list/detail, count, status, moderator role, queue, action, automatic hiding,
Notification, email, Activity or abuse classifier. Angular merges this private state client-side
and exposes an accessible EN/RU form to authenticated accounts, including those without a
PublicProfile. See `PLATFORM_P6_6_REPORTING.md`.

## 18.21 Community moderation authorization boundary (Platform P6.7)

The additive `users.is_community_moderator` flag follows the repository's existing narrow
capability pattern while remaining fully independent from `is_catalogue_reviewer`. One policy
derives effective authority from the stored flag plus current active/non-deleted account state;
PublicProfile presence or lifecycle never participates. The reusable authenticated dependency is
the only authorization boundary future P6.8 community-moderation endpoints may consume.

`GET /api/v1/moderation/capabilities` projects one boolean for the session User only. P6.7 exposes
no arbitrary-User lookup, assignment mutation, moderator directory/navigation, Report reader,
queue, content action or private-resource bypass. Provisioning remains a controlled operator
database change until a separately approved administration surface exists. No generic RBAC graph,
frontend feature or public moderator identity was introduced. See
`PLATFORM_P6_7_MODERATION_ROLES.md`.

## 18.22 Moderation queue boundary (Platform P6.8)

The additive `discussion_report_resolutions` table stores one immutable terminal decision for each
private Report. A narrow moderation service owns bounded queue/detail projection, note
normalization, row-locked resolution and atomic content removal. Open reports are oldest first;
resolved reports are newest decision first. One set-loaded query joins only the current Comment,
safe author profile and canonical public Item context required for the page, preventing per-row
lookups and avoiding private ownership fields.

Moderator endpoints reuse the P6.7 safe/unsafe dependencies. Queue DTOs contain immutable Report
evidence plus either current public-safe target context or an explicit unavailable/removed state;
they contain no reporter account identity, moderator identity, private Item/Media data or unrelated
account state. The Angular `/moderation` route is guarded by the server capability and exposes the
same two explicit outcomes with EN/RU, responsive and accessible UI.

`content_removed` sets a separate Comment lifecycle marker in the same transaction as its
Resolution. Existing discussion list/reply, edit, replyability, report eligibility and Notification
projection paths all enforce that marker. The operation preserves other authors' replies and the
immutable Report snapshot; it creates no delivery job or broad sanction. One existing AuditEvent
records the acting moderator, Report resource and outcome without private note/evidence. See
`PLATFORM_P6_8_MODERATION_QUEUE.md`.

## 18.23 Community abuse-control boundary (Platform P6.9)

A narrow community-abuse service owns effective posting-restriction lookup, Report-scoped
imposition/revocation and three account mutation budgets. Discussion create/reply/edit calls it
inside the existing transaction after target/author eligibility; restriction is evaluated before
rate capacity. Reporting resolves public target and self-report first, then resolves duplicate
state under the same User lock as its successful-new-Report slot. Controllers only translate typed
domain failures into safe structured errors.

The durable abuse-event ledger is used because edits have no immutable event row and concurrent
limits require shared account serialization. Locking the authenticated User prevents threshold
crossing; transaction rollback removes the provisional event with the failed mutation. This is a
small database design, not a generic limiter, Redis dependency, queue or event bus.

Moderator actions extend the P6.8 report detail without creating general account lookup. Angular
loads the affected User's minimal self-state alongside their public-profile capability, suppresses
root/reply/edit controls during an active restriction, retains Delete/Report/read actions and
renders localized expiry guidance. See `PLATFORM_P6_9_ABUSE_CONTROLS.md`.

## 18.24 Notification email worker boundary (Platform P6.10)

In-app Notification insertion remains synchronous domain truth. When the private User-owned email
channel is explicitly enabled, the same transaction inserts one unique
`NotificationEmailDelivery` and one encrypted `send_notification_email` BackgroundJob. The job
payload contains only the delivery UUID; PostgreSQL queue idempotency and delivery uniqueness
prevent duplicate logical work without a broker or asynchronous in-app fan-out.

The existing worker resolves the current active recipient, verified email, locale, Notification
availability, safe actor, public Item title and canonical route immediately before sending through
the provider-neutral email adapter. Preference/source/account ineligibility records a terminal
suppression; transient adapter errors use existing retry/backoff. Sent/suppressed handlers are
idempotent, while the established provider-send/process-crash ambiguity remains a P7.10 reliability
review boundary.

SMTP/File adapters support local delivery; production sends the same EN/RU content through the
Mailganer HTTPS adapter. Live sending domain, SPF/DKIM/DMARC and delivery remain P7.8
activation work. Angular extends the existing preferences page with one accessible default-off
channel switch and exposes no job/delivery state.
See `PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.

## 18.25 Discussions, notifications and moderation closure boundary (Platform P6.11)

P6.11 adds no runtime component or persistence. It closes the integrated P6.1–P6.10 architecture
after verifying that canonical public Item discussions, private Notifications/preferences,
Mentions, private Reporting, narrow moderator authorization, the moderation queue, audited terminal
actions, abuse controls and optional provider-neutral email delivery operate as one privacy-safe
community-management layer.

Phase 4 effective public visibility remains the only discussion target authority. Notification,
Report, moderation and restriction state never grant general private-resource access; authorized
moderators may read immutable Report evidence but not current private target content. The next
boundary is P7.1 production topology, which P6.11 does not begin. See
`PLATFORM_P6_11_DISCUSSIONS_NOTIFICATIONS_MODERATION_CLOSURE.md`.

## 18.26 Initial production topology boundary (Platform P7.1)

P7.1 approves logical deployment units without claiming production implementation: one public
reverse-proxy/TLS boundary, immutable localized Angular static assets, one internal FastAPI
modular monolith, one distinct initial worker, one private PostgreSQL authority and provider-neutral
private S3/email boundaries. PostgreSQL remains both relational store and durable queue; no Redis,
RabbitMQ, Kubernetes, service mesh or microservice split is introduced.

PostgreSQL and object storage are the authoritative persistent state. Proxy, frontend, backend and
worker are disposable release components. Off-host PostgreSQL backup, object-storage protection
and an external uptime signal are required, but their providers/tools are deferred. The same-origin
`/api` route preserves the current session/CSRF model. Development Garage, Mailpit, reload server,
bind mounts and mutable Compose volumes are not production services.

Physical placement and capacity belong to P7.2; environment values, domain, proxy, database,
storage, email, secrets, worker reliability, health, observability, backups, migration operations,
security and deployment remain P7.3–P7.18. See `PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md`.

## 18.27 Closed-Alpha capacity boundary (Platform P7.2)

P7.2 measures the unchanged modular-monolith topology and approves an initial dedicated
4-vCPU/8-GB/80-GB host class. One FastAPI process, one separate sequential worker and colocated
PostgreSQL are the initial process/placement decision; private bulk media remains external S3.
Measured image processing, not API or relational load, sets the dominant memory peak, so effective
heavy-job concurrency remains one. PostgreSQL separation and additional worker/backend processes
require observed contention, backlog or availability evidence.

The primary recommendation is a capacity-limited Hetzner CAX21 in Helsinki, with UpCloud Helsinki
as fallback; this is a measured planning decision, not a purchase or production configuration.
Normal load must retain 30–40% memory headroom, an explicit 50-connection database budget and
bounded temporary disk. See `PLATFORM_P7_2_CAPACITY_PLANNING.md` and its aggregate evidence file.

## 18.28 Environment-separation boundary (Platform P7.3)

The P7.1 topology is configured through exactly four identities: `local`, `test`, `staging`, and
`production`. `SMC_ENVIRONMENT` is the sole identity source; resource names, hosts, adapters, and
frontend builds are validated against it rather than used to infer it. One typed Settings
constructor and runtime-safety validator is shared by FastAPI and the worker, so an unsafe deployed
configuration fails before requests are served or jobs are claimed.

Local keeps persistent PostgreSQL/Garage/Mailpit development behavior. Test automation remains
disposable and independently guarded. Staging and production require explicit HTTPS identity,
private non-local S3, production-capable email, secure cookie/origin policy, debug disabled, and
separate DB/bucket/secret identities; production additionally rejects repository test/staging
resources. Angular retains a relative same-origin `/api/v1` base and contains no server secret.

This is a configuration-policy decision, not a deployment: no domain, provider, secret, proxy,
database, bucket, sender, or infrastructure resource was created by P7.3. See
`PLATFORM_P7_3_ENVIRONMENT_SEPARATION.md`.

## 18.29 Public identity and domain contract (Platform P7.4)

The owner-selected public brand is **OMA VERSTAS** in both supported locales. The intended canonical
production origin is `https://omaverstas.com`, with localized UI paths and the existing same-origin
`/api/v1` route; `www` is redirect-only, not a second app origin. The conceptual staging host is
`staging.omaverstas.com`. The future transactional sending namespace is `mail.omaverstas.com`.
`SMC_PUBLIC_APP_URL` remains the single environment-configured source for auth and notification
email links, while Angular continues to use a relative API base. No public worker, database, or
storage hostname is selected. These are decisions, not active DNS/TLS/deployment or domain ownership.
See `PLATFORM_P7_4_DOMAIN_DNS.md`.

## 18.30 Reverse-proxy and offline TLS boundary (Platform P7.5)

The approved edge is a version-pinned Nginx container that directly serves the compiled EN/RU
Angular artifacts and routes same-origin `/api` to one internal FastAPI process. It implements
canonical apex/www and HTTP/HTTPS behavior, modern TLS, conservative HSTS, bounded requests,
static-only gzip/cache, safe forwarding and token-redacted access logs. Backend Uvicorn trusts
one explicit private edge peer, not arbitrary forwarding headers or a whole subnet; its
request-line access log is disabled. The worker and PostgreSQL remain private and unchanged.

The edge is verified with a disposable offline HTTPS fixture, not deployed on the intended
`omaverstas.com` domain. Local/automation HTTP workflows are unchanged; live DNS, certificate
issuance, providers and production Compose remain later activation work. See
`PLATFORM_P7_5_REVERSE_PROXY_TLS.md`.

## 18.31 Private production PostgreSQL contract (Platform P7.6)

One PostgreSQL 18.6 authority remains the system of record and durable job queue. The approved
offline contract has no published DB port, uses an internal-only network, a persistent PG18 volume,
SCRAM authentication, restricted runtime and separate migration roles, bounded API/worker pools,
and a 50-connection / 1.5-GiB database budget from P7.2. Alembic runs once as a controlled
deployment step, never in API/worker startup. A custom-format logical dump and isolated restore
are verified offline; encrypted off-host scheduling, monitoring and live provisioning are not yet
implemented. See `PLATFORM_P7_6_PRODUCTION_POSTGRESQL.md`.

## 18.32 Private production object-storage contract (Platform P7.7)

One private external S3-compatible bucket remains behind `ObjectStorage`; the future target is
Yandex Object Storage `ru-central1`, not yet provisioned. The bucket uses server-controlled
class prefixes, SigV4 scoped short grants, narrow production/staging CORS and no anonymous access.
Versioning starts OFF pending an all-versions privacy purge policy; canonical originals are not
subject to a short provider lifecycle, while transient objects have bounded application cleanup
and later provider safety-net expiry. Independent off-host protection is P7.13. Real offline
Garage tests exercise the HEIC and ordinary image API/worker path but do not claim live-provider
compatibility. See `PLATFORM_P7_7_PRODUCTION_OBJECT_STORAGE.md`.

## 18.33 Transactional email preparation (Platform P7.8A)

The provider-neutral `EmailService` renders account verification, password reset and P6.10
Notification copies once for local SMTP and Mailganer. The Mailganer adapter sends inline EN/RU
text/HTML and maps provider failures into existing durable worker outcomes. Production intends OMA VERSTAS
`<noreply@omaverstas.com>`; `mail.omaverstas.com` remains a candidate technical return-path
namespace. The web domain and TLS are active, but no Mailganer key, email DNS or external
send is active. P7.8 remains open pending those live requirements; see
`PLATFORM_P7_8_TRANSACTIONAL_EMAIL_PREPARATION.md` and
`RELEASE_CLOSURE_2_MAILGANER.md`.

## 18.34 Production secret delivery (Platform P7.9)

The approved initial single-host Compose architecture uses owner-restricted host files and
service-specific read-only `/run/secrets/` mounts. API and worker share runtime DB, job-payload and
scoped S3 credentials; only API receives the anonymous-CSRF key, only worker receives the
Mailganer API key, and only the migration runner receives the migration DB password. PostgreSQL's
root-stage entrypoint transfers its owner-only files into container-only postgres-owned tmpfs
before privilege drop. Deployed settings build role-specific URLs from files and reject direct
secret values; local/test fixtures remain isolated. One optional previous AES job-payload key can
read old queued rows during controlled rotation, while the active key writes. This is a secret
contract, not a production deployment or P7.8 activation. See
`PLATFORM_P7_9_PRODUCTION_SECRETS.md`.

## 18.35 Worker reliability (Platform P7.10)

The separate sequential worker retains the PostgreSQL `BackgroundJob` queue and at-least-once
semantics. Claims use `SKIP LOCKED`, renewable time-bounded leases and per-claim fencing tokens;
completion/failure and renewal require the current unique process identity. Retry exhaustion follows
each job's persisted attempt limit and terminal payload bytes are erased. An additive
`worker_instances` table records database-time heartbeats and running/draining/stopped state. The
worker drains on SIGTERM/SIGINT within the Compose grace, while hard crashes become stale and jobs
are reclaimed after lease expiry. Read-only CLI output is redacted. No broker, public endpoint, UI,
or monitoring system was introduced. See `PLATFORM_P7_10_WORKER_RELIABILITY.md`.

## 18.36 Health and readiness (Platform P7.11)

`/health/live` is dependency-free process liveness. `/health/ready` uses the normal runtime pool
under one two-second deadline and requires both a trivial query and the Alembic-supported schema
head; it never migrates or repairs. Worker availability remains a separate P7.10 database-time
heartbeat signal, with aggregate accepting-worker and exact-process container checks. S3 and email
are opt-in operator diagnostics rather than core API readiness. Public responses are minimal,
uncached and topology-free. See `PLATFORM_P7_11_HEALTH_READINESS.md`.

## 18.37 Observability preparation (Platform P7.12A)

The initial one-host contract uses allowlisted JSON stdout/stderr events, trusted UUID request
correlation across Nginx and FastAPI, P7.10 queue/heartbeat state, P7.11 health, runtime-safe
PostgreSQL aggregates, a Linux host resource checker, and bounded Docker logs. Pure uptime and
alert-transition state machines are offline verified; no monitoring cluster, dashboard, analytics,
new table, live checker, or alert transport exists. See
`PLATFORM_P7_12_OBSERVABILITY_PREPARATION.md`.

## 18.38 Backup and restore preparation (Platform P7.13A)

The backup unit uses PostgreSQL's exported repeatable-read snapshot to pair a PG 18 custom-format
dump with the database-referenced private/Catalogue media inventory. A versioned SHA-256 manifest
and completion marker are encrypted client-side into a restic S3 repository; successful creation is
followed by full repository-data checking and retention. Restore is an explicit operator-only flow
to separately named empty database/bucket targets, followed by schema/count/object reconciliation
and application/worker/media smoke. The real repository must be off-host and independent of both
the production VPS and primary object-storage account. Only a three-storage Garage simulation is
active today. See `PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`.

## 18.39 Migration and deploy safety (Platform P7.14)

Deployments are identified by an immutable Git commit/image digest and admitted through a clean
preflight, verified backup evidence, upgrade-only migration review, one dedicated migration runner,
P7.10 drain where needed, P7.11 readiness/worker checks and bounded synthetic functional smoke.
One host lock excludes concurrent deploys. Schema-changing releases are reviewed for old/new API,
worker and queued-payload overlap; expand/contract is preferred. Code rollback, schema downgrade
and database restore are distinct decisions, and no downgrade is automatic. Strict production
admission remains blocked until P7.13 independent off-host protection is active. See
`PLATFORM_P7_14_MIGRATIONS_DEPLOY_SAFETY.md`.

## 18.40 Admin recovery (Platform P7.15)

Exceptional recovery is a host-only, purpose-built Python CLI, not a public route or generic admin
surface. Exact User/job/restriction identifiers, bounded operator attribution/reason, dry-run and
deterministic confirmation gate the supported session, verification/reset, dead-email,
posting-restriction and reviewer/moderator repairs. Normal auth token issuance, P6 moderation and
P7.10 fencing remain authoritative. Every mutation and its safe old/new summary share one database
transaction with the existing append-only `AuditEvent`; dead jobs remain as evidence and a fresh
bounded job is linked by audit. No new schema or application secret is required. Host access is the
offline boundary; strong named operator access/MFA must be activated before external alpha. See
`PLATFORM_P7_15_ADMIN_RECOVERY.md`.

## 18.41 Focused security hardening (Platform P7.16)

P7.16 reviews the existing modular-monolith trust boundaries rather than adding a security
subsystem. Nginx remains the sole ingress, FastAPI remains the authorization boundary, PostgreSQL
remains the source of session/role/job truth, and private S3 access remains grant-based. The edge
adds a tested restrictive CSP, framing/browser-capability denial and retains query-safe logging;
staging/production omit interactive API schema routes. The backend base moves to Debian Trixie to
remediate current oldstable runtime advisories. There is no WAF, SIEM, new auth/token design,
provider activation or schema change. See `PLATFORM_P7_16_SECURITY_HARDENING.md`.

## 18.42 Deployment and rollback preparation (Platform P7.18A)

The activation-ready one-host Compose contract binds immutable Git/image identities to P7.14's
backup, migration, drain, readiness, worker and smoke gates. Deployment evidence is a protected,
allowlisted host artifact rather than an application table. Code rollback, explicit safe schema
downgrade and coherent DB/media restore remain distinct mechanisms. A disposable two-release
rehearsal proves candidate failure and previous-release recovery without changing the modular
monolith, adding an orchestrator, or claiming a production host exists. See
`PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md`.

## 18.43 Pre-production messaging and exchange extension

I1 connects these modules through a typed Message-level reference rather than a Conversation or
transaction aggregate. New sends first resolve M1 idempotency, then validate an actually new
context through the canonical X1 policy and participant/Offer-owner match. History resolution
collects unique references and performs one set-wise eligibility query before reusing the X2 public
projector; unavailable rows become detail-free markers. See
[`PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md`](PREPRODUCTION_I1_CONTEXTUAL_EXCHANGE_MESSAGING.md).

The approved extension remains inside the FastAPI modular monolith, Angular application, and
PostgreSQL. Messaging uses a fixed canonical two-slot `DirectConversation`, immutable plaintext
`DirectMessage` rows, conversation-local sequences, monotonic per-slot read boundaries, and
sender-scoped idempotency. Authenticated bounded HTTP pagination/polling is sufficient; no
WebSocket, SSE, Redis, broker, messaging service, attachment storage, or generic participant model
is authorized.

A directed `UserBlock` edge in either direction blocks new conversation/send in both directions.
Direct-message reports are a separate evidence/resolution aggregate but reuse the existing narrow
moderator capability and audit philosophy; moderators receive only submitted minimal evidence, not
arbitrary conversation access. Evidence has the approved 90-day post-resolution expiry lifecycle.

R5D adds one owner-only `PublicProfile.incoming_message_policy` column through migration
`20261031_0071`. A participant lookup first resolves an existing canonical conversation; only its
absence invokes the advisory ordinary-initiation projection. `people_i_follow` means recipient →
sender effective Follow, `any_active_profile` uses the live-profile base, and `nobody` denies new
ordinary initiation. The actual first send rechecks profile, symmetric block, policy and exact
directional Follow under the existing canonical User-pair lock in the same transaction as
conversation/Message persistence, so a denied or stale request leaves no partial row. Existing
conversations do not reapply initiation preference. Exact live Exchange context bypasses only the
ordinary preference and retains its offer-owner/currentness checks and no-fallback rule.

`CollectionItemExchangeOffer` is a one-to-one owner intent row whose public projection is derived
from current Item, Catalogue, owner, profile, visibility, archive, and deletion state. The optional
typed message context is re-authorized on read and becomes detail-free unavailable when its source
is no longer eligible. It is navigation context, never transaction state.

X1 implements this row with a composite owner/physical-Item foreign key and cascade, a unique
physical-Item constraint, a focused current-state eligibility policy, and authenticated owner-only
GET/PUT/DELETE routes. Stored intent may exist while private, unlinked, profile-ineligible, or
temporarily non-owned; only active/non-deleted/non-archived `owned` Items accept a new row. See
[`PREPRODUCTION_X1_EXCHANGE_DOMAIN.md`](PREPRODUCTION_X1_EXCHANGE_DOMAIN.md).

X2 adds one set-wise public Exchange loader and allowlisted projector reused by an authenticated
CatalogueItem list and anonymous PublicProfile list/PublicItem detail. SQL candidate narrowing uses
the X1-owned predicate helper and every row is rechecked by the X1 evaluator. Pages use bounded
timestamp/UUID keysets and eligible-only totals. Approved Catalogue media is loaded through the
existing batched projector; personal Item media and private parent Collection data are never
queried. Measured 4,000-row PostgreSQL plans use the existing Catalogue-link, X1 owner/order and
unique Item indexes, so no migration, cache or denormalized Catalogue key was added. See
[`PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md`](PREPRODUCTION_X2_EXCHANGE_PUBLIC_PROJECTIONS.md).

One typed capability equivalent to `SMC_MESSAGING_EXCHANGE_ENABLED=false` gates backend routes and
all Angular entry points fail closed. Additive migrations may ship OFF; activation later requires
configuration/restart, OFF/ON smoke, bounded P7 delta revalidation, and explicit small-alpha
approval. See
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).

M1 implements only the two persistence tables and internal transactional helpers. User rows are
locked in canonical order for live-pair creation/send policy, then the Conversation row is locked
for sequence allocation; partial live-pair uniqueness remains authoritative. User FKs use
`RESTRICT`, requiring future C1 to atomically redact a slot before account erasure, while Message
authorship survives in `sender_slot`. PublicProfile and request authorization policy remain M3;
Block enforcement is supplied by M2. See
[`PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md`](PREPRODUCTION_M1_MESSAGING_PERSISTENCE.md).

M2 adds a separate directed `UserBlock` aggregate whose either-direction messaging effect is
checked under the same canonical User-pair locks as sends. Dedicated direct-message Report and
Resolution tables retain only submitted recipient-authorized evidence; the internal moderator
projection reads those tables, never arbitrary Conversations. Terminal resolution, optional
canonical Message tombstoning, the exact 90-day deadline and minimized AuditEvent are one
transaction. A bounded `SKIP LOCKED` primitive purges due evidence unless an explicit legal/safety
hold is active. Three new event types reuse the User-serialized PostgreSQL abuse ledger, with M3
responsible for deriving send/new-conversation reservations from M1 idempotency outcomes before
commit. No M2 API, frontend, scheduler or feature gate exists. See
[`PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md`](PREPRODUCTION_M2_MESSAGING_ABUSE_MODERATION.md).

M3 exposes the participant boundary as authenticated HTTP: keyset-paginated inbox, sequence-based
history, explicit read advancement, Conversation-count unread summary, idempotent start/send,
participant-derived block actions, recipient report state, and evidence-only moderator report
routes. Current PublicProfile eligibility is locked and checked for start/send while history remains
readable after block or profile/account inactivation. M1 persistence outcome is authoritative before
M2 abuse capacity is reserved in the same transaction, so retries consume nothing and a limit
failure rolls back the whole attempted send. DTOs contain no User UUID/email/private profile field,
peer read receipt, raw block graph, transcript or unrelated moderation data. No schema migration,
realtime component, Notification or feature-gate implementation is introduced. See
[`PREPRODUCTION_M3_MESSAGING_API.md`](PREPRODUCTION_M3_MESSAGING_API.md).

## 18.44 C1 data/privacy closure

C1 adds no service or public erasure API. A purpose-built host command performs exact-confirmed,
two-phase account erasure: disable/session revocation and pending-job neutralization; private object
deletion; then one locked database transaction that redacts Conversation slots, minimizes report
identity, deletes Offers/blocks/private ownership data and deletes the User. Account Data Export 1.0
reuses the existing private ExportJob/worker/Garage/grant/expiry architecture and takes one
repeatable-read, read-only snapshot. Portable Collection 1.3 adds stored Exchange intent only.

Daily/startup worker maintenance invokes the existing bounded M2 evidence purge with `SKIP LOCKED`.
No broker, cache, scheduler, generalized export framework or identity tombstone service is added.
See
[`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`](PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md).

## 18.52 INFRA-2 object-storage migration boundary

The operator-created private Yandex bucket is compatible with the existing provider-neutral
storage shape without a schema or domain change: PostgreSQL retains exact opaque keys. A bounded,
resumable operator tool inventories and SHA-256 hashes the complete Garage bucket, uses create-only
target writes, re-reads copied bytes and independently compares full source/target manifests. Its
live acceptance smoke covers SigV4/path-style SDK operations, signed POST/GET, copy/delete, KMS
evidence and anonymous denial.

Live acceptance copied and independently re-read 5,978 objects / 4,504,476,548 bytes. Exact
source/target key, size, SHA-256 and content-type comparison found no difference; a second run
verified every existing object without copying. This closes storage-corpus integrity, not public
application cutover or independent backup.

There is no public production writer, so later cutover uses an explicit write freeze plus final
delta inventory rather than dual-write complexity. Garage and the durable historical checkpoint
remain unchanged for rollback. The primary Yandex bucket is not an independent backup; external
restic storage, the erasure journal and the production-image CVE gate remain separate blockers. See
[`INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md`](INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md).

## 18.53 COMMUNITY-1 Post and linked-object boundary

COMMUNITY-1 adds a dedicated `Post` aggregate without reusing legacy `SocialActivity`. Plain-text
Posts carry only public/follower audience and lifecycle identity. Separate private `PostMedia` and
derivative rows reuse the existing storage grants, image processor and PostgreSQL worker; provider
identity never enters the model.

`PostLinkedObject` implements the pre-Community hybrid decision: exactly one real typed FK per row
for CatalogueItem, CollectionItem or Collection, enforced by PostgreSQL. Create validation and
read projection are grouped/set-wise behind an explicit resolver registry. Community core receives
only neutral safe display fields; current domain privacy is re-evaluated at read time and collapses
to a detail-free unavailable state. ExchangeOffer is excluded because its identity is transient
stored intent. A future domain extends typed schema/resolvers rather than adding automotive fields,
generic JSON, or an opaque object registry.

The only list is an author's keyset chronology. `/community` does not rank content and Posts do not
enter legacy `/feed`. The independent `SMC_COMMUNITY_NETWORK_ENABLED` gate is strict, defaults OFF,
and preserves data while OFF. See [`COMMUNITY_NETWORK.md`](COMMUNITY_NETWORK.md).

## 18.54 COMMUNITY-4 interest and ranked-feed boundary

COMMUNITY-4 adds three rebuildable neutral structures: global `InterestTerm` identities,
versioned Post-to-term assignments, and private user/term/source evidence. The scale-model adapter
may inspect Catalogue structure; candidate retrieval and `ForYouRankerV1` consume only normalized
terms and a platform-neutral feature vector. Collection ownership provides immediate cold start
without copying Collection data into Community tables.

For You bounds affinity, social and recent retrieval before deduplication/ranking, reapplies current
PUBLIC/audience/profile/account/block eligibility, and hydrates through the existing set-wise Post
projector. A viewer-bound HMAC cursor fixes ranking time and carries only ranker version plus
delivered identities. It exposes no score and requires neither cache nor persistent feed
materialization at Closed Alpha scale. Exact weights, rebuild, privacy and future telemetry seams
are in [`COMMUNITY_RECOMMENDATION_V1.md`](COMMUNITY_RECOMMENDATION_V1.md).

## 18.55 COMMUNITY-5 feedback and reranking boundary

Migration `20261010_0050` adds private rendered `PostImpression`, reversible per-Post feedback, and
recommendation-only author suppression. Signed viewer-bound delivery claims let the browser
acknowledge meaningful rendering without storing a delivery event at API response time. Retention
uses the existing bounded worker loop; PostgreSQL remains the only runtime dependency.

`ForYouRankerV2` preserves bounded affinity/social/recent retrieval, then applies current explicit
preferences, seven-day same-Post fatigue, bounded 30-day impression evidence, author/topic marginal
diversity, and deterministic seeded exploration. All enrichment is set-wise over the candidate
window. The V2 cursor freezes time and seed and rejects V1 versions. No domain-specific branch,
score, feature vector, or exploration label reaches the Post DTO. Exact behavior is in
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md).

## 18.56 COMMUNITY-7 trust and acceptance boundary

Migration `20261010_0051` distinguishes collector reports from bounded automated review signals
and extends the existing abuse ledger with successful Post/comment deletion evidence. A central,
domain-neutral evaluator runs after structural/rate checks and returns only allow, review, or
obvious-spam rejection. Review does not quarantine content or alter recommendation reach; only the
existing explicit moderator action can remove it. An optional vendor-neutral provider can request
review but cannot punish an account, and provider failure preserves the deterministic result.

The queue loads report targets, profiles, and evidence set-wise and exposes only a bounded human
reason. Content fingerprints are ephemeral, bodies are not duplicated into logs or a new profile,
and the existing 90-day evidence retention, export exclusions and erasure behavior remain
authoritative. Cross-browser/mobile/theme and final product/security acceptance are documented in
[`COMMUNITY_ACCEPTANCE.md`](COMMUNITY_ACCEPTANCE.md). No new service, cache, broker, external AI,
quarantine aggregate, onboarding flow, or production activation is introduced.

## 18.57 Closed Alpha access and role boundary

ALPHA-1 keeps the existing session, CSRF, tenant isolation and narrow reviewer/moderator
capabilities. Two additive default-false User capabilities represent application Owner/Admin and
Closed Alpha participation; they are not host or infrastructure roles. A pseudonymized,
single-use invitation row gates production registration without exposing the allowlist. Protected
social routers require an active participant server-side, while Community and Messaging/Exchange
also retain their independent OFF-by-default runtime gates. Personal collection/account recovery
and existing public visibility rules remain separate. Initial Owner/Admin assignment is an exact,
audited host operation. The `/admin` application surface may search accounts, change verified
non-owner access status, manage pseudonymized invitations and delegate only participant, Catalogue
reviewer and Community moderator capabilities. Disabling an account revokes live sessions.
Owner/Admin remains immutable in the application API, and the host path protects the final active
owner. See [`CLOSED_ALPHA_ACCESS_CONTROL.md`](CLOSED_ALPHA_ACCESS_CONTROL.md) and
[`CLOSED_ALPHA_ADMIN_PANEL.md`](CLOSED_ALPHA_ADMIN_PANEL.md).

## 18.58 Device-local collection boundary

The Angular application offers a separate `/collections/local` data source. Structured records are
stored in a versioned IndexedDB database; original user-selected photo bytes use OPFS when the
browser supports it and otherwise use an IndexedDB `ArrayBuffer`. The local service imports no
HTTP client and performs no event-analytics call. Local and account collection IDs are separate,
and there is no implicit synchronization, identity merge or server fallback.

Portable ZIP v1.3 is the only explicit transfer boundary. Import creates new IDs and collections;
export includes canonical relational JSON, a convenience workbook, original photo bytes and a
checksum manifest. UI copy states the browser-profile, shared-device, eviction, backup and
unencrypted-at-rest limitations. Persistent-storage permission is an explicit user action, not a
guarantee.

The localized production client is an installable PWA. Its Angular Service Worker prefetches only
the versioned app shell and static brand assets. `/api/**` and `/health/**` are excluded from
navigation fallback and no API data cache is configured, so authenticated responses do not cross
account boundaries through Cache Storage. IndexedDB/OPFS data remains independent of the app-shell
version and is never uploaded implicitly. Connectivity is confirmed against uncached
`/health/live`, and the UI reports unavailable server features while retaining the local workspace.
New shell versions require an explicit ready-version activation and reload.

## 18.59 Catalogue logo operation boundary (Renovation R2D.2B)

`CatalogueLogo` remains a separate append-only domain from vehicle `CatalogueMedia`, Quick
Publish, factory jobs and private `CollectionItem` media. Logo targets are exactly manufacturer,
series and the fixed `PUBLIC_MANUFACTURER_GROUPS` keys. Owner target search and per-target history
are cursor-bounded (20/50 and 10/25 default/maximum respectively), page before enrichment and query
only the exact requested target/language slot's active logo.

Additive migration `20261028_0065` introduces `CatalogueLogoOperation`, a durable exact Owner
command/result for activation and disable. Owner plus idempotency key is unique; the request
fingerprint binds command kind, target, logo, expected checksum, immutable rights request and the
explicit expected active logo. Expected `null` means the Owner observed no active row. A stable
target-derived PostgreSQL advisory transaction lock serializes first activation, replacement and
disable; the partial unique active-target index remains an independent invariant.

Image validation and operation-specific original/display writes precede compare-and-activate, so a
failed replacement leaves the prior active logo public. Authoritative status is persisted and can
report successful activation even if a signed preview grant is temporarily unavailable. Quarantine
is owned by the historical logo row. Reconciliation is repeatable and may delete only the exact
unreferenced original/display keys owned by that failed operation; it performs no bucket scan and
cannot touch active/historical logo objects, vehicle media or private personal media. Public
projection keeps localized text fallback. Additive migration `20261209_0081` adds independent
`default`/`ru`/`en` logo and operation slots with same-slot composite foreign keys and an active
unique index per target/scope. Catalogue projections explicitly pass the viewer locale; exact
language wins over historical `default`, with no opposite-language fallback. Old default command
fingerprints and history cursors remain replayable. Target serialization remains conservative
across languages while compare-and-activate checks the exact slot. Non-default history blocks
schema downgrade rather than being collapsed or deleted.

## 18.60 Execution and colour read foundation (local preparation, 9 December 2026)

Migration `20261209_0082` adds opt-in presentation fields to existing `CatalogueVariant`, explicit
`CatalogueColourVariant` children and separate `CatalogueColourMediaReview` history. Composite
foreign keys bind child/execution/media to one unchanged base Item. It imports no research data,
merges no Catalogue identities and changes no Collection/Wishlist link. The existing generic merge
preview includes the new evidence in its fingerprint and blocks execution/colour-bearing pairs with
`execution_reconciliation_required`; it never implicitly moves those exact approvals. Downgrade rejects populated
new evidence or presentation fields; an empty additive installation can round-trip safely.

`GET /api/v1/catalogue/items/{catalogue_item_id}/executions` is a public read-only paged contract
(`page`, `page_size` 1–100, default 50; `image_size` thumbnail/gallery/detail). It follows
`X-OMA-Locale` and authenticated language preference. Pages enumerate ordered confirmed execution
candidates and then filter evidence eligibility, so an invalidated candidate can leave a short page
with `has_more=true`. Children are actual explicit confirmed combinations, with an optional exact
approved image; storage failures leave the confirmed metadata readable with `image=null`.

Evidence is not inferred from archive filenames, delivery flags or image availability. Execution
facts must occur uniquely by `source_fact_key` in the SourceRecord candidate's `variants` array and
match its designation/type and every populated localized presentation field. Colour facts must
occur uniquely in `colour_variants` and match `colour_key`, `name_ru`, optional `name_en`/`colour_hex`,
plus `variant_source_fact_key` and `variant_source_record_id` of the exact parent. Both records must
still target the same base Item, be reviewed approved/applied and have a candidate hash that equals
both the reviewed hash and the current JSON bytes' canonical hash. This is a future ingestion
contract: the existing legacy adapter is not extended to import these archives in this change.

The internal Owner-only `record_colour_media_review` service compares the complete expected
snapshot fingerprint while locking relevant facts/evidence/media, records an approval/withdrawal
and audit event, and never invokes base-cover publication. Public projection checks the latest
review, its retained snapshot hash, current facts, all approved canonical-media rights and the full
derivative manifest. Changed evidence, colour, equipment, master bytes, rights, derivatives or base
facts remove the image until a new exact review. It does not expose an Owner write HTTP endpoint,
frontend selector, personal execution selection, batch import or deployment.

## 19. Current and Open Decisions

The architecture decisions in this document are approved. Only these remain open:

- production provisioning and provider confirmation, domain registration/control, live DNS,
  production edge activation/certificate operations, live object-storage activation, Mailganer email
  activation/authentication/bounce handling, and independent backup-repository activation;
- final public/commercial legal/privacy policy. The extension's approved erasure and moderation
  retention lifecycle is product policy, not a substitute for that review.

See `OPEN_QUESTIONS.md`; implementation must not decide them implicitly.

## 18.51 Runtime Messaging/Exchange activation

The modular monolith exposes one anonymous, non-secret runtime capability and applies one reusable
FastAPI dependency to the interactive Messaging/Exchange routers. Angular caches that capability,
guards Messages routes and suppresses gated compositions; it does not compile deployment state into
the bundle. Moderation, retention, exports, erasure and recovery remain ungated lifecycle paths.
No new service, cache, broker, WebSocket or readiness dependency exists.

Rollback preserves schema 0046 and durable extension data. OFF is the first safety brake; only
code proven compatible with the forward schema may replace the current release. Disaster restore
is a separate quarantined workflow with post-snapshot erasure replay. See
`PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`.
