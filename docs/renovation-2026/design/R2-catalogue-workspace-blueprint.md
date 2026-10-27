# R2 Catalogue Administration Workspace Blueprint

**Status:** R2A baseline plus accepted/implemented R2B.1 publication contract; R2B.2-R2D proposed

**Audit date:** 2026-10-27

**Runtime checkpoints:** R2A base `c5598b8b06297ea28855534eef9887ff67fe43f2`; R2B.1 commit is
recorded by Git closeout

**Governance:** [ADR-R1-001](../adr/ADR-R1-001-catalogue-governance.md) remains authoritative for
roles. [ADR-R2-001](../adr/ADR-R2-001-catalogue-media-publication-boundary.md) is `ACCEPTED`; R2B.1
implements its bounded membership, concurrency and public-projection slice without changing roles.

## Purpose and boundary

R2 should present one understandable administrative workspace without inventing a second Catalogue
or flattening the existing domain into a false linear state machine. The desired human journey is:

> Create record -> add image and rights evidence -> inspect -> decide -> publish -> replace or
> correct without losing history.

The runtime implements that journey through five independent state axes. R2A may improve navigation,
editor discoverability and explanation while reusing the existing routes and authorization. It must
not change media, selection, suitability, cohort, merge, provenance or role semantics.

This document is a static code-and-contract audit, not evidence that production has the same SHA or
data. No production data, media, deployment, migration or mass generation was used.

## Actual lifecycle: five independent axes

The word "published" currently appears in more than one domain. UI copy must always name the axis.

| Axis                                    | Durable state / identity                                                                                                                              | Who changes it                                                                                                         | Important transitions and guards                                                                                                                                                                                                                                                                                                                                                          |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Catalogue editorial state            | Manufacturer, Series and CatalogueItem each have `draft`, `published`, `archived` plus `lock_version`                                                 | Owner Admin                                                                                                            | HTTP create starts in `draft`. Every update/publish/archive carries `expected_lock_version`; stale writes fail with 409. Series publication requires a published manufacturer. Item publication requires a published manufacturer and, when present, a published series. A parent with published children cannot be archived. Item publish/archive appends content-revision snapshots.    |
| 2. CatalogueMedia processing/moderation | `awaiting_upload`, `quarantined`, `processing`, `pending_review`, `approved`, `rejected`, `withdrawn`, `hidden`, `duplicate`, `failed`                | Owner uploads/finalizes/approves/hides/restores; Reviewer or Owner may reject or route bounded illustration correction | Finalize freezes the rights declaration and queues durable processing. The worker decodes bytes, strips metadata, writes private original plus thumbnail/gallery/detail derivatives, and detects exact same-item bytes. Only `pending_review` with a current review fingerprint and all three derivatives can become `approved`. `hidden` and non-approved states fail public projection. |
| 3. Illustration suitability             | Append-only per-item decision history: active `suitable` or `replacement_required`; decision binds the exact selection fingerprint and media checksum | Catalogue Reviewer or Owner Admin                                                                                      | A decision requires the current item `lock_version` and selection fingerprint. `replacement_required` requires a comment. A new selection or an image-significant item edit supersedes the active decision. Suitability is an editorial assessment, not publication.                                                                                                                      |
| 4. Current candidate selection          | At most one active `CatalogueItemMediaSelection` per item; source `factory`, `manual_upload`, or `migration`                                          | Owner explicitly selects; legacy/factory fallback may be resolved before a row is persisted                            | Resolution order is persisted active selection, then selected attempt of a `published` illustration job, then approved direct `is_primary` media. Fingerprint is SHA-256 over item ID, media ID, attempt ID and content checksum. Explicit selection appends a row and supersedes the previous selection and decision.                                                                    |
| 5. Cohort/publication gate              | Active `CatalogueMediaCohortPublication` for a manufacturer, series or presentation group plus immutable item/media/selection/decision snapshot rows  | Owner Admin publishes/unpublishes; Reviewer and Owner can inspect readiness                                            | Every current cohort member must have a selection, a matching active `suitable` decision, approved canonical media and all three derivatives. Publish snapshots the complete cohort using policy `complete-reviewed-series-v1`. Unpublish requires a reason.                                                                                                                              |

