# Pre-Community Domain-Neutrality Audit

**Project:** OMA VERSTAS

**Status:** Accepted architecture gate for the Community Network package

**Audit date:** 2026-10-09

**Repository baseline:** `b6539a1365b2c79c4f52b9ef6dc65f8acbb3d1e6`

**Database baseline after reconciliation:** Alembic `20261006_0046`

## 1. Decision summary

Community Network may start after architectural review of this document. It does **not** require a
Catalogue rewrite or a pre-Community code migration. The required foundation is a contract:

- Community owns neutral `Post`, feed, impression, feedback, reach and moderation concepts.
- Domain modules own collectible-specific records, public projections and affinity extraction.
- Posts link to public objects through a strongly constrained typed link table and resolver
  boundary. Community must not add `catalogue_car_id`, `vehicle_model_id` or equivalent fields.
- Ranking consumes normalized candidates and affinity terms. It must not inspect vehicle,
  manufacturer or scale-model fields directly.
- The current Catalogue, illustration factory, matching, import/export and Collection Item fields
  remain the supported scale-model/vehicle domain. They are not the template for platform-level
  Community schemas.
- Existing P5 feed/activity, Saved and item-comment tables are bounded legacy product slices. They
  may coexist during migration, but must not be stretched into the new Post aggregate.

The result is **documentation/contracts only**. No foundational code refactor is necessary before
Community because the new boundary can be introduced alongside the existing slices without data
loss, API breakage or speculative generalization.

## 2. Local schema reconciliation evidence

The development database used by the repository was identified as database `smc_local`, user
`smc_local`, in container `scale-model-collection-postgres-1` and Docker volume
`scale-model-collection_postgres-data`. It was treated as non-disposable.

Before migration:

- Alembic revision: `20261004_0041`;
- database size: `50,026,175` bytes;
- non-self active database sessions: `0`;
- core counts: 3 users, 5 collections, 162 collection items, 1,042 Catalogue items, 1,271
  Catalogue media, 3,393 Catalogue derivatives, 1,042 illustration plans, 1,347 illustration
  attempts, 934 illustration jobs, 1,412 background jobs, 9 private media and 27 private-media
  derivatives.

The safety checkpoint is:

`/Users/olegshaltaev/Backups/oma-verstas/pre-community-db/20261009T181218Z`

Its custom-format dump is `smc-local-0041.dump` (5,455,678 bytes), with SHA-256:

`f6eb4266ca152a7725d1abcccf01b55248435083909445a87ff00f19b9652c30`

The dump was listed with `pg_restore` and restored into an independent disposable PostgreSQL 18.6
instance with no published ports. The restored revision was `0041`; every pre-existing table count
matched the source. The disposable restore was then removed.

Migrations `0042` through `0046` were inspected as one linear chain. They add Messaging, abuse and
moderation, Exchange, contextual Exchange messaging and account-erasure/export integrity. The
only changed deletion semantics are explicit privacy/erasure relationships in `0046`; none of the
migrations reads, writes, renames or deletes object-storage keys. A duplicate 4.5 GB object snapshot
was therefore neither necessary nor created. The existing verified full-corpus checkpoint and
off-host backup remain untouched.

The normal project Alembic runner migrated the live local database from `0041` to `0046`. Afterward:

- database size was `50,403,007` bytes;
- every pre-existing table count matched its pre-migration value;
- the new Messaging/Exchange tables existed with zero rows;
- all 1,110 PostgreSQL constraints were validated;
- `alembic current`, the sole `alembic heads` result and repository head all resolved to
  `20261006_0046`;
- `alembic check` reported no new upgrade operations;
- a second `upgrade head` was a no-op;
- backend and worker returned healthy, `/health/ready` returned `ready`, and runtime capabilities
  returned `messaging_exchange_enabled: false`.

## 3. Current architecture

OMA VERSTAS is a modular monolith: FastAPI and SQLAlchemy/PostgreSQL provide the backend, Angular
provides the client, a PostgreSQL-backed durable worker runs asynchronous work and S3-compatible
storage holds private and Catalogue media. The current public/social layer is a bounded set of
features built around public collections and physical items rather than a general Post system.

The important existing separation is sound:

