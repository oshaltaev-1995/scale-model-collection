# Platform Master Roadmap

**Project:** Scale Model Collection / future collector platform
**Repository:** `oshaltaev-1995/scale-model-collection`
**Status:** Canonical forward-looking product roadmap
**Last updated:** 2026-10-26

**Production checkpoint — Unified UI/UX Correction RC:** release
`63784d18f9a69f52761a1b84fcfa17b93ebec6c6` was deployed on 2026-10-25 after the full protected
Selectel gate, a verified independent backup and code-only schema preflight. Production remains on
schema `20261023_0061`; Catalogue and owner-collection fingerprints are unchanged. Guest Catalogue,
backend publication-consent enforcement, protected photo viewing, Analytics/Collection/Catalogue
layout corrections, shared footers and server-side social metadata are live. See
`docs/OMA_UIUX_RELEASE_REPORT.md` for immutable digests, backup/rollback evidence and residuals.

---

## 1. Purpose

This document defines the next product-development program for the project.

The project began as a private collection-management application for scale-model collectors. The long-term direction is broader: a modern collector platform that can eventually combine collection management, a shared catalogue, public/private profiles, social discovery, discussions, notifications, moderation, and later trading/marketplace capabilities.

The immediate strategy is deliberately local-first:

> Build and reconcile the platform locally as far as practical, validate the product with real usage, and perform the first production hardening/deployment only after the planned pre-alpha platform layers are complete.

This reduces duplicated infrastructure work and allows the production architecture to be based on the real alpha candidate rather than an intermediate collection-only MVP.

---

## 2. Relationship to historical implementation phases

This Master Roadmap defines a **new product-development program**.

Its phase numbering does **not** correspond directly to the historical Collection MVP Phase 0–8 implementation plan.

Historical status:

- Legacy Phase 0 — Foundation — complete
- Legacy Phase 1 — Identity / Sessions — complete
- Legacy Phase 2 — Collections / Items — complete
- Legacy Phase 3 — History / Lifecycle — complete
- Legacy Phase 4 — Private Media — complete
- Legacy Phase 5 — Daily Use / Wishlist — complete
- Legacy Phase 6 — Import / Export — complete
- Legacy Phase 7 — Analytics / Hardening — complete
- Legacy Phase 8 — original Private-Beta Readiness plan — **superseded as the immediate next step**

The useful parts of the old Phase 8 are not discarded. They are split into:

1. **durable architecture/readiness work** that can be done locally whenever it is useful; and
2. **real production infrastructure work** that is deferred to Platform Phase 7 — Production Hardening.

The existing repository is authoritative for already implemented and approved behaviour.

Before implementing any package in this roadmap:

- reconcile roadmap requirements against current code, migrations, tests, and documentation;
- classify each requirement as `COMPLETE`, `PARTIAL`, `MISSING`, or `CONFLICT`;
- do not rebuild working functionality merely to match roadmap numbering;
- do not silently replace approved domain behaviour;
- if roadmap requirements conflict with existing approved behaviour, stop and report the conflict before implementation.

---

## 3. Current baseline

The current application already contains substantially more than a minimal collection CRUD baseline.

Implemented baseline includes, among other things:

- user registration, email verification, login, logout, logout-all, password reset;
- opaque PostgreSQL-backed sessions;
- CSRF/origin protections;
- multiple collections per user with one default collection;
- physical `CollectionItem` records;
- holding roles including normal collection and duplicates;
- lifecycle/disposition history;
- archive and recoverable deletion;
- acquisition and packaging records;
- valuations;
- custom collector events;
- collection-scoped rarity/category data;
- custom characteristics;
- private photos and derivatives;
- wishlist;
- XLSX import;
- portable export with photos;
- analytics;
- responsive desktop/mobile UI;
- EN/RU localisation foundation;
- isolated development/test/E2E/visual-review environments;
- local Mailpit email flow;
- CI and regression coverage.

Therefore the first step of the Master Roadmap is **reconciliation**, not blind reimplementation.

---

# 4. Pre-roadmap stabilization

Before beginning Platform Phase 2, establish a clean local baseline.

## 4.1 Finish EN/RU localisation repair

Requirements:

- EN and RU both function as complete application locales;
- language switching changes system UI, not user data;
- selected locale survives navigation and refresh;
- auth flows preserve locale;
- local development can test both languages;
- visible machine codes are localized;
- dates and money use human-readable locale-aware presentation;
- no meaningless monetary formatting such as `125.0000 EUR`;
- RU layouts remain responsive;
- localisation completeness has automated coverage.

## 4.2 Manual real-use pass

Use the application with real representative collection data.

Exercise:

- creating collections;
- adding items;
- adding photos;
- editing items;
- acquisition;
- packaging;
- valuations;
- history events;
- duplicates;
- archive;
- wishlist;
- import;
- export;
- analytics;
- mobile navigation;
- EN/RU switching.

Fix immediately only issues that materially interfere with normal usage.

### Fix immediately

- data loss;
- incorrect persistence;
- broken auth;
- broken localisation;
- wrong route behaviour;
- incorrect lifecycle behaviour;
- failed valid form submissions;
- missing photos;
- unsafe destructive behaviour;
- obvious broken UI;
- severe usability blockers.

### Record but defer

- optional new analytics;
- alternative layouts;
- additional filters;
- speculative fields;
- new catalogue ideas;
- community ideas;
- marketplace ideas;
- minor cosmetic polish.

## 4.3 Stable baseline checkpoint

Before Platform Phase 2:

- all current tests green;
- CI green;
- manual dev data preserved;
- EN/RU usable;
- no known critical collection-core bug;
- repository docs reconciled enough to describe current behaviour accurately.

---

# 5. Platform Phase 2 — Collection Core Reconciliation & Completion

**Status: CLOSED.** P2.1–P2.14 are complete. The final acceptance evidence and retained deferrals
are recorded in `PLATFORM_P2_14_COLLECTION_CORE_CLOSURE.md`.

A bounded post-Phase-2 Collection UX enhancement later added an optional per-item visual shade and
server-side natural model-number sorting without reopening any Phase 2 package or beginning Phase 3.
See `POST_P2_COLLECTION_COLOR_SORT.md`.

## Goal

Turn the current collection application into a stable collection-core module that can support the future catalogue, profiles, social layers, and shared platform features without losing the current physical-item model.

This phase starts with an audit.

## Canonical Phase 2 package taxonomy

This is the execution taxonomy for Platform Phase 2. It supersedes the earlier package breakdown
that grouped mature implementation areas differently. Reconciliation remains mandatory before each
package so already-correct functionality is preserved.

## P2.1 — Collection domain audit and completion

Reconcile the mature `Collection` implementation, then close only genuine gaps in collection
identity, ownership, default behavior, stable owner-scoped slugs, archive/restore, safe permanent
deletion, active inbound targets, authorization, migrations, tests, and private/public projection
boundaries. `CollectionItem` and historical-entity redesign remain outside this package.

## P2.2 — Collection management UI

Complete only remaining collection-management interaction gaps using the frozen Collector Cabinet
visual baseline. Do not reopen completed product-UX or visual-design decisions.

Status: complete. The reconciled frontend behavior and verification boundary are recorded in
`PLATFORM_P2_2_COLLECTION_MANAGEMENT_UI.md`.

## P2.3 — CollectionItem domain completion

Reconcile the physical-item aggregate, including genuine historical-model limitations. Preserve
stable physical-item identity, `holding_role`, lifecycle/archive separation, and optional future
catalogue linkage.

P2.3a — lifecycle and persistence integrity — is complete. It preserves fulfilled Wishlist state
after final physical-item purge, enforces the existing historical-date and Acquisition/Packaging
currency shapes in PostgreSQL, and records the safe boundary for a future same-owner collection
move. That move remains unimplemented: no name-based taxonomy mapping or silent metadata clearing
is allowed, and incompatible collection-scoped metadata must produce an explicit conflict.

P2.3b — historical semantic reconciliation — is complete. Packaging is now multi-row,
history-preserving, orthogonally classifies presence/kind/condition, derives current state
deterministically, and uses void rather than destructive delete. Disposition adds `disposed` and
`other`, both mapped to lifecycle `disposed`. See `PLATFORM_P2_3B_HISTORICAL_SEMANTICS.md`.

Platform P2.3 is complete. Collection movement, physical cloning, first-class variants, and
Catalogue linkage remain deferred and were not pulled into either package.

## P2.4 — Item create/edit UX

Reconcile existing Quick Add and detailed edit workflows; close only demonstrated usability or
contract gaps while keeping common collector input restrained.

Status: complete. Quick Add remains a Collection-and-name-only capture flow, while the detailed
editor now isolates Overview, Acquisition, Packaging, and characteristic drafts and adopts each
mutation's authoritative response without refreshing unrelated unsaved input. The frontend-only
completion and verification boundary are recorded in `PLATFORM_P2_4_ITEM_CREATE_EDIT_UX.md`.

## P2.5 — Item detail/history timeline

Reconcile the existing detail view and authoritative assembled timeline across acquisition,
packaging, valuation, disposition, and custom events without duplicating domain authority.

Status: complete. The private Item page consumes the dynamically assembled five-source timeline in
backend order, keeps current facts distinct from chronology, retains voided CustomEvents as read-only
owner history, restores Collection context, and uses reset-safe locally recoverable history actions.
See `PLATFORM_P2_5_ITEM_HISTORY_TIMELINE.md`.

## P2.6 — Photo storage abstraction

Confirm that logical storage keys and provider-neutral private-object interfaces remain suitable for
future platform media without exposing environment-specific paths.

Status: complete. The existing `ObjectStorage` boundary remains authoritative and provider-neutral.
Media processing now persists the retained original from the exact byte buffer that passed decode
and validation, and upload-expiry cleanup removes a late-recreated quarantine object for pending,
processing, ready, failed, and deleted media without disturbing valid retained artifacts. See
`PLATFORM_P2_6_PHOTO_STORAGE_ABSTRACTION.md`.

## P2.7 — Photo gallery/upload

Reconcile existing private upload, validation, derivatives, ordering, primary-photo, gallery, and
deletion behavior. Private ownership photos must remain distinct from future shared catalogue media.

Status: complete. The Item gallery now distinguishes loading, empty, failed, processing, and ready
states; keeps upload and mutation feedback inside photo management; bounds processing polling with
manual recovery; retries idempotent finalisation without re-uploading; protects primary, order,
type, and delete commands; and refreshes an expired private derivative grant once before showing a
neutral fallback. The frontend-only boundary and intentional caption/deduplication deferrals are
recorded in `PLATFORM_P2_7_PHOTO_GALLERY_UPLOAD.md`.

## P2.8 — Search/filter/sort

Reconcile current tenant-scoped search, filter, sort, table, and gallery behavior across collection,
role, lifecycle, archive, and supported collector fields.

Status: complete. Collection browsing now composes owner- and Collection-scoped text, condition,
manufacturer, brand, series, scale, vehicle type, category, role, lifecycle, archive/deletion, and
allowlisted sort inputs with stable pagination. The daily personal search uses the same private text
predicate, exposes result counts and pagination beyond the first 12 items, and retains Collection and
state context. Angular guards stale responses and distinguishes loading, request failure, true empty,
and filtered-zero states. No migration, external index, Catalogue search, Tags, packaging/acquisition
filter, or cross-currency valuation sort was introduced. See
`PLATFORM_P2_8_SEARCH_FILTER_SORT.md`.

## P2.9 — Tags

Add tags only after their relationship to collection-scoped categories and custom characteristics is
explicit. Do not introduce a duplicate organization concept without that reconciliation.

Status: complete. Private user-owned Tags are a distinct reusable many-to-many organization layer
with deterministic Unicode normalization, database-enforced tenant agreement, owner-safe CRUD and
atomic Item assignment replacement. Collection and Home filtering uses explicit multi-Tag AND
semantics without changing free-text search or result-card density. ItemPage provides compact local
assignment, creation, rename, delete, usage, Save/Cancel, EN/RU and responsive/accessible controls.
Portable export is version `1.1` with structured Tags/ItemTags and a readable localized Tags column;
Tag import remains deferred to P2.10. See `PLATFORM_P2_9_PRIVATE_USER_TAGS.md`.

## P2.10 — CSV/XLSX import

Extend the existing safe XLSX workflow only where reconciled requirements show a real gap, including
CSV support if approved. Preserve preview, immutable approval, exactly-once application, and physical
item identity.

Status: complete. P2.10a established the shared bounded XLSX/UTF-8 CSV inspection,
mapping, normalization, persisted-preview, approval, and atomic-apply pipeline. CSV supports comma,
semicolon, and tab delimiters with deterministic fail-closed Auto selection; every source column is
explicitly mapped or ignored; preview pages and complete Category decision values remain reviewable;
exact normalized duplicates and repeated source hashes are advisory only; terminal worker failures
settle the owning import safely. P2.10b adds one explicit Tags target with newline grammar, dry-run
existing/planned decisions, frozen owner-safe identity, conflict-safe atomic definition reuse/create,
Item assignments, EN/RU review/result UX, and unchanged portable export `1.1`. Platform P2.10 is
closed. See `PLATFORM_P2_10A_UNIFIED_TABULAR_IMPORT.md` and
`PLATFORM_P2_10B_TAG_IMPORT.md`.

## P2.11 — Export + portable backup

Reconcile the existing readable XLSX and portable ZIP backup implementations. Preserve multiple
collections, original accepted photos, versioned manifests, private data, and source history.

Status: complete. Portable `1.2` adds canonical lossless deterministic `data.json`, retains the
structured workbook as a visibly bounded convenience view, and hashes exact JSON/workbook/photo
bytes in the manifest. Readable XLSX now uses canonical current valuations, collision-proof custom
headings, useful current fields, and localized overflow markers. Exhausted export workers settle the
owner ExportJob safely, while the Transfer workspace distinguishes list failure, resumes active
polling, localizes timestamps, and announces terminal state. CSV export and portable restore remain
deliberately deferred. See `PLATFORM_P2_11_PORTABLE_BACKUP.md`.

## P2.12 — Personal dashboard/analytics

Reconcile private canonical analytics and daily-use summaries. Never silently combine currencies or
turn personal metrics into public rankings.

Status: complete. The existing private canonical summary now adds a bounded recent-additions view
based on `CollectionItem.created_at`, personal raw-value prototype-brand and series distributions,
and transparent current-item counts for missing manufacturer, scale, Acquisition, and usable photo.
The Analytics workspace prevents stale request publication, separates Collection-choice and report
failure/retry state, renders only response-applied filters, explains top-N and selected-Collection
Wishlist semantics, and marks archived Collection choices. Home remains the operational recently
updated workspace. Currency, lifecycle, historical-date, Category identity, tenant isolation, and
the frozen Cabinet visual system remain unchanged. See `PLATFORM_P2_12_PERSONAL_ANALYTICS.md`.

## P2.13 — Mobile/responsive/accessibility pass

Validate existing responsive and accessible behavior at representative phone, tablet, and desktop
sizes without introducing a new design system.

Status: complete. Session expiry now clears authenticated state and moves coherently to the existing
auth entry, while skip/main targets and meaningful SPA route focus provide deterministic keyboard
and assistive-technology navigation. The frozen Cabinet now completes mobile current-page state,
Collection tab/table semantics, truthful Item disclosures, contextual action names, named and
failure-safe Wishlist dialogs, owner-workspace loading/error boundaries, high-contrast dual focus,
touch targets, and reduced-motion behavior. The repaired 50-case Playwright baseline plus bounded
320 px, 200%-zoom-equivalent, keyboard, EN/RU, and serious/critical axe smoke coverage form the
frontend regression gate. No backend, API, domain, or schema change was made. See
`PLATFORM_P2_13_MOBILE_ACCESSIBILITY.md`.

## P2.14 — Collection Core regression/security/docs

Run the final collection-core regression and tenant-isolation pass, reconcile documentation with
actual behavior, and verify that future catalogue/public layers can remain optional and privacy-safe.