The derived public image state is not a sixth editable status. It is the result of the public
projection checks described below. The editorial state controls whether the Catalogue record is
public; the media gate independently controls whether that public record has an image or the OMA
placeholder.

### Editorial transitions

```text
HTTP create -> draft
draft/archived --Owner publish + expected_lock_version--> published
draft/published --Owner archive + expected_lock_version--> archived
```

The canonical `name` is immutable in the update schemas. RU/EN display fields and the other allowed
facts are editable; item aliases are additive. Changing an item's prototype model or colour name
retires its active suitability decision. The internal ingestion/legacy-contribution mutation service
has historical `published` defaults, but it is not the normal Owner authoring route and must not be
copied into R2 forms.

### Media transitions

```text
awaiting_upload --Owner finalize + rights declaration--> quarantined -> processing
processing --valid bytes + derivatives-----------------> pending_review
processing --same-item checksum------------------------> duplicate
processing/finalize --validation or storage failure----> failed
pending_review --Owner approval------------------------> approved
pending_review/duplicate --Reviewer or Owner reject----> rejected
approved --Owner hide----------------------------------> hidden
hidden --Owner restore---------------------------------> approved (not primary)
active pre-review state --original submitter withdraw--> withdrawn
```

Rejected, withdrawn and failed object sets are queued for cleanup. Approved/hidden evidence and
history are retained. An approved row may be marked `is_primary`, but primary and explicit current
selection are distinct concepts; the UI must not label them as synonyms.

### Selection and decision invalidation

Selection is append-only. Selecting a different approved candidate retires the previous active
selection and suitability decision. Before a persisted selection exists, the resolver may use a
published factory attempt or approved primary as a fallback. Cohort publication persists such a
fallback as a selection snapshot.

After a persisted selection exists, changing only `is_primary` does not change that active
selection. A replacement workflow therefore needs the explicit `/select` action, a new suitability
decision and a new cohort publication; it cannot rely on `/primary` alone. Whether R2 should retain
both user-facing concepts or redefine one is an Owner decision in ADR-R2-001.

## Exact public image eligibility

The public Catalogue item and its image have separate gates.

### Public Catalogue record

- list: item is `published`, manufacturer is `published`, and item is not a merge tombstone;
- detail: item and manufacturer are `published`; a historical tombstone detail may still resolve by
  its old UUID so existing links can explain/canonicalize a merge;
- guest and authenticated viewers share the allowlisted public projection; ownership/Wishlist
  enrichment is added only for an authenticated viewer.

### Public image

For the requested item and derivative kind (`gallery` in list, `detail` in detail), all of the
following must be true:

1. An active, non-revoked cohort publication exists with the exact supported policy version
   `complete-reviewed-series-v1`.
2. That publication's immutable snapshot contains the item.
3. The snapshot checksum still equals the referenced media checksum.
4. The item is still a current eligible member of the snapshot's named scope.
5. The snapshot's selection is still the active exact selection with matching fingerprint/checksum.
6. The snapshot's decision is still the item's active decision and is `suitable`.
7. The canonical media row (`duplicate_of_id` target or the row itself) is still `approved` and has
   the matching checksum.
8. The exact requested derivative row exists.
9. Object storage can issue a short-lived read grant for that derivative.

If any check fails, the public projection omits the image and the client uses the placeholder. It
does not expose the private original, storage key, submitter identity, reviewer identity or internal
rights evidence. Public attribution is included only in the allowlisted image projection.

The public projector validates current membership, selection, decision, checksum, approval and
requested derivative in bounded item batches. It does not recompute the whole cohort readiness
fingerprint on every Catalogue read. Publish-time freshness is instead enforced by the mandatory
Owner-reviewed readiness fingerprint and transactional scope/member locks from ADR-R2-001.

