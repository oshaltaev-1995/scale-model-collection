# ADR-R2-002 — Independent Catalogue Item Media Publication

**Status:** accepted and implemented for the R2B.2A repository slice

**Decision date:** 2026-10-27

**Implementation:** `codex/renovation-r2b2`, implementation commit
`d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`, migration/real-browser verification commit
`cff87f319414bc00f21d1abf90d7975e8aad42ed`; not merged or deployed

**Supersedes:** only the mandatory complete-cohort publication unit in ADR-R2-001. Its layered
fail-closed predicates, explicit-selection rule, history preservation and conservative merge
contract remain authoritative.

## Context

The Owner requires two equal ways to supply the global Catalogue: a manual, one-model workflow and
a future batch factory. A manually uploaded, rights-documented candidate must not be sent through
the factory, and one ready model must not wait for every member of its manufacturer, series or
presentation group.

The existing complete-cohort snapshots remain valid historical authorization. Deleting or rewriting
them would destroy audit evidence and could remove long-published correct images. Treating a
synthetic one-item cohort as a shortcut would distort Catalogue structure. A new additive,
item-scoped publication event is therefore required.

## Decision

OMA VERSTAS keeps the five independent layers from ADR-R2-001:

1. Catalogue editorial state;
2. technical `CatalogueMedia` approval;
3. exact active selection;
4. exact current suitability decision;
5. Owner-authorized public publication checkpoint.

The fifth layer may now be satisfied by a current per-item checkpoint or, for untouched legacy
items, by a valid historical cohort snapshot. `CatalogueMedia.approved`, selection and suitability
remain necessary but never publish by themselves.

Only Owner Admin may upload/finalize global media, technically approve/reject/hide/restore it,
select a candidate, record suitability, publish or revoke. Catalogue Reviewer is read-only for
global media queues, evidence, item state, history and readiness preview. Historical reviewer
decisions remain immutable evidence. Personal `CollectionItem` photo operations keep their separate
owner-private authorization.

## Per-item checkpoint

`CatalogueMediaItemPublication` is an append-only event stream per `CatalogueItem`. Its monotonically
increasing `event_number` records either:

- `published`: exact item, media, selection, suitability decision, media checksum, current media
  review fingerprint, canonical rights/provenance fingerprint, derivative-manifest fingerprint,
  item-facts fingerprint, technical readiness fingerprint, request fingerprint and actor; or
- `revoked`: actor and a mandatory bounded reason.

The database constrains each event shape and retains restrictive foreign keys to the exact media,
selection and decision. No event updates or deletes an earlier event. Policy version
`catalogue-media-item-v1` identifies this public contract.

The additive API remains under `/api/v1`:

```http
GET  /api/v1/catalogue/review/illustrations/items/{item_id}/publication
POST /api/v1/catalogue/review/illustrations/items/{item_id}/publication/publish
POST /api/v1/catalogue/review/illustrations/items/{item_id}/publication/revoke
```

Reviewer or Owner may read the preview. Both mutations require Owner Admin, normal unsafe-request
CSRF/origin protection and server-derived identity. Publish accepts the exact
`expected_readiness_fingerprint`; revoke accepts a reason.

Management state is one of:

- `unpublished` — no valid legacy or per-item basis;
- `legacy_cohort` — public only through a valid historical cohort snapshot;
- `active` — the latest per-item checkpoint matches current readiness;
- `replacement_staged` — another candidate is selected/prepared while the frozen prior checkpoint
  remains publicly valid;
- `update_required` — the latest per-item publication no longer satisfies a fail-closed predicate;
- `revoked` — the latest per-item event explicitly withdrew publication.

## Exact optimistic concurrency and idempotency

The read response computes two related fingerprints:

- technical readiness binds the published item and parents, exact selection and checksum, current
  suitable decision, media moderation/rights state and required derivatives;
- the publication request fingerprint additionally binds the latest per-item event identity.

Publish locks the `CatalogueItem`, reloads the complete readiness set in one PostgreSQL transaction,
and compares the supplied request fingerprint. Selection and other item-changing workflows use the
same item lock, so a concurrent selection, decision, moderation change or revocation serializes
before or after publication. A changed token returns
`CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE` (`409`) with no partial event or false success. An
unchanged but incomplete item returns `CATALOGUE_ILLUSTRATION_ITEM_NOT_READY` (`409`).

Repeating the same successful request returns the existing event. A token previewed before a
revocation cannot republish afterward. A legacy fallback selection may be materialized once at
publish, preserving `is_primary` and factory history; `/primary` and `/select` remain distinct.

## Public projection and precedence

For each requested item, public projection resolves authorization in this order:

1. If any per-item event exists, only its latest event is authoritative. A matching `published`
   event may expose the exact derivative; `revoked` or invalid/stale state withholds it. The item may
   not fall back to an older cohort snapshot.
2. If no per-item event exists, an existing valid cohort member snapshot remains eligible under
   ADR-R2-001.
3. Otherwise no Catalogue image is exposed.

This gives explicit item revocation priority over legacy cohort authorization without changing the
old cohort row. Conversely, revoking a cohort does not revoke a valid newer per-item publication.
Old rights, provenance, moderation, selection, decision and publication history remain unchanged.

The projector fails closed for an unpublished/merged item, invalid parent, changed image-significant
item facts, missing/hidden/non-approved media, checksum mismatch, changed canonical rights/review
fingerprint, missing/changed derivative manifest, or a same-selection suitability change. Reads
batch-load both item and cohort candidates and derivatives; they do not recompute readiness or add
an item-by-item query loop.

