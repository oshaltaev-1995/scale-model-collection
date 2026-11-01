# Platform P3.6B — Production Catalogue Illustration Factory

> **Post-closure visual contract recovery (2026-10-14):** the active future-generation standard is
> `docs/CATALOGUE_ILLUSTRATION_VISUAL_STANDARD.md`. It centralizes the accepted late V2/R4 canvas,
> background, orientation, framing and restrained catalogue presentation without reopening this
> closed factory, rewriting historical assets or authorizing a new generation batch.

> **R1C governance supersession — 2026-10-27.** This document preserves historical factory and
> operator evidence. Its reviewer provisioning/approval commands are not current application-role
> authority. Under ADR-R1-001, application canonical/publication mutations are Owner/Admin-only,
> and any host/operator use requires an explicit Owner-authorized audited procedure. R1C ran no
> factory, campaign, generation, approval, or image mutation.
>
> **R2B.2A amendment — 2026-10-27.** Catalogue Reviewer is now read-only for global media;
> rejection, suitability, selection and publication require Owner. Future R7 factory tooling is an
> optional candidate/QA/recommendation source with narrow operational authority and recorded
> rule/model/evidence, never an ordinary Owner account or autonomous publisher. Manual external
> upload remains equal and never requires a factory rerun. Historical commands and results below
> are evidence, not current authorization.
>
> **R7A mandatory-integration reconciliation — 2026-11-01.** Owner has included R7 in the next
> accumulated release. This does not reopen the historical P3.6B campaign or authorize the commands
> below. R7 uses a new provider-neutral, bounded job/handoff/registration contract; Reviewer is
> read/recommend only and all product-effect media/publication decisions remain Owner-only. The
> executable historical assistant-campaign Reviewer mutation is a conflict that must be fenced
> before any R7 pilot. Manual upload remains an equal full fallback. See
> `docs/renovation-2026/design/R7-controlled-media-recovery-contract.md`.

## Status and reason for insertion

P3.6B is an owner-approved production package between the closed P3.6A-R1 revision and P3.7.
It integrates the proven illustration evidence with P3.6 shared media; it does not reopen P3.6 or
start P3.7. The implementation, production run, two owner moderation passes, publication
reconciliation, and closure verification are complete. P3.6B is **CLOSED**; P3.7 is the next
execution package. Unaudited or policy-bypassing automatic approval remains forbidden.

## Post-closure MVP research-gate reconciliation

The 2026-09-27 MVP reconciliation keeps P3.6B closed and preserves all 177 approved illustrations.
It corrects the remaining operator workflow before black-box testing; it is not a regeneration
campaign and it does not change publication or frontend behavior.

The factory now distinguishes three source roles:

- `generation_input` is a checksum-bound image that passed the existing image-level QA and the
  Public Domain / CC0 / CC BY allowlist. Only this role may be supplied to image generation or
  conditioning.
- `visual_verification_only` is lightweight page metadata—URL, title, verified characteristics,
  and bounded notes—used to establish real vehicle geometry. It may include ordinary public
  museum, manufacturer, archive, magazine, auction, forum, classified, or historical-photo pages.
  It is not downloaded into an application archive, published, or passed to img2img, ControlNet,
  IP-adapter, or an equivalent conditioning path unless it separately qualifies as a
  `generation_input`.
- `publishable_asset` is the platform's own generated illustration after P3.6 processing and human
  approval. A research reference is never promoted into this role.

A visual reference does **not** need a redistributable licence merely to be consulted for factual
vehicle verification. Licence restrictions determine what can be used as generative input or
published, not what an operator may consult to learn the factual shape of a vehicle. In
particular, `Автолегенды СССР` pages may be recorded as `visual_verification_only`; scans and
photographs are not product assets and are not generation inputs without a separate compatible
licence.

Every new generation cycle now requires a small `prototype-research-v1` dossier in the existing
job search metadata. It records target view, geometry needed for that view, geometry actually
verified, compact prototype facts, verification-only URLs, and resolved/unresolved variant
conflicts. There is no universal source-count quota. A common vehicle can pass with little research;
an obscure or disputed modification needs more. A permissible rear three-quarter input can support
a front three-quarter illustration only when separate verification establishes the needed front
and side geometry. Missing geometry, unresolved facelift/body/version conflict, uncertain identity,
or an explicit owner-review flag keeps the job in `reference_review_required`. Missing visual
information always triggers more research or review, never invention.

The factory supports two legitimate generation modes:

- `licensed_visual_conditioning` is preferred when an assessed PD/CC0/CC BY
  `generation_input` exists. Its licence, checksum, provenance, and visual-QA requirements are
  unchanged.
- `research_grounded_text_only` is available when no acceptable generation input exists. It is
  allowed only after the dossier resolves the target identity, target-view geometry, visible
  body/fascia/lamp/grille/bumper/window/proportion facts, and variant conflicts. Its generated
  packet has an empty `selected_references` list, records `visual_conditioning_used=false`, and
  transforms only verified facts into the prompt. Verification URLs remain metadata outside the
  prompt. No third-party reference pixel is supplied to the generator.

The executable sequence is now:

```text
CatalogueItem
  -> conservative prototype resolution and reuse planning
  -> existing approved-illustration reuse check
  -> licence-qualified generation-input discovery/QA when available
  -> factual verification and variant reconciliation
  -> prototype-research dossier gate
  -> licensed-conditioned or research-grounded text-only generation (maximum three attempts)
  -> technical plus factual vehicle QA
  -> evidence-directed correction or human escalation
  -> owner review
  -> P3.6 publication
```

`smc-illustration-factory record-research` records or previews the dossier and derives the gate;
`smc-illustration-factory workload` reports remaining work by reusable visual prototype rather than
assuming one image per Catalogue release. Verification-only sources never enter the legacy
`CatalogueIllustrationReference` table, whose rows remain generation-input evidence with strict
licence, checksum, and visual-QA requirements. This JSON-metadata extension therefore needs no
schema migration and remains compatible with the closed published corpus.

The source-controlled policy canary is
`reference/catalogue/illustration-mvp-canary-v1.json`. It proves four gate paths without publishing
media: a common ВАЗ-2101 uses licensed visual conditioning; ГАЗ-24-02 is text-only ready from
complete front/side/roof/rear facts; a rare РАФ-977 family fallback is text-only ready while an
`Автолегенды СССР` page remains verification-only; and a ВАЗ-2103 year/restoration
conflict remains blocked for owner review. Correction text remains bounded to verified differences,
and the existing one-initial-plus-two-corrections ceiling remains unchanged.

The read-only manual-catalogue reassessment at this reconciliation found 990 active CatalogueItems,
252 already covered, and 738 uncovered. Of the uncovered set, 199 still require identity review and
539 map to 444 reusable visual prototypes, so grouping already avoids 95 release-specific images.
No additional item was silently attached to a published illustration; zero advisory
normalized-identity matches were safe to apply without variant review. The 444 unresolved targets
therefore remain the upper bound for new illustrations, not 738. None has yet recorded the newly
required dossier, so the truthful current classification is 0 licensed-conditioned ready, 0
text-only ready, 444 needing factual dossiers, 0 currently recorded unresolved-geometry conflicts,
0 currently recorded unresolved-variant conflicts, and 0 genuinely blocked. Lack of a licensed
input is not itself a blocker.

### 2026-09-27 real raster canary and owner gate

The ignored review evidence is under
`artifacts/catalogue-illustration-factory/mvp-text-only-canary/`; it is deliberately not committed,
imported, approved, or published.

- ВАЗ-2101 is the licensed-conditioning control. Its exact CC0 input checksum matched the
  existing reference record. Attempt 1 passed technical plus recorded factual QA at 94/100.
- ГАЗ-69 used no generation image. Public references established the base two-door body,
  canvas top, front treatment, spare-wheel position, and proportions; only the factual dossier was
  sent as text. Attempt 1 passed at 93/100.
- ИЖ-14 used no generation image. Attempt 1 failed factual QA for generic modernized proportions,
  oversized tires, and an invented C-pillar vent. Attempt 2 removed those faults but used a
  horizontal grille that an owner-supplied museum front view disproved. Two further owner-supplied
  road views then established the compact three-door body while exposing incompatible front-fascia
  treatments across the available cars: the museum car has a broad slotted fascia with stacked
  amber/clear corner lamps, while the road cars have a narrower central slotted grille and simple
  amber outer indicators. The final bounded text-only correction fixed the grille direction and
  lamp count but invented a five-door body. It failed at 69/100. All three owner images remained
  verification-only metadata: their pixels were not sent to the generator, copied into the
  repository, or made publishable. The three-attempt ceiling is exhausted and the target is now
  `NEEDS_REFERENCE_REVIEW`; no incompatible variants will be blended or guessed.