## Why `suitable` does not always produce a publish action or public image

`suitable` is one item's decision on one exact selection. It is not cohort readiness and is not an
authorization to publish.

- A Reviewer can record suitability but cannot publish. The publish control is Owner-only under
  ADR-R1-001.
- Publication exists only for an exact manufacturer, series or presentation-group scope. A global
  Catalogue/search result has no single cohort to publish.
- Another member of the selected cohort may have no image, require review or require replacement.
- A selected row can be hidden/unapproved or lack one of the three required derivatives even while
  an older suitability decision remains visible in the lightweight review summary.
- The review list currently includes non-merged draft and archived items, while series and
  manufacturer cohort membership mostly uses published, non-merged items. Summary counts can
  therefore differ from cohort readiness counts.
- `publication_state=active` and compatibility `published=true` require the active publication's
  item count and readiness fingerprint to equal the current cohort. Membership/readiness drift
  produces `update_required`; explicit withdrawal produces `revoked`.

The existing integration test explicitly covers `suitable` remaining publicly withheld until a
complete cohort is published. R2 should explain the missing cohort prerequisites, not add an
item-level bypass.

## Current screens and flows

All route examples are locale-prefixed by the application. Existing bookmarks must continue to
work.

| Route                                     | Current purpose                                                                                                   | Role                                                                                                                    | Current dependency / limitation                                                                                                                                                                                           |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/catalogue/manage`                       | Create/edit manufacturer, series and item drafts; publish/archive; link to image work                             | Owner                                                                                                                   | One long master/detail page; item list is server-paged but manufacturer/series lists are fetched whole; editor can sit below the selected list on narrow screens.                                                         |
| `/catalogue/media?catalogueItemId=<uuid>` | Upload one exact item's candidate, declare rights, show uploader's submission history, approve/select/open review | Owner for new upload/finalize/approve/select; own historical reads/withdraw remain authenticated compatibility behavior | Direct upload plus worker polling; history is scoped to the current user, not all Owner activity. After `/select`, the screen still keys its review link off `is_primary`, although selection does not set primary.       |
| `/catalogue/media-review`                 | Item-centric illustration grid/detail, selection history, suitability decision and cohort readiness/publication   | Reviewer or Owner; selection/publication controls Owner-only                                                            | This is not the raw media moderation queue. It carries item suitability and cohort publication. A cohort is available only after an exact scope is selected. The list calculates filtered state in memory before slicing. |
| `/catalogue/duplicates`                   | Discover candidates, compare, preview affected graph and conflicts, execute confirmed merge                       | Reviewer/Owner preview; Owner execute                                                                                   | Preview is fingerprint-protected. It is a separate canonical-identity workflow, not a media cleanup shortcut.                                                                                                             |
| `/catalogue/logos`                        | Upload rights-documented manufacturer/series/group logo, activate replacement, disable active logo                | Owner                                                                                                                   | Logo activation is immediate and separate from vehicle-image cohort publication.                                                                                                                                          |

### Current Owner flow

1. Create or edit at `/catalogue/manage`; save remains a draft.
2. Publish the canonical record separately when its facts and parent states are ready.
3. Follow **Review or upload images** to `/catalogue/media` with the item UUID.
4. Create an upload intent, send the file directly to private object storage, finalize immutable
   rights evidence, then poll own submissions while processing runs.
5. On the uploader history screen, technically approve and explicitly select the candidate. The
   backend selection action does not set `is_primary`, while this screen exposes the suitability
   link only for a primary row; the Owner may need to navigate to `/catalogue/media-review?item=...`
   through the shared navigation. The unused `/primary` API is not an implied step.
6. In item-centric illustration review, record or receive a `suitable` decision for the exact
   selection.
7. Select an exact manufacturer/series/presentation-group scope and publish only when every member
   is ready.

### Current Reviewer flow

1. Use the item-centric illustration screen to inspect the selected candidate, media/decision
   history and generated-attempt QA.
2. Inspect an item selection and record `suitable` or `replacement_required` using the current
   selection fingerprint and item lock version.
3. Inspect cohort readiness and duplicate merge previews; never publish or execute a merge.

The backend also supports a raw pending-media queue, evidence detail, reject and bounded illustration
actions (`regenerate`, identity review, reference review, leave missing) for Reviewer/Owner. No
current routed Angular page calls those queue/action service methods. R2B/R2C must treat this as a
missing surface, not claim that `/catalogue/media-review` already exposes it.

### Current replacement/correction flow

1. Preserve the old media, selection, decision and publication rows.
2. Upload and process a new candidate with a new rights declaration.
3. Owner approves and explicitly selects the new candidate.
4. Selection supersedes the old active selection and decision; the old public snapshot fails closed.
5. Reviewer or Owner decides suitability on the new fingerprint.
6. Owner republishes the now-complete cohort, appending a new publication and snapshot; the previous
   active publication is revoked as superseded.

Hiding currently approved media also fails the public status check. Restoring it does not make it
primary and does not silently renew a stale selection/decision/publication.

## Target workspace information architecture

R2 should use one navigation shell over the existing routes, not a replacement backend or a second
admin application.

```text
Catalogue administration
|- Records        /catalogue/manage
|  |- Manufacturers
|  |- Series
|  `- Models
|- Images         /catalogue/media?catalogueItemId=...
|- Review queue   /catalogue/media-review
|- Duplicates     /catalogue/duplicates
`- Logos          /catalogue/logos
```

### Shared workspace language

Each item workspace should show five compact, independently labelled badges rather than one
misleading progress status:

- **Record:** Draft / Published / Archived;
- **Media:** Uploading / Processing / Needs technical review / Approved / Hidden / Failed;
- **Selected candidate:** None / current media ID with source;
- **Suitability:** Needs review / Suitable / Replacement required;
- **Public image:** Withheld / Published via named cohort, with the blocking reason when withheld.

The primary action area should show only role-allowed next actions. A Reviewer may see why the Owner
action is unavailable but must not receive a disabled control that suggests Reviewer authority.
Legal and technical detail should remain available through accessible disclosure panels; the
default surface should explain the next task in plain language.

### Proposed guided item flow for R2B

This is a UI proposal, not permission to implement new domain behavior:

1. **Record facts.** Create/save draft using the existing authoring API and optimistic locking.
2. **Image and rights.** Upload for the exact item; show file restrictions, content kind, source,
   licence/permission and public attribution before finalize.
3. **Processing.** Keep the item workspace open, poll the submission detail/list with bounded
   backoff, and distinguish queued, decoding, duplicate and failed states.
4. **Technical review.** Link to the existing review evidence. Owner approves; Reviewer may reject
   or route a bounded non-publishing action.
5. **Candidate and suitability.** Owner explicitly selects an approved candidate; Reviewer or Owner
   records suitability on the exact fingerprint.
6. **Cohort readiness.** Show which cohort and which other members block readiness. Only Owner gets
   publish/unpublish actions.
7. **Public verification.** After publication, read the public projection and display its result;
   do not infer public visibility merely from a successful mutation response.

R2B must not implement domain-level changes until ADR-R2-001 is decided by the Owner. A purely
presentational guided flow may be reviewed against existing semantics, but any new combined
mutation, altered selection meaning, cohort rule or public gate is stopped.

## State UX contract

### Loading and processing

- Use skeleton/compact status rows for list and detail fetches; never render an empty queue while a
  request is unresolved.
- Preserve the selected item and filters in route query parameters so reload/back/bookmark work.
- Show upload transfer separately from server processing. A completed object-store upload is not a
  completed submission.
- Poll only active statuses (`awaiting_upload`, `quarantined`, `processing`) with bounded backoff;
  stop on terminal state, route change or component destruction. Provide a manual refresh.
- Do not describe every pending image as needing regeneration. Ordinary photographs and generated
  illustrations have different review actions and evidence.

### Empty, error and stale states

- Empty states must distinguish no records, no filter matches, no selected item and a cohort with no
  eligible members.
- Preserve backend error codes and map them to a concise next step. Rights-evidence, stale review,
  stale item facts, incomplete cohort, retry limit and storage errors are not interchangeable.
- A 409/412 authoring conflict must reload/compare; never silently overwrite.
- A stale media review fingerprint or suitability fingerprint must reload exact bytes/facts; never
  automatically retry the mutation with a new fingerprint.
- Storage-read failures must not turn into a false `no image` decision. Show a retryable service
  error while the server continues to fail closed publicly.

### Queue at current and larger scale

The media review endpoint is server-paged and prioritizes actionable illustration corrections,
granularity, plan reuse and canonical name. The illustration item endpoint currently loads all
matching rows, derives states in memory, then slices to 24. R2B can reuse it for guided work, but R2C
should define a server-paged aggregate queue before relying on it for materially larger catalogues.

The future queue should:

- filter independently by editorial, media, selection, suitability and public state;
- expose reason codes and counts, not only colour;
- retain manufacturer/series/group scope, search and current item in the URL;
- support previous/next review without losing position;
- show Owner-only and Reviewer-allowed actions accurately;
- batch navigation, not batch irreversible mutations;
- expose owner-wide processing/failure history instead of only the current uploader's submissions;
- keep media/decision/publication history available from an item detail.

## Role contract

This is a UI restatement of ADR-R1-001, not a new authorization policy.

| Operation                                           | Guest | Ordinary User | Catalogue Reviewer | Owner Admin |
| --------------------------------------------------- | ----: | ------------: | -----------------: | ----------: |
| Read published Catalogue and eligible public image  |   Yes |           Yes |                Yes |         Yes |
| Create/edit/publish/archive canonical record        |    No |            No |                 No |         Yes |
| Upload/finalize new shared Catalogue media          |    No |            No |                 No |         Yes |
| Inspect media/review evidence                       |    No |            No |                Yes |         Yes |
| Reject / bounded non-publishing illustration action |    No |            No |                Yes |         Yes |
| Approve/hide/restore/set primary/select media       |    No |            No |                 No |         Yes |
| Record suitability                                  |    No |            No |                Yes |         Yes |
| Inspect cohort readiness                            |    No |            No |                Yes |         Yes |
| Publish/unpublish cohort                            |    No |            No |                 No |         Yes |
| Preview duplicate merge                             |    No |            No |                Yes |         Yes |
| Execute duplicate merge                             |    No |            No |                 No |         Yes |
| Manage logos/material exports                       |    No |            No |                 No |         Yes |

Existing own-submission read/withdraw endpoints remain compatibility access for authenticated users
who have historical rows; ordinary users cannot create new Catalogue media.

## Reusable API matrix

### Canonical authoring

| API                                                                                 | Role  | Reuse in R2                                                                                            |
| ----------------------------------------------------------------------------------- | ----- | ------------------------------------------------------------------------------------------------------ |
| `GET /api/v1/catalogue/authoring/overview`                                          | Owner | Workspace counts by editorial state.                                                                   |
| `GET /api/v1/catalogue/authoring/manufacturers`, `/series`, `/items`, `/items/page` | Owner | Selectors and record lists; prefer paged items. Manufacturer/series endpoints are currently unbounded. |
| `GET /api/v1/catalogue/authoring/manufacturers/{id}`, `/series/{id}`, `/items/{id}` | Owner | Exact editor reload after conflict/deep link.                                                          |
| `POST /api/v1/catalogue/authoring/manufacturers`, `/series`, `/items`               | Owner | Create draft only.                                                                                     |
| `PATCH /api/v1/catalogue/authoring/{kind}/{id}`                                     | Owner | Update with `expected_lock_version`.                                                                   |
| `POST /api/v1/catalogue/authoring/{kind}/{id}/publish`, `/archive`                  | Owner | Explicit editorial lifecycle action with `expected_lock_version`.                                      |
| `GET /api/v1/catalogue/exports/materials/plan`, `/materials`                        | Owner | Keep as source-material operation; do not fold into public media.                                      |

### Upload, processing and moderation

| API                                                           | Role                          | Reuse in R2                                                                     |
| ------------------------------------------------------------- | ----------------------------- | ------------------------------------------------------------------------------- |
| `POST /api/v1/catalogue/media/items/{itemId}/upload-intent`   | Owner                         | Idempotent exact-item upload start.                                             |
| `POST /api/v1/catalogue/media/{mediaId}/finalize`             | Owner, same uploader          | Freeze rights declaration and enqueue processing.                               |
| `GET /api/v1/catalogue/media/submissions`, `/{mediaId}`       | Authenticated, own rows       | Poll/history for the uploader; insufficient for an owner-wide operations queue. |
| `POST /api/v1/catalogue/media/submissions/{mediaId}/withdraw` | Authenticated, own active row | Preserve historical compatibility; do not advertise as ordinary-user creation.  |
| `GET /api/v1/catalogue/review/media/queue`, `/{mediaId}`      | Reviewer or Owner             | Evidence/moderation queue; views are `review`, `approved`, `hidden`.            |
| `POST /api/v1/catalogue/review/media/{mediaId}/approve`       | Owner                         | Technical approval with review fingerprint and derivative check.                |
| `POST .../{mediaId}/reject`, `/illustration-action`           | Reviewer or Owner             | Reject or bounded generated-illustration routing.                               |
| `POST .../{mediaId}/hide`, `/unhide`, `/primary`, `/select`   | Owner                         | Moderation, legacy primary, and explicit selection remain separate actions.     |

### Suitability and cohort publication

| API                                                               | Role              | Reuse in R2                                                                |
| ----------------------------------------------------------------- | ----------------- | -------------------------------------------------------------------------- |
| `GET /api/v1/catalogue/review/illustrations/items`, `/items/{id}` | Reviewer or Owner | Item state, selection, decision/public reason and history.                 |
| `PUT /api/v1/catalogue/review/illustrations/items/{id}/decision`  | Reviewer or Owner | Suitability bound to expected selection fingerprint and item lock version. |
| `GET /api/v1/catalogue/review/illustrations/cohorts/{kind}/{key}` | Reviewer or Owner | Exact readiness fingerprint/counts and `active/update_required/revoked/unpublished` state. |
| `POST .../cohorts/{kind}/{key}/publish`                           | Owner             | Requires `expected_readiness_fingerprint`; stale preview is `409`; no item-level bypass. |
| `POST .../cohorts/{kind}/{key}/unpublish`                         | Owner             | Explicit reason; preserves immutable publication/member history.           |

### Duplicates, logos and public verification

| API                                                           | Role                 | Reuse in R2                                                                                                 |
| ------------------------------------------------------------- | -------------------- | ----------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/catalogue-merge-reviews/candidates/{itemId}`     | Reviewer or Owner    | Deterministic duplicate candidates/signals.                                                                 |
| `POST /api/v1/catalogue-merge-reviews/preview`                | Reviewer or Owner    | Fingerprinted differences, conflicts, affected graph and planned actions.                                   |
| `POST /api/v1/catalogue-merge-reviews/execute`                | Owner                | Confirmed canonical merge only.                                                                             |
| `GET /api/v1/catalogue/logos`; upload-intent/finalize/disable | Owner                | Separate rights-documented logo lifecycle.                                                                  |
| `GET /api/v1/catalogue/items`, `/items/{id}`                  | Optional auth/public | Verify the actual public record/image projection; not an admin-state source.                                |
| `GET /api/v1/catalogue/media/items/{id}/gallery`              | Authenticated        | Uses the same cohort-gated projection; public pages do not require it because list/detail embed image DTOs. |

