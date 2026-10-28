# R2 Catalogue Administration Workspace Blueprint

**Status:** R2A + R2B.1 + R2B.2A + R2B.2B + Polish + R2B.2C + R2C.1 + R2C.2 +
R2D.1 + R2D.2A + R2D.2B implemented; R2D.2C/D proposed

**Audit date:** 2026-10-28

**Runtime checkpoints:** R2A `c5598b8b06297ea28855534eef9887ff67fe43f2`; R2B.1
`2cd08c83147eda7646a4cf29b533a094df52b5f8`; R2B.2A
`d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`; migration/real-browser verification
`cff87f319414bc00f21d1abf90d7975e8aad42ed`; R2B.2B design
`e23b8096d609321191c81c8e7f61e97d76b21f74`; guided workspace
`1a188dff775335574adea54834740a1e38a71640`; visual polish
`8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`; R2B.2C backend
`a83e21f68e224bcf3671c383a98f6f41d78ae4c8`; workspace
`958ae32b28de0ca4b847aa1105eb9de21c2c33ad`; R2C.1 queue/preview
`3fa485dfcd62fc06c7b53057a124ddc2faaa2c0a`; R2C.2 backend/migration `da443c2`;
frontend/acceptance `435329d`; R2D.1 merge safety `ae4b0b4`; Owner/Reviewer UX `b9e5bcf`;
R2D.2A build hygiene `529c11c`; real merge acceptance `2569998`

**Governance:** [ADR-R1-001](../adr/ADR-R1-001-catalogue-governance.md) remains authoritative for
roles, including the R2B.2A global-media read-only amendment for Reviewer.
[ADR-R2-001](../adr/ADR-R2-001-catalogue-media-publication-boundary.md) retains the five-layer and
historical cohort contract; [ADR-R2-002](../adr/ADR-R2-002-independent-item-media-publication.md)
defines the normal independent item checkpoint and compatibility precedence. The implemented
one-intent alternative is bounded by
[ADR-R2-003](../adr/ADR-R2-003-owner-quick-publish.md). Selective independent execution is bounded
by [ADR-R2-004](../adr/ADR-R2-004-durable-selective-batch-publication.md).
Duplicate merge/publication compatibility is bounded by
[ADR-R2-005](../adr/ADR-R2-005-duplicate-merge-publication-safety.md).

## Purpose and boundary

R2 should present one understandable administrative workspace without inventing a second Catalogue
or flattening the existing domain into a false linear state machine. The desired human journey is:

> Create record -> add image and rights evidence -> inspect -> decide -> publish -> replace or
> correct without losing history.

The runtime implements that journey through five independent state axes. R2B.2A changes the fifth
axis from mandatory complete-cohort publication to a normal per-item checkpoint with legacy cohort
compatibility and narrows global-media mutations to Owner. R2B.2B now presents the five axes as one
guided Owner surface without flattening them or chaining independent mutations.

R2B.2B Polish makes that surface candidate-first and mobile-task-first. R2B.2C implements the
ADR-R2-003 Owner-only **Save and publish** intent, orchestrating the same separately evidenced
operations after processing while **Save as candidate** remains deferred/manual.

R2C.1 adds a server-paged visual queue and exact, bounded, read-only multi-item preview. R2C.2 adds
one Owner-authorized durable command over those exact preview fingerprints. It does not alter the
five state axes: every item still uses the ordinary ADR-R2-002 checkpoint and receives an
independent result.

R2D.1 extends exact preview authorization across the canonical graph and all media-publication
workflows, then presents those consequences as a readable Keep/Merge comparison. It preserves
original-UUID decision/publication history and never converts moved media into public authority.

R2D.2A restores the real optimized localized web/native build under unchanged budgets and adds one
guarded current-source browser merge with database verification. Its
[R2D.2 administration contract](R2D2-catalogue-administration-contract.md) documents, but does not
implement, the remaining logo, timeline and Owner-wide media-audit slices.

This document is a static code-and-contract audit, not evidence that production has the same SHA or
data. No production data, media, deployment, migration or mass generation was used.

## Actual lifecycle: five independent axes

The word "published" currently appears in more than one domain. UI copy must always name the axis.