- `CatalogueItem` is shared descriptive knowledge (`models.py:1009`).
- `CollectionItem` is a collector's physical object/ownership episode (`models.py:1820`).
- public projections re-check current privacy and lifecycle state.
- private `Media` and public approved `CatalogueMedia` remain distinct (`models.py:2887`,
  `models.py:3817`).
- Exchange is stored intent on a physical item and current public eligibility is projected by the
  server (`models.py:1950`, `public_exchange.py:67-115`).
- Direct-message Exchange context dynamically reuses that safe projection and resolves references
  set-wise (`message_exchange_context.py:73-98`).

The current feed is chronological followed-profile activity, not the planned For You system
(`feed.py:20-47`). It should be regarded as an existing product slice and migration source, not the
domain model for Community Posts.

## 4. Classification

### 4.1 Platform-neutral core

These concepts are neutral or can remain neutral without changing their present semantics:

- identity, sessions and audit: `User`, `Session`, `AuditEvent` (`models.py:351`, `4060`, `4172`);
- public identity and social graph: `PublicProfile`, `PublicProfileFollow`, `UserBlock`
  (`models.py:393`, `433`, `473`);
- one-to-one messaging and report retention: `DirectConversation`, `DirectMessage`,
  `DirectMessageReport` (`models.py:504`, `603`, `666`);
- the container/ownership concepts `Collection` and the lifecycle portion of `CollectionItem`
  (`models.py:843`, `1820-1926`);
- collection-defined categories and typed custom characteristics (`models.py:886-931`);
- generic media processing, derivatives, jobs and object storage (`models.py:3817-3914`,
  `storage.py`);
- block/report/moderator capabilities and neutral abuse controls;
- Exchange mechanics as an optional state attached to an owned physical item
  (`models.py:1950-1974`), although its current safe projection is Catalogue-domain-specific;
- future Post, Impression, FeedFeedback, InterestTerm, UserInterest, ContentInterest and reach
  controls, provided they follow sections 8-10.

`PublicProfile.interests_json` (`models.py:426`) is user-authored profile copy, not the future
Interest Graph. It must not be silently repurposed as ranking state.

### 4.2 Scale-model domain

These are legitimate current-domain concepts and should remain strongly typed:

- model manufacturer, brand, series, article/issue number, release, scale and colour
  (`models.py:934-1087`);
- acquisition, packaging, condition, duplicate holding role, valuation and physical-model history;
- Wishlist fields for manufacturer, model, series and scale;
- Catalogue matching and duplicate review;
- Catalogue contribution/provenance/source records;
- approved Catalogue images and their review workflow;
- the readable/portable collection formats. The export identifies itself as
  `scale-model-collection-portable-data` and emits scale-model fields
  (`portable_export.py:188-201`, `457`, `725-795`);
- current `/catalogue`, `/collections`, `/items`, `/wishlist` and `/transfers` feature routes
  (`frontend/src/app/app.routes.ts:102-152`).

These fields are not flaws. They describe the supported product and retain SQL constraints,
searchability, provenance and export fidelity. They must not be converted to EAV or arbitrary JSON
for hypothetical future categories.

### 4.3 Vehicle-specific domain

The following are specifically transport/vehicle concepts and must stay behind the current domain
boundary:

- `CollectionItem.vehicle_type`, `prototype_brand` and `prototype_model`
  (`models.py:1927-1929`);
- Catalogue `prototype_model` and vehicle-oriented matching signals (`models.py:1076`,
  `catalogue_matching.py:239-345`);
- illustration granularity `exact_modification`, `base_vehicle`, `vehicle_family` and the
  real-vehicle illustration job (`models.py:272-280`, `3101-3162`);
- illustration planning/generation vocabulary such as vehicle key, body type, modification and
  production years (`catalogue_illustration_factory.py` and
  `catalogue_illustration_revision.py`);
- related frontend DTO fields and filters (`frontend/src/app/core/collection.service.ts:74-104`,
  `frontend/src/app/core/catalogue.service.ts:30-60`).

This specificity is correct for the existing vehicle Catalogue. It becomes a defect only if a
platform Community table, ranking service, moderation target or generic Post DTO depends on it.

## 5. Coupling findings and severity

### BLOCKER before Community implementation

The following are contract blockers, not requests for a pre-emptive Catalogue rewrite:

