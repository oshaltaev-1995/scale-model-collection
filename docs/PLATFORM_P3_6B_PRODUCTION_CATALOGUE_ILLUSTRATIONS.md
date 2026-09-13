# Platform P3.6B — Production Catalogue Illustration Factory

## Status and reason for insertion

P3.6B is an owner-approved production package between the closed P3.6A-R1 revision and P3.7.
It integrates the proven illustration evidence with P3.6 shared media; it does not reopen P3.6 or
start P3.7. The implementation and first bulk run are complete, but closure remains blocked on
human moderation: the development environment has no Catalogue reviewer and automatic approval is
forbidden. The roadmap therefore remains open at P3.6B.

> A generated Catalogue illustration represents the real vehicle prototype or an explicitly
> labelled base/family fallback. It is not a photograph of a specific scale model release and must
> never be presented as one.

> A user's private CollectionItem photos remain separate personal media and are never
> auto-published or replaced by prototype illustrations.

> A lawfully licensed reference is not automatically a generation-quality reference. Rights
> validation and visual-reference QA are separate gates.

## Production design

P3.6 remains the publication authority. P3.6B adds a narrow illustration-work graph, not a broad
vehicle Prototype graph:

- `CatalogueIllustrationJob` is one curated, reusable real-vehicle target and retains identity,
  exact/base/family granularity, search diagnostics, generation packet, batch QA, state, and review;
- `CatalogueIllustrationItemPlan` maps each active Catalogue release to that target or records an
  explicit unresolved reason without merging CatalogueItems;
- `CatalogueIllustrationReference` retains the verified page/file URLs, creator, licence,
  attribution, retrieval time, checksum, dimensions, reference granularity, selection decision,
  and visual QA; third-party reference bytes are not application data;
- `CatalogueIllustrationAttempt` retains each of at most three generated attempts, its provider,
  model, template, correction request, candidate object/checksum, structured QA, and optional
  moderated `CatalogueMedia` candidate;
- `CatalogueMedia.content_kind` distinguishes `photograph` from `prototype_illustration`, while
  `prototype_granularity` durably retains `exact_modification`, `base_vehicle`, or
  `vehicle_family`.

The source-controlled `reference/catalogue/illustration-factory-v1.json` is the reviewed planning
authority. `reference/catalogue/illustration-production-evidence-v1.json` is the compact sanitized
closed-run evidence needed for deployment. Deterministic UUIDs, object keys, job idempotency keys,
and uniqueness constraints make plan and import replay safe. `smc-illustration-factory` exposes
preview/apply planning, R1 evidence import, processing-state reconciliation, aggregate metrics,
sanitized evidence export, and an ignored operator review bundle.

## Identity, grouping, and backfill boundary

The planner uses exact reviewed match rules. One prototype illustration may cover several distinct
Catalogue releases, but it never merges those releases or upgrades fallback granularity. Ambiguous
or unknown names remain `identity_review_required`; fuzzy similarity does not create generation
work. Approved direct primary Catalogue media outranks a reusable prototype fallback.

The first development run scanned 990 active CatalogueItems. The accepted 30-target experiment
mapped 79 releases to 28 prototype targets; `vaz-2110` and `zil-115` had no matching current
Catalogue release. The remaining 911 rows were checkpointed as requiring identity curation. This is
not a claim that lawful references do not exist; it prevents an unstructured release name from
silently becoming an exact vehicle identity.

The 28 mapped targets retained 437 primary-verified Commons candidates, 220 bounded reference-QA
records, and 28 selected references (25 CC BY and three CC0). Thirty-five retained generation
attempts produced 28 final QA passes; 24 passed on the first attempt, seven were correction retries,
and the closed V2 batch-consistency score is 95/100. Target granularity is 22 exact, three base, and
three family. The accepted candidates were copied through real object storage into P3.6 quarantine,
processed into 84 derivatives, and left pending review. No candidate was auto-published.

## Discovery, rights, generation, and QA

The production search plan preserves Wikidata identity, canonical and alternate names, Commons
category, and bounded Commons/Openverse diagnostics from P3.6A-R1. New target curation must follow
Wikidata identity → deep Commons discovery and primary file-page verification → bounded Openverse
supplement only where useful. Rate limits, search exhaustion, rights rejection, image-quality
rejection, and identity ambiguity remain distinct outcomes.