Platform Phase 2 is complete only when all genuine deltas found by these packages are closed, all
already-correct behavior is preserved, and tests and documentation match the implementation.

Status: complete. The final tenant-isolation, security, migration, portability, scale, frontend,
accessibility, localization, and documentation gates are green. The three final Playwright failures
were repaired at their mocked fixture/request-control boundaries without changing production code.
See `PLATFORM_P2_14_COLLECTION_CORE_CLOSURE.md`.

---

# 6. Platform Phase 3 — Global Catalogue

**Status:** **CLOSED / COMPLETE**. P3.8 verified all eight exit criteria across the integrated
Catalogue domain. P3.1 Catalogue Foundation, the complete P3.2 ingestion/source-adapter layer, the
intentional P3.2c Saratov historical-evidence extension, P3.3 advisory matching, P3.4
contributions, P3.5 controlled duplicate merge, P3.6 Catalogue media, the bounded P3.6A/R1
illustration experiments, P3.6B Production Catalogue Illustration Factory, and P3.7 Catalogue
provenance are closed; see
`PLATFORM_P3_1_CATALOGUE_FOUNDATION.md`,
`PLATFORM_P3_2A_CATALOGUE_INGESTION_FOUNDATION.md`, and
`PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md`, plus
`PLATFORM_P3_2C_SARATOV_CATALOGUE.md`, `PLATFORM_P3_3_CATALOGUE_MATCHING.md`, and
`PLATFORM_P3_4_CATALOGUE_CONTRIBUTIONS.md` and
`PLATFORM_P3_5_CATALOGUE_DUPLICATE_MERGE.md`, `PLATFORM_P3_6_CATALOGUE_MEDIA.md`, and
`PLATFORM_P3_6A_CATALOGUE_ILLUSTRATION_POC.md` and
`PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md`. The authoritative integrated closure record is
`PLATFORM_P3_8_GLOBAL_CATALOGUE_CLOSURE.md`.

**Current Phase 7 status:** Platform Phases 4, 5 and 6 are closed/complete; Platform Phase 7 is
active, P7.1–P7.11 and P7.14–P7.16 are closed. P7.12 is active across host alerts, Better Stack and
external liveness/readiness monitoring. P7.13 has verified independent Cloud.ru recovery evidence
and an active production backup schedule.

## Goal

Add a shared catalogue layer without replacing the user's physical collection records.

The catalogue describes **what a model/release is**.

`CollectionItem` describes **the user's physical example and ownership history**.

## P3.1 — Catalogue Foundation

Status: complete. This reviewed package supersedes the earlier specification-only placeholder and
includes the minimal normalized shared domain, authenticated bounded read surface, safe optional
physical-Item link, and compact Item-detail reference. It supports both publication/issue Series and
ordinary manufacturer/article catalogues.

`CatalogueManufacturer`, `CatalogueBrand`, `CatalogueSeries`, `CatalogueScale`, `CatalogueItem`, and
`CatalogueAlias` are global reference entities. `CollectionItem.catalogue_item_id` is nullable and
uses `ON DELETE SET NULL`. Personal fields remain authoritative; creation, Quick Add, Wishlist
conversion, XLSX/CSV import, search/filter, history, and export remain valid without Catalogue data.
Ordinary collectors have no global Catalogue write endpoint.

P3.1 deliberately adds no scraper, source-specific schema, Prototype knowledge graph, automatic or
fuzzy matching, suggestions, candidate workflow, public browser, shared Catalogue media, or social
projection. Portable `1.2` additively retains the stable link and only the referenced display
snapshots. See `PLATFORM_P3_1_CATALOGUE_FOUNDATION.md`.

## P3.2 — Catalogue ingestion and staging

Status: complete. P3.2a and P3.2b are closed.

Introduce reviewed external-source ingestion without coupling canonical Catalogue tables to one
scraper format:

```text
external source -> raw source record -> normalized candidate -> validation/review -> Catalogue
```

This package owns provenance/source records, source-specific adapters, validation, review, replay,
and controlled mutation authorization. The approved first wave is Автолегенды СССР, Автомобиль на
службе, Автолегенды СССР. Грузовики, Автолегенды. Новая эпоха, Автолегенды СССР. Лучшее, and Наш
Автопром. It must not auto-link private Items.

P3.2a delivered the reusable `CatalogueSource` → Batch → SourceRecord → review → per-record apply
flow, item-level SourceLinks, deterministic hashes, existing-worker job kinds, an internal operator
CLI, and a local fixture adapter. P3.2b added six bounded factual adapters, idempotent Source
bootstrap, summaries, safe clean-create bulk review, deterministic minimal fixtures, explicit live
verification, and initial development data. Five complete Sources applied 990 records; the official
Best schedule remains 90 staged rows because its current HTML omits 42 names. See
`PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md`.

### P3.2c — Saratov Catalogue historical evidence extension

Status: **CLOSED**. The additive pre-matching extension introduces documented factory executions,
many-to-many historical article assignments, exact historical price observations, and relational
production/manufacturer history. A sanitized, versioned curation manifest reconstructs 44 approved
Saratov base Items and retains six conflicts without exposing the private workbook's acquisition,
seller, valuation, condition, or personal-note data. Reserved A-numbers create no fake Items;
article reuse never becomes Item identity. Catalogue remains optional for every physical Item.

Closure verification completed on 2026-09-01: additive manual-database upgrade and exact 990/990/161
row preservation; isolated fresh/`0015 → 0016`/downgrade-re-upgrade migration coverage; 44 applied
Saratov Items with 15 Variants, 34 ArticleCodes, 52 ArticleAssignments, 52 PriceEvidence rows, 29
ProductionAssignments, and six retained conflicts; 249 backend tests plus the opt-in Mailpit test;
138 frontend tests; 1011/1011 localized messages; and 66 Playwright tests. No P3.3 matching was
implemented.

Future Catalogue UX must keep this complexity behind image-first cards, one clear Add action,
Catalogue-versus-physical-copy language, visual shelves, reliable owned/total progress, progressive
disclosure, Report an Error, and rights-proven Catalogue media. See
`PLATFORM_P3_2C_SARATOV_CATALOGUE.md`.

## P3.3 — Matching, suggestions, and discovery

Status: **CLOSED**. A dedicated deterministic service produces a bounded, explained `strong`,
`possible`, or `weak` shortlist for an active unlinked physical Item. Exact Saratov A-number requires
Saratov primary/production context; reused article codes remain ambiguous and article alone creates
no candidate. No approximate or fuzzy matching is used and no suggestion mutates a link.

Collectors explicitly confirm through the existing owner-scoped link operation, can unlink without
changing personal facts, and can dismiss one Item/candidate pair durably. Dismissal fingerprints let
materially changed evidence resurface without repeatedly nagging on unchanged evidence. The Item
page adds a compact explanation-first review flow and a bounded manual Catalogue-search fallback.
Personal Collection search and all import/export independence remain unchanged. See
`PLATFORM_P3_3_CATALOGUE_MATCHING.md`.

## P3.4 — Catalogue contribution workflow

Status: **CLOSED / GOVERNANCE SUPERSEDED BY R1C**. P3.4 delivered the original authenticated
collector proposal workflow. ADR-R1-001 now makes the global Catalogue centrally administered:
ordinary users and Catalogue Reviewers cannot create new contributions or corrections. Historical
pending proposals preserve evidence and submission-time values; their owners may still read and
withdraw them, a Reviewer may inspect and reject them, and only Owner/Admin may approve one into
canonical data. Stale corrections still conflict, approval remains transactional/repeat-safe, and
only allow-listed Catalogue fields pass through `CatalogueMutationService`.

The narrow `is_catalogue_reviewer` capability is enforced server-side for delegated queue review
and rejection and does not create a general RBAC/admin platform. Likely duplicates warn without
deciding identity; article alone remains unsafe. Approval never relinks a CollectionItem. The
lightweight EN/RU historical contributor view and review queue expose no ingestion or
historical-evidence internals. All contribution rows, provenance, UUIDs and audit events remain
retained. See ADR-R1-001 and
`PLATFORM_P3_4_CATALOGUE_CONTRIBUTIONS.md`.

## P3.5 — Duplicate detection and merge strategy

Status: **CLOSED / GOVERNANCE SUPERSEDED BY R1C**. Exact deterministic hints assist a Catalogue
Reviewer or Owner/Admin but never decide identity. Either role may compare candidates and build a
non-mutating relationship-aware preview; only Owner/Admin may select the final operation parameters,
supply the reason and execute the fingerprint-bound atomic merge. Identity conflicts and stale plans
fail closed.

The duplicate remains a traceable tombstone redirect. CollectionItem FKs and active Catalogue
evidence move to the survivor without changing personal metadata; SourceRecord and contribution
history retain their original meaning. Active search, P3.3 matching, contribution mutation, and
ingestion resolution exclude or canonicalize tombstones as appropriate. The operation is audited,
repeat-safe, chain-safe, EN/RU reviewer UI is included, and no real development Catalogue rows are
merged. See `PLATFORM_P3_5_CATALOGUE_DUPLICATE_MERGE.md`.

## P3.6 — Catalogue media

Status: **CLOSED / GOVERNANCE SUPERSEDED BY R1C**. Shared Catalogue images use a dedicated aggregate,
Catalogue-only object-key namespace, versioned rights declaration and server-side
validation/derivatives. Owner/Admin controls upload, approval, hide/restore, primary selection and
cohort publication. A Catalogue Reviewer may inspect evidence, reject, use the bounded
non-publishing review action and record illustration suitability. Only approved, otherwise eligible
rows can appear in bounded gallery and primary projections; exact-byte duplicates remain
non-published evidence records, and PostgreSQL enforces zero/one approved primary.

The R2B.2A amendment supersedes that historical Reviewer mutation sentence: current Catalogue
Reviewer access to global media is read-only, and only Owner may reject with product effect or
change suitability, selection or publication. Historical Reviewer decisions remain evidence.

Private CollectionItem photos are never promoted or used as fallback. P3.5 merge preview and
execution preserve Catalogue-media rights/history and deterministic primary behavior. Existing P3.3
surfaces receive only an approved primary thumbnail. Historical records remain retained and the
Owner/Reviewer flows are EN/RU complete;
the withdrawn Catalogue Browse/Search/Detail scope remains withdrawn. Production activation remains
gated on final legal review of declaration/terms wording. See `PLATFORM_P3_6_CATALOGUE_MEDIA.md`.

## P3.6A — Catalogue illustration feasibility POC

Status: **CLOSED as a bounded feasibility experiment; recommendation REVISE POC**. A fixed
30-vehicle manifest, rights-allowlisted Wikidata/Commons reference path, versioned generation
packet, bounded correction loop, deterministic plus semantic QA, resumable state, and an ignored
human-review bundle were exercised without changing the database or P3.6 publication semantics.

All identities resolved, but only 3/30 retained eligible references after visual triage. The three
generated candidates reached QA pass within two correction retries; all remain human-review-only.
Metadata-only reference filtering admitted watermarked, modified, and poorly isolated vehicles, so
a production follow-on must add a stronger image-level reference gate and improve lawful reference
coverage without weakening the PD/CC0/CC BY allowlist. See
`PLATFORM_P3_6A_CATALOGUE_ILLUSTRATION_POC.md`.

### P3.6A-R1 — Reference Coverage & Visual Consistency Revision

Status: **CLOSED as a bounded revision; P3.6 and P3.6A remain closed**. The same 30 identities were
re-run through deeper lawful discovery, primary Commons licence verification, a checksum-and-target
bound image-quality gate, V2 standardized generation, bounded correction, and batch-consistency QA.
Reference coverage increased from 3/30 to 30/30; 27 new candidates reached final QA pass in 30
attempts, and the V2 batch passed consistency at 95/100. All artifacts remain ignored,
human-review-only experimental evidence. See `PLATFORM_P3_6A_R1_REFERENCE_COVERAGE.md`.

### P3.6B — Production Catalogue Illustration Factory

Status: **CLOSED**. The narrow
production factory retains reusable prototype targets, exact/base/family semantics, lawful
reference provenance, bounded generation attempts and QA, deterministic Item planning, and
restart-safe operator state while P3.6 remains the publication authority. P3.6B-R1 reconciled the
911 initially unresolved names with bounded source-aware rules: 791 of 990 releases now map to 624
prototype targets and 199 remain explicitly unresolved rather than guessed. Lawful direct-Commons
discovery, checksum-bound reference QA, V2 generation, automated candidate QA, and the existing
P3.6 quarantine/derivative path were exercised. R3 reconciled the actionable queue and the owner
completed its first human pass. P3.6B-R4 preserved those decisions while standardizing only
opposite-facing candidates to the corrected nose-left/driver-side visual contract, repairing the
owner-found identity/fascia defects, and projecting locale-aware prototype labels. Corrected media
received fresh human decisions. Final reconciliation publishes 177 current illustrations covering
252 of 990 CatalogueItems (25.45%): 152 exact, 11 base, and 14 family. Four current targets are
owner-rejected, zero actionable candidates remain, zero reverse-orientation images remain in the
approved set, and all prior candidates and provenance remain intact. The explicit unresolved
identity/reference/QA/rejected backlogs are deferred coverage opportunities; no private Media or
Catalogue facts were repurposed. P3.7 is next but was not started by this closure. See
`PLATFORM_P3_6B_PRODUCTION_CATALOGUE_ILLUSTRATIONS.md`.

A post-closure MVP workflow reconciliation now distinguishes licensed generation inputs from
ordinary visual-verification-only research, requires a completed geometry/variant dossier before
any new attempt, and reports remaining work by reusable prototype rather than Catalogue release.
Licensed visual conditioning remains preferred but is no longer mandatory: a complete dossier may
instead produce a research-grounded text-only packet that sends no third-party reference pixels to
the generator. The bounded raster canary produced review-only candidates and did not publish or
start the backlog. The approved corpus and personal-photo → approved-illustration →
branded-empty-state product contract remain unchanged.

The final campaign-handoff patch adds explicit `owner` versus `assistant_campaign` review
provenance, a fail-closed delegated-approval policy, deterministic coverage-first candidate
selection, and database-backed wave summaries/checkpoints. It does not start generation or weaken
the existing human escalation path; ambiguous and deep-research targets remain separate while
routine fully verified candidates can receive an auditable delegated moderation decision.

The R7A reconciliation on 2026-11-01 supersedes that delegated-moderation policy for all future
execution without rewriting its historical evidence. Catalogue Reviewer is now read/recommend only;
only Owner can approve/reject with product effect, select, decide suitability or publish/unpublish.
R7 is included in the next accumulated release through a new provider-neutral external/interactive
handoff and candidate-registration contract. The production backend does not call a generator,
manual upload remains an equal fallback and no candidate becomes public automatically. See
`docs/renovation-2026/design/R7-controlled-media-recovery-contract.md`.

The 2026-10-04 operational completion supersedes the historical coverage snapshot above without
rewriting it: source-release-first reconciliation and audited atomic R4 replacements finish the
corpus at 1,042 / 1,042 covered CatalogueItems with 798 active approved prototype illustrations.
The source-release reaudit remains append-only and routes factual replacements through R4. A fully
verified P7.13 checkpoint and independent database/Garage restore cover this final state. The
factory is closed; no new generation campaign or DM / Exchange package is implied.

Catalogue Recovery 1 (2026-10-13) preserves that complete internal candidate/review corpus but
supersedes approval-only public presentation. A centralized complete-reviewed-series gate now
fails closed until Recovery 2 introduces the reviewed-cohort registry; therefore no existing
Catalogue media, including media for items without a series, is returned by public primary/gallery
projections. Catalogue browse/detail uses one branded 4:3 placeholder, while personal
CollectionItem photographs and the privileged reviewer workspace remain unchanged. Previously
issued signed derivative URLs may remain usable until their natural short expiry and are not
retroactively revoked by the projection gate.