## Provenance and history invariants

R2 must preserve rather than overwrite:

- Catalogue UUIDs, canonical names, aliases, source records and contribution history;
- media original target, submitter, immutable rights declaration, checksum, original and derivative
  identities, moderation reason and timestamps;
- generated job, plan, reference and attempt lineage;
- append-only selection and suitability histories, including superseded rows;
- cohort publication and immutable membership snapshots, including revocation reason;
- merge record, preview fingerprint, audit events and the duplicate tombstone;
- logo source/author/rightsholder/legal note/checksum and disabled history.

A replacement is a new candidate plus new selection/decision/publication history. A correction to
rights evidence after finalize requires a replacement submission; the current declaration is
immutable. UI convenience must never turn replacement into destructive overwrite.

## Duplicate and logo boundaries

Duplicate preview finds same-manufacturer candidates using shared normalized identity/aliases or
series/issue signals. It blocks incompatible manufacturer, brand, series, scale, prototype, colour,
release facts, variant collisions, conflicting illustration targets and insufficient identity.
Execution locks both Catalogue items, rebuilds and verifies the preview fingerprint, rewires the
canonical graph and media, preserves the duplicate as a tombstone and appends audit history.

The preview fingerprint currently does not cover media-selection, suitability-decision or cohort-
publication rows, and execution does not rewire those histories. Media rows move while historical
selection/decision rows remain attached to their original item identities. R2 must display this
truth and must not invent a post-merge media outcome; any semantic change belongs in ADR-R2-001 or
a dedicated follow-up ADR.