Generation-eligible reference rights are only Public Domain, CC0, and CC BY, preferred in that
order. CC BY requires creator, source page, licence name/identifier/URL, and attribution text.
BY-SA, NC, ND, unknown, missing, or contradictory rights remain ineligible. Reference metadata is
escaped data; leaked Commons template styling is stripped before persistence. Attribution is
retained for legal/operator inspection without asserting that this engineering policy is final
legal advice or that every generated display has settled attribution requirements.

The versioned production packet remains `COLLECTOR_CATALOGUE_ILLUSTRATION_V2`: a complete real
vehicle, consistent front-left three-quarter museum-catalogue composition, ivory background,
restrained lighting/shadow, plausible factory colour, and no scenery, people, packaging, toy
styling, invented geometry, registration text, watermark, or random lettering. Candidate QA
retains identity, body geometry, factory details, text/artifact, composition, and template scores.
The retry ceiling is one initial attempt plus two evidence-directed corrections.

The web application does not carry generation-provider credentials. Provider calls and live source
discovery remain explicit operator actions using the reviewed P3.6A/R1 tooling; accepted outputs
enter production only through the deterministic import and P3.6 worker. `retry_queued`, identity
review, and reference review are durable hand-off states rather than fabricated success.

## Moderation, publication, and projections

The existing reviewer authorization, Origin/CSRF protection, row locks, review fingerprint, reason,
and audit event remain authoritative. Reviewer cards add prototype target(s), granularity, selected
sources/licences, reference QA, attempt history, candidate QA, warnings, and bounded alternative
actions. Approve publishes through P3.6 and marks every mapped plan covered; reject, regenerate,
identity review, reference review, and leave missing keep explicit durable states. A processing
reconciliation command repairs state after a worker/deployment interruption without duplicating
media.

Only approved media appears in normal projections. An approved explicitly primary Catalogue image
remains strongest. Otherwise an approved published prototype illustration may provide the
deterministic Catalogue thumbnail/gallery fallback for all mapped Items, retaining its fallback
label. Search, matching, and linked Item detail call it **Prototype illustration** / **Иллюстрация
прототипа** or **Catalogue illustration** / **Каталожная иллюстрация**. A physical Item's private
primary photo remains the personal visual; Catalogue fallback is separate and labelled, and is
never inserted into `Media`.

P3.5 merge preview includes illustration plans. A merge is blocked if the two records map to
different prototype jobs; a compatible plan is moved/consolidated with its original-item evidence.
Media rights and moderation history continue to follow the existing P3.6 merge rules.

## Storage and security

Generated attempts use deterministic `catalogue-illustration/candidates/...` object keys. Selected
candidates separately enter P3.6 `catalogue-media/quarantine/...`; the worker performs full decode,
MIME, byte, pixel, dimension, animation, and checksum validation before creating metadata-free
derivatives. Originals remain protected and signed URLs remain short-lived. Reference bytes stay
ignored/ephemeral. No private Media bytes, Collection facts, source credentials, copied HTML, or
downloaded reference images are committed.

The existing P3.6 remote-upload boundary is unchanged. Future live discovery must continue to use
the established HTTPS/host allowlist, SSRF, redirect, timeout, size, MIME, pixel, filename,
checksum, and bounded-concurrency controls. Normal CI uses sanitized evidence and performs no live
network or generation call.

## Current resumable state and closure gate

The development database retains 990 active CatalogueItems, 990 SourceLinks, 161 CollectionItems,
zero contributions, zero reviewers, zero merges, and nine private Media. P3.6B added 28 illustration
jobs, 990 plans, 220 reference records, 35 attempts, 28 pending-review CatalogueMedia records, 84
derivatives, and 28 completed processing jobs. Repeated plan/import/reconciliation creates no work.

Publication metrics remain deliberately zero until a different authorized reviewer performs
human review. Consequently visual coverage is currently 0/990 published even though 79 releases
have QA-passed candidates. Human review time is unmeasured. P3.6B may be marked CLOSED only after
those decisions and final verification; P3.7 remains deferred until then.

Deferred: curation/discovery/generation for the 911 unresolved releases, any newly added Catalogue
Items, live-provider CI, perceptual deduplication, product-specific miniature photography, private
photo promotion, a broad Prototype graph, public Catalogue browsing, final legal determination of
generated-reference attribution presentation, and P3.7 fact provenance.