Catalogue Recovery 2 Saratov checkpoint (2026-10-15) records owner visual acceptance for the
complete 52-record historical Saratov lineage. The first reviewed-cohort registry is deliberately
item-specific because those records have no shared `series_id`: it pins every stable
`CatalogueItem` to the selected media SHA-256 and grants no eligibility to cross-series items that
reuse the same illustration target. Public delivery additionally requires the current published
selected attempt, approved media and matching content checksum. Owner visual acceptance is not
documented as independent release-level historical proof. Production activation remains subject to
the bounded append-only reconciliation and all normal backup, security, deployment and rollback
gates; the illustration factory stays closed.

Catalogue Recovery 3A (2026-10-16) reconciles Catalogue terminology and reviewed exact search
aliases without changing taxonomy. Catalogue Recovery 3B then adds an exact, manifest-backed
read-only presentation group for the same 52 Saratov records in historical order. The group is not
a manufacturer or Series, preserves each record's original identity and provenance, and grants no
media eligibility or cross-series membership. See `CATALOGUE_RECOVERY_3A.md` and
`CATALOGUE_RECOVERY_3B.md`.

The 2026-10-19 Catalogue presentation package promotes that exact registry into one public
«Saratov line» maker-group filter alongside DeAgostini and Nash Avtoprom. All 52 approved records
remain their existing Tantal, Radon, Agat, Mossar, Argon and other historically accurate Catalogue
entities; membership is pinned by stable `CatalogueItem` UUID and is never inferred from a future
maker name. The old presentation-group URL remains compatible. Server-side natural ordering runs
before pagination, and a conservative audited reconciliation fills only unambiguous prototype
marques while preserving conflicts and unresolved records. This is presentation and reference-data
reconciliation, not a new manufacturer, Series, media cohort or publication grant.

The 2026-10-20 Catalogue review workspace replaces the old submission-centric owner view with a
release-centric, version-bound review flow. Legacy media moderation and factory QA remain historic
evidence; suitability and complete-cohort publication are now separate additive records. Existing
Saratov decisions/publication are reconciled against the exact 52 UUID/checksum pairs, while the
12 accepted cross-series decisions remain non-public until their own complete cohorts are ready.
Ordinary Catalogue image upload is closed without affecting personal CollectionItem photos or
text proposals. Russian presentation titles are a separate conservative projection over unchanged
source identities and aliases. See `CATALOGUE_ILLUSTRATION_REVIEW_WORKSPACE.md`.

The 2026-10-21 Catalogue owner-workspace Wave A release added explicit
draft/published/archived authoring for manufacturers, optional series and Catalogue records,
optimistic concurrency, audit, account-backed onboarding state, Owner-only shared-media upload and
bounded source-material export. Published scope membership and media-publication membership are
immutable snapshots, so adding future drafts does not alter an existing public cohort. The exact
52-record Saratov lineage becomes a persisted presentation group without flattening its historical
manufacturers. Image-significant factual edits fail closed for public media until a fresh exact
review and Owner publication. Third-party logos remained text fallbacks until an exact binary had a
recorded compatible reuse basis. Wave B Catalogue-linked Wishlist, progress and Home aggregates
were subsequently delivered under the same approved package. See
`CATALOGUE_OWNER_WORKSPACE.md` and `CATALOGUE_LOGO_SOURCES.md`.

The 2026-10-21 Wave B release extends the existing private Wishlist with an
optional exact Catalogue UUID and series snapshot while preserving every
manual row. Idempotent Catalogue add, create-or-link acquisition, merge-safe
history, readable export identity, immutable published-revision denominators,
DISTINCT current-ownership progress, server-side owned/missing filters and the
bounded collector Home are implemented locally. Historical imports without a
real OMA publication timestamp are excluded from Catalogue news. Exact release
`40878b661efbb6144de5443150c5c847f650a2d7` passed the protected Selectel gate,
advanced production to schema `20261021_0056`, retained all bounded account,
collection and media counts, and passed readiness, worker, Catalogue and
collection smoke against digest-pinned backend/edge images. Closed Alpha,
Community and Messaging/Exchange remained enabled for the controlled cohort.
See `CATALOGUE_WISHLIST_PROGRESS_HOME.md` for the backup, image and preservation
evidence.

A narrow production follow-up at
`a7e9f59426f569698146c7688078d0d33a047a0c` corrected zero-valued series totals
on manufacturer pages without a migration or data mutation. The full protected
Selectel gate and exact-image security scan passed, production browser smoke
confirmed DeAgostini totals of 310, 56, 39 and 80, and the schema and bounded
preservation counts remained unchanged.

The bounded Catalogue completion release on 2026-10-22 closes the remaining
navigation, owner-media, review-safety, Wishlist and logo-management tails. The
public top level now contains the three populated catalogue sections rather
than empty manufacturer cards; legacy Saratov links map to the persistent
52-item group, and detail breadcrumbs use that authoritative group without
rewriting factual manufacturers. Numeric issue ordering happens before 24-item
pagination. Owner authoring also uses server-side search/filtering and 24-item
pagination rather than loading all 1,042 rows.
Technical media approval, Owner selection, exact item suitability and cohort
publication are separate append-only actions. Stale review cards bind to both
selected bytes and image-significant item version; historical reconciliation
preserves later human decisions and never publishes. Manufacturer-scoped
cohorts support the 505-record «Наш автопром» catalogue without a fake series,
and its full material export is split into bounded manifest-backed parts.
Owner-managed logos use isolated validated storage and per-file rights/source
metadata; original OMA navigation artwork may record `own_work` or `generated`
provenance without a fabricated external URL and is rendered through a separate
3:2 contain pipeline. The 13 current external candidates remain individual text
fallbacks until their documented conditions are met. Migrations
`20261021_0057` through `20261021_0059` do not rewrite media, review or
publication history. Release `abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe`
is deployed with the protected gate, backup and release record described in
`CATALOGUE_COMPLETION_CHECKPOINT.md`.

The 2026-10-22 Catalogue navigation/import reconciliation installs the eight
owner-approved generated navigation artworks, adds explicit empty IST Models
and DiP Models placeholders without fake CatalogueItems, exposes the existing
DeAgostini series cards, and extends the private tabular pipeline with bounded
DOCX tables plus fail-closed Catalogue-link decisions. The source-controlled
ten-scenario control matrix independently freezes import/export/analytics
expectations. The complete-cohort vehicle-media gate is unchanged.

This package includes the previously agreed real-owner XLSX/CSV dry-run and
subsequent analytics verification: genuine Excel plus varied bounded fixtures,
column/model mapping, ambiguity, duplicates and failures are checked before
accepted results. Full collection archive/restore with photos, local/offline
collection and cross-device synchronisation remain later, separate roadmap
work. DOCX support is intentionally limited to simple tables; arbitrary Word
text and a new illustration factory are not part of this sequence.

## P3.7 — Catalogue provenance

Status: **CLOSED**. Ordinary canonical Catalogue facts now have value-bound assertions backed by
reviewed ingestion SourceRecords or approved contributions. Current support, stale values,
conflicts, multiple sources, and unsupported populated facts are derived without treating a
SourceLink as blanket authority. Saratov history and media/generation provenance remain specialized;
merge retains original assertion targets. The authenticated bounded API and linked-Item disclosure
present uncertainty progressively in EN/RU. The deterministic development backfill created 4,829
assertions across all 990 current CatalogueItems without changing canonical values or private data.
See `PLATFORM_P3_7_CATALOGUE_PROVENANCE.md`.

Shared facts should have traceable provenance where practical.

Potential sources:

- manufacturer documentation;
- packaging;
- collector references;
- reviewed historical contributions;
- later external datasets.

Avoid presenting uncertain catalogue data as unquestionable fact.

## P3.8 — Catalogue exit criteria

Status: **CLOSED**. The integrated exit audit passed all eight criteria, the Phase 3 invariants,
privacy and tenant-isolation review, development-data integrity checks, and the full regression
matrix. No runtime or schema defect was found; closure required documentation only. See
`PLATFORM_P3_8_GLOBAL_CATALOGUE_CLOSURE.md`.

Phase 3 is complete when:

1. shared catalogue records exist;
2. physical items can optionally link to them;
3. catalogue does not replace personal ownership data;
4. search/discovery works;
5. Catalogue governance preserves historical contribution provenance while restricting canonical
   authoring and publication to Owner/Admin;
6. duplicate strategy exists;
7. catalogue media is separated from private media;
8. privacy is preserved.

---

# 7. Platform Phase 4 — Profiles, Privacy & Sharing

**Status:** **CLOSED / COMPLETE**. P4.8 verified all seven exit criteria across P4.1 Public profile
identity, P4.2 Privacy model, P4.3 Public collection views, P4.4 Shareable links, P4.5 Public profile
collections, P4.6 Privacy controls UX and P4.7 Privacy/security audit. The authoritative integrated
closure record is `PLATFORM_P4_8_PROFILES_PRIVACY_CLOSURE.md`. Phase 5 is active and proceeds
independently from this closed phase.

## Goal

Introduce user-facing identities and controlled sharing while keeping private collections private by default.

## P4.1 — Public profile identity

Add a public profile layer distinct from authentication identity.

Possible fields:

- display name;
- avatar;
- short bio;
- location at coarse optional level;
- collecting interests;
- joined date;
- optional links.

Do not expose email address.

Do not use private account fields as public profile fields automatically.

Status: **CLOSED**. An explicitly created `PublicProfile` is separate from `User`; a permanent,
normalized handle resolves the allowlisted anonymous `/u/:handle` projection only while active.
Email, account roles/metadata, Collections, CollectionItems, Wishlist and private Media remain
private. Avatar and portable-export integration are explicitly deferred rather than reusing private
media or silently changing the backup contract. See `PLATFORM_P4_1_PUBLIC_PROFILE_IDENTITY.md`.

## P4.2 — Privacy model

Define explicit visibility levels.

Likely scopes:

- private;
- followers/approved audience if introduced;
- public.

Visibility may apply to:

- profile;
- collections;
- individual items;
- wishlist;
- activity.

Default should remain privacy-preserving.

Status: **CLOSED**. Current enforceable resource visibility is `private | public`, defaults and all
existing Collection/CollectionItem rows are private, and an owner-level Wishlist preference uses
the same vocabulary. Effective eligibility additionally requires an active account, active
`PublicProfile`, and active resource lifecycle. Collection and Item preferences are independent;
private `Media` never becomes public through either. Followers/activity, anonymous projections,
share links and comprehensive controls remain in their designated later packages. See
`PLATFORM_P4_2_PRIVACY_MODEL.md`.

## P4.3 — Public collection views

Allow selected collections/items to have public read-only views.

Public views should exclude by default:

- private notes;
- purchase price;
- seller;
- private valuation details;
- private operational metadata.

Public rendering must be based on explicit visibility rules, not accidental frontend hiding.

Status: **CLOSED**. Dedicated anonymous Collection and standalone Item allowlists consume the P4.2
effective policy at `/u/:handle/collections/:collectionSlug` and `/u/:handle/items/:publicItemId`.
Public Collection pages count/list only explicitly public active Items; standalone public Items hide
private parents. Personal Media, money, seller data, notes, arbitrary Tags/custom characteristics
and operational metadata are structurally absent, while approved shared Catalogue media may appear
with prototype-illustration semantics. Contextual stale-safe owner controls and preview links are
included; `/u/:handle` remains identity-only. No migration, token link, profile Collection listing
or broad privacy center was added. See `PLATFORM_P4_3_PUBLIC_COLLECTION_VIEWS.md`.

## P4.4 — Shareable links

Add stable public/share routes where appropriate.

Do not expose internal/private UUID access without authorization merely because a route exists.

Status: **CLOSED**. `ShareLink` is a separate revocable bearer capability, not a visibility value.
One active high-entropy, hash-only link may target a Collection or Item; create/regenerate returns
the raw URL once, revocation immediately disables it, and lifecycle/account gates fail closed. The
generic `/s/:token` page uses an explicit P4.3-compatible safe allowlist, never private Media or
ownership data. Collection links are live and include current/future active Items; direct Item
links do not disclose private parents. PublicProfile is optional, management is owner-only and
audited, and share links remain unlisted. See `PLATFORM_P4_4_SHAREABLE_LINKS.md`.

## P4.5 — Public profile collections

Show only explicitly shared content.

Support:

- collection summaries;
- selected items;
- catalogue-linked identity where useful.

Do not automatically expose total financial value or personal collection totals.

Status: **CLOSED**. `/u/:handle` now composes the existing identity with independently paginated
public Collection summaries and explicitly public Item cards. Counts include public content only;
private parents, ownership/financial facts, private Media and P4.4 share-only resources remain
absent. The additive content endpoint reuses P4.2 eligibility and P4.3 Catalogue/media allowlists,
with deterministic ordering, EN/RU responsive rendering and no migration or featured-item model.
See `PLATFORM_P4_5_PUBLIC_PROFILE_COLLECTIONS.md`.

## P4.6 — Privacy controls UX

Visibility controls must be understandable.

Avoid dozens of low-level toggles.

Prefer sensible defaults and clear scopes.

Status: **CLOSED**. Authenticated `/privacy` presents PublicProfile state, bounded stored-public
Collection/Item exposure and active ShareLinks as two independent dimensions. Owners can reduce
exposure through existing stale-safe make-private/revoke/regenerate commands; raw regenerated URLs
remain one-time, private resources are not bulk-listed, and Wishlist state is described without a
nonexistent public page. No visibility value, schema migration, bulk publisher or P4.7 audit was
added. See `PLATFORM_P4_6_PRIVACY_CONTROLS_UX.md`.

## P4.7 — Privacy/security audit

Test:

- private profile access;
- private collection access;
- public item access;
- mixed visibility;
- deleted/archived content;
- direct URL attempts;
- API tenant isolation.

No private data may be exposed by relying only on UI visibility.

Status: **CLOSED**. Direct URL/API, mixed-visibility, lifecycle, two-user tenant-isolation,
private-Media, ShareLink, DTO, CSRF/origin, logging and dependency audits pass with zero unresolved
Critical or High Phase 4 finding. The only deferred operational concern is token-bearing access-log
redaction when Platform Phase 7 selects the production proxy/runtime. See
`PLATFORM_P4_7_PRIVACY_SECURITY_AUDIT.md`.

## P4.8 — Profiles/Privacy exit criteria

Phase 4 is complete when:

1. public profiles exist;
2. authentication identity remains private;
3. explicit visibility model exists;
4. public collections/items work;
5. sensitive ownership fields remain private;
6. API authorization enforces visibility;
7. privacy tests are comprehensive.

Status: **CLOSED**. All seven criteria pass. Public identity remains separate from authentication;
private-by-default stored/effective visibility, public Collection/Item projections, unlisted
ShareLinks, public-profile composition and the owner privacy workspace integrate without exposing
personal Media or ownership facts. Server-side authorization, two-user isolation and direct-route
coverage pass with zero unresolved Critical or High Phase 4 finding. See
`PLATFORM_P4_8_PROFILES_PRIVACY_CLOSURE.md`.

---

# 8. Platform Phase 5 — Social Layer & Activity Feed

**Status:** **CLOSED / COMPLETE**. P5.7 verified all six integrated social-layer exit criteria.
P5.1 Follow model through P5.6 Feed privacy enforcement remain closed. The authoritative closure
record is `PLATFORM_P5_7_SOCIAL_LAYER_CLOSURE.md`.

## Goal

Create a lightweight social discovery layer around collecting without immediately building a full forum or marketplace.

## P5.1 — Follow model

Allow users to follow public profiles where appropriate.

Define:

- follow/unfollow;
- follower/following counts if useful;
- privacy interaction;
- blocked users later if required.

Do not introduce complex friendship semantics unless needed.

Status: **CLOSED**. `PublicProfileFollow` is a one-way, unique, private relationship from an
authenticated User to an active PublicProfile. Follow/unfollow, separate authenticated viewer state
and a bounded owner-only `/following` workspace are implemented without requiring the follower to
publish a profile. Stored rows survive target deactivation while effective-follow queries suppress
inactive accounts/profiles. Following grants no visibility or ShareLink access, exposes no public
graph/count, and creates no Activity, Feed or notification. See `PLATFORM_P5_1_FOLLOW_MODEL.md`.