1. **Posts need an approved neutral link contract.** A Post must not gain direct car/manufacturer
   fields or a single `catalogue_item_id`. Section 8 is the required contract.
2. **Community needs neutral content and moderation identifiers.** Post reports, impressions,
   feedback, reach controls and saves must address a Community content ID, while linked-object
   resolution stays behind an authorized projector. The existing item-comment moderation query is
   concretely joined to `PublicItemComment` and `CollectionItem`
   (`moderation_queue.py:120-162`) and is not reusable as a universal target.
3. **The For You pipeline must consume normalized signals.** Candidate ranking must not import
   `CatalogueItem`, vehicle fields or manufacturer logic. Sections 9-10 define the boundary.

These blockers are resolved at design level by this document. The next package must implement the
contracts as written or return for architectural review. There is no unresolved prerequisite that
requires a pre-Community code commit.

### SHOULD FIX in the Community package before its public surface ships

- Introduce a new `Post` aggregate rather than renaming or adding variants to `SocialActivity`.
  `SocialActivity` currently has a three-value type and mutually exclusive concrete FKs
  (`models.py:2525-2609`). It may remain as legacy publication activity or become one candidate
  source through an adapter.
- Give Post reactions, comments, reports, impressions and saves direct FKs to Post (or Post-owned
  child records). Do not overload the existing activity-like, item-comment and
  `SavedPublicContent` shapes. Current Saved accepts only Collection/Item
  (`models.py:2650-2700`; `saved-content.service.ts:8-43`).
- Define a resolver registry in application code for linked-object eligibility, safe projection,
  moderation evidence and ranking enrichment. Registration is code/configuration, not a universal
  database object registry.
- Add neutral API DTO names from day one: `post_id`, `linked_objects`, `candidate_id`,
  `content_id`, `interest_terms`, `feedback_kind`. Do not copy the current feed literals from
  `api/feed.py:52-78` into new foundational DTOs.
- Record impression/feedback provenance and model/ranker version internally, without displaying
  scores or recommendation reasons as numeric user-facing claims.

### SAFE TO DEFER

- renaming `CatalogueItem`, Catalogue routes or the existing scale-model fields;
- splitting one universal Catalogue into multiple category catalogues before a second domain is
  approved;
- changing vehicle illustration schemas, prompts or storage prefixes;
- generalizing current import, export, matching, Wishlist, Exchange or analytics;
- migrating legacy `SocialActivity`, Saved Collection/Item rows or public-item comments to Post;
- replacing `PublicProfile.interests_json`;
- a database-backed category/plugin registry;
- ML embeddings, vector search, collaborative filtering or model serving;
- non-vehicle domain schemas, UI and sample data.

## 6. Detailed coupling audit

### Backend schema and services

Strong foreign keys and checks are consistently used and should be preserved. The present public
activity table deliberately encodes Collection, Collection Item and Catalogue Contribution with
nullable typed FKs (`models.py:2525-2609`). Saved content similarly encodes Collection/Item
(`models.py:2650-2700`). These are safe for their current scopes but would grow an unbounded column
matrix if reused for every future Post link type.

Notifications currently originate from public-item discussions and carry item/comment FKs
(`models.py:2304-2378`). The delivery/preference mechanism is reusable; Community should add neutral
Post event types and Post references rather than manufacturing a `CollectionItem` context.

Direct Messaging is neutral at the conversation/message level. Its only context kind is the
intentionally bounded `exchange_offer` (`models.py:614-663`). That is not a generic attachment
system and must not be expanded with arbitrary JSON. A future Post share, if approved, should use a
separately typed context migration.

Exchange public projections join the current scale-model Catalogue and approved Catalogue media.
That is valid domain behavior, not platform ranking input (`public_exchange.py:67-115`).

### APIs and frontend

Top-level routes are feature-oriented, not branded as automotive. The shell already separates
Collection, Catalogue, Community and Manage groups (`frontend/src/app/app.html:7-164`). OMA VERSTAS
is neutral. `/catalogue` remains an accurate current-domain route.

The existing feed transport is coupled to the bounded activity domain: its subject kind is
`collection | item | catalogue_contribution` and its save target is `collection | item`
(`api/feed.py:52-78`; `frontend/src/app/core/feed.service.ts:8-34`). The Community APIs must be new
neutral Post DTOs rather than a fourth/fifth literal appended indefinitely.

