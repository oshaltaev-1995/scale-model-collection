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

The planner uses reviewed manifest rules first, followed by the bounded P3.6B-R1 source-aware
resolver for the five packaged P3.2b source families. That resolver removes only reviewed terminal
year/country and commercial colour suffixes, decomposes explicit maker/model/body designations,
groups equivalent Latin/Cyrillic spellings, and emits stable hashed target keys. It never uses an
article number, miniature manufacturer, fuzzy similarity, or guessed chassis/body relation as
prototype identity. One prototype illustration may cover several distinct Catalogue releases, but
it never merges those releases or upgrades fallback granularity. Ambiguous or unknown names remain
`identity_review_required`. Approved direct primary Catalogue media outranks a reusable prototype
fallback.

The first development run scanned 990 active CatalogueItems. Its 79 mapped releases were the exact
intersection with the accepted 30-target experiment, not the practical ceiling of the production
Catalogue. P3.6B-R1 reconciled all 911 old unresolved rows through the source-aware resolver. The
result is 791 mapped releases and 199 still unresolved, across 624 distinct current prototype
targets. The 712 newly resolved Items are deterministic decisions; the remaining 199 are explicit
non-decisions: 98 titles lack an explicit manufacturer or model, 95 have an ambiguous chassis/body
designation, and six lack enough prototype detail. These records remain reviewable instead of
being converted into guessed identities.

The original 28 mapped targets retained 437 primary-verified Commons candidates, 220 bounded
reference-QA records, and 28 selected references (25 CC BY and three CC0). Thirty-five retained
generation attempts produced 28 final QA passes; 24 passed on the first attempt, seven were
correction retries, and the closed V2 batch-consistency score is 95/100. P3.6B-R1 preserves every
one of those jobs, references, attempts, candidates, and provenance records while adding resumable
discovery and generation work for resolved Catalogue targets. Exact run totals are recorded below.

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
enter production only through the deterministic import and P3.6 worker. P3.6B-R1 adds the
source-aware `plan`, per-job `discover`, checksum-bound `assess-reference`, and
`record-candidate` operator path. Discovery checkpoints each job and candidate import is
checksum-idempotent. `retry_queued`, identity review, and reference review are durable hand-off
states rather than fabricated success.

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

## P3.6B-R1 full-Catalogue reconciliation

P3.6B-R1 is a completion run inside the active P3.6B package, not a new roadmap phase. It keeps the
30-vehicle evidence as the highest-priority curated rule set and extends planning only where a
source adapter has explicit, testable title semantics. The resolver is deliberately conservative:

- common year/country suffixes are metadata, not identity;
- NAP colour/commerce suffixes are release attributes, not prototype identity;
- explicit service body or equipment designations stay in the target key;
- chassis/body strings that cannot be decomposed safely stay unresolved;
- Latin/Cyrillic aliases can share one target only after normalized token equivalence;
- rerunning the planner reuses current jobs, supersedes obsolete unreferenced jobs, and reactivates
  a current target if an earlier interrupted run marked it superseded.

The lawful discovery adapter performs bounded direct Wikimedia Commons queries, verifies each file
page's primary licence metadata, retains only Public Domain/CC0/CC BY, applies technical image QA,
and stores ignored reference artifacts with checksum-bound database evidence. HTML fallback and
Openverse remain optional supplementary paths; the recorded R1 run used direct Commons because the
Docker environment was correctly denied by Commons robots policy and the host operator path was
available. A search hit is not an identity decision: false-positive and body-mismatched references
were rejected at the visual gate.

Generation remains a bounded interactive operator step because this environment has no unattended
generation-provider API or credentials. The built-in image generator was invoked once per distinct
asset with the selected lawful reference and V2 packet. Automated QA pass candidates entered real
P3.6 quarantine and the worker produced three derivatives each. Failed attempts remain evidence;
they do not become media. No generated candidate was approved, made primary, or published.

## Current resumable state and closure gate

The development database retains 990 active CatalogueItems, 990 SourceLinks, 161 CollectionItems,
zero contributions, zero reviewers, zero merges, and nine private Media. P3.6B-R1 does not alter any
of those Catalogue or Collection records. The full pass searched all 596 new targets. Its final
per-target diagnostics retain 7,913 Commons search candidates and 774 bounded shortlist downloads;
643 new primary-verified lawful references cover 202 new targets. Image-level QA selected 33 new
targets for generation and explicitly rejected recorded wrong-identity examples. Thirty-six new
attempts across those 33 targets produced 29 first-attempt passes, three successful correction
retries, one safely retained exhausted/open retry target, and 32 new final passes.

Together with the preserved initial batch, the database therefore contains 863 reference records,
61 selected lawful references (37 CC BY and 24 CC0), 71 generation attempts, 60 final-QA-pass
prototype illustrations, 60 `pending_review` CatalogueMedia records, and 180 processed derivatives.
Those candidates could cover 133 CatalogueItems (13.43%) if approved; published coverage remains
zero. Repeated planning produces zero changes after reconciliation, rediscovery skips completed
jobs and queues only 18 genuinely incomplete/reviewable searches, and replaying an imported
candidate checksum returns the existing attempt/media.

Publication metrics remain deliberately zero until a different authorized reviewer performs human
review. Consequently visual coverage is currently 0/990 published even though substantially more
releases now have QA-passed candidates. Human review time is unmeasured. P3.6B may be marked CLOSED
only after those decisions and final verification; P3.7 remains deferred until then.

Deferred: explicit human identity curation for the remaining 199 unresolved releases, reference
review and generation for the still-open resolved targets, any newly added Catalogue Items,
live-provider CI, perceptual deduplication, product-specific miniature photography, private photo
promotion, a broad Prototype graph, public Catalogue browsing, final legal determination of
generated-reference attribution presentation, and P3.7 fact provenance.