## P5.2 — Activity model

Status: **CLOSED**.

Define which events may become social activities.

Examples:

- user added a public item;
- user completed a collection milestone;
- user published a catalogue contribution;
- user shared a new collection;
- user updated selected public content.

Do not expose private acquisition prices, sellers, valuations, notes, or private item actions.

Implemented as the constrained `SocialActivity` aggregate with three initial trusted event types:
explicit Collection publication, explicit Item publication, and approved Catalogue contribution
publication. Actor identity is an active PublicProfile; snapshots contain only bounded safe display
facts. Private/profile-ineligible actions emit nothing, privacy withdrawal durably retires the old
publication epoch, and re-publication creates a distinct idempotent event without resurrecting the
old one. An internal bounded current-eligibility query exists for P5.3, but no public Activity API,
Feed, notification, update/milestone Activity, or historical backfill was added. See
`PLATFORM_P5_2_ACTIVITY_MODEL.md`.

## P5.3 — Feed

Status: **CLOSED**.

Create a feed based on approved public activity.

Initial feed may prioritize:

- followed users;
- relevant catalogue/collecting interests;
- recent public contributions.

Avoid opaque algorithmic ranking initially.

Chronological or lightly ranked feed is sufficient.

Implemented as authenticated `/feed` and `GET /api/v1/feed`: a reverse-chronological, cursor-paged
projection of currently effective P5.2 Activities from currently effective P5.1 followed
PublicProfiles. The viewer needs no PublicProfile. Cards use explicit public-safe actor/subject DTOs,
canonical P4 routes and approved CatalogueMedia only. No Feed persistence/fan-out, global stream,
recommendations, interest ranking, reactions, bookmarks, comments or notifications were added. See
`PLATFORM_P5_3_FEED.md`.

## P5.4 — Reactions

Status: **CLOSED**.

Introduce a minimal reaction/like mechanism if useful.

Avoid excessive engagement mechanics.

No gamified pressure loops.

Implemented as one unique, idempotent authenticated User Like on a currently viewer-Feed-eligible
`SocialActivity`. Feed adds only aggregate count and current-viewer state using one batched query;
reactor identities remain private and count never changes chronology, inclusion or cursor state.
Likes survive unfollow but cannot expose unavailable Activity, and old publication-epoch Likes do
not transfer to a republished Activity. There are no notification, Activity-on-Like, public metric,
reaction picker, ranking or gamification paths. See `PLATFORM_P5_4_REACTIONS.md`.

## P5.5 — Saved/bookmarked public content

Status: **CLOSED**.

Optionally allow saving public catalogue/social content for later reference.

Keep this separate from Wishlist unless the product semantics clearly overlap.

Implemented as the private `SavedPublicContent` User relationship to exactly one canonical public
Collection or CollectionItem. Save creation reuses P4 effective-public policy; ShareLink-only and
self-owned targets are rejected. `/saved`, public resource controls and Feed subject controls expose
only owner state, with no public graph/count, ranking, notification or Activity. Relationship-only
storage lets privacy withdrawal show a detail-free unavailable placeholder and later
re-publication restore the same canonical bookmark. Wishlist and Like remain independent. See
`PLATFORM_P5_5_SAVED_PUBLIC_CONTENT.md`.

## P5.6 — Feed privacy enforcement

Status: **CLOSED**.

Every activity entry must derive from content that is actually visible to the viewer.

Visibility changes must propagate correctly.

If content becomes private, corresponding feed access must disappear.

The integrated Follow → Activity → Feed → Like → Saved audit confirms that every social projection
re-evaluates current Phase 4 visibility and lifecycle. Privacy withdrawal, actor suppression,
unfollow and page-cursor continuation fail closed; retired publication epochs and their Likes do not
resurface, while canonical Saved relationships become detail-free unavailable placeholders. One
narrow client defect was fixed so a neutral unavailable Save response immediately evicts the stale
Feed card through an authoritative refetch. No new persistence, Activity type, social feature or
public endpoint was added. See `PLATFORM_P5_6_FEED_PRIVACY_ENFORCEMENT.md`.

## P5.7 — Social exit criteria

Status: **CLOSED**.

Phase 5 is complete when:

1. public users can be followed;
2. public activity can be produced safely;
3. feed works;
4. private events never leak;
5. visibility changes are respected;
6. basic interaction is available without turning the app into a generic social network.

All six criteria pass. Follow remains a private one-way preference, Activity remains a trusted
public-event candidate, Feed remains a live chronological composition of effective follows and
effective Activities, and Like/Saved remain bounded independent interactions. Phase 4 visibility
and lifecycle are re-evaluated throughout; social state never acts as authorization. Private
events, ownership fields and personal Media remain absent, while recommendations, public social
graphs, gamification and Phase 6 domains were not introduced. See
`PLATFORM_P5_7_SOCIAL_LAYER_CLOSURE.md`.

---

# 9. Platform Phase 6 — Discussions, Notifications & Moderation

**Status:** **CLOSED / COMPLETE**. P6.11 verified all eight integrated community-management exit
criteria across P6.1 — Comments / discussions through P6.10 — Notifications worker integration.
The authoritative closure record is
`PLATFORM_P6_11_DISCUSSIONS_NOTIFICATIONS_MODERATION_CLOSURE.md`.

## Goal

Add the community-management layer required before inviting a larger closed alpha.

This phase provides the beginnings of the modern alternative to fragmented forum/group discussion.

## P6.1 — Comments / discussions

Status: **CLOSED**.

Allow discussions around suitable public entities.

Possible targets:

- catalogue entries;
- public collection items;
- public posts/activity;
- dedicated discussion topics if justified.

Start with a small coherent model.

Do not immediately build a legacy forum clone with deep subforum hierarchy.

Implemented as a flat, bounded public discussion attached only to canonical public
`CollectionItem` pages. Anonymous visitors may read; posting requires an authenticated active
PublicProfile. Plain-text comments are oldest-first, author-deletable and live-gated by target and
author lifecycle. Private/share-only/archived/deleted Items have no discussion surface. No replies,
editing, notifications, Activity, reactions, reporting or moderation were added. See
`PLATFORM_P6_1_COMMENTS_DISCUSSIONS.md`.

## P6.2 — Discussion structure

Status: **CLOSED**.

Support:

- comments/messages;
- authorship;
- timestamps;
- edit/delete rules;
- pagination;
- reply structure if needed.

Avoid unlimited deeply nested threads.

Implemented as one reply level on the existing public-Item comment aggregate. Authors may edit
their own roots/replies without reordering; author soft deletion and lifecycle suppression preserve
visible foreign replies behind a detail-free root tombstone. Root and reply pages are separately
bounded, reply previews/counts are set-based and privacy-filtered, and permanent author erasure does
not cascade another user's replies. No new discussion target, notification, mention, reaction,
report or moderation domain was added. See `PLATFORM_P6_2_DISCUSSION_STRUCTURE.md`.

## P6.3 — Notifications domain

Status: **CLOSED**.

Introduce durable notifications for meaningful events.

Potential types:

- reply;
- comment;
- mention;
- follow;
- catalogue contribution decision;
- moderation action;
- important account event.

Keep in-app notification semantics independent of email delivery.

Implemented as a durable private recipient-User inbox for two existing discussion events only:
foreign root comments notify the public Item owner, and foreign replies notify the root author.
Self-events are suppressed and unique event/source/recipient identity is retry-safe. Projection
rechecks current actor, comment and P4 Item eligibility; unavailable rows expose no source or actor
details and do not pressure the unread badge. The bounded owner inbox and read operations expose no
comment-body/private snapshot and add no email, push, worker, polling, preference, mention or other
event type. See `PLATFORM_P6_3_NOTIFICATIONS_DOMAIN.md`.

## P6.4 — Notification preferences

Status: **CLOSED**.

Allow users to control appropriate notification channels.

Start simple:

- in-app;
- email for selected classes.

Do not create dozens of toggles initially.

Implemented as two private, default-enabled in-app creation controls matching the only current
notification types: comments on the User's public Items and replies to the User's comments.
Missing rows mean enabled; explicit User/type rows are unique and prospective only. Opt-out skips
future trusted emission without affecting discussion success, existing inbox history, read state or
unread counts; re-enable performs no backfill. The authenticated settings page requires no
PublicProfile and exposes no email/push, mention, mute, frequency or future-event controls. See
`PLATFORM_P6_4_NOTIFICATION_PREFERENCES.md`.

## P6.5 — Mentions

Status: **CLOSED**.

If mentions are implemented:

- validate target users;
- avoid notification spam;
- handle renamed/deleted accounts safely.

Implemented only in public-Item roots/replies. A bounded parser reuses canonical PublicProfile
handles, resolves only currently active public identities and stores one durable relation per
Comment/Profile without changing the plain-text body. Unknown/inactive tokens remain non-disclosing
text; edits retain/remove/reactivate relations without repeat notification spam. The new
`mention_created` in-app type and default-enabled preference use preference-aware precedence so an
ordinary comment/reply notification and explicit Mention do not duplicate for the same recipient
and source event. Rendering uses text nodes plus safe active-profile links; deletion/lifecycle
withdrawal exposes no stale identity. No directory/autocomplete, SocialActivity, email/worker,
reporting or moderation was added. See `PLATFORM_P6_5_MENTIONS.md`.

## P6.6 — Reporting

Status: **CLOSED**.

Users need a way to report:

- comments;
- public profiles;
- public collection content;
- catalogue content;
- other user-generated public material.

Reports must be durable and auditable.

The initial bounded implementation reports currently renderable public Item roots/replies only.
`DiscussionReport` is private authenticated-User state with a five-value reason, optional bounded
plain-text context and an immutable report-time body snapshot. Reporter/author/Comment/Item
references become null on permanent erasure so evidence survives without stale identity. One
reporter/Comment pair is conflict-safe; self-reporting and direct UUID access to hidden content fail
closed. Reporting never changes content or authors and creates no public count, Notification,
email, Activity, moderation role, queue or automatic action. A separate bounded owner-state lookup
drives the EN/RU Report/Reported UI without changing the viewer-independent Comment DTO. Public
profiles, Items, Catalogue and other roadmap targets remain deliberate later extensions. See
`PLATFORM_P6_6_REPORTING.md`.

## P6.7 — Moderation roles

Status: **CLOSED**.

Define narrow moderation permissions.

Possible roles:

- user;
- moderator;
- admin.

Keep moderation powers explicit and auditable.

Do not grant broad database-like access through the UI.

Implemented as one private, default-false `User.is_community_moderator` capability, separate from
PublicProfile identity and the Catalogue reviewer capability. Effective moderation requires the
stored flag plus the existing live active-account gate; profile state is irrelevant. A reusable
server dependency and authenticated self-only capability endpoint prepare P6.8 without adding a
queue, Report reader, content action, navigation or public role signal. There is no self-service or
in-app assignment surface; trusted operator provisioning/revocation remains an explicitly
documented boundary until approved administration infrastructure exists. See
`PLATFORM_P6_7_MODERATION_ROLES.md`.

## P6.8 — Moderation queue

Status: **CLOSED**.

Provide a practical moderation workflow:

- pending reports;
- content review;
- action;
- reason;
- audit trail.

Potential actions:

- no action;
- hide;
- remove;
- warn;
- restrict;
- suspend.

Exact policy can evolve, but technical state transitions must be explicit.

Implemented as one private moderator-only queue over P6.6 Reports, with deterministic open and
resolved views, immutable report-time evidence, current public target context where still eligible,
and one terminal resolution per Report. The only approved P6.8 outcomes are `no_action` and
`content_removed`; content removal is an atomic moderation lifecycle marker, preserves replies
behind the existing neutral root tombstone, and does not delete evidence. Resolution records retain
the decision, optional private note and nullable internal moderator reference, while a separate
AuditEvent records the moderator, Report and outcome without the note or evidence. No warning,
restriction, suspension, notification, email, appeal, role-management or abuse-control program was
started. See `PLATFORM_P6_8_MODERATION_QUEUE.md`.

## P6.9 — Abuse controls

Status: **CLOSED**.

Introduce proportionate controls:

- rate limits;
- spam protection;
- repeated-report handling;
- blocked/restricted accounts where required;
- safe URL/content handling.

Do not overbuild machine-learning moderation before real usage exists.

Implemented as one private, temporary account-level community-posting restriction plus bounded
account mutation rates. A moderator may impose exactly 24-hour, 7-day or 30-day posting/editing
restrictions only from a Report; expiry/revocation restores participation, while reading,
author-deletion, reporting and all non-discussion domains remain available. Durable row-locked
account event ledgers enforce shared root/reply, edit and successful-new-Report budgets without
Redis or background delivery. Existing plain-text, Mention and duplicate-Report bounds remain the
spam baseline. No block graph, warning, full suspension, permanent/shadow ban, trust score,
automatic sanction, ML classifier, Notification, email or worker was added. See
`PLATFORM_P6_9_ABUSE_CONTROLS.md`.

## P6.10 — Notifications worker integration

Status: **CLOSED**.

Use durable background jobs where email or asynchronous fan-out is appropriate.

Do not introduce Redis/RabbitMQ merely because social features exist unless measured load justifies it.

Durable in-app Notification creation remains synchronous. A private default-off account preference
may prospectively request email copies of the three enabled discussion notification types; each
new Notification then creates at most one delivery plus encrypted PostgreSQL job in the same
transaction. The existing worker resolves current verified recipient email, locale, safe actor and
canonical public Item context at processing time, terminally suppressing stale/private/disabled
work. Provider-neutral text/HTML mail contains no discussion body, private data, ShareLink or
tracking. No broker, realtime transport, fan-out worker or production email-provider setup was
added. See `PLATFORM_P6_10_NOTIFICATIONS_WORKER_INTEGRATION.md`.

## P6.11 — Discussions/Notifications/Moderation exit criteria

Status: **CLOSED**.

Phase 6 is complete when:

1. public discussions work;
2. notifications work;
3. users can report content;
4. moderators have a safe queue;
5. moderation actions are audited;
6. spam/rate-limit basics exist;
7. private content cannot be pulled into public discussion accidentally;
8. email notification delivery remains provider-neutral.

All eight criteria pass. Public Item discussions, private durable Notifications and preferences,
Mentions, private Reporting, the narrow moderator capability and queue, terminal audited
resolutions, proportionate abuse controls, and opt-in provider-neutral email copies operate as one
privacy-safe layer. Phase 4 public visibility remains authoritative, Phase 5 social state remains
unchanged, and no Phase 7 production work was started. See
`PLATFORM_P6_11_DISCUSSIONS_NOTIFICATIONS_MODERATION_CLOSURE.md`.

---

# 10. Platform Phase 7 — Production Hardening & Closed-Alpha Readiness

**Status:** **ACTIVE**. P7.1 — Production topology, P7.2 — Capacity planning, P7.3 — Environment
separation, P7.4 — Domain and DNS, P7.5 — Reverse proxy / TLS, P7.6 — Production PostgreSQL,
and P7.7 — Production object storage are closed; P7.9 — Secrets through P7.11 — Health and
readiness, plus P7.14 — Migrations and deploy safety and P7.15 — Admin recovery, are closed.
P7.8 — Transactional email is closed. P7.12 — Observability is active across host alerts, Better
Stack and external liveness/readiness monitoring. P7.13 has verified independent Cloud.ru recovery
evidence and an active production backup schedule. P7.16 — Security hardening is
closed. The accepted backend/worker and edge artifacts both have zero Critical and zero High exact-
image findings. P7.17 passed after the canonical 1,042-item Catalogue projection and live
browse/detail/media/Quick Add acceptance. P7.18 passed its production rollback rehearsal. The
first production deployment and RELEASE-CLOSURE-3 are complete; P7.19/P7.20 and Closed Alpha
activation remain open.