- НАТИ-2 remains a no-raster blocked control because available evidence describes multiple
  body variants without resolving which variant the Catalogue target intends.

On 2026-09-27 the owner approved the ВАЗ-2101 and ГАЗ-69 pass candidates. ИЖ-14 remains a rejected
identity/variant control rather than an approval candidate and is explicitly excluded from staged
generation until its target variant is resolved. The raster canary therefore passes its owner gate
for the staged 10-prototype pilot; it does not authorize an unbounded catalogue run. Each candidate
still requires an explicit, auditable owner or policy-qualified delegated moderation decision.

### Delegated campaign moderation and resume contract

An authorized assistant campaign may moderate routine candidates without falsely attributing the
decision to the owner. The existing `CatalogueMedia` and `CatalogueIllustrationJob` reviewer UUID,
timestamp, reason, fingerprint, and status remain the publication authority. An append-only
`AuditEvent` with action `catalogue_illustration.assistant_campaign_review` distinguishes the
delegated source and records `reviewer_type=assistant_campaign`, the stable campaign identity,
prototype and attempt, decision, confidence, bounded reason, factual-QA summary, evidence
fingerprint, covered CatalogueItem IDs, coverage gain, and timestamp. Existing human decisions have
no such event and are exported as `reviewer_type=owner`; their rows and history are unchanged.

Delegated approval fails closed unless identity is exact/high, the research dossier and generation
packet pass the existing geometry/fact/variant gate, technical and factual QA categories pass, the
candidate has all three publication derivatives, the evidence fingerprint is current, the retry
ceiling is respected, and no owner-review flag exists. Ambiguous targets remain in the identity or
reference-review queue. The assistant may explicitly reject, request an evidence-directed retry,
or return a target to deep research, but cannot bypass the same moderation state machine.

Campaign progress is database-backed rather than a new workflow engine. The audit event is the
machine-readable review record; published/rejected job state prevents completed targets from being
selected again. `campaign-next` orders eligible pending candidates deterministically by descending
uncovered CatalogueItem coverage, then identity confidence and prototype key. `campaign-summary`
emits decisions, the separate deep-research queue, next candidates, counts, and a deterministic
checkpoint hash; it may also write this sanitized summary under the already ignored operator
artifact directory. Replaying the same campaign/prototype/decision is idempotent, while a conflicting
replay fails closed. One deep-research or failed target therefore does not block the next candidate.

Generated legacy jobs whose original search evidence is already immutable use the existing R4
replacement command rather than rewriting that evidence. Its optional
`immutable_legacy_research` record is append-only on the replacement attempt and must preserve the
exact prior-attempt count, name the source-release context and recovery reason, and contain a fully
typed `prototype-research-v1` dossier for the same prototype. The replacement import re-runs the
normal identity, visible-geometry, text-only fact, source, owner-review, and variant-conflict gate.
Delegated moderation accepts this evidence only on the R4 template and only when the original job
has no dossier; malformed, incomplete, cross-target, or attempt-count-mismatched recovery evidence
fails closed. The previously reviewed candidate must remain the selected approved/rejected source,
so its history is retained and the replacement still requires fresh media processing and moderation.

An orphaned legacy candidate with no current target plan is never approved or remapped over newer
work. The delegated campaign may reject it only when the candidate's own Catalogue item is already
covered by a different published illustration job. That audited decision records the covered item,
`legacy_superseded_candidate=true`, and zero coverage gain; all attempt rows remain intact. Any
other no-plan candidate still fails closed.

### Staged catalogue-completion handoff

After explicit owner acceptance of the raster canary, use the existing transparent operator phases;
do not run one opaque full-backlog command:

1. capture `smc-illustration-factory workload` and freeze the reviewed target list;
2. research and record dossiers in a **10-prototype pilot**; stop on any identity/variant ambiguity;
3. generate/import candidates one prototype at a time, respecting the three-attempt ceiling, then
   complete explicit owner or policy-qualified delegated moderation for that entire pilot;
4. if factual QA, style consistency, retry rate, and moderation are acceptable, run a
   **25-prototype validation batch** with the same gates;
5. only after another explicit owner checkpoint, proceed in batches of at most **50 prototypes**,
   recalculating workload and reuse between batches;
6. stop the campaign immediately for systematic identity drift, unexpected third-party visual
   conditioning, unresolved geometry, high correction/exhaustion rate, or style inconsistency.