| Axis                                    | Durable state / identity                                                                                                                              | Who changes it                                                                              | Important transitions and guards                                                                                                                                                                                                                                                                                                                                                          |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Catalogue editorial state            | Manufacturer, Series and CatalogueItem each have `draft`, `published`, `archived` plus `lock_version`                                                 | Owner Admin                                                                                 | HTTP create starts in `draft`. Every update/publish/archive carries `expected_lock_version`; stale writes fail with 409. Series publication requires a published manufacturer. Item publication requires a published manufacturer and, when present, a published series. A parent with published children cannot be archived. Item publish/archive appends content-revision snapshots.    |
| 2. CatalogueMedia processing/moderation | `awaiting_upload`, `quarantined`, `processing`, `pending_review`, `approved`, `rejected`, `withdrawn`, `hidden`, `duplicate`, `failed`                | Owner Admin; Reviewer read-only                                                             | Finalize freezes the rights declaration and queues durable processing. The worker decodes bytes, strips metadata, writes private original plus thumbnail/gallery/detail derivatives, and detects exact same-item bytes. Only `pending_review` with a current review fingerprint and all three derivatives can become `approved`. `hidden` and non-approved states fail public projection. |
| 3. Illustration suitability             | Append-only per-item decision history: active `suitable` or `replacement_required`; decision binds the exact selection fingerprint and media checksum | Owner Admin; Reviewer read-only                                                             | A decision requires the current item `lock_version` and selection fingerprint. `replacement_required` requires a comment. A new administrative selection or an image-significant item edit supersedes the active decision. Suitability is an editorial assessment, not publication.                                                                                                       |
| 4. Current candidate selection          | At most one active `CatalogueItemMediaSelection` per item; source `factory`, `manual_upload`, or `migration`                                          | Owner explicitly selects; legacy/factory fallback may be resolved before a row is persisted | Resolution order is persisted active selection, then selected attempt of a `published` illustration job, then approved direct `is_primary` media. Fingerprint is SHA-256 over item ID, media ID, attempt ID and content checksum. Explicit selection appends a row and supersedes the previous selection and decision.                                                                    |
| 5. Item/publication gate                | Latest append-only `CatalogueMediaItemPublication`; historical `CatalogueMediaCohortPublication` fallback only when no item event exists              | Owner Admin publishes/revokes; Reviewer and Owner inspect readiness                         | One ready item publishes under `catalogue-media-item-v1` with exact selection/decision/checksum, current rights/review, derivatives and item facts. Latest item revoke/staleness blocks cohort fallback. Untouched legacy cohort members retain `complete-reviewed-series-v1` compatibility.                                                                                              |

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
pending_review/duplicate --Owner reject----------------> rejected
approved --Owner hide----------------------------------> hidden
hidden --Owner restore---------------------------------> approved (not primary)
active pre-review state --original submitter withdraw--> withdrawn
```

Rejected, withdrawn and failed object sets are queued for cleanup. Approved/hidden evidence and
history are retained. An approved row may be marked `is_primary`, but primary and explicit current
selection are distinct concepts; the UI must not label them as synonyms.

### Selection and decision invalidation

Selection is append-only. Selecting a different approved candidate retires the previous active
administrative selection and suitability decision. Before a persisted selection exists, the
resolver may use a published factory attempt or approved primary as a fallback. Item or historical
cohort publication materializes such a fallback as a selection snapshot.

After a persisted selection exists, changing only `is_primary` does not change that active
selection. A replacement workflow therefore needs the explicit `/select` action, a new suitability
decision and a new item checkpoint; it cannot rely on `/primary` alone. ADR-R2-002 deliberately
retains both concepts. A different replacement can be staged while the frozen previous checkpoint
serves its still-valid bytes; changing the published candidate's own evidence fails closed.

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

1. The latest per-item event is a matching `catalogue-media-item-v1` publish; or, only when no item
   event exists, a valid `complete-reviewed-series-v1` cohort snapshot contains the item.
2. The item remains published, non-merged and has currently published required parents.
3. The frozen item facts still match.
4. The checkpoint checksum equals the referenced canonical media checksum.
5. Its exact selection/fingerprint and exact `suitable` decision still match the checkpoint.
6. The canonical media row (`duplicate_of_id` target or the row itself) remains `approved`, visible
   and has the matching technical and canonical rights/review fingerprints.
7. The derivative manifest still matches and the exact requested derivative row exists.
8. Object storage can issue a short-lived read grant for that derivative.

If any check fails, the public projection omits the image and the client uses the placeholder. It
does not expose the private original, storage key, submitter identity, reviewer identity or internal
rights evidence. Public attribution is included only in the allowlisted image projection.

The public projector unions item-event and cohort candidates and validates them in bounded item
batches. It does not recompute readiness on every Catalogue read. Item publish-time freshness is
enforced by a mandatory token binding current technical readiness plus the latest event and by the
transactional CatalogueItem lock. Historical cohort publication retains ADR-R2-001 scope/member
locks.

## Why `suitable` does not always produce a publish action or public image

`suitable` is one item's decision on one exact selection. It is not an authorization to publish.

- Reviewer can inspect suitability but cannot record or publish it. Both mutations are Owner-only
  under amended ADR-R1-001.
- The item may still be draft/archived, have an invalid parent, or lack current technical approval,
  rights/provenance review, complete derivatives or an explicit Owner checkpoint.
- A selected row can be hidden/unapproved or lack one of the three required derivatives even while
  an older suitability decision remains visible in the lightweight review summary.
- `publication_state=active` requires the latest item checkpoint to match current technical
  readiness. Different-candidate staging produces `replacement_staged`; invalidation produces
  `update_required`; explicit withdrawal produces `revoked`; cohort-only compatibility is
  `legacy_cohort`.

Integration tests cover `suitable` remaining withheld until an exact Owner item checkpoint. The
item checkpoint is the approved publication path, not a bypass of technical or rights predicates.

## Current screens and flows

All route examples are locale-prefixed by the application. Existing bookmarks must continue to
work.

| Route                                                              | Current purpose                                                                                                             | Role                                                                                                                    | Current dependency / limitation                                                                                                                                                                                     |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/catalogue/manage`                                                | Browse/manage manufacturer, series and item records; open the exact item workspace                                          | Owner                                                                                                                   | The legacy master/detail editor remains for compatibility and specialist record work; model create/edit actions now link to the guided workspace.                                                                   |
| `/catalogue/manage/items/new` and `/catalogue/manage/items/{uuid}` | Create or resume one model through facts, manual media, review, exact publication and public verification                   | Owner; Reviewer read-only for an existing UUID                                                                          | This is the R2B.2B primary one-item path. R2C.1 links here from a context-preserving aggregate queue; Owner-wide processing history remains future work.                                                            |
| `/catalogue/media?catalogueItemId=<uuid>`                          | Upload one exact item's candidate, declare rights, show uploader's submission history, approve/select/open review           | Owner for new upload/finalize/approve/select; own historical reads/withdraw remain authenticated compatibility behavior | Direct upload plus worker polling; history is scoped to the current user, not all Owner activity. After `/select`, the screen still keys its review link off `is_primary`, although selection does not set primary. |
| `/catalogue/media-review`                                          | Server-paged candidate-first queue, exact detail/history, bounded preview, selective publication and durable result history | Reviewer read-only for preview/results; Owner alone authorizes publication                                              | R2C.1 stores filters/page/focus/selection in the URL; R2C.2 adds one durable command for exact preview fingerprints without mass approval/selection/suitability.                                                    |
| `/catalogue/duplicates`                                            | Search readable records, compare facts/images, preview affected graph/public consequences and execute confirmed merge       | Reviewer/Owner preview; Owner execute                                                                                   | R2D.1 exact preview covers selection/suitability/publication/Quick/batch state; active workflows block, technical IDs are disclosed and publication never transfers.                                                |
| `/catalogue/logos`                                                 | Upload rights-documented manufacturer/series/group logo, activate replacement, disable active logo                          | Owner                                                                                                                   | Logo activation is immediate and separate from vehicle-image cohort publication.                                                                                                                                    |