INFRA-1 is closed: the production VPS survived reboot with official Docker Engine/Compose/Buildx,
the canonical protected filesystem layout, active UFW/key-only SSH/swap and no application/public
listener. No production service, domain, migration, P7.17/P7.19/P7.20 or Closed Alpha was activated.
INFRA-2 storage migration is verified: exact source/target manifests cover 5,978 objects /
4,504,476,548 bytes with zero missing, extra or mismatched keys, and a second run copied nothing.
Garage remains intact. Cloud.ru Evolution Object Storage is the verified independent off-host
destination: real credentials, encrypted snapshot import, wrong-key/corruption checks and an exact
isolated restore passed without source dependencies. Live production scheduling remains deferred
until production PostgreSQL exists. See
[`INFRA1_PRODUCTION_HOST_BOOTSTRAP.md`](INFRA1_PRODUCTION_HOST_BOOTSTRAP.md) and
[`INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md`](INFRA2_PRODUCTION_OBJECT_STORAGE_MIGRATION.md),
plus [`INFRA2_INDEPENDENT_OFFHOST_BACKUP.md`](INFRA2_INDEPENDENT_OFFHOST_BACKUP.md).

## Goal

Take the completed local alpha candidate and make it safe, observable, recoverable, and deployable as an internet service.

This phase absorbs the majority of the historical Phase 8 Private-Beta Readiness plan.

Production infrastructure should be finalized **here**, after the application shape is known.

## P7.1 — Production topology

Status: **CLOSED**.

Define final initial topology.

Expected starting shape:

- reverse proxy;
- Angular frontend;
- FastAPI backend;
- durable worker;
- PostgreSQL;
- private S3-compatible storage;
- transactional email provider;
- monitoring/observability;
- off-host backups.

Remain a modular monolith.

No Kubernetes unless a measured requirement appears.

The approved initial logical topology is one containerized modular monolith behind a sole public
reverse-proxy/TLS boundary: immutable localized Angular static assets, one internal FastAPI
application, one distinct initial worker, one private PostgreSQL authority/job queue, private
provider-neutral S3 storage, provider-neutral transactional email, monitoring with an external
uptime boundary and off-host backup. Physical placement, capacity and every provider/configuration
choice remain assigned to P7.2 and later packages. No production infrastructure was provisioned.
See `PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md`.

## P7.2 — Capacity planning

Status: **CLOSED**.

Use real measurements.

Known current reference VPS:

- 2 vCPU;
- ~4 GB RAM;
- 80 GB disk.

This server is already used by other workloads and should not be assumed to be the final Collector production host.

Before deployment:

- choose production VPS size/provider;
- benchmark image processing;
- benchmark imports/exports;
- check worker concurrency;
- check PostgreSQL memory;
- establish reasonable resource limits.

A separate Collector production machine is preferred.

Isolated synthetic measurements approve a dedicated initial 4-vCPU/8-GB/80-GB host class, one
FastAPI process, one separate sequential worker with heavy-job concurrency one, and initially
colocated PostgreSQL. Hetzner CAX21 Helsinki is the primary provider candidate and UpCloud
Helsinki is the fallback; no resource was purchased or provisioned. A 2-vCPU/4-GB/60-GB host is
only the constrained minimum. See `PLATFORM_P7_2_CAPACITY_PLANNING.md` and the compact aggregate
evidence in `evidence/p7_2_capacity_results.json`.

## P7.3 — Environment separation

Status: **CLOSED**.

Finalize:

- local;
- automation/test;
- staging;
- production.

Ensure:

- no development providers in production;
- no test database names;
- no Mailpit/file mail adapter;
- no local Garage assumptions;
- no debug configuration.

One typed, shared API/worker configuration policy now recognizes exactly `local`, `test`,
`staging`, and `production`. Unknown identities fail; deployed modes reject repository test DBs,
local/test/staging resource crossover, Garage/Mailpit/File/SMTP dependencies, HTTP/localhost public
identity, placeholder credentials, and debug behavior. Local/manual and guarded disposable
automation workflows remain intact. Staging/production templates contain placeholders only, and no
domain, provider, secret, infrastructure, or migration was created. See
`PLATFORM_P7_3_ENVIRONMENT_SEPARATION.md`.

## P7.4 — Domain and DNS

**Status:** **CLOSED**. The owner selected **OMA VERSTAS**, intended `omaverstas.com` as the
canonical apex origin with same-origin `/api/v1`, `www` redirect-only, conceptual staging host,
and `mail.omaverstas.com` as a future transactional sending namespace. No domain was registered,
DNS/TLS activated, provider configured, or production service deployed. This is not a trademark
exclusivity claim. See `PLATFORM_P7_4_DOMAIN_DNS.md`.

Choose:

- final brand;
- `.com` domain if available/preferred;
- app hostname;
- API routing;
- sending domain.

Configure DNS only after the production candidate is ready.

## P7.5 — Reverse proxy / TLS

Implement:

- HTTPS;
- HSTS where appropriate;
- secure proxy headers;
- trusted proxy configuration;
- upload limits;
- request timeouts;
- compression where appropriate;
- static asset caching.

Validate real client IP handling for rate limits/audit logs.

Status: **CLOSED**. A versioned Nginx edge serves compiled EN/RU Angular and proxies same-origin
API traffic over the approved TLS/hostname contract. Offline curl and browser tests verify
redirects, headers, trusted client IP, cache, upload bounds, compression, and bearer-path log
redaction without public deployment or a live certificate. The production activation checklist
and deferred provider boundaries are in `PLATFORM_P7_5_REVERSE_PROXY_TLS.md`.

## P7.6 — Production PostgreSQL

Status: **CLOSED**.

Configure:

- dedicated credentials;
- backup strategy;
- migration procedure;
- connection limits;
- reasonable PostgreSQL memory settings;
- storage monitoring.

Do not expose PostgreSQL publicly.

P7.6 approved and offline-verified a private PostgreSQL 18.6 unit: dedicated runtime/migration
roles, SCRAM access, bounded API/worker pools and 50 connections, conservative 1.5-GiB memory
settings, explicit Alembic step, custom-format logical dump/isolated restore, persistent volume,
and aggregate size monitoring. It did not provision live infrastructure or implement off-host
backup automation. See `PLATFORM_P7_6_PRODUCTION_POSTGRESQL.md`.

## P7.7 — Production object storage

Status: **CLOSED**.

Choose S3-compatible provider/geography.

Configure:

- private buckets;
- lifecycle/versioning/protection;
- CORS narrowly;
- presigned URLs;
- retention/purge behaviour;
- backup/protection expectations.

Validate HEIC/image pipeline against real storage.

P7.7 selected Yandex Object Storage in Russia (`ru-central1`) as a future private S3-compatible
target without opening an account, spending money or configuring live credentials. The existing
provider-neutral adapter remains authoritative; one bucket with separate private media,
Catalogue media, quarantine, import and export prefixes is the initial contract. Production
privacy, SigV4 grants, narrow CORS, 24-hour application expiry and transient-prefix lifecycle
are specified. Versioning begins OFF so permanent deletion does not silently retain old versions;
P7.13 now has independent Cloud.ru recovery evidence for the authoritative pre-production set.
Real offline Garage verification covers HEIC/JPEG through the API and worker, scoped/expired grants
and anonymous denial. Production activation and provider-specific acceptance remain later
owner-authorized work.
See `PLATFORM_P7_7_PRODUCTION_OBJECT_STORAGE.md`.

## P7.8 — Transactional email

Status: **CLOSED**.

Configure real provider, initially Brevo unless changed by explicit decision.

Complete:

- sending domain;
- SPF;
- DKIM;
- DMARC strategy;
- sender identity;
- API credentials;
- verification email;
- reset email;
- notification email;
- bounce/error handling where supported.

Do not use provider delivery as application idempotency truth.

P7.8A completed provider-neutral EN/RU payloads. The final 2026-10-11 RELEASE-CLOSURE-2 decision
retired the never-activated Brevo/Postbox candidates and selected Mailganer's direct
transactional HTTPS API with one worker-only key; generic SMTP remains forbidden. The real
Mailganer account, sending domain, SPF/DKIM/DMARC, protected credential and ten-message EN/RU
verification/reset/notification smoke all passed. The replacement exact backend image passed with
zero Critical and zero High findings. See `PLATFORM_P7_8_TRANSACTIONAL_EMAIL_PREPARATION.md`,
`RELEASE_CLOSURE_2_MAILGANER.md`, and `RELEASE_CLOSURE_2_ACTIVATION.md`.

## P7.9 — Secrets

Status: **CLOSED**. P7.8 is **CLOSED**; P7.12 is **ACTIVATED / APPLICATION ENDPOINTS WAITING FOR
FIRST DEPLOYMENT**; P7.10 and P7.11 are **CLOSED**, and P7.13 has a verified real off-host
pre-production drill with live scheduling deferred.

Move all production secrets out of repository and local defaults.

Cover:

- DB credentials;
- session/security secrets where applicable;
- Mailganer transactional API key;
- object-storage credentials;
- admin recovery secrets;
- monitoring credentials.

Document rotation procedure.

P7.9 established the host-managed, owner-only file and service-specific Docker Compose secret
contract, fail-closed deployed `*_FILE` resolution, separate PostgreSQL role credentials,
provider-key boundaries, and bounded encrypted-job key rotation. Disposable offline fixtures
verified mounts, image/environment/log hygiene, migration/runtime DB access and provider-neutral
adapters without creating real secrets or provisioning a service. See
`PLATFORM_P7_9_PRODUCTION_SECRETS.md`.

## P7.10 — Worker reliability

Status: **CLOSED**. P7.8 is **CLOSED**; P7.12 is **ACTIVATED / APPLICATION ENDPOINTS WAITING FOR
FIRST DEPLOYMENT**; P7.11 is **CLOSED**, and P7.13 has a verified real off-host pre-production drill
with live scheduling deferred.

Validate:

- leasing;
- retry/backoff;
- fencing;
- dead jobs;
- idempotency;
- graceful shutdown;
- stuck-job detection;
- heartbeat/health.

Add operational visibility for failed/dead jobs.

P7.10 preserves the PostgreSQL queue and adds per-process identity, durable running/draining/stopped
heartbeats, database-time stale detection, signal-aware bounded drain, stricter lease-loss
cancellation, persisted per-job retry limits, non-zero bounded jitter, terminal-history retention,
and redacted read-only operator commands. Real two-process SIGTERM/hard-kill tests and a 100-job
two-worker test validate recovery and no duplicate completion. Migration `20261004_0041` adds the
heartbeat table and terminal lookup index. See `PLATFORM_P7_10_WORKER_RELIABILITY.md`.

## P7.11 — Health and readiness

Status: **CLOSED**. P7.8 is **CLOSED**; P7.12 is **ACTIVATED / APPLICATION ENDPOINTS WAITING FOR
FIRST DEPLOYMENT**; P7.13 has a verified real off-host pre-production drill with live scheduling
deferred.

Production endpoints should distinguish:

- process alive;
- DB reachable;
- critical dependencies ready;
- worker state where appropriate.

Do not leak secrets or internal topology.

P7.11 preserves the minimal `/health/live` and `/health/ready` surface, makes readiness a bounded
runtime-pool and exact-Alembic-head check, and reuses P7.10 database-time heartbeats for separate
aggregate and per-process worker availability. Read-only opt-in storage/email diagnostics remain
outside public API readiness and report inactive providers honestly. Real disposable PostgreSQL,
worker and HTTPS-edge failure/recovery tests verify the contract without a migration or external
activation. See `PLATFORM_P7_11_HEALTH_READINESS.md`.

## P7.12 — Observability

Status: **ACTIVE / EXTERNAL HEALTH MONITORS VERIFIED**. P7.13 has verified off-host recovery and an
active live schedule; P7.14 and P7.15 are closed.

Implement minimum viable production observability:

- structured logs;
- request IDs;
- error logging;
- worker failure monitoring;
- disk/memory/CPU;
- PostgreSQL health;
- storage/email errors;
- uptime checks;
- alerting.

Avoid building an enterprise observability stack for a small closed alpha.

P7.12A standardizes allowlisted JSON API/worker events and request correlation, preserves P7.5
token-safe edge logs, reuses P7.10/P7.11 worker/health state, adds safe PostgreSQL/queue operator
signals, Linux host resource checks, bounded Docker log rotation, and offline-tested uptime/alert
dedupe state machines. The five-minute VPS host timer is active, its provider-neutral Better Stack
heartbeat is delivered, and a controlled failure plus recovery produced real operator emails. The
external UptimeRobot liveness/readiness checks are active. Production evidence on 2026-10-11
showed that the free monitors use HEAD; an exact-route edge correction aligned HEAD with the
authoritative GET status contract without changing other routes. Both five-minute monitors are Up,
while the host monitor reports application, worker/database, TLS and backup freshness healthy.
See `PLATFORM_P7_12_OBSERVABILITY_PREPARATION.md`, `RELEASE_CLOSURE_2_ACTIVATION.md` and
`RELEASE_CLOSURE_3_FIRST_DEPLOY.md`.

## P7.13 — Backup / restore

Status: **REAL OFF-HOST PRE-PRODUCTION DRILL VERIFIED / LIVE SCHEDULE DEFERRED**. P7.14 and P7.15
are **CLOSED**.

Production backup requirements:

- encrypted PostgreSQL backups;
- off-host storage;
- media protection/versioning as appropriate;
- documented retention;
- automated verification;
- actual restore drill.

Initial private/closed-alpha targets may remain approximately:

- RPO <= 24h
- RTO <= 8h

Final targets should be reviewed before broader public launch.

P7.13A adds an encrypted restic repository containing one coherent PostgreSQL custom-format dump,
manifest and all database-referenced media originals/derivatives; daily scheduling, 7 daily / 4
weekly / 6 monthly retention, freshness status and full repository verification are
activation-ready. Its original isolated two-database/three-storage Garage drill proved wrong-key
and corruption failure, empty-target restore, database/media reconciliation, application/worker
startup and representative derivative regeneration. INFRA-2B then activated the independent
Cloud.ru repository, imported the authoritative `final-1042` snapshot and passed a real isolated
restore without Yandex, Garage or an original PostgreSQL dependency. Live scheduling remains
deferred until production PostgreSQL exists. See
`PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`.

## P7.14 — Migrations and deploy safety

Status: **CLOSED**. P7.15 is **NEXT / NOT STARTED**.

Define safe deployment procedure:

1. predeploy backup;
2. migration review;
3. deploy;
4. health checks;
5. smoke tests;
6. rollback procedure.

Avoid irreversible migration patterns without explicit review.

P7.14 adds a clean immutable-release preflight, upgrade-only migration risk review, fresh verified
backup admission, explicit irreversible approval/restore-plan gate, one-migrator/least-secret
contract, deployment lock and ordered readiness/worker/functional-smoke success gates. Disposable
PostgreSQL/API/worker/edge rehearsal verifies previous-head upgrade, transactional migration
failure, recovery and graceful worker replacement. Strict production remains non-ready until the
live backup schedule and all other production gates are active; P7.13's independent
pre-production off-host recovery proof is complete and no production deploy occurred. See
`PLATFORM_P7_14_MIGRATIONS_DEPLOY_SAFETY.md`.

## P7.15 — Admin recovery

Status: **CLOSED**. Production operator MFA/strong-access
activation remains required before external alpha.

Provide narrow audited operational tools for:

- account recovery;
- verification recovery;
- stuck jobs;
- selected moderation/admin repair actions.

Require strong authentication/MFA before external alpha where planned.

Do not build a generic database admin interface.

P7.15 adds a host-only, purpose-built CLI for exact account inspection, session revocation, normal
verification/reset issuance, safe dead-email job reconstruction, posting-restriction revoke and
independent reviewer/moderator role repair. Every mutation is confirmed, dry-runnable,
transactional and recorded in the existing append-only audit model. No public admin route,
password/token reveal, generic database editor or migration was added. See
`PLATFORM_P7_15_ADMIN_RECOVERY.md`.

## P7.16 — Security hardening