Each stage keeps research, generation, candidate import, and owner publication as separate actions.
The next authorized action is the separately initiated 10-prototype pilot described above. No
full-backlog campaign is authorized by this reconciliation, and no pilot work was started in this
package.

The repository-side commands for each later stage are deliberately explicit (replace only the
non-secret placeholders):

```bash
# Read-only baseline before selecting a stage.
docker compose exec backend uv run smc-illustration-factory workload

# Preview, then persist one reviewed dossier. This creates either a conditioned or text-only packet.
docker compose run --rm -v "$PWD/artifacts/catalogue-illustration-factory/operator:/operator:ro" \
  backend uv run smc-illustration-factory \
  record-research <prototype-key> /operator/research/<prototype-key>.json
docker compose run --rm -v "$PWD/artifacts/catalogue-illustration-factory/operator:/operator:ro" \
  backend uv run smc-illustration-factory \
  record-research <prototype-key> /operator/research/<prototype-key>.json --apply

# After the operator generated and factually assessed one raster: preview, then import it.
docker compose run --rm -v "$PWD/artifacts/catalogue-illustration-factory/operator:/operator:ro" \
  backend uv run smc-illustration-factory \
  record-candidate <prototype-key> /operator/candidates/<candidate>.png \
  /operator/qa/<candidate>.json --submitter <owner-user-uuid>
docker compose run --rm -v "$PWD/artifacts/catalogue-illustration-factory/operator:/operator:ro" \
  backend uv run smc-illustration-factory \
  record-candidate <prototype-key> /operator/candidates/<candidate>.png \
  /operator/qa/<candidate>.json --submitter <owner-user-uuid> --apply

# Produce bounded review evidence and remeasure after the whole stage is moderated.
docker compose exec backend uv run smc-illustration-factory review-bundle
docker compose exec backend uv run smc-illustration-factory metrics
docker compose exec backend uv run smc-illustration-factory workload

# Delegated supervisor: list the next policy-eligible pending candidates.
docker compose exec backend uv run smc-illustration-factory campaign-next --limit 10

# Preview the exact moderation operation, then apply it explicitly. The fingerprint comes from
# campaign-next/review-bundle; the reviewer UUID is an active Catalogue reviewer distinct from the
# candidate submitter. Use rejected, retry, or deep_research_required instead of approved when the
# evidence calls for it.
docker compose exec backend uv run smc-illustration-factory campaign-review <prototype-key> \
  approved --reviewer <reviewer-user-uuid> --campaign <wave-id> --confidence high \
  --evidence-fingerprint <64-lowercase-hex> --reason '<bounded factual decision note>'
docker compose exec backend uv run smc-illustration-factory campaign-review <prototype-key> \
  approved --reviewer <reviewer-user-uuid> --campaign <wave-id> --confidence high \
  --evidence-fingerprint <64-lowercase-hex> --reason '<bounded factual decision note>' --apply

# Resume/checkpoint after every decision or interruption. The optional file is ignored evidence,
# not a source-controlled raster archive.
docker compose exec backend uv run smc-illustration-factory campaign-summary \
  --campaign <wave-id> --limit 10
```

The dossier, raster, and QA paths are host-authorized operator mounts and are not repository assets.
The generator remains an interactive operator action; no provider credential or unattended backlog
runner was introduced.

The catalogue image product contract is unchanged: a user's personal photo is first, an approved
prototype illustration is the second-choice fallback, and the branded empty state is last.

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
- `CatalogueIllustrationAttempt` retains generated attempts, provider, model, template, correction
  request, candidate object/checksum, structured QA, and optional moderated `CatalogueMedia`
  candidate. Automatic generation remains bounded to three attempts per cycle; a higher hard
  storage bound permits explicit human-directed correction cycles without discarding history;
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

The accepted production style remains V2: a complete real vehicle, consistent three-quarter
museum-catalogue composition, ivory background,
restrained lighting/shadow, plausible factory colour, and no scenery, people, packaging, toy
styling, invented geometry, registration text, watermark, or random lettering. Candidate QA
retains identity, body geometry, factory details, text/artifact, composition, and template scores.
The retry ceiling is one initial attempt plus two evidence-directed corrections.

R4 removes an ambiguity in the old “front-left” wording. The authoritative image-coordinate rule
is: the vehicle nose/front is on the **left** of the canvas, the rear is on the **right**, and the
driver's longitudinal side is visible in the established three-quarter view at approximately
headlamp height. A finished raster must never be horizontally mirrored to meet this rule. The R4
packet records this contract explicitly and replacement QA records `canonical`, `reverse`,
`ambiguous`, or a reasoned exemption.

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