Current Collection and Catalogue DTOs expose vehicle and scale fields. They belong to their feature
services and are not shared shell/auth/profile types. No mass frontend rename is warranted.

### Search, filtering, import and export

Current Catalogue matching uses manufacturer, prototype, article, series and scale. Personal item
search exposes manufacturer/model/scale/vehicle filters. Current XLSX import and exports map the
same scale-model vocabulary. These are domain adapters. Community search must accept neutral
content/profile/topic queries and delegate linked-object search to registered domain providers.

Account Data Export may continue to export domain-specific records under their true names. A future
Community export should preserve Post text, links, feedback and interest-source semantics while
re-projecting or marking linked objects unavailable; it must not embed private/stale linked-object
snapshots.

### Media, provenance and storage

Private physical-item media uses owner/item paths such as `originals/{owner}/{media}/original` and
`derivatives/{owner}/{media}/...` (`jobs.py:696-698`). Catalogue media and factory candidates use
explicit domain namespaces (`catalogue-media/...` at `catalogue_media.py:156-160` and
`catalogue-illustration/candidates/...` at `catalogue_illustration_factory.py:1153`). These prefixes
are correct and need no migration.

Post media must receive its own namespace and lifecycle, for example `community/posts/...`; it must
not masquerade as Catalogue evidence or private CollectionItem media. A linked Post references a
safe projection—it does not copy a private original, Catalogue provenance row or mutable signed
URL.

## 7. Future Community pressure points

| Future concept | Neutral invariant | Domain adapter responsibility |
| --- | --- | --- |
| `Post` | author, body, publication/reach/moderation state | none |
| `PostAttachment` | Post-owned media identity and lifecycle | optional media classification only |
| `PostLinkedObject` | typed link, order/role, current availability | safe projection and authorization |
| `FeedCandidate` | content ID, author, time, quality/safety features | domain affinity terms and object quality |
| `Impression` | viewer, candidate, surface, position, time/version | none |
| `UserInterest` | normalized term, source, strength/time | extraction from domain behavior |
| `ContentInterest` | normalized terms attached to content | extraction from Post text and linked objects |
| internal affinity | opaque feature map/vector | domain-specific feature production |
| topic/category affinity | registered namespace + stable term | labels and hierarchy for a domain |
| moderation target | Community content ID and evidence policy | detail-safe linked-object evidence |
| Saved Post | direct FK to Post with current availability | linked objects remain projections |

## 8. Community Post/object linking contract

### Alternatives considered

**A — nullable FKs on Post:** strong integrity but only one link of each type, poor ordering and a
growing Post row. Rejected.

**B — unconstrained `(type, id)` reference:** compact and extensible but loses database FK
integrity, cascade semantics and reliable privacy cleanup. Rejected.

**C — universal object registry:** can preserve a central FK, but introduces a second identity and
lifecycle system for every domain object before multiple domains exist. Rejected for now.

**D — hybrid typed link table plus resolver interface:** recommended.

### Recommended shape

Create a neutral `posts` table and a `post_linked_objects` child table. The child owns:

- `id`, `post_id`, stable `position`, and a small platform link role such as `subject` or
  `reference`;
- constrained `link_kind`;
- one nullable, strongly typed FK for each **approved current** link target;
- a CHECK requiring exactly one target FK and agreement with `link_kind`;
- uniqueness/order constraints appropriate to one Post.

Initial approved target columns should be limited to `catalogue_item_id`, `collection_item_id` and
`collection_id`. `exchange_offer_id` should be added only if Community product design includes a
durable Exchange reference: offers are ephemeral and privacy-sensitive. If added, use `ON DELETE
SET NULL`, preserve `link_kind`, and render a neutral unavailable link—matching the proven Direct
Message context pattern. Do not infer or copy the underlying item.

Deletion behavior:

- Post deletion cascades to links.
- Deleting a linked public resource must never delete the Post.
- A target that can be physically deleted uses `SET NULL` while retaining the constrained kind and
  becomes unavailable.
- A target that uses tombstones/merges may retain its FK and canonicalize in the domain resolver.
- Projectors re-authorize visibility on every read; a non-public target yields only `unavailable`.