Status: **CLOSED** for the P7.16 application review. RELEASE-CLOSURE-1 rebuilt the exact
linux/amd64 backend/worker runtime on the current Alpine base, published immutable GHCR artifacts
and obtained 0 Critical / 0 High exact-image evidence without ignoring base findings. The unchanged
edge artifact remains clean. See [`RELEASE_SECURITY_GATES.md`](RELEASE_SECURITY_GATES.md). P7.17
remains **NOT STARTED / DEPLOYED ENVIRONMENT REQUIRED**.

Perform focused security review:

- session cookies;
- CSRF;
- origin/referrer;
- rate limits;
- auth enumeration;
- reset/verification tokens;
- object access;
- public/private authorization;
- SSRF/file handling;
- upload validation;
- moderation permissions;
- secrets;
- dependency audit;
- proxy trust.

Fix critical/high findings before alpha.

The focused pre-alpha threat/authorization review preserves existing session, CSRF, token,
tenant/media, moderation, secret and proxy boundaries; adds a restrictive tested browser policy,
removes interactive API schema routes from deployed environments and moves the backend off the
advisory-affected Debian oldstable base. Offline regression and dependency evidence leaves zero
open Critical or High findings. Live provider/host/MFA activation and exact release-image rescans
remain deployment gates, not false completion claims. See `PLATFORM_P7_16_SECURITY_HARDENING.md`.

## P7.17 — Production smoke/E2E

Status: **PASS**. The 2026-10-11 first production deployment passed public/browser, account
lifecycle, collection, media, export, privacy, worker, email-authentication and feature-OFF checks.
On 2026-10-11/12 the bounded canonical projection added 1,042 real Catalogue items without
replacing the production database or changing unrelated account state. EN/RU browse, pagination,
filter/search, representative detail, approved illustration delivery, Catalogue-linked Quick Add
and backlink, manual-item behavior and mobile/desktop rendering passed. A verified post-import
Cloud.ru backup covers schema `20261010_0051` and all 5,983 Yandex objects. Liveness and readiness
continue to pass both external GET and the free UptimeRobot HEAD contract. See
[`RELEASE_CLOSURE_3_FIRST_DEPLOY.md`](RELEASE_CLOSURE_3_FIRST_DEPLOY.md).

Create smoke coverage for deployed environment:

- root/app load;
- login;
- registration/verification where safe;
- collection read;
- item read;
- photo read;
- catalogue read;
- public profile;
- feed;
- discussion;
- notification;
- worker;
- logout.

Use dedicated smoke accounts/data.

Do not use real user private data.

C2 prepares, but does not execute in production, an additional OFF/ON matrix: runtime capability,
absent/present Messaging and Exchange surfaces, two-user DM/unread/read, Block, Report/moderation,
Exchange intent and projections, contextual proposal/privacy suppression, Account Data Export and
controlled erasure. The first deploy must prove OFF before any explicit activation.

## P7.18 — Deployment and rollback

Status: **PRODUCTION REHEARSAL PASSED**. The 2026-10-11 edge-only rehearsal rolled back to the
previous schema-compatible release in seven seconds and restored the current release in six
seconds. PostgreSQL, backend and worker were preserved, liveness/readiness passed in both
directions, and no schema downgrade or database restore occurred. The later Catalogue data-only
import did not change any application image or invalidate the rehearsal. P7.19 remains **NOT
STARTED** and P7.17 is **PASS**.

Document exact commands/procedure for:

- first deploy;
- normal deploy;
- failed deploy;
- rollback;
- database restore;
- media incident;
- worker recovery.

Run a real rollback rehearsal before inviting users.

P7.18A binds P7.9–P7.16 controls to digest-pinned release identity, exact first/normal/failed-deploy
commands, a protected deployment record, deterministic recovery decisions and media/worker/DB
incident runbooks. A disposable production-like stack operated two distinct releases, injected
startup/smoke/worker/edge failures, restored the previous release and preserved synthetic data; the
P7.13/P7.14 drills supply coherent restore and schema-change evidence. The real production
rehearsal is now retained as root-only evidence alongside the protected deployment record. See
`PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md` and
`RELEASE_CLOSURE_3_FIRST_DEPLOY.md`.

## P7.19 — Closed-alpha readiness review

**2026-10-22 IMPORT-UX release candidate:** the existing staged import architecture now presents a
compact 25-row preview with whole-job attention/error/warning/ready/unlinked/excluded filters,
expandable human-readable row evidence and explicit versioned scalar corrections. Original cells,
atomic exactly-once apply, conservative Catalogue matching, tenant isolation and all three export
contracts remain unchanged. Import-only spelling normalization can reconcile punctuation/city
qualifiers when independent article/manufacturer context is present; it does not make articles
globally unique or create Catalogue records. The owner has separately authorized applying the
`Коллекция` sheet of `143.xlsx` after the final gate and backup. `Бывшие` remains
excluded because the source has no safe header/status mapping for historical disposition. A ninth
owner-generated navigation logo for DeAgostini was activated append-only by exact target and
checksum; vehicle media and the prior eight active logos were not changed. Final release evidence is
recorded in `IMPORT_UX_ANALYTICS_ACCEPTANCE.md`.

**2026-10-23 IMPORT-UX production acceptance:** release
`5c1032d02f3a2b1a3628fe1ff436c4a40a568940` is live on schema `20261022_0060` after the full
Selectel gate and independent backup. The owner-authorised production import created 158 physical
items atomically in the owner's private collection: 110 linked to existing Catalogue identities and
48 explicitly retained without a Catalogue link. Eight blank/totals rows were skipped and no global
Catalogue records were created. Production analytics and the readable XLSX export reconcile to the
same physical count and 743,800 RUB acquisition total. The `Бывшие` sheet remains excluded because
the source has no safe historical-disposition mapping. Exact release, export and rollback evidence
is recorded in `IMPORT_UX_ANALYTICS_ACCEPTANCE.md`.

**2026-10-22 current production note — Catalogue navigation and transfers:**
application release `34a2dddc7bb6ddf692c66939d9dfb1f1aab15208`, schema
`20261022_0060`, backend digest
`sha256:acfad8be2bcc2c7678c1cff57701137cdabb8817272a05654f9ba065ef3f6656`
and edge digest
`sha256:a27676fb0e56c9a69e89b25ce51a7ff15bf7b0409999e03fc1566184cccd5566`
are live. The exact Selectel gate passed with zero Critical/High findings;
GitHub Actions were not used. The independent rollback point is backup
`20261022T061616Z-d292562a` / restic snapshot
`dceadc2a0ec997269d8115bb4913cc6efee6845bc4a4e08d5b807ef2c144961e`;
the protected production record is under
`/var/lib/omaverstas/deployments/release-34a2dddc7bb6ddf692c66939d9dfb1f1aab15208/20261022T081514Z/`.
The release adds the honest empty IST Models and DiP Models routes, four-series
DeAgostini navigation, owner-generated logo derivatives, CSV/XLSX plus bounded
simple-table DOCX staging, fail-closed Catalogue linking and the ten-scenario
import/export/analytics matrix. The original eight owner-approved generated artworks are
active by exact checksum and target; a ninth generated DeAgostini manufacturer-card artwork was
activated append-only later on 2026-10-22 as recorded by the IMPORT-UX candidate. The earlier
external candidates remain inactive. The real owner workbook `143.xlsx` was inspected locally and staged
in production without apply. Production job
`2d8bf5d5-037c-4f6d-9a60-f1002201b0a3` preserved the exact source checksum and
left all 98 Catalogue-review decisions explicit; no CollectionItem was created.
The cutover retained all 1,042 Catalogue identities, 1,304 media rows, 64 active
review decisions, 1,042 active selections and the active Saratov publication by
exact fingerprints. Closed Alpha enforcement, Community and Messaging/Exchange
retained their existing enabled state. See `CATALOGUE_COMPLETION_CHECKPOINT.md`;
this package does not close the separate legal remainder.

**2026-10-23 local portability/offline sequence:** Packages 1 through 4 are complete locally on the
isolated feature branch. Package 1 restores the active DeAgostini identity on the Catalogue
overview, makes completed import history honest after row-detail retention expiry, and separates
personal item metadata labels from Catalogue coverage terminology. Package 2 implements a strict,
tenant-scoped Portable ZIP v1.3 preview/apply workflow with deterministic ID remapping, new-private-
collection semantics, exact Catalogue identity checks, byte-for-byte original-photo recovery,
atomic database publication and storage cleanup. Package 3 adds a distinct on-device workspace to
the same Angular application: versioned IndexedDB records, OPFS photo storage with IndexedDB
fallback, explicit storage choice and warning, local CRUD/search/statistics, and local Portable ZIP
v1.3 import/export without account authentication or network mutation. Package 4 adds the localized
installable app manifest, approved-brand icons, static-only Angular Service Worker, explicit update
lifecycle, fail-closed server reachability status and a real-network-off browser round trip. The
worker has no API data cache and excludes API/health navigation fallbacks. Schema head advances
compatibly to `20261023_0061`; no production migration occurred. Chromium automation passed;
Firefox, Safari and physical iOS/Android PWA lifecycle remain explicitly not tested. No production
access, deployment, Actions run, push, or feature activation occurred. See
[`LOCAL_PORTABILITY_OFFLINE_CHECKPOINT.md`](LOCAL_PORTABILITY_OFFLINE_CHECKPOINT.md).

**2026-10-23 local Catalogue expansion candidate — six DeAgostini series:** the owner research
workbook has been normalized into a deterministic 313-release manifest. The bounded reconciliation
preserves 157 existing item UUIDs while moving issues 151–283, Sport, Militia and four general
specials out of the 310-record main line; it creates 148 «Лучшее» and eight base UAZ releases. All
42 initially blank «Лучшее» titles were resolved from researched sources, while conflicting UAZ
colour variants and exact Militia #6/#7 modification details remain explicit backlog. Six
owner-generated logo originals are checksum-pinned to the new series through the existing managed
logo architecture. Apply/idempotency/rollback, media and user-link preservation, Catalogue API,
RU/EN responsive navigation and fail-closed public media were verified against the isolated
1,042-item database copy. Schema remains `20261023_0061`; there was no production access, push,
deployment, Actions run, illustration generation or public-media activation. See
[`CATALOGUE_EXPANSION_SIX_DEAGOSTINI_SERIES.md`](CATALOGUE_EXPANSION_SIX_DEAGOSTINI_SERIES.md).

**2026-10-24 local native client continuation — iOS Simulator and iPhone XR foundation:** full Xcode 27.1, iOS
SDK/Simulator 27.1 and CocoaPods 1.17.0 are installed. Tauri generated the source-controlled Xcode
project and produced an unsigned arm64 Simulator bundle. The Simulator passed local collection/item
creation, system Photos selection and WebKit persistence across a full process restart and
install-over-build. The lifecycle smoke exposed and corrected a native routing defect by retaining
the physical localized `index.html` and using Angular hash routing only inside Tauri; normal browser
routing is unchanged. Files import plus Share Sheet export/re-import passed with a 30-item/30-photo
Portable ZIP v1.3; the exported 176,296-byte archive passes `unzip -t`, and both restored collections
survive terminate/relaunch. The Share Sheet avoids the observed Tauri iOS document-provider
zero-byte finalization while macOS keeps the native save dialog. A free Personal Team then signed an
embedded-assets package build for the owner's iPhone XR on iOS 18.7.10. The physical device passed
local collection/two-item/two-photo persistence, search/statistics, install-over-build preservation,
and Share Sheet export in Airplane Mode with Wi-Fi both on and off. The exported Portable ZIP passes
all four recorded integrity checks. The generated default iOS icon set was replaced by the approved
OMA icon master and confirmed on the home screen. Physical account handoff and dedicated native
safe-area/list-layout polish remain open. No Apple credentials or signing material are committed.
The fixed Zod 4.6.7 patch is pinned without an Angular upgrade and the production npm audit is clean;
eight remaining findings are confined to development build/test dependencies. No production access,
deployment, push, merge, TestFlight or App Store action occurred.

**2026-10-24 local native mobile UX polish:** the shared Angular/Tauri client now presents a compact
mobile-native workspace instead of the earlier technical prototype. The header exposes explicit
**On this device / OMA account** destinations, compact RU/EN and named theme controls; the account
handoff still uses the system browser and never implies synchronization. Local onboarding, storage
and backup warnings, collection creation/restore, statistics, search, item cards, grouped forms,
photo controls and the legal footer were normalized to one mobile spacing/control system. Item cards
now use persisted first-photo thumbnails, meaningful identity lines and localized lifecycle state
without raw enum values or empty separators. `viewport-fit=cover` and the native shell centrally
handle top/side/bottom safe areas for portrait, landscape, long forms and the home indicator.
Regression evidence is 442 Angular tests, lint, 2/2 RU/EN 390 px Playwright flows with offline reload,
2,792/2,792 translation parity, native-output isolation, Rust fmt/Clippy/tests, an embedded-assets
Simulator build and a rebuilt ad-hoc signed macOS `.app`. Signed iPhone builds were installed over
the accepted XR application without uninstalling or changing the local-data contract. Physical
review exposed and closed three final issues: the theme control is a single touch-sized glyph backed
by the native three-option picker, the storage disclosure no longer stretches or escapes its
surface, and the account control opens the existing login route in the system browser. The latter
required the scoped Tauri `open_url` command permission in addition to the existing default-URL
allowlist. The owner accepted build `0.1.0.5` with the two existing models and photographs preserved.
Visual evidence is stored outside Git in the dated Native Mobile UX artifacts folder under the
owner's Documents directory. No Catalogue change, sync, production access, deployment, push, merge,
TestFlight or App Store action occurred.

**2026-10-24 unified local release candidate RC-1:** the accepted import/Portable ZIP, local
collections, Web/PWA, six-series DeAgostini expansion and Tauri macOS/iOS milestones now coexist in
one linear candidate tree. A public `/en/apps` and `/ru/apps` information surface explains the
tested-but-not-public macOS/iPhone clients, the available web entry point, local/account storage and
the absence of automatic synchronization; native download controls stay absent until both a verified
stable URL and `available` status are configured. Crawler-visible localized Open Graph/Twitter
metadata and the owner-approved original 1672 × 941 OMA social card are emitted in the initial HTML without Angular
execution and excluded from native bundles. An isolated 1,042-item Catalogue cycle independently
reconfirmed 1,198 final items, 641 DeAgostini items, ten DeAgostini series, 156 creates, 157 stable
UUID reassignments, 228 preserved media relationships, idempotent apply and safe rollback/reapply.
Schema remains locally at `20261023_0061`; production remains on `20261022_0060`. RC-1 has not been
pushed, merged, passed through Selectel or deployed. It must proceed through independent integration
review before the full release gate, backup and one controlled deployment. See
[`UNIFIED_RELEASE_CANDIDATE_RC1.md`](UNIFIED_RELEASE_CANDIDATE_RC1.md).

**2026-10-25 unified UI/UX correction candidate:** after RC-1 production acceptance, the confirmed
Audit 1–7 correction set was consolidated on `codex/uiux-correction-rc`. The package makes
published Catalogue reads genuinely guest-safe, enforces current field-complete public-profile
consent at backend projection boundaries, clarifies Closed Alpha registration, adds usable public
mobile navigation and resolves existing direct-message pairs before composition. One shared
protected-derivative photo viewer now serves server and local collections with keyboard, touch,
focus, expiry and non-cropping behavior. Collection/Catalogue card geometry, Analytics metrics,
empty local storage, light wordmark contrast, responsive filters and the public/authenticated/native
footer family are reconciled without a schema, Catalogue manifest, media-policy or synchronization
change. The approved original social-card bytes remain unchanged and public crawler discovery adds
an explicit `robots.txt`. Exact validation, release SHA, backup, image digests and production
integrity are recorded in [`OMA_UIUX_RELEASE_REPORT.md`](OMA_UIUX_RELEASE_REPORT.md); confirmed audit
closures and visual evidence are recorded in [`OMA_AUDIT_1_7_CLOSURE_MATRIX.md`](OMA_AUDIT_1_7_CLOSURE_MATRIX.md)
and [`OMA_UIUX_VISUAL_ACCEPTANCE.md`](OMA_UIUX_VISUAL_ACCEPTANCE.md). Audit 7 remains PARTIAL outside
the explicitly exercised findings; the package does not claim formal WCAG or new physical-iPhone
acceptance.