## P3.6B-R2 automated completion run

P3.6B-R2 is a bounded completion run inside the still-active P3.6B package. It does not approve or
publish media and does not start P3.7. The run first recovered every locally retained reference
binary (including 192 legacy records that lacked a current artifact-path annotation), rendered 169
target-bound contact sheets, and completed semantic assessment of the 607 technical-review and 192
previously unassessed reference records. Of the 169 reference-bearing targets, 123 became
generation-ready, four retained an honest semantic-review decision, and 42 had every stored image
rejected. The 528 newly completed decisions in that cohort were 269 pass, 221 reject, and 38 review;
the 221 rejected references carried 222 recorded reason observations: 76 wrong/adjacent identity,
46 other semantic-quality failures, 37 insufficient complete geometry, 33 non-vehicle or prohibited
media, 29 modified/damaged/non-factory subjects, and one technical-resolution failure. The one
extra observation belongs to a reference with two applicable reasons.

The exact-resolution sanity audit found systematic overstatement in descriptive service,
chassis/body, and family titles. It conservatively downgraded 28 targets without changing any
CatalogueItem identity. A normalization correction also makes the three documented GAZ-21/M-21
spellings reuse one prototype instead of generating duplicate illustrations. All 199 unresolved
CatalogueItems were reconsidered against source links and normalized evidence; none could be
resolved without inference, so the authoritative buckets remain 98 titles lacking an explicit
manufacturer/model, 95 ambiguous chassis/body descriptions, and six titles lacking prototype
detail.

All 18 interrupted searches were resumed from checkpoints, and every one of the 376 shallow
Commons misses received the deep route: expanded aliases, Commons API/category/file-page search,
bounded HTML fallback, primary-page licence verification, and a supplementary Openverse attempt.
The old miss set yielded 30 new lawful records across ten targets. Nine newly planned targets were
also searched, producing 21 more lawful records across seven targets. No rate-limit or transport
response was treated as an empty result. Wikimedia Commons completed; Openverse consistently
returned an external HTTP error, so 369 active targets retain `source_discovery_incomplete` rather
than a false exhausted assertion. A malformed or missing candidate licence URL is now skipped and
recorded as a warning instead of aborting the checkpointed batch.

The final reference store contains 914 lawful records: 530 image-QA pass, 346 reject, and 38 review;
194 are selected. Across R2, 850 checksum/target-bound semantic assessments were completed (799
existing records and all 51 newly discovered records). Lawful references now cover 237 active
prototype targets and generation-quality references cover 185.

Generation exhausted every active ready target through the existing three-attempt bound. R2 added
166 generated attempts: 106 targets passed on their first R2 attempt, 36 correction attempts were
used, and 127 new pending-review candidates resulted. The outstanding ErAZ job passed its third and
final attempt. Four targets—Avtokam-2160, IZH-2126 “Orbita”, ZIS-101A, and Ural-4320—remain
`qa_failed` after three attempts. The resulting development state is 237 total attempts, 187
final-QA-passing prototype jobs, 187 pending-review `CatalogueMedia`, and 561 derivatives. Those
candidates represent 262/990 CatalogueItems (26.46% potential coverage); approved, published, and
published coverage all remain zero.

The final active funnel is 990 CatalogueItems → 791 resolved Items → 621 unique targets (595 exact,
12 base, 14 family) → 237 targets with lawful references → 185 with generation-quality references
→ 191 generated targets → 187 final-QA-passing/pending candidates → 262 potentially covered Items.
The ignored operator bundle is
`artifacts/catalogue-illustration-factory/p3.6b-r2-review.json`; compact ignored hand-off manifests
are `p3.6b-r2-unresolved-identities.json` (199 Items grouped by reason) and
`p3.6b-r2-unresolved-references.json` (436 resolved targets grouped by retrieval/visual-review
reason) in the same directory. The authenticated moderation route remains the human-facing queue;
the JSON files are operator evidence, not a replacement UI.

Planner and reconciliation replays both report zero changes. There are no active planned targets in
`generation_ready`, `queued`, `generating`, or `retry_queued`. Human review remains the closure
gate: 181 current candidates require an authorized moderation pass; six additional pending media
rows are retained superseded evidence. Identity/reference review and the four exhausted candidate
failures remain explicit follow-up decisions. P3.6B stays ACTIVE and P3.7 stays NOT STARTED.