Application resolvers are registered by `link_kind` and implement four bounded operations:

```text
validate_link(actor, target_id) -> AcceptedLink | neutral rejection
project_link(viewer, target_ids[]) -> map[target_id, SafeProjection | unavailable]
moderation_evidence(target_ids[]) -> bounded public evidence | unavailable
affinity_terms(target_ids[]) -> normalized InterestSignal[]
```

Resolution is set-wise by kind to avoid N+1 queries. The API exposes `kind`, `state` and a
kind-specific safe projection; it never exposes raw owner IDs, private Collection membership,
storage keys or eligibility reason codes.

Adding the first future domain means adding its domain table, one typed FK/migration to the link
table, and one resolver registration. This is intentional migration work that retains relational
integrity; it is preferable to an opaque reference that accepts nonexistent or unauthorized data.

## 9. Interest Graph contract

Use neutral taxonomy identity with domain-owned extraction:

```text
InterestTerm
  id
  namespace       # e.g. platform, scale-model, vehicle, railway, coin
  kind            # bounded inside its namespace, not one global enum
  stable_key
  parent_term_id? # optional hierarchy
  lifecycle/status

InterestSignal
  term_id (or registered namespace/kind/key before resolution)
  strength
  polarity        # positive/negative
  source_kind
  occurred_at
  confidence
```

`(namespace, kind, stable_key)` is unique. Localized labels and domain metadata belong to the
taxonomy/domain projection, not ranking keys. Do not place heterogeneous value payloads into one
EAV table and do not define one enum containing every possible collectible attribute.

Domain extractors live beside the domain they understand. The current vehicle/scale-model adapter
may emit terms for scale, model manufacturer, series, vehicle marque/model, era and category. A
railway adapter may emit maker/operator/traction/class; a coin adapter country/denomination/era.
Platform extractors emit profile follows, author affinity and generic Post/topic interactions.

Platform ingestion attributes signals to explicit sources: owned collection, Catalogue browse,
Saved object/Post, follow, Post interaction, search and explicit negative feedback. Aggregation may
later build `UserInterest` and `ContentInterest`; raw source events remain auditable and expiry or
down-weighting remains possible. No ML dependency is required for the first implementation.

## 10. Recommendation pipeline boundary

Domain sources produce normalized, versioned candidate enrichment. Platform Community owns the
pipeline:

```text
candidate retrieval
  -> context and feature enrichment
  -> eligibility and safety
  -> personalized ranking
  -> quality and trust
  -> diversity and exploration
  -> final feed
  -> impressions and explicit feedback
```

Minimum internal shapes:

```text
Candidate {
  content_id, author_profile_id, published_at, source,
  interest_terms[], domain_features{}, quality_features{}
}

ViewerContext {
  viewer_id, followed_profile_ids[], interest_signals[],
  recent_impressions[], negative_feedback[]
}

RankDecision {
  content_id, ranker_version, retrieval_sources[],
  internal_feature_contributions{}, eligibility_decision
}
```

`domain_features` uses a namespaced adapter contract and remains internal. The generic ranker must
not branch on `car`, `vehicle`, `manufacturer` or `scale`. Domain modules may translate their facts
into stable affinity terms and bounded features. Safety and current-visibility filtering always
precede delivery and are rechecked independently of relevance.

Scores and feature contributions are operational evidence, not user-facing explanations. The UI
must not display invented percentages, point totals or recommendation scores. Product success is
collector value—saves, meaningful object opens, constructive participation and discovery—not raw
engagement or outrage.

## 11. Future-category expansion

The stable platform core is User/Profile/Follow/Block, Collection ownership/lifecycle, Post and Post
media, Post social actions, Messaging, moderation, interest-signal transport, recommendation,
impressions/feedback, jobs and storage.

The current scale-model/vehicle module owns its Catalogue, matching, provenance, illustration,
Exchange projection, import/export fields and search filters. It should not be renamed merely
because other model types may arrive.

Category discovery starts as a code-level registry of installed domain adapters. A registration
declares a stable domain key, supported linked-object kinds, safe projector, interest extractor and
search/enrichment provider. Do not build a user-editable plugin marketplace or database schema
language now.

When the first non-car scale-model category arrives:

1. decide from real fields whether it can share the scale-model Catalogue core;
2. add a strongly typed subtype/domain table for genuinely category-specific facts;
3. register its projector/search/interest adapter;
4. add only the required typed Post-link target and migration;
5. leave Post, follow, impressions, moderation and ranking orchestration unchanged.

When the first non-scale-model domain arrives, it may have a separate Catalogue module and tables.
Collections can expose multiple domain-backed item types only after ownership/export/privacy rules
are designed. Community does not wait for or dictate that schema.

## 12. Brand and terminology

`OMA VERSTAS` is domain-neutral and remains the product brand. The Russian descriptor
«Коллекции масштабных моделей» and current Collection/Catalogue labels accurately describe the
shipping product and are not renamed during this gate.

Acceptable specialization includes model manufacturer, scale, prototype, vehicle illustration and
Catalogue filters inside Collection/Catalogue/import/export surfaces. Problematic lock-in would be
platform terms such as “car post”, “vehicle feed candidate”, “car interest graph” or
`post.catalogue_car_id`; no such Community schema should be introduced.

No current user-facing copy required a trivial correction. Repositioning OMA VERSTAS as a platform
for all collections before those domains exist would be misleading.

## 13. Rejected over-generalization

The following are explicitly rejected:

- EAV conversion of Catalogue or CollectionItem;
- arbitrary JSON replacing constrained current fields;
- generic polymorphic `(type, id)` links without FKs;
- a universal object registry before a second domain demonstrates the need;
- mass renames from vehicle/model to collectible;
- a single global enum for all interest dimensions;
- speculative schemas for trains, aircraft, coins or stamps;
- exposing ranking scores or opaque “match percentages”;
- copying mutable/private object snapshots into Post links;
- using Post as Exchange transaction, order or negotiation state;
- microservices, Redis, a vector database or ML serving without measured need.

## 14. Exact pre-Community changes and deferrals

No repository runtime change is required in this gate. The Community implementation package must,
before exposing Posts:

1. implement the neutral Post and typed-link aggregate from section 8;
2. implement safe set-wise link resolvers and current-state authorization;
3. give Post comments/reactions/saves/reports/impressions direct Post identity;
4. implement neutral candidate/signal interfaces from sections 9-10;
5. keep Community DTOs free of vehicle-only fields;
6. cover erasure, moderation tombstones, unavailable links and account export;
7. preserve EN/RU, responsive and accessibility requirements.

All items in `SAFE TO DEFER` remain explicitly deferred. No migration of legacy activities, Saved
rows or comments is required unless the Community product specification chooses to show them as
Posts; that decision must include a lossless compatibility plan.

## 15. Community implementation constraints

- Inspect this document and the implemented privacy/projector code before schema design.
- Preserve `CatalogueItem != CollectionItem != Post`.
- A Post is public UGC; drafts/private audiences require an explicit later contract.
- Linking never grants visibility and never republishes private media.
- Link validation on write does not replace authorization on read.
- Resolvers fail closed and return one neutral unavailable state.
- Query linked objects set-wise by kind; no per-Post/per-link N+1.
- Moderation tombstones and erased identities are detail-free.
- Reports retain only approved bounded evidence and honor existing retention/hold semantics.
- Saved Post uses a Post FK; it does not add Post to the legacy Collection/Item XOR table.
- Impression and feedback events are append-only/auditable, bounded and privacy-aware.
- Internal affinity/ranking values never become public UI scores.
- Recommendation optimizes collector value and applies eligibility/safety before ranking delivery.
- Messaging/Exchange stays behind `SMC_MESSAGING_EXCHANGE_ENABLED=false` until its separate
  production gate is approved.
- Do not begin First-Run Onboarding until Community is complete enough to be introduced coherently
  with Collection, Catalogue and Exchange.

## 16. Readiness verdict

The local schema is reconciled and recoverable. The architecture has a sufficient platform-neutral
core. Its existing scale-model and vehicle specificity is localized enough that Community can be
implemented without a major Catalogue rewrite, provided the Post linking, moderation and
recommendation boundaries above are treated as mandatory.

**Verdict: READY FOR COMMUNITY NETWORK ARCHITECTURAL REVIEW AND IMPLEMENTATION; Community itself
was not started by this gate.**