### Current Owner flow

1. Open **Create model** or an exact existing model workspace from Records/Review.
2. Save facts as a draft; creation replaces `new` with the stable UUID without losing component
   state or the next image action.
3. Upload a rights-documented manual candidate through private object storage and wait for bounded
   worker processing, or resume an existing candidate without re-uploading.
4. Perform technical approval, explicit selection and exact-fingerprint suitability as separate
   state-driven actions.
5. Publish the canonical record with its own confirmation when required.
6. Publish the exact item image with the readiness token and its own confirmation.
7. Treat success as verified only after the public Catalogue DTO contains the eligible image and
   the browser loads the derivative. Stage later replacement beside the still-public old image.

### Current Reviewer flow

1. Use the item-centric illustration screen to inspect the selected candidate, media/decision
   history, generated-attempt QA and readiness.
2. Inspect item/cohort publication preview and blocking reasons; never mutate media, suitability or
   publication.
3. Inspect duplicate merge previews; never execute a merge.

The backend also supports a raw pending-media queue and evidence detail for Reviewer/Owner; reject
and bounded illustration actions (`regenerate`, identity review, reference review, leave missing)
are Owner-only. No current routed Angular page calls those raw queue/action service methods. R2C
must treat this as a missing aggregate Owner surface, not claim that `/catalogue/media-review` or
the guided item workspace exposes it.