## P3.6B-R3 moderation-queue integrity and owner-review preparation

P3.6B-R3 reconciled every one of the 187 `pending_review` generated media rows against its attempt,
selected attempt number, job, and current Item plans. The exact classification is 181
`active_review_candidate`, six `superseded_candidate`, zero `evidence_only_candidate`, zero
orphan/integrity errors, and zero duplicate actionable candidates. All 187 remain valid selected
QA-pass generation evidence; none was deleted or rejected.

The six non-actionable rows are the earlier `-volga` prototype-key candidates for GAZ-22,
GAZ-31029, GAZ-3105, GAZ-3110, GAZ-31105, and GAZ-3111. R2's reviewed normalization moved their
CatalogueItem plans to replacement normalized prototype keys, each of which has its own current
candidate. The old jobs deliberately retained their attempts, media, derivatives, QA, and lawful
reference history. They are therefore superseded evidence, not database orphans. The earlier
187-versus-181 report mixed retained media history with current plan coverage.

The normal pending-review projection now requires a generated candidate to be the job's selected
QA-pass attempt, for a `needs_human_review` job, with at least one current targeted Item plan.
Photograph submissions keep their existing review behavior. A direct moderation request repeats
the generated-candidate checks under row locks and fails closed if planning changed since the queue
was loaded. No schema or data rewrite is required.

The owner queue defaults to exact-modification, then base-vehicle, then vehicle-family candidates;
within each class it orders higher release coverage first and canonical prototype name next. It is
paginated at 50 rows and offers compact granularity, QA-warning, and retry-used filters. Cards show
the large candidate, prototype semantics, all covered releases, final QA score/result, correction
retry count, warnings, template, and selected lawful reference creator/licence/source. A completed
decision reloads the current page so the reviewed row naturally disappears and the next row fills
its place. Bulk decisions remain deferred: individual fingerprint-bound actions are already fast
and auditable, while a bulk workflow would expand the stale-state and confirmation surface.

The current development database still has zero Catalogue reviewers; P3.4 intentionally seeded no
privilege and there is no application endpoint or existing operator CLI that grants it. There are
two active accounts: one submitted the generated candidates and is ineligible to review them under
the existing self-review prohibition; the other is the only currently eligible distinct reviewer.
An operator must identify the intended owner account rather than guessing from that count. From the
repository:

```console
docker compose exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Then, in `psql`, inspect accounts and replace the placeholder only after choosing the exact owner.
The submission count makes the self-review boundary visible, and the update repeats it fail-closed:

```sql
SELECT
  u.email,
  u.status,
  u.is_catalogue_reviewer,
  count(m.id) FILTER (WHERE m.content_kind = 'prototype_illustration')
    AS generated_candidates_submitted
FROM users u
LEFT JOIN catalogue_media m ON m.submitter_user_id = u.id
GROUP BY u.id
ORDER BY u.email;

UPDATE users u
SET is_catalogue_reviewer = true
WHERE u.email = 'OWNER_SELECTED_EMAIL'
  AND u.status = 'active'
  AND NOT EXISTS (
    SELECT 1
    FROM catalogue_media m
    WHERE m.submitter_user_id = u.id
      AND m.content_kind = 'prototype_illustration'
  )