Logos use their own aggregate and object prefix. Finalization validates and immediately activates a
new row while disabling the previous active row for the target. Missing/disabled logo falls back to
text and never blocks vehicle-media publication. There is no reason to put logos in the five-axis
vehicle illustration stepper.

## Reviewable package plan

### R2A — workspace foundation (authorized now)

- one clear administrative navigation across existing routes;
- record editor discoverability, mobile focus/navigation and entity-specific headings;
- obvious required manufacturer and Save-disabled reasons;
- canonical-name/immutability guidance before save;
- concise disclosure of technical/legal guidance;
- no backend/domain/role/publication changes.

### R2B.1 — publication contract and safety (implemented)

- accepted layered fail-closed terminology and active-selection authority;
- aligned all three cohort membership rules;
- added mandatory expected readiness fingerprint and transactional scope/member recheck;
- added bounded current-membership/selection/decision/checksum public validation;
- added `active`, `update_required`, `revoked`, and `unpublished` management states.

### R2B.2 — guided item media flow (proposed next UI slice)

- item workspace status rail for all five axes;
- upload/right-evidence/processing/review/select/suitability/cohort guidance using existing APIs;
- precise blocking reasons and post-action public verification;
- append-only replacement flow;
- submit the currently displayed readiness fingerprint and reload on stale conflict;
- use the R2B.1 API contract without a combined mutation or item-level publication bypass.