### Current replacement/correction flow

1. Preserve the old media, selection, decision and publication rows.
2. Upload and process a new candidate with a new rights declaration.
3. Owner approves and explicitly selects the new candidate.
4. Selection supersedes the old active administrative selection and decision, but the old frozen
   per-item checkpoint may continue to serve its still-valid candidate.
5. Owner decides suitability on the new fingerprint.
6. Owner publishes the one ready item with its new token; the append-only event cuts the public
   projection over to the replacement.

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
- **Public image:** Withheld / Legacy cohort / Published / Replacement staged / Update required /
  Revoked, with the blocking reason when withheld.

The primary action area should show only role-allowed next actions. A Reviewer may see why the Owner
action is unavailable but must not receive a disabled control that suggests Reviewer authority.
Legal and technical detail should remain available through accessible disclosure panels; the
default surface should explain the next task in plain language.

### Implemented manual Owner flow in R2B.2B

This approved target is implemented by the exact-item workspace:

1. **Record facts.** Create/save draft using the existing authoring API and optimistic locking.
2. **Image and rights.** Upload for the exact item; show file restrictions, content kind, source,
   licence/permission and public attribution before finalize.
3. **Processing.** Keep the item workspace open, poll the submission detail/list with bounded
   backoff, and distinguish queued, decoding, duplicate and failed states.
4. **Technical review.** Show the existing review evidence; Owner approves/rejects/routes work.
   Reviewer may inspect the same evidence only.
5. **Candidate and suitability.** Owner explicitly selects an approved candidate and records
   suitability on the exact fingerprint.
6. **Item readiness.** Show the one item's exact blockers and retained token. Owner publishes or
   revokes this item without selecting a cohort or waiting for other models.
7. **Public verification.** After publication, read the public projection and display its result;
   do not infer public visibility merely from a successful mutation response.

The default surface should reduce the human workflow to **Save draft**, **Add/replace image**, and
**Review and publish**, with one current next step and a compact five-state summary. Backend calls
may remain separate. If asynchronous processing is pending, the UI reports that state rather than
success. Record and image publication outcomes are shown independently. A convenience orchestration
must not hide a partial result or weaken provenance, transaction or audit boundaries.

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

- Empty states must distinguish no records, no filter matches, no selected item, no candidate and a
  legacy cohort with no eligible members.
- Preserve backend error codes and map them to a concise next step. Rights-evidence, stale review,
  stale item facts, incomplete item/legacy cohort, retry limit and storage errors are not
  interchangeable.
- A 409/412 authoring conflict must reload/compare; never silently overwrite.
- A stale media review fingerprint or suitability fingerprint must reload exact bytes/facts; never
  automatically retry the mutation with a new fingerprint.
- Storage-read failures must not turn into a false `no image` decision. Show a retryable service
  error while the server continues to fail closed publicly.

### Queue at current and larger scale

R2C.1 makes the illustration item endpoint genuinely server-paged. Search, manufacturer, series,
queue state and trustworthy candidate source become SQL predicates; count/summary/order/offset/
limit execute before projection. Latest candidates, candidate counts, selection, suitability,
publication, derivatives and exact readiness are fetched in bounded sets for the page. A 251-item
regression proves the statement count does not grow one query per card.

The queue now:

- exposes reason codes/counts and human state, not only colour;
- retains manufacturer/series scope, search, state/source filters, page, current item and up to 20
  selected item IDs in the URL;
- restores context across reload, Back/Forward and exact workspace continuation;
- shows Owner-only mutations and Reviewer read-only behavior accurately;
- lets a protected reader select 1–20 items and request exact publication preview without implicit
  approval, selection, suitability or publication;
- shows ready/blocked totals and exact new/replacement/unchanged/withheld effects;
- keeps media/decision/publication history available from item detail.

R2C.2 now stores the Owner-only command and one independently revalidated
`success/skipped/stale/blocked/failed` result per item. The bounded batch history is available on
the same route; broader Owner-wide media processing/failure history remains future work. No result
permits a fake aggregate success or a hidden mass editorial mutation.

## Role contract

This is a UI restatement of ADR-R1-001, not a new authorization policy.