RETURNING u.email, u.status, u.is_catalogue_reviewer;
```

Exactly one intended row should be returned. Reload the application, open
`/catalogue/media-review`, and review the 181 actionable candidates. This capability assignment is
an explicit local operator action; P3.6B-R3 does not guess an account or grant it automatically.
Approval and publication counts remain zero until those human decisions occur. After moderation,
the owner must resolve any deliberately routed follow-up states, verify approved projection and
attribution behavior, record review/coverage metrics, run final regression and legal/policy checks,
and only then decide whether P3.6B can close. P3.7 remains not started.

## P3.6B-R4 final visual standardization and owner-found corrections

The owner completed the first actionable moderation pass: 181 candidates received decisions (175
approved and six rejected). Approval is immediately eligible for the normal Catalogue projection,
so those 175 jobs were published. Six older GAZ/Volga `pending_review` rows remain deliberately
superseded evidence and were never actionable. R4 preserves every decision, attempt, QA record,
derivative, and lawful-reference record; a previously approved binary is never overwritten.

The corrected and authoritative image-coordinate contract is nose/front on the **left**, rear on
the **right**, and the driver's longitudinal side visible in the established three-quarter view.
The 175 accepted candidates classified as 107 canonical, 67 reverse, and one near-frontal
reasoned exemption (`UAZ-3741`). The 107 canonical candidates and the exemption were not
regenerated. The 67 reverse candidates received new generated attempts and new media objects; no
finished raster was mirrored. Together with six targeted corrections, the final
publication-worthy candidate set is 180 canonical plus one explicit exemption, with zero reverse
candidates. Background, lighting, complete-vehicle framing, and exact/base/family labels remain
consistent with V2. This yields 100% safe orientation standardization and a 99/100 batch score when
the explicit near-frontal exemption is counted as a small consistency variance.

The six targeted corrections correspond exactly to recorded owner findings. `UAZ Profi` and
`Ural-375D` had correct jobs, packets, selected lawful references, and Item plans, but their
candidate binaries were crossed during recording/binding. Both now have identity-correct
replacements, and replacement import verifies candidate/reference/media prototype keys plus
cross-job candidate checksums. `IZH-21251` now records and renders its verified two round lamps,
dark grille, bumper, and liftback identity. `IZH-27175` now preserves its VAZ-2104-derived front
and raised cargo body rather than a generic van. The bounded fascia audit corrected the two other
high-confidence recorded defects: rectangular headlamps for `Moskvich-412` and four headlamps for
`Moskvich-408 Tourist`. No speculative bulk fascia regeneration was performed.

Rights-cleared generation references and visual-verification research remain separate. Formal
generation input is still restricted to primary-verified Public Domain, CC0, or CC BY records.
Ordinary web pages may support a structured factual check of geometry, lamps, grille, or model
identity, but those pages/images are not imported, copied into storage, or represented as reusable
references. R4's structured QA records verification URLs under that explicit non-reuse boundary.

Prototype names are now locale-aware projections rather than rewrites of source facts. A verified
Cyrillic alias or the bounded Soviet/Russian maker vocabulary produces labels such as `ВАЗ-2101`,
`ГАЗ-24`, `УАЗ-452`, and `ИЖ-21251` in RU; EN retains `VAZ-2101`, `GAZ-24`, `UAZ-452`, and
`IZH-21251`. Foreign Latin-standard identities such as `ARO 240`, `Dacia 1300`, and
`FSO Warszawa` remain Latin in both locales. Prototype keys, imported Catalogue names, source
records, aliases, and user-entered CollectionItem names do not change. The reviewer response
contains both labels, selects the active locale for display, and exposes the structured correction
reason without requiring raw JSON.

R4 replacement recording is an explicit operator action. It validates the selected source media,
normal production QA, R4 orientation, fascia/headlamp assertions, and three-way target binding;
rejects a candidate checksum already bound to another job; rejects a pixel-identical horizontal
mirror of the reviewed raster; and is checksum-idempotent. It creates a new attempt and a new
quarantined media object, retains the old row as approved/rejected history (hiding only a replaced
approved projection), then uses the normal worker to create derivatives and move the replacement
to `pending_review`. It never carries approval forward. The normal automatic generation cycle
remains capped at three attempts. Migration `20260915_0022` raises only the database's historical
attempt ordinal ceiling to 99 so explicit later human correction cycles can be retained without
discarding earlier attempts.

The resulting owner queue contains 73 actionable replacements: 67 orientation, two binding
mismatches, two identity corrections, and two front-fascia corrections. Its critical ordering is
binding mismatch, identity correction, front fascia, then orientation; the established
exact/base/family, release-coverage, and canonical-name ordering remains within each class. The 73
rows are 64 exact, five base, and four family candidates covering 102 CatalogueItems. Current
media state is 108 approved, 67 hidden replaced approvals, 79 pending (73 actionable replacements
plus six historical superseded rows), and six retained owner rejections. All 181 original owner
decisions remain intact. The unchanged approved set plus the replacement set still potentially
covers 262 of 990 CatalogueItems (26.46%); R4 deliberately adds no coverage.

## Final owner decisions, publication reconciliation, and closure

The owner completed all 73 R4 replacement decisions: 69 replacements were approved and four were
rejected. The current rejected targets are `IZH-21251`, `Lada Bronto March-1`, `Moskvich-411`, and
`Москвич-412`; their recorded reasons, reviewer identities, timestamps, attempts, references, and
QA remain unchanged. No rejected replacement restored its predecessor. Across the 73 chains, all
predecessor media remain non-selected history: 67 are hidden and six retain their earlier rejected
state. The six remaining `pending_review` rows are the already documented GAZ/Volga evidence-only
jobs with no active Item plan, so the normal moderation projection contains zero actionable rows.

The final current production set contains 177 approved and published prototype illustrations: 152
exact-modification, 11 base-vehicle, and 14 vehicle-family assets. They cover 252 of 990 active
CatalogueItems, or **25.45% actual published coverage**, with an average of 1.42 Items per
illustration. The 791 resolved Items still map to 621 active planned targets. Deferred coverage is
explicit: 199 unresolved Item identities, 388 reference-review-required targets, 48 targets with
no lawful reference, four prior QA-failed targets, and four human-rejected targets covering ten
Items. These are future improvement opportunities, not unfinished moderation.

The final current approved orientation set is 176 canonical nose-left/driver-side illustrations
plus the documented near-frontal `UAZ-3741` exemption; zero current approved images have reverse
orientation. The 69 approved R4 replacements carry structured canonical-orientation QA, while the
unchanged set is the 107 canonical examples and one exemption preserved by the R4 audit. No raster
was mirrored. Locale-aware projection continues to render the reviewed Cyrillic maker forms in RU,
Latin/export forms in EN, and foreign Latin-standard identities unchanged. The UI labels these
assets `Prototype illustration` / `Иллюстрация прототипа`, retains exact/base/family fallback
semantics, and keeps private physical-model photos separate.

Every current published job has one selected, primary-verified Wikimedia Commons generation
reference with source page, creator, licence URL, checksum, generation packet, attempts, QA, and
human moderation evidence. The final selected reference mix is 90 CC BY and 87 CC0; no disallowed
licence is selected. Five ordinary web URLs used for R4 factual visual verification remain only in
the explicitly non-reusable QA field and were not promoted into generation-reference provenance.
All 531 current published derivatives (three per illustration) exist in object storage and produce
read grants. P3.6's deterministic fallback projection publishes the selected approved attempt for
all 252 covered Items; rejected, hidden, non-selected, and evidence-only rows are excluded.

Final database media state is 260 generated `CatalogueMedia` rows: 177 approved, 67 hidden, ten
rejected (four current plus six historical predecessors), and six evidence-only pending rows. There
are 750 retained derivatives across current and historical media. CatalogueItems (990), source
links (990), CollectionItems (161), and private Media (nine) did not change.

Closure found and fixed two replay-integrity defects without changing owner data. Planning replay
now preserves `covered` Item plans for published jobs instead of demoting them to `targeted`, and
processing-state reconciliation now reads only the job's selected attempt instead of allowing a
historical rejected predecessor to compete with its approved replacement. A regression test models
that exact chain. With the packaged R1 manifest, both apply and preview replays report zero created
jobs, zero changed plans, zero supersessions, and zero reconciliation changes; all owner decisions
remain stable.

P3.6B is **CLOSED**. The production factory, lawful-reference and QA gates, P3.6 publication path,
human moderation, replacement history, localization, orientation contract, and private-media
boundary are operational. P3.7 remains not started and is the next roadmap package.

## Final operational completion — 2026-10-04

The later bounded completion campaign preserves the historical closure figures above while
finishing the operational catalogue corpus. Source-release-first resolution now outranks broad
legacy family matches, and a required `SourceReleaseAnchor` keeps catalogue-release pages and
miniature pixels in visual-verification-only metadata. The reviewed release index contains 585
unique source/issue or source/article identities; unknown releases still fail closed into explicit
identity or research work.

R4 replacement import is now atomic with moderation: an approved predecessor remains selected and
published while a replacement is processed, and approval performs the predecessor hide, selected-
attempt switch, and any reviewed split-plan remap in one transaction. Rejection leaves existing
coverage intact. The append-only source-release reaudit records verified, non-material-difference,
replacement-required, or identity-review-required findings without changing publication state;
factual replacement continues through the audited R4 path and preserves prior assets.

The final verified live state is 1,042 CatalogueItems, 1,042 covered illustration plans, and
798 active approved prototype illustrations at Alembic `20261004_0041`. The coherent P7.13
checkpoint `20261004T181009Z-db66d3f6` (restic snapshot
`6202566934b573d19a09e3c4e3caded300909961aa7346b5e9a75ecf5be2fe37`) independently restored the
database and all 4,556 referenced Garage objects / 2,128,470,643 bytes; every restored object size,
SHA-256, and content type matched, and `restic check --read-data` passed. This closes the
illustration factory corpus; it does not authorize a new generation campaign or begin later DM /
Exchange work.