**Stop:** R2B.2 must not add combined publication mutations, item-level publication, new Reviewer
powers or another selection state machine.

### R2C — scalable queue and audit visibility

- server-paged aggregate work queue and counts across independent axes;
- Owner-wide in-flight/failed/rejected/withdrawn history;
- cohort publication history/read-only audit projection;
- durable URL filters, previous/next workflow and accessible bulk navigation;
- no mass approval, suitability or publication mutation.

### R2D — duplicate, logo and provenance integration

- bring duplicate preview and logo management into the shared shell without combining their domain
  lifecycles;
- item activity/provenance timeline across authoring, media, selection, decision and publication;
- make merge effects on media history understandable;
- retain Reviewer preview versus Owner execute and Owner-only logo activation.

## Known blockers and contract gaps

R2B.1 resolves the publication boundary. Remaining gaps are UI/scale/merge work, not permission to
silently change domain semantics.

1. `is_primary` and active selection can diverge after an explicit selection exists. The current
   upload/history page calls `/select` but gates its suitability-review link on `is_primary`;
   `/primary` exists in the service/API but has no Catalogue frontend caller.
2. Illustration review summary includes draft/archived items and tests only selection/decision
   matching; cohort readiness additionally tests approval and all derivatives.
3. There is no unified workspace DTO, Owner-wide in-flight media queue, cohort history endpoint or
   durable Reviewer-recommendation/countersignature state. The raw media review queue/reject/action
   APIs exist but have no routed Angular surface.