**2026-10-23 local native client candidate — macOS foundation, initial iOS prerequisite blocker:**
the owner authorized a local-only exception to the earlier native-client deferral. Tauri 2 now wraps
the same localized Angular application with embedded offline assets, a separate native build tree,
minimal file-dialog/filesystem/opener capabilities, an ad-hoc signed macOS bundle and explicit
on-device versus account-storage boundaries. Local collections continue to use the existing
IndexedDB plus OPFS/fallback model and Portable ZIP v1.3; no parallel Swift domain model, automatic
sync, production API change or Service Worker inside the native bundle was introduced. Web/PWA
output isolation and regression tests pass. The host has only Apple Command Line Tools: full Xcode,
the iOS SDK/Simulator, CocoaPods, a signing identity and a connected iPhone are absent, so iOS
project generation and target-specific acceptance remain **NOT TESTED** rather than inferred from
browser evidence. The macOS release-like application passed native ZIP open/save, a 30-model and
30-photo restore, edit/search, persistence after a complete window close/reopen, RU/EN switching and
dark theme. Its exported Portable ZIP v1.3 passed archive, count and all 32 recorded checksum checks.
A custom-protocol localized-route reload loop found during the executable smoke was fixed with a
CSP-compatible external pre-bootstrap shim. A final process-isolated smoke denied network operations
only to the release application while keeping the host online; embedded startup, offline editing and
a second checksum-valid Portable ZIP export passed. No push, merge, Selectel gate, production
access, deployment, TestFlight or App Store action occurred. See
[`NATIVE_MACOS_IOS_ARCHITECTURE.md`](NATIVE_MACOS_IOS_ARCHITECTURE.md) and
[`NATIVE_BUILD_AND_ACCEPTANCE.md`](NATIVE_BUILD_AND_ACCEPTANCE.md).

**2026-10-22 current production note — Catalogue completion:** application
release `abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe`, schema
`20261021_0059`, backend digest
`sha256:e0ae833cb47d2d0049bf4e10693a8a5b97622e877b605cb50a8d731852ff5760`
and edge digest
`sha256:5a492e5d2de17aab4c0ce5c2dbd0ee5c859dfaea18a8c9e1d069ad444effe34d`
are live. The exact Selectel gate passed with zero Critical/High findings. The
independent rollback point is backup `20261022T000135Z-ffeda8fe` / restic
snapshot `53e075dfdefeb92b6e2eb862b31b03f718d2639b9fd2214f22cdc8e82dc51ce5`;
the protected production record is under
`/var/lib/omaverstas/deployments/release-abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe/20261022T000133Z/`.
The cutover preserved all 1,042 Catalogue identities, 1,304 media rows, 64
active review decisions, 1,042 active selections and the active Saratov
publication by exact fingerprints. Public filters and breadcrumbs now use the
three populated catalogue sections consistently; owner authoring is bounded,
the logo form is responsive, Wishlist has one empty-state CTA and four bounded
Russian display-title fixes are audited. No external logo candidate was
activated without file-specific rights evidence. Closed Alpha enforcement,
Community and Messaging/Exchange retained their existing enabled state. See
`CATALOGUE_COMPLETION_CHECKPOINT.md`; this package does not close the separate
legal remainder.

**2026-10-20 UI-audit correction candidate:** the bounded OV-UI-01—09 package centralizes
Catalogue search-only normalization, moves reviewer summary counts to the complete selected set,
repairs `/account` session bootstrap/return handling, updates Contacts and historical Exchange
copy, localizes discussion dates, restores real reviewer-grid focus, and makes theme state visible
on mobile. It preserves Catalogue identities, cohort publications, review decisions and user data.
The detailed cause/evidence matrix and editorial source-review remainder are in
`CLOSED_ALPHA_UI_AUDIT_2026-10-20.md`. This technical checkpoint does not independently close P7 or
RELEASE-LEGAL; production identity and protected gate/deployment evidence are recorded by the
release procedure for the exact candidate commit.

**2026-10-20 current production note — Catalogue review workspace:** application release
`a90e9c544aecb001c0fd7e5ccd0789e9ddf627d3`, schema `20261020_0054`, backend digest
`sha256:bbb79ec140e9d9932fbaec3bdfa6db60d0ce2d66c24f529ef1993ae0820a24e5` and edge digest
`sha256:76077d8596b66e1783335e1d3ef4efbbeacc336d892ede7e340b1094da54a1ac` are live. The release
preserved all 1,042 Catalogue identities and populated a separate Russian display field for every
active row: 297 reviewed projections and 745 intentionally unchanged source titles. Exact
reconciliation matched 52 Saratov plus 12 cross-series decisions with no mismatches. Only the
complete 52-record Saratov cohort remains publicly enabled; no DeAgostini series was published.
The independent rollback point is backup `20261020T000437Z-c071c928` / restic snapshot
`f15fbf6a6acd1c945c70314fedafd34fff7bfdce293921f922733ab73b01bb1a`. The full gate passed with
zero Critical/High findings and the protected production record is under
`catalogue-review/a90e9c544aecb001c0fd7e5ccd0789e9ddf627d3/`. Closed Alpha enforcement, Community and
Messaging/Exchange remain enabled exactly as before this package. This Catalogue tooling release
does not alter the separate legal remainder below.

**2026-10-19 historical production note (superseded by the Catalogue review release):**
application release `25ab2112fa8483fc5e2d9f0d210e06c1954c32e4`, schema
`20261017_0053`, backend digest `sha256:271dd915cc45e90dd4eeaeabf94aab581137829ebed9b666e1c3faf5a0214ca5`
and edge digest `sha256:aae1e4801d030bf086d6b2f81c1fd76ec25cd6ba00ab7428e19ec0881edc2aa7`
are the verified baseline for the next Catalogue package. The release used predeploy dump
`catalogue-presentation/25ab2112fa8483fc5e2d9f0d210e06c1954c32e4/postgres-predeploy.dump`
at `2026-10-19T20:08:20Z`. Its `independent-backup.json` references the genuinely verified earlier
full-bucket snapshot `20261019T021907Z-51b16c77` / restic snapshot
`7787084096de92ef07d6c79e8426980f59edaf10188d6a0e1e6f9e44d2c7ee94`, verified at
`2026-10-19T03:09:55Z`; it is not evidence that a second independent snapshot was created during
the later cutover. The bounded brand reconciliation and PostgreSQL recreate followed the dump;
the final A32 identity correction followed deployment and is recorded separately. The earlier
release `5c5153d03ae8efe2d20b4921aee95a11ab1bb413` introduced the active RU/EN voluntary-support channel;
the bounded social replay evidence below remains attached to release
`8438335785ad644f62bb283346b40ca1ae581656`. The support publication and later test-harness
stabilization do not change the replay result, roles, Closed Alpha enforcement or legal remainder.

**2026-10-19 owner-controlled replay closure:** the current production release
`8438335785ad644f62bb283346b40ca1ae581656` completed the remaining two-session replay. User 2
blocked and unblocked User 1 without a manual reload between the two actions; the composer changed
state immediately, two bounded messages passed in opposite directions and survived reload, and no
block edge remained. A17 was withdrawn from Exchange, stayed withdrawn after reload and disappeared
from User 1's Exchange actions, then was relisted, persisted after reload and again exposed the
Exchange composer. User 2's collection and A17 remain public. Read-only database verification
recorded six messages / sequence six, one live A17 offer and zero block rows between the two users.
The root-only evidence is
`release-8438335785ad644f62bb283346b40ca1ae581656/20261018T215310Z/closed-alpha-production-replay-20261019.json`.
The original first-attempt unblock 403 is consistent with the observed CSRF bootstrap path, but the
retained evidence does not prove its exact request-level cause; it did not reproduce on the current
release. This closes the functional replay remainder without declaring RELEASE-LEGAL complete.

**2026-10-18 owner-controlled A–G acceptance checkpoint:** the permanent Owner/Admin, one
Moderator + Catalogue Reviewer, two ordinary users and a guest completed the bounded production
matrix across invite registration, public-profile/collection publication, Community,
notifications, direct messaging, Exchange, blocking, reporting and moderation. Community and
Messaging/Exchange are now ON only inside the enforced invited alpha; the domain mailbox is
operational. No cross-account private collection or photo exposure was observed. The follow-up
found two narrow residuals: a stale-CSRF 403 on the first unblock attempt (the same request passed
after CSRF bootstrap) and Exchange actions that remained visible while messaging was blocked. The
current package adds one exact `AUTH_CSRF_INVALID` refresh/replay for unsafe same-origin API
requests, a viewer-specific symmetric Exchange availability projection, and immediate block /
unblock composer regression coverage. Generic 403 errors are never retried and the server remains
authoritative. Targeted local coverage passed; final Selectel gate and bounded production replay
passed and are retained with release `8438335785ad644f62bb283346b40ca1ae581656`.

| Original P7.19 readiness item        | Status                                | Evidence and scope                                                                                                                                  | Concrete remainder                                                       |
| ------------------------------------ | ------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Known critical bugs = 0              | PASS (controlled scope)               | 2026-10-18 A–G run plus the retained 2026-10-19 production replay; no data-loss/security-critical defect and no remaining functional replay failure | Observe real alpha load                                                  |
| Backups verified / restore tested    | PASS                                  | P7.13/P7.18 and current deployment records; this package adds no migration or destructive data path                                                 | Reuse remains applicable                                                 |
| Monitoring active                    | PASS                                  | Better Stack host heartbeat plus UptimeRobot live/ready checks; unrelated to this UI/API projection change                                          | None                                                                     |
| Email works                          | PASS                                  | Mailganer transactional delivery plus Selectel inbound `support@` / `privacy@` mailbox evidence                                                     | None                                                                     |
| Privacy controls tested              | PASS (controlled scope)               | 2026-10-18 publication and cross-account isolation matrix                                                                                           | Qualified broader legal review remains separate                          |
| Moderation available                 | PASS (controlled scope)               | Owner-controlled report review/closure without sanction                                                                                             | Observe real alpha load                                                  |
| Admin recovery available             | PASS                                  | P7.15 host recovery and `/admin` capability management                                                                                              | None                                                                     |
| Capacity acceptable                  | PASS (current alpha)                  | Selectel host monitoring and bounded four-account trial                                                                                             | Re-evaluate with growth                                                  |
| Deployment repeatable                | PASS                                  | Selectel gate, P7.18 digest-pinned deployment/rollback and release `8438335785ad644f62bb283346b40ca1ae581656` evidence                              | None for the replay package                                              |
| Security review complete             | PASS for current application boundary | P7.16 plus role-negative tests and zero Critical/High image gates                                                                                   | MFA remains required before broader beta                                 |
| Terms/privacy/legal minimum reviewed | PARTIAL                               | RU/EN documents and versioned acceptance are live; RKN status is `submitted_registry_pending`                                                       | Finland/Russia jurisdiction, operator address and qualified legal review |

P7.19 therefore remains **PARTIAL**, even when the functional replay passes: controlled technical
readiness is not a declaration of RELEASE-LEGAL completion.

**2026-10-18 controlled-social recovery checkpoint:** the bounded four-account production trial
identified a common request-contract defect in otherwise authorized unsafe commands. The frontend
now opts affected commands into an explicit empty JSON body and content type without changing the
global interceptor, upload, `FormData` or object-storage contracts. Exchange offer/withdraw and
messaging unblock browser regressions reject the former empty/non-JSON requests. The same package
normalizes private-photo management into contained 4:3 previews with controls in document flow and
replaces schematic onboarding panels with a small source-controlled set of already reviewed,
public-eligible Catalogue illustrations. It does not change Catalogue eligibility, private media,
roles, consent, registration or database schema. Final production evidence and the inter-account
unblock/message/exchange replay are now retained with release
`8438335785ad644f62bb283346b40ca1ae581656`; this checkpoint does not by itself close P7.19, P7.20
or RELEASE-LEGAL.

**2026-10-18 application-administration checkpoint:** the minimal Owner/Admin `/admin` surface
extends the existing ALPHA-1 + ROLE-1 and P7.15 contracts without introducing general RBAC. It
provides bounded account search/status controls, pseudonymized invitation management, independent
participant/reviewer/moderator delegation, links to the existing moderation queues and an
administrative audit view. Backend authorization is independent of UI visibility; owner mutation,
self-escalation, unverified activation and removal of the final active Owner/Admin fail closed. See
[`CLOSED_ALPHA_ADMIN_PANEL.md`](CLOSED_ALPHA_ADMIN_PANEL.md). The permanent owner identity is
verified in protected production evidence, not inferred from a similar email. Community and
Messaging/Exchange were subsequently activated for the enforced invited alpha; the 2026-10-18
owner-controlled A–G checkpoint above records their bounded black-box acceptance.

**2026-10-18 contact-channel checkpoint:** the existing Selectel-hosted
`support@omaverstas.com` mailbox and `privacy@omaverstas.com` alias are operational, monitored and
covered by a verified independent backup. This resolves the prior inbound-contact blocker without
changing the remaining jurisdiction/legal-review status. See
[`PRODUCTION_DOMAIN_MAILBOX.md`](PRODUCTION_DOMAIN_MAILBOX.md).

**2026-10-17 legal/activation implementation checkpoint:** public RU/EN Terms, Personal Data
Processing Policy, Community Guidelines and Contacts routes; versioned registration acceptance;
separate field-specific revocable public-profile dissemination consent; anonymous read-only
Catalogue routing; and a fail-closed paired social-feature activation contract are prepared. The
implementation and exact open decisions are documented in
[`CLOSED_ALPHA_LEGAL_MINIMUM.md`](CLOSED_ALPHA_LEGAL_MINIMUM.md). This checkpoint is not a legal
approval and does not close P7.19, P7.20 or RELEASE-LEGAL. The owner removed `.fi` addresses from
scope. The intended controlled matrix is the permanent Owner/Admin, one Moderator + Catalogue
Reviewer, two ordinary users and an anonymous guest; exact invitee addresses must be supplied by
the operator and are not inferred from similar account names.

**2026-10-16 access-control milestone:** ALPHA-1 + ROLE-1 adds the additive Owner/Admin and
Closed Alpha participant capabilities, pseudonymized single-use registration invitations, audited
host provisioning and backend participant gates. Existing accounts default to no participation;
no account is inferred or promoted from its email. Community and Messaging/Exchange remain OFF.
See [`CLOSED_ALPHA_ACCESS_CONTROL.md`](CLOSED_ALPHA_ACCESS_CONTROL.md).

**2026-10-13 legal milestone:** the OMA VERSTAS operator notification was submitted to
Roskomnadzor (RKN) through ESIA/Gosuslugi. Status: **SUBMITTED — registry inclusion pending**.
Submission is not regulatory approval and does not complete RELEASE-LEGAL or P7.19. Privacy Policy,
Terms, lawful-basis/consent review and the other legal-readiness work remain open. No private
notification key, passport detail or residential address is retained here. Registry inclusion
remains pending and is not approval. Controlled invited testing is active; broader external use
remains blocked by the unresolved jurisdiction/qualified-review items rather than by the registry
wait alone.

Before opening access:

- known critical bugs = 0;
- backups verified;
- restore tested;
- monitoring active;
- email works;
- privacy controls tested;
- moderation available;
- admin recovery available;
- capacity acceptable;
- deployment repeatable;
- security review complete;
- terms/privacy/legal minimum reviewed.

## P7.20 — Phase 7 exit criteria