| Operation                                          | Guest | Ordinary User | Catalogue Reviewer | Owner Admin |
| -------------------------------------------------- | ----: | ------------: | -----------------: | ----------: |
| Read published Catalogue and eligible public image |   Yes |           Yes |                Yes |         Yes |
| Create/edit/publish/archive canonical record       |    No |            No |                 No |         Yes |
| Upload/finalize new shared Catalogue media         |    No |            No |                 No |         Yes |
| Inspect media/review evidence                      |    No |            No |                Yes |         Yes |
| Reject / bounded illustration action               |    No |            No |                 No |         Yes |
| Approve/hide/restore/set primary/select media      |    No |            No |                 No |         Yes |
| Record suitability                                 |    No |            No |                 No |         Yes |
| Inspect item/cohort readiness/history              |    No |            No |                Yes |         Yes |
| Publish/revoke item or legacy cohort               |    No |            No |                 No |         Yes |
| Preview duplicate merge                            |    No |            No |                Yes |         Yes |
| Execute duplicate merge                            |    No |            No |                 No |         Yes |
| Manage logos/material exports                      |    No |            No |                 No |         Yes |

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
| `POST .../{mediaId}/reject`, `/illustration-action`           | Owner                         | Reject or bounded generated-illustration routing.                               |
| `POST .../{mediaId}/hide`, `/unhide`, `/primary`, `/select`   | Owner                         | Moderation, legacy primary, and explicit selection remain separate actions.     |

### Suitability and publication

| API                                                               | Role              | Reuse in R2                                                                                                  |
| ----------------------------------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------ |
| `GET /api/v1/catalogue/review/illustrations/items`, `/items/{id}` | Reviewer or Owner | Item state, selection, decision/public reason and history.                                                   |
| `PUT /api/v1/catalogue/review/illustrations/items/{id}/decision`  | Owner             | Suitability bound to expected selection fingerprint and item lock version.                                   |
| `GET .../items/{id}/publication`                                  | Reviewer or Owner | Exact item blockers/token and `unpublished/legacy_cohort/active/replacement_staged/update_required/revoked`. |
| `POST .../items/{id}/publication/publish`                         | Owner             | Exact latest-event-bound token; atomic item recheck and idempotent success.                                  |
| `POST .../items/{id}/publication/revoke`                          | Owner             | Append-only explicit reason; item event has priority over cohort fallback.                                   |
| `GET /api/v1/catalogue/review/illustrations/cohorts/{kind}/{key}` | Reviewer or Owner | Exact readiness fingerprint/counts and `active/update_required/revoked/unpublished` state.                   |
| `POST .../cohorts/{kind}/{key}/publish`                           | Owner             | Transitional complete-cohort compatibility; requires exact readiness fingerprint.                            |
| `POST .../cohorts/{kind}/{key}/unpublish`                         | Owner             | Explicit reason; preserves immutable publication/member history.                                             |

### Duplicates, logos and public verification

| API                                                           | Role                 | Reuse in R2                                                                           |
| ------------------------------------------------------------- | -------------------- | ------------------------------------------------------------------------------------- |
| `GET /api/v1/catalogue-merge-reviews/candidates/{itemId}`     | Reviewer or Owner    | Deterministic duplicate candidates/signals.                                           |
| `POST /api/v1/catalogue-merge-reviews/preview`                | Reviewer or Owner    | Fingerprinted differences, conflicts, affected graph and planned actions.             |
| `POST /api/v1/catalogue-merge-reviews/execute`                | Owner                | Confirmed canonical merge only.                                                       |
| `GET /api/v1/catalogue/logos`; upload-intent/finalize/disable | Owner                | Separate rights-documented logo lifecycle.                                            |
| `GET /api/v1/catalogue/items`, `/items/{id}`                  | Optional auth/public | Verify the actual public record/image projection; not an admin-state source.          |
| `GET /api/v1/catalogue/media/items/{id}/gallery`              | Authenticated        | Uses the same item-first/cohort-compatible projection; public pages embed image DTOs. |

## Provenance and history invariants

R2 must preserve rather than overwrite:

- Catalogue UUIDs, canonical names, aliases, source records and contribution history;
- media original target, submitter, immutable rights declaration, checksum, original and derivative
  identities, moderation reason and timestamps;
- generated job, plan, reference and attempt lineage;
- append-only selection and suitability histories, including superseded rows;
- per-item publication/revocation events and cohort publication/member snapshots, including
  reasons and exact frozen fingerprints;
- merge record, preview fingerprint, audit events and the duplicate tombstone;
- logo source/author/rightsholder/legal note/checksum and disabled history.

A replacement is a new candidate plus new selection/decision/publication history. A correction to
rights evidence after finalize requires a replacement submission; the current declaration is
immutable. UI convenience must never turn replacement into destructive overwrite.

### Adjacent approved contracts