4. Merge execution remains unchanged. ADR-R2-001 now requires history to stay on original UUIDs,
   no automatic publication transfer, and a new checkpoint for affected survivor media in R2D.
5. Logo history exposes `failed` as a model state but finalize failures do not provide the same
   durable processing/history surface as CatalogueMedia; logos remain a separate R2D concern.

## Source and regression map

The line ranges below identify the audited implementation at the runtime checkpoint; later edits may
move them.

| Concern                            | Primary implementation                                                                                                                                                                  | Existing regression evidence                                                                                                                                                |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Editorial models and authoring     | `backend/src/scale_model_collection/models.py:1775-2012`; `api/catalogue_authoring.py:324-862`; `catalogue_content_revisions.py:21-118`                                                 | `backend/tests/integration/test_catalogue_authoring.py:15-227`; `test_catalogue_authoring_migration.py:13`                                                                  |
| Media model, upload and moderation | `models.py:318-328,3870-4051,4508-4520`; `api/catalogue_media.py:730-1665`; `catalogue_media.py:278-624`                                                                                | `backend/tests/integration/test_catalogue_media.py:320-1846`                                                                                                                |
| Selection, suitability and cohorts | `models.py:4054-4260,4460-4505`; `catalogue_media_review.py:63-660`; `api/catalogue_illustration_review.py:197-753`                                                                     | `backend/tests/unit/test_catalogue_media_review_workflow.py:19-82`; `test_catalogue_public_media.py:27-108`; integration cohort tests at `test_catalogue_media.py:938-1147` |
| Public Catalogue projection        | `api/catalogue.py:640-939`; `catalogue_media.py:252-270`; `catalogue_media_review.py:587-660`                                                                                           | `backend/tests/unit/test_catalogue_public_media.py:27-108`; integration withheld-after-suitability case at `test_catalogue_media.py:320-365`                                |
| Illustration factory lineage       | `models.py:4538-4784`; `catalogue_illustration_factory.py:1815-1857`                                                                                                                    | Generated moderation and queue cases in `backend/tests/integration/test_catalogue_media.py`                                                                                 |
| Duplicate merge                    | `api/catalogue_merges.py:189-264`; `catalogue_merges.py:172-1152`; migration `20260904_0019_catalogue_item_merges.py`                                                                   | `backend/tests/integration/test_catalogue_merges.py:272-732`; media merge cases at `test_catalogue_media.py:1648-1846`                                                      |
| Logos                              | `models.py:4263-4326`; `api/catalogue_logos.py:51-357`; migrations `20261021_0058_catalogue_logos.py`, `20261021_0059_catalogue_logo_own_artwork.py`                                    | `backend/tests/integration/test_catalogue_media.py:754-908`; `test_catalogue_logo_migration.py:11`                                                                          |
| Frontend routes/services           | `frontend/src/app/app.routes.ts:288-343`; `core/catalogue-authoring.service.ts`; `core/catalogue-media.service.ts`; `core/catalogue-merge.service.ts`; `core/catalogue-logo.service.ts` | Page/component specs and R2A browser matrix are reported in the R2A package report.                                                                                         |

Relevant additive migrations are `20260905_0020_catalogue_media.py`,
`20260913_0021_catalogue_illustration_factory.py`, `20261020_0054_catalogue_review_workflow.py`,
`20261021_0055_catalogue_authoring.py`, `20261021_0057_catalogue_media_manufacturer_scope.py`,
`20261021_0058_catalogue_logos.py`, `20261021_0059_catalogue_logo_own_artwork.py` and
`20261022_0060_catalogue_placeholders.py`.

## R2B.1 conclusion

R2B.1 resolves the domain decision and hardens the boundary. R2B.2 may now build the compact guided
UX against this exact API, while R2C scale and R2D merge execution remain separately scoped.