**2026-10-19 reconciliation:** criteria 1–12 are **PASS** on the retained production, provider,
backup/restore, monitoring, rollback, smoke and security evidence described in P7.1–P7.18. The
frontend/API recovery release and its 2026-10-19 two-session replay do not invalidate those
independent controls. Criterion 13 is **PARTIAL**: a four-account enforced Closed Alpha is operating
and its bounded A–G matrix plus unblock/message/Exchange replay passed, but P7.19 and RELEASE-LEGAL
still contain the concrete qualified jurisdiction/legal-review items above. Phase 7 therefore
remains **PARTIAL**, not fully complete.

Phase 7 is complete when:

1. production infrastructure exists;
2. HTTPS/domain work;
3. real PostgreSQL works;
4. real private S3 works;
5. transactional email works;
6. secrets are protected;
7. worker is observable/recoverable;
8. backups run off-host;
9. restore drill passes;
10. deploy/rollback are documented and rehearsed;
11. production smoke tests pass;
12. security review passes;
13. closed alpha can begin safely.

---

# 10A. Pre-production Product Extension — Private Messaging & Exchange Fund

**Decision date:** 2026-10-05. **Status:** **CLOSED / IMPLEMENTATION COMPLETE / PRODUCTION
ACTIVATION PENDING**; D0, M1–M4, X1–X3b, I1, C1 and C2 closed.

This is a bounded amendment between the locally completed/offline-rehearsed Platform Phase 7 work
and first production activation. It does not reopen Platform Phase 6 or rewrite the historical MVP.
It adds only private one-to-one messaging, unread state, blocking/reporting/abuse controls, explicit
exchange intent on eligible physical Items, public eligible-offer discovery, and optional
exchange-offer message context behind one OFF-by-default Closed-Alpha capability.

The extension is not a marketplace: sales, prices, checkout, payments, escrow, orders, shipping,
auctions, settlement, reservations, ratings, disputes, realtime/group/attachment messaging, and
Wishlist matching remain out of scope. Full trading/marketplace work remains post-alpha.

Approved package order D0, M1, M2, M3, M4, X1, X2, conditional X3a, X3b, I1, C1 and C2 is complete.
C2 passed the bounded local P7 delta and left external infrastructure, a fixed/clean backend image,
real feature-OFF deployment, P7.17, deployed rollback, P7.19/P7.20 and explicit enablement pending.
See
[`PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md`](PREPRODUCTION_C2_ACTIVATION_P7_REVALIDATION.md).

Canonical scope, domain/security invariants, account-erasure policy, 90-day post-resolution
moderation-evidence retention, activation contract, Wishlist deferral, and package definitions are
in
[`PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md`](PREPRODUCTION_MESSAGING_EXCHANGE_EXTENSION.md).

---

# 11. Closed Alpha

Closed Alpha is not merely another implementation phase.

It is the first period where real external collector behaviour becomes a primary source of requirements.

Initial alpha should be deliberately small.

Goals:

- verify onboarding;
- verify collection creation/import;
- verify catalogue usefulness;
- verify privacy expectations;
- verify public profile/social value;
- verify discussion quality;
- verify notifications;
- observe performance;
- observe moderation load;
- collect failure cases.

Do not immediately optimize for growth.

---

# 12. Post-alpha product directions

The following are **future directions**, not commitments to implement before closed alpha.

Their priority should be decided from real usage.

## 12.1 — Trading / Exchange / Marketplace

The bounded pre-production exchange-intent row and messaging context approved in section 10A are
not a trading platform. Everything below remains post-alpha product direction.

Potential future scope:

- public duplicate listings;
- wanted/trade matching;
- offers;
- sale listings;
- transaction workflow;
- reputation;
- dispute handling;
- marketplace moderation.

Do not implement payments merely because listings exist.

Legal/tax/platform obligations must be reviewed before real marketplace operation.

## 12.2 — Billing / SaaS plans

Potential monetization:

- free collection limit;
- paid larger collections;
- media/storage limits;
- advanced exports;
- advanced analytics;
- premium tools.

Pricing should be validated after usage exists.

Do not let billing architecture distort the core product prematurely.

## 12.3 — AI assistance

Potential features:

- photo recognition suggestions;
- OCR of packaging/markings;
- catalogue-match suggestions;
- duplicate detection assistance;
- data-entry suggestions.

AI outputs must be suggestions requiring user confirmation.

Do not silently overwrite collector records.

## 12.4 — PWA / Native mobile

Responsive web remains the primary client until real usage justifies more.

Possible sequence:

1. responsive web;
2. PWA/offline improvements;
3. native/mobile wrapper or dedicated app if justified.

Do not duplicate the product across platforms too early.

The owner approved a local-only Tauri 2 feasibility and macOS/iOS candidate on 2026-10-23. This is
an explicit exception for shared-code validation, not authorization for public native distribution.
The browser PWA remains supported, the native shell reuses the same Angular/local-storage domain,
and iOS acceptance now has target-specific Simulator plus physical iPhone XR evidence. Public
distribution still requires a separately authorized Apple Developer/TestFlight/App Store package;
the current Personal Team build is local development only.

## 12.5 — Broader collector domains

The initial platform is centered on scale models.

Architecture should avoid unnecessary assumptions that make later expansion impossible, but current product design should not become generic to the point of losing scale-model collector usefulness.

Expansion to trains, motorcycles, buses, other transport models, or adjacent collectible categories should be evidence-driven.

---

# 13. Cross-cutting principles

These rules apply to every phase.

## 13.1 — Existing behaviour first

Before implementation:

- read current code;
- read migrations;
- read tests;
- read source-of-truth docs.

Do not assume a roadmap package is missing.

## 13.2 — Privacy by default

Private collector data remains private unless explicitly shared.

Never expose:

- private notes;
- seller information;
- private valuation;
- purchase history;
- private wishlist;
- personal financial totals;

through public/social features without explicit product rules.

## 13.3 — Physical item != catalogue record

This distinction is foundational.

A catalogue record is shared descriptive knowledge.

A `CollectionItem` is a user's physical collectible / ownership episode.

Never collapse them into one entity.

## 13.4 — RU and EN from every package

All new user-facing system UI must support:

- English;
- Russian.

User-entered/imported content is never automatically translated.

Every new route/dialog/action must be checked in both locales.

## 13.5 — Responsive from every package

Desktop and mobile are first-class.

Do not implement a desktop-only feature and postpone mobile indefinitely.

## 13.6 — Accessibility

Maintain:

- semantic navigation;
- keyboard controls;
- visible focus;
- correct labels;
- dialog focus management;
- non-colour-only status indication;
- practical touch targets.

## 13.7 — No unnecessary distributed architecture

Remain a modular monolith until evidence requires otherwise.

Current preferred architecture:

- Angular;
- FastAPI;
- PostgreSQL;
- durable PostgreSQL job queue;
- S3-compatible storage;
- provider-neutral email.

Do not add:

- Kubernetes;
- Redis;
- RabbitMQ;
- microservices;

without a measured need.

## 13.8 — Durable jobs for asynchronous work

Use the existing worker architecture for suitable asynchronous tasks.

Examples:

- email;
- image processing;
- exports;
- notification fan-out;
- maintenance/purge jobs.

Handlers must remain idempotent.

## 13.9 — No destructive test access to manual dev data

Automation must remain isolated from manual development.

Automated tests, E2E, visual review, and synthetic seeding must never reset or mutate the normal manual development DB/media store.

## 13.10 — Data portability

Users should be able to export their personal collection data.

Future social/catalogue features must not make personal collection records hostage to the platform.

## 13.11 — No silent currency conversion

Currencies remain distinct unless explicit FX behaviour is intentionally designed later.

## 13.12 — Incremental moderation

Build moderation proportionate to actual public functionality.

Do not build a giant policy engine before users exist.

But do not launch public UGC without reporting/moderation basics.

---

# 14. Phase execution protocol

For every roadmap package:

1. verify correct repository/worktree;
2. read `AGENTS.md`;
3. read source-of-truth docs;
4. perform reconciliation against current code;
5. identify `COMPLETE / PARTIAL / MISSING / CONFLICT`;
6. implement only real gaps;
7. preserve approved behaviour;
8. update tests;
9. validate EN/RU;
10. validate desktop/mobile;
11. update docs;
12. run regression suite;
13. commit;
14. normal push;
15. verify CI;
16. stop at package boundary.

Never force push.

Do not automatically begin the next package.

---

# 15. Recommended immediate sequence

Current recommended execution order:

```text
Legacy Collection MVP Phases 0–7
        ✅

Pilot 1–3 UX
        ✅

Local DB/E2E/media isolation + Mailpit
        ✅

EN/RU localisation repair
        ✅

Manual real-use pass
        ✅

Actual bugfix package(s), only where justified
        ✅

P2 reconciliation audit
        ✅

P2 Collection Core completion
        ✅

P3.1 Catalogue Foundation
        ✅

P3.2 Catalogue ingestion and staging
        ✅

P3.2c Saratov historical evidence extension
        ✅

P3.3 Matching, suggestions, and discovery
        ↓

P4 Profiles + Privacy
        ↓

P5 Social Layer + Feed
        ↓

P6 Discussions + Notifications + Moderation
        ↓

P7 Production Hardening
        ↓

Pre-production Messaging & Exchange Fund extension
        ↓

Bounded P7 delta revalidation
        ↓

INFRA-1 / INFRA-2 production foundations
        ✅

PRE-COMMUNITY GATE
        ↓

Community Network
        ↓

First-run onboarding / import UX
        ✅
        ↓

Remaining production / security gates
        ↓

Closed Alpha
        ↓

Roadmap reprioritization from real user evidence
```

The accepted forward sequence is therefore:

```text
PRE-COMMUNITY GATE
→ COMMUNITY NETWORK
→ FIRST-RUN ONBOARDING / IMPORT UX
→ remaining production/security gates
→ CLOSED ALPHA
```

Community precedes the final first-run experience so onboarding can introduce Collection,
Catalogue, Community and Exchange as one coherent product. The domain boundary and implementation
constraints for Community are authoritative in
[`PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md`](PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md).

COMMUNITY-1 is complete. It established the independently gated Post aggregate, private validated
Post media, public/follower audiences, typed-FK CatalogueItem/CollectionItem/Collection links,
set-wise neutral resolvers, author chronology, and the `/community` compose/detail foundation.
There is no global/For You feed and legacy `SocialActivity` Feed remains unchanged. See
[`COMMUNITY_NETWORK.md`](COMMUNITY_NETWORK.md).

COMMUNITY-2 is complete. It adds one positive Post reaction, one-level Post discussion, private
saves, typed Post/comment reports, 90-day bounded evidence, moderator removal/dismissal, block and
abuse enforcement, safe comment/reply notifications, Account Data Export 1.1 and erasure
integration. Counts/viewer state are set-wise and never rank content. Community remains OFF in
production. COMMUNITY-3+ retains global/following retrieval, Interest Graph, impressions, ranking,
quality/trust reach controls and onboarding; none began in COMMUNITY-2.

COMMUNITY-3 is complete. It adds deterministic keyset `Latest` and `Following` Community sources,
set-wise fully hydrated Post cards, viewer-authorized Public Profile Posts, immediate
follow/unfollow and block/audience transitions, notification discussion deep links, and a clear
legacy `SocialActivity` Feed coexistence/deprecation boundary. No schema migration, ranking,
Interest Graph, impressions, cache, or recommendation infrastructure was introduced. Community
and Messaging/Exchange remain OFF in production. The shared projection/card seam is the boundary
used by COMMUNITY-4 for ranked retrieval without a presentation redesign.

COMMUNITY-4 is complete. It adds the neutral InterestTerm boundary, versioned scale-model domain
extractor, source-attributed private user interests, Collection-backed cold start, bounded
affinity/social/recent candidates, deterministic `ForYouRankerV1`, signed ranked pagination, and a
default `For You / Для вас` Community tab while retaining Following and Latest. Account Data Export
1.2 contains bounded recommendation-profile provenance without internal weights; account erasure
cascades derived signals. Community and Messaging/Exchange remain OFF in production. COMMUNITY-5+
retains accurate rendered impressions, negative feedback, diversity/exploration, learned ranking,
and deeper trust/reach work. See
[`COMMUNITY_RECOMMENDATION_V1.md`](COMMUNITY_RECOMMENDATION_V1.md).

COMMUNITY-5 is complete. It adds signed viewer-bound rendered-impression acknowledgement,
90-day bounded telemetry retention, reversible Post and author recommendation preferences,
seven-day repeat suppression, bounded negative-term and author fatigue, domain-neutral
author/topic diversity, deterministic seeded exploration, `ForYouRankerV2`, V2 cursors, Account
Data Export 1.3, and private erasure-safe operator summaries. Community and Messaging/Exchange
remain OFF in production. Learned ranking, embeddings, semantic NLP, trending, fine-grained dwell,
groups, AI moderation, and onboarding remain deferred. See
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md).

COMMUNITY-6 is complete. It establishes a platform-wide semantic Light/Dark token layer, a
flash-free local `System | Light | Dark` preference, theme-aware native controls and browser chrome,
responsive shell/account controls, a full hard-coded-colour reconciliation, and a dual-theme
visual pass across existing product surfaces without changing product behavior. The operator
monochrome archive was checksum-audited: two distinct full dark compositions were preserved as
canonical source artwork, four exact duplicates were not re-added, three redundant boxed
wordmarks were deferred, and no unused runtime or raster assets were introduced. Community and
Messaging/Exchange remain OFF in production. Onboarding remains deferred. See
[`DARK_MODE_AND_THEME_SYSTEM.md`](DARK_MODE_AND_THEME_SYSTEM.md).

COMMUNITY-7 is complete. It adds centralized deterministic abuse evaluation, privacy-conscious
ephemeral content fingerprints, conservative automated review provenance, deletion-loop evidence,
a moderator-visible user-versus-system source, final privacy/export/erasure reconciliation, and a
Chromium/Firefox/WebKit plus Android/iPhone-class acceptance matrix. Review content is not
quarantined or reach-reduced; automation cannot sanction accounts. Both product feature gates
remain OFF, no production deployment occurred, and onboarding remains the next package. See
[`COMMUNITY_ACCEPTANCE.md`](COMMUNITY_ACCEPTANCE.md).

RELEASE-CLOSURE-1 has completed its repository implementation and exact-image gate. The accepted
linux/amd64 backend/worker and edge artifacts are published by immutable GHCR digest and scan at
0 Critical / 0 High without excluding base findings. Journal-first permanent erasure, the dedicated
immutable Cloud.ru journal contract, fail-closed restore quarantine, authoritative replay and
explicit quarantine release are implemented. The 2026-10-10 live synthetic journal-backed
erase/old-backup-restore/replay drill produced verified root-only evidence and closed both mandatory
RELEASE-CLOSURE-1 gates. P7.17, the real P7.18 rehearsal, P7.19 and P7.20 remain open. See
[`RELEASE_SECURITY_GATES.md`](RELEASE_SECURITY_GATES.md) and
[`ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md`](ERASURE_JOURNAL_AND_PRIVACY_RESTORE.md).

---

# 16. Explicit non-goals before Closed Alpha

Unless a later reviewed decision changes this roadmap, do not prioritize before Closed Alpha:

- real-money payment processing;
- complex marketplace transactions;
- native mobile application, except the owner-authorized 2026-10-23 local Tauri shared-code
  feasibility candidate; public distribution remains a non-goal before a separate decision;
- opaque recommendation algorithms;
- ad platform;
- advanced gamification;
- microservice decomposition;
- Kubernetes;
- generalized support for every collectible category;
- AI auto-editing without confirmation.

---

# 17. Definition of success for the Master Roadmap

The Master Roadmap has succeeded when the project reaches Closed Alpha with:

- a strong private collection core;
- optional shared catalogue linkage;
- safe public profiles and sharing;
- a useful social feed;
- discussions;
- notifications;
- moderation;
- reliable EN/RU UX;
- responsive desktop/mobile;
- production-grade privacy and security;
- repeatable deployment;
- off-host backups and tested restore;
- observable worker/infrastructure health;
- enough real users to determine the next product direction from evidence rather than speculation.

At that point, the roadmap should be reviewed and rewritten from actual alpha usage rather than extended mechanically.