- **Manual and factory:** manual upload is always available and never requires a factory rerun.
  Future R7 candidates enter the same media/provenance/review path with source, rule/model version,
  evidence and operator actions recorded. Narrow operational tooling may recommend; only Owner
  publishes.
- **Personal CollectionItem display (R3):** ready private primary/ordered photo wins; otherwise use
  an eligible published Catalogue photograph or prototype illustration with a truthful label;
  otherwise use the placeholder. Deleting the last private photo restores fallback and relinking
  changes it. A load failure is not absence. This is set-wise display resolution, never a byte copy
  or permission transfer, and never exposes private media in public DTOs.

## Duplicate and logo boundaries

Duplicate preview finds same-manufacturer candidates using shared normalized identity/aliases or
series/issue signals. It blocks incompatible manufacturer, brand, series, scale, prototype, colour,
release facts, variant collisions, conflicting illustration targets and insufficient identity.
Execution locks both Catalogue items, rebuilds and verifies the preview fingerprint, rewires the
canonical graph and media, preserves the duplicate as a tombstone and appends audit history.

The preview fingerprint currently does not cover media-selection, suitability-decision, per-item
publication or cohort-publication rows, and execution does not rewire those histories. Media rows
move while historical selection/decision/publication rows remain attached to their original item
identities. R2 must display this truth and must not invent a post-merge media outcome; ADR-R2-001/
ADR-R2-002 require a fresh survivor checkpoint when affected.

Logos use their own aggregate and object prefix. Finalization validates and immediately activates a
new row while disabling the previous active row for the target. Missing/disabled logo falls back to
text and never blocks vehicle-media publication. There is no reason to put logos in the five-axis
vehicle illustration stepper.

## Reviewable package plan

### R2A — workspace foundation (implemented)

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

### R2B.2A — item publication foundation (implemented)

- accepted ADR-R2-002 and the amended ADR-R1-001 Reviewer role;
- added append-only item publish/revoke events and exact item concurrency;
- made item events authoritative over historical cohort fallback;
- implemented safe different-candidate staging and same-candidate fail-closed invalidation;
- preserved public query budget, cohort history, manual upload and legacy selection fallback;
- recorded R2C batch, R3 personal-photo and R7 factory integration contracts.

### R2B.2B — compact manual Owner flow (implemented)

- one item workspace with **Save draft**, **Add/replace image**, and **Review and publish**;
- upload/right-evidence/processing/review/select/suitability/item-readiness guidance;
- comparison of existing/new candidates and return-to-queue context;
- precise blockers, stale reload and real post-action public verification;
- RU/EN, Light/Dark, keyboard/focus and desktop/tablet/390/320 acceptance against a real isolated
  API/storage stack.

R2B.2B passed real isolated Owner/Reviewer API/storage/worker acceptance without combining backend
success, adding Reviewer writes, invoking the factory or touching real candidates.

### R2B.2B Polish — candidate-first visual hierarchy (implemented)

- candidate replaces an empty public placeholder when no public image exists;
- current task/result and image precede collapsed technical detail on mobile;
- published state is complete with one optional replacement action;
- candidate count/navigation, persisted choice and accessible enlargement;
- truthful RU/EN empty, processing, review, replacement and completion copy.

### R2B.2C — Owner Quick Publish (implemented)

- **Save and publish** stores one durable exact-item Owner authorization;
- after technical processing, a narrow worker performs independently audited approval, selection,
  suitability and item publication only while exact locks/fingerprints remain current;
- **Save as candidate** keeps the current deferred path;
- stale/failure stops honestly, the valid old public replacement remains, and success requires
  public DTO/derivative verification;
- no factory, batch queue, Reviewer mutation or production scope.

The durable intent records exact authorization and status before upload. The ordinary processing
job binds accepted bytes, then a narrow fenced worker resumes technical approval, selection,
suitability, optional exact draft publication, item checkpoint and public projection/derivative
verification. Page reload reads that state; it does not perform the privileged chain.

### R2C.1 — scalable queue and batch preview (implemented)

- server-paged aggregate work queue and counts across independent axes;
- durable URL filters, page/focus and accessible selection of up to 20 items;
- exact selected-item publication preview with ready/blocked and
  new/replacement/unchanged/withheld effects;
- read-only Reviewer access, direct Ordinary/Guest denial;
- no mass approval, suitability or publication mutation and no false aggregate success.

### R2C.2 — selective batch publication (implemented)