## Safe replacement and cutover

Selecting a different candidate stages a replacement. It supersedes current administrative
selection/suitability, but the previous checkpoint retains the exact old selection and decision for
public projection until the new candidate is approved, suitable and explicitly published. The new
unready candidate therefore cannot accidentally remove a still-valid public image.

This exception is deliberately narrow. If the suitability, moderation, rights, checksum,
derivatives or item facts of the already published candidate change, the public projection fails
closed rather than using frozen invalid evidence. Successful publication of the replacement appends
a new event and atomically changes the public bytes selected for that item.

## Batch publication contract for R2C

Batch publication is orchestration over independent per-item operations, never a new weaker gate.
The preview must retain one request fingerprint per item and show ready/blocked counts and exact
replacement effects. After explicit Owner confirmation, the server revalidates each selected item
independently and reports one of `success`, `skipped`, `stale`, `blocked` or `failed` for every item.

Retries use stable request identities and per-item idempotency. Ready items may succeed while other
selected items remain blocked, but a batch response must not claim aggregate success or silently
approve media. R2C.1 implemented bounded exact preview; R2C.2 and
[ADR-R2-004](ADR-R2-004-durable-selective-batch-publication.md) implement the durable Owner command,
independent transactions/recovery and sanitized result/history projection.

## Manual and factory convergence

Manual upload and the future R7 factory both create candidates in the same `CatalogueMedia`
aggregate and use the same processing, rights/provenance, moderation, selection, suitability and
publication history. Candidate source does not change the publication predicates.

R7 may create or assess candidates, attach rule/model versions and evidence, and make suitability
recommendations through narrowly authorized operational tooling. It may not autonomously publish
or gain a general user account with Owner rights. Owner may always replace a factory candidate with
a manually uploaded external candidate. R2B.2A does not run or change the factory pipeline.

## Personal-photo display contract for R3

This ADR records but does not implement PRD-04 / OWNER-UX-017. In authenticated personal owner
views, display resolution is:

1. a ready personal primary photo, or the defined safe ordering of remaining ready personal photos;
2. otherwise the currently eligible published Catalogue photograph or prototype illustration,
   labelled truthfully by content kind;
3. otherwise the placeholder.

Adding the first ready personal photo replaces the Catalogue fallback in personal cards, gallery,
detail and supported web/native lists. Removing the last restores the fallback; relinking uses the
new Catalogue item. A private-media load error is not evidence that no private photo exists. No
Catalogue bytes are copied into `CollectionItem`, and no private media may enter public Catalogue or
public-personal DTOs. R3 must implement this set-wise without N+1 queries and test cross-owner
denial; R2B.2A changes none of those projections.

## Duplicate merge compatibility

ADR-R2-001's merge contract remains unchanged. Per-item events stay attached to the original UUID;
publication never transfers automatically from duplicate to survivor. Merge-significant survivor
changes require a new review and checkpoint, and stale projections fail closed. R2B.2A itself did
not change merge execution or migrate publication history; R2D.1 later implements the contract under
ADR-R2-005 without rewriting this event stream.

## Schema, migration and compatibility

Migration `20261027_0062_catalogue_item_media_publication` only adds the item-event table, checks,
foreign keys and index. Its local-test downgrade removes only that new table. It neither backfills
nor rewrites cohort snapshots or other data. Applying it to production requires a separately
authorized accumulated release migration and gate under OPS-01.

Existing cohort read/publish/revoke APIs remain as transitional compatibility; no new item
publication depends on complete-cohort readiness. Existing public records without item events keep
their historical cohort behavior. API consumers that do not use the additive item endpoints are
not silently migrated.

## Consequences and deferred work

- R2B.2A establishes and tests the backend/security/public-projection foundation.
- R2B.2B must build the compact Owner workflow for create, upload/replace, review, select, publish
  and real public verification; no such workflow is claimed here.
- [ADR-R2-003](ADR-R2-003-owner-quick-publish.md) permits one future Owner Quick Publish
  authorization to orchestrate those same independent operations after technical processing. It
  does not merge the five layers, weaken fingerprints or authorize implementation inside R2B.2B
  Polish.
- R2C.1/R2C.2 implement the server-paged queue, exact preview and honest durable batch results under
  the contract above and ADR-R2-004.
- R3 implements the personal-photo priority/fallback contract.
- R7 may integrate factory candidates but cannot remove manual upload or explicit Owner publication.
- OPS-01 remains active: this decision and repository implementation do not authorize production
  migration, real-data publication, merge or deployment.

## Evidence

- model and migration: `backend/src/scale_model_collection/models.py` and
  `backend/alembic/versions/20261027_0062_catalogue_item_media_publication.py`;
- transactional readiness/public projection:
  `backend/src/scale_model_collection/catalogue_media_review.py`;
- API/security: `backend/src/scale_model_collection/api/catalogue_illustration_review.py` and
  `backend/src/scale_model_collection/api/catalogue_media.py`;
- integration/security/concurrency:
  `backend/tests/integration/test_catalogue_media.py`;
- migration round-trip:
  `backend/tests/integration/test_catalogue_item_publication_migration.py`;
- real Reviewer role/API/browser:
  `backend/scripts/r2b2a_reviewer_fixture.py` and
  `frontend/e2e/r2b2a-reviewer-real-api.spec.ts`;
- package and run evidence:
  [R2B.2A package](../packages/R2B2A-independent-item-publication.md) and
  [R2B.2A report](../reports/2026-10-27-R2B2A-independent-item-publication.md).