- Owner-only durable command containing exact expected item-publication fingerprints;
- bounded execution in independent per-item transactions using existing locks/revalidation;
- idempotent batch identity and append-only linkage to each item publication event;
- truthful `success/skipped/stale/blocked/failed` per-item and aggregate results;
- stale/blocked items never rebind automatically and no hidden approval/selection/suitability;
- committed checkpoints enter durable verification and cannot be blindly republished after
  interruption;
- protected bounded history is read-only for Reviewer; broader item/cohort audit projection may be
  added only with bounded, privacy-safe reads.

### R2D.1 — duplicate merge safety and review UX (implemented)

- exact merge preview covers media/derivatives, selection, suitability, item/cohort publication,
  Quick Publish and selective batch state;
- active Quick Publish or unfinished active batch members block merge; execute deterministically
  locks/rebuilds and rejects a stale hash;
- media can move for administration, but original targets and all decision/publication histories
  stay bound to original UUIDs; duplicate publication never transfers;
- readable Keep/Merge search, facts, protected images and calculated consequences replace the
  UUID-first primary surface while retaining technical disclosure;
- Reviewer remains preview-only and Owner alone supplies the reason and confirms execution.

### R2D.2A — contracts and release build hygiene (implemented)

- real optimized EN/RU web/native builds now pass the unchanged 4/8 kB component-style budgets;
- cohesive media-review child components replace one 16.18 kB parent style boundary without moving
  the page to global CSS or changing publication behavior;
- the guarded real browser path proves Owner merge, stale `409`, Reviewer read-only, public survivor
  derivative, original-UUID history and transactional private-link preservation;
- the exact future contracts are recorded in
  [R2D.2 Catalogue Administration Contract](R2D2-catalogue-administration-contract.md).

### R2D.2B — Logos Administration UX & Reliability (implemented)

- bounded human target search for manufacturer, series and existing manufacturer-group keys;
- active-versus-proposed/history presentation and conditional rights fields;
- exact durable idempotent activation/disable, target-level serialization, honest authoritative
  postcondition state and safe previous-logo cutover;
- Owner-only reads/evidence/mutations; logos remain distinct from vehicle `CatalogueMedia`;
- additive migration `20261028_0065`; no public DTO expansion or historical rewrite.

### R2D.2C — Catalogue Provenance & Activity Timeline (proposed)

- bounded keyset-paged Owner/Reviewer read projection across existing authoritative records;
- no second event store, invented actor or collapse of cohort/per-item/Quick semantics;
- privacy allowlist, technical disclosure and constant-query enrichment.

### R2D.2D — Owner-wide Catalogue Media Audit (proposed)

- extend `/catalogue/media-review` with Images, Needs attention and History;
- bounded server filters/cursors and set-wise enrichment over global `CatalogueMedia` only;
- preserve R2C mutation routes, Reviewer read-only and private personal-media exclusion.

## Known blockers and contract gaps

R2B.2A resolves the independent item publication boundary, R2B.2B its bounded manual one-item
surface, Polish its visual hierarchy, R2B.2C the exact durable one-action path, R2C.1 the
server-paged queue/read-only preview, R2C.2 bounded durable selective execution, R2D.1 safe merge
integration and R2D.2A the optimized-build/real-merge acceptance gap. Remaining runtime gaps are
broader Owner-wide operational history plus logo/provenance integration; neither permits weakening
the completed boundary.

1. The compatibility upload/history page still keys one link on legacy `is_primary`, while the
   guided workspace correctly treats explicit selection as authoritative. `/primary` remains a
   separate legacy API and is not an implied step.
2. R2C.1 adds the bounded aggregate item projection, but there is no Owner-wide in-flight media
   history, item/cohort history endpoint or durable read-only Reviewer recommendation/
   countersignature state. Raw Owner reject/action APIs still have no aggregate routed surface.
3. Logo operations now provide durable bounded processing/result/failure state and operation-scoped
   reconciliation. Broader item activity correlation remains the separate R2D.2C concern.
4. Fact provenance is publicly projected per Catalogue item and domain audit events exist, but
   there is no bounded unified administrative activity contract joining these histories by links
   while preserving their separate authority and privacy rules.

## Source and regression map

The line ranges below identify the audited implementation at the runtime checkpoint; later edits may
move them.

| Concern                                | Primary implementation                                                                                                                                                                                                       | Existing regression evidence                                                                                      |
| -------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Editorial models and authoring         | `backend/src/scale_model_collection/models.py:1775-2012`; `api/catalogue_authoring.py:324-862`; `catalogue_content_revisions.py:21-118`                                                                                      | `backend/tests/integration/test_catalogue_authoring.py:15-227`; `test_catalogue_authoring_migration.py:13`        |
| Media model, upload and moderation     | `models.py:318-328,3870-4051,4508-4520`; `api/catalogue_media.py:730-1665`; `catalogue_media.py:278-624`                                                                                                                     | `backend/tests/integration/test_catalogue_media.py:320-1846`                                                      |
| Selection, suitability and publication | `models.py`; `catalogue_media_review.py`; `api/catalogue_illustration_review.py`                                                                                                                                             | media integration suite, including item/cohort, stale/concurrent/repeat/revoke/replacement cases                  |
| Durable Quick Publish                  | `catalogue_quick_publish.py`; `api/catalogue_quick_publish.py`; `catalogue_media.py`; `jobs.py`; migration `20261028_0063_catalogue_media_quick_publish.py`                                                                  | Quick Publish integration/migration tests plus real isolated Owner/role/reload/replacement E2E                    |
| Durable selective publication          | `catalogue_batch_publication.py`; `api/catalogue_batch_publication.py`; `jobs.py`; migration `20261028_0064_catalogue_media_batch_publication.py`                                                                            | R2C.2 integration/migration tests plus real Owner/Reviewer/reload/public-derivative E2E                           |
| Public Catalogue projection            | `api/catalogue.py`; `catalogue_media.py`; `catalogue_media_review.py`                                                                                                                                                        | public-media units plus integration fail-closed/query-budget cases                                                |
| Illustration factory lineage           | `models.py:4538-4784`; `catalogue_illustration_factory.py:1815-1857`                                                                                                                                                         | Generated moderation and queue cases in `backend/tests/integration/test_catalogue_media.py`                       |
| Duplicate merge                        | `api/catalogue_merges.py`; `catalogue_merges.py`; migration `20260904_0019_catalogue_item_merges.py`; `frontend/src/app/catalogue/duplicate-review-page.*`                                                                   | `test_catalogue_merges.py`; `test_catalogue_merge_publication_safety.py`; R2D.1 focused Angular and visual matrix |
| Logos                                  | `models.py`; `api/catalogue_logos.py`; migrations `20261021_0058_catalogue_logos.py`, `20261021_0059_catalogue_logo_own_artwork.py`, `20261028_0065_catalogue_logo_operations.py`; `frontend/src/app/catalogue/catalogue-logo-page.*` | focused logo integration/migration tests plus real isolated Owner/role/public-fallback E2E                       |
| Frontend routes/services               | `frontend/src/app/app.routes.ts`; `catalogue/catalogue-item-workspace-page.*`; `core/catalogue-authoring.service.ts`; `core/catalogue-media.service.ts`; `core/catalogue-merge.service.ts`; `core/catalogue-logo.service.ts` | R2A page/component evidence plus R2B.2B unit and real Owner/Reviewer browser/API/storage/worker acceptance.       |

Relevant additive migrations are `20260905_0020_catalogue_media.py`,
`20260913_0021_catalogue_illustration_factory.py`, `20261020_0054_catalogue_review_workflow.py`,
`20261021_0055_catalogue_authoring.py`, `20261021_0057_catalogue_media_manufacturer_scope.py`,
`20261021_0058_catalogue_logos.py`, `20261021_0059_catalogue_logo_own_artwork.py`,
`20261022_0060_catalogue_placeholders.py` and
`20261027_0062_catalogue_item_media_publication.py` and
`20261028_0063_catalogue_media_quick_publish.py`,
`20261028_0064_catalogue_media_batch_publication.py` and
`20261028_0065_catalogue_logo_operations.py`.

## R2 through R2D.2B conclusion

R2B.2A provides the independent item checkpoint and Owner-only mutation boundary. R2B.2B exposes it
through the compact, real-service-verified manual Owner UX while keeping each mutation and public
verification honest; Polish makes its hierarchy candidate-first. R2B.2C implements ADR-R2-003 as
an exact durable orchestration without changing the five facts or Reviewer permissions. R2C.1
adds bounded server pagination and read-only exact batch preview over those same facts. R2C.2 adds
the bounded Owner command, independent exact-item execution and durable honest results without
changing preparation facts or Reviewer permissions. R2D.1 makes canonical duplicate merge honor
those facts and provides readable role-correct review without publication transfer. R2D.2A closes
the optimized-build blocker, proves that path through a real browser merge and freezes bounded
contracts for the remaining work. R2D.2B now completes the existing Owner logo surface with exact
commands and recovery while keeping public DTO and media domains separate. R2D.2C item history,
R2D.2D media audit, R3 personal-collection work and R7 factory integration remain separately
scoped.
