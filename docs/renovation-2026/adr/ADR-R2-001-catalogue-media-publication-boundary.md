# ADR-R2-001 — Catalogue Media Publication Boundary

**Status:** accepted for its layered fail-closed foundation; mandatory complete-cohort publication
unit partially superseded by ADR-R2-002 on 2026-10-27

**Accepted:** 2026-10-27 by the Owner

**Implemented slice:** R2B.1 on `codex/renovation-r2b1`; no production change

**Scope:** historical cohort contract, retained layered predicates, active selection, cohort
compatibility, public validation and merge compatibility

> **R2B.2A amendment.**
> [ADR-R2-002](ADR-R2-002-independent-item-media-publication.md) makes an independent
> Owner-authorized per-item checkpoint the normal publication unit. Existing complete-cohort
> snapshots and endpoints remain immutable compatibility history, but new items no longer wait for
> full cohort readiness. Where this document says a cohort is required, read it as the historical
> path for items without a per-item event. ADR-R2-002 governs precedence, item revocation,
> replacement staging and exact item concurrency.

## Decision

OMA VERSTAS uses **Option A — Layered Fail-Closed Publication**. The following five states are
independent and must never be presented as one status:

1. Catalogue editorial state;
2. `CatalogueMedia` technical moderation state;
3. active item-media selection;
4. item suitability decision;
5. Owner publication checkpoint, historically a complete cohort and now also an independent item
   under ADR-R2-002.

`CatalogueMedia.approved` means that one rights-documented candidate and its derivatives passed
technical moderation. It does not make the image public. A public image requires an eligible
published Catalogue item, the current exact selection, a current matching `suitable` decision, an
matching Owner checkpoint containing that exact selection/decision/checksum, approved canonical
media, and the requested derivative. Any failed predicate withholds the image.

ADR-R1-001 remains authoritative for roles. Its R2B.2A amendment reserves every global-media
mutation—including rejection, illustration actions and suitability—to Owner Admin. A Catalogue
Reviewer may inspect queues, evidence, readiness and history only. Historical Reviewer decisions
remain preserved. This ADR grants no authority to Ordinary User.

## Primary and active selection

The new administrative workflow treats the append-only active
`CatalogueItemMediaSelection` as authoritative:

- `/select` appends a selection and retires the previous active selection and suitability;
- `/primary` maintains legacy `CatalogueMedia.is_primary` compatibility and is not a synonym for
  `/select`;
- before an explicit row exists, the resolver may still fall back to the selected published
  illustration attempt and then to approved `is_primary` media;
- publication materializes that resolved legacy choice as an explicit selection without deleting
  the legacy flag or history;
- replacing the selection requires a current suitability decision and a new publication
  checkpoint before the replacement can be public. ADR-R2-002 lets a valid frozen prior per-item
  checkpoint remain visible while a different replacement candidate is staged.

Selections, suitability decisions, media rows, moderation evidence and publication snapshots are
append-only history. Superseded rows remain available for audit.

## Historical authoritative cohort membership

| Scope                | Eligible current membership                                                                                                                                                  |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `series`             | Published, non-merged CatalogueItems whose `series_id` is the requested published Series, and whose Manufacturer is published.                                               |
| `manufacturer`       | Every published, non-merged CatalogueItem of the requested published Manufacturer, including items with `series_id`. This deliberately preserves whole-manufacturer meaning. |
| `presentation_group` | Published, non-merged CatalogueItems in the requested published group, with a published Manufacturer and, when `series_id` exists, a published Series.                       |

Unknown, malformed, draft or archived scope roots return `CATALOGUE_ILLUSTRATION_COHORT_UNKNOWN`;
they are not valid empty cohorts. A valid published scope may be empty, but readiness remains false
because an empty cohort cannot be published.

Membership drift does not mass-revoke a snapshot:

- an unchanged member in the same still-valid scope may continue to use its exact old snapshot;
- a new member has no snapshot and remains withheld;
- a changed selection, suitability decision, checksum, approval or derivative fails closed for
  that member;
- an item removed from the scope no longer qualifies through the old snapshot;
- management distinguishes `active`, `update_required`, `revoked`, and never-published
  `unpublished` state.

This preserves long-published correct images without allowing changed/new/removed records to borrow
old authorization.

## Historical cohort optimistic publication contract

The Owner publishes the exact readiness preview they inspected:

```http
GET /api/v1/catalogue/review/illustrations/cohorts/{kind}/{key}
-> readiness_fingerprint, ready, publication_state, counts

POST /api/v1/catalogue/review/illustrations/cohorts/{kind}/{key}/publish
{ "expected_readiness_fingerprint": "<64 lowercase hex>" }
```

The fingerprint is mandatory. A changed preview returns HTTP `409` with
`CATALOGUE_ILLUSTRATION_COHORT_STALE`. An unchanged but incomplete cohort returns HTTP `409` with
`CATALOGUE_ILLUSTRATION_COHORT_NOT_READY`. Validation errors do not revoke the prior publication or
append a partial snapshot.

Within one PostgreSQL transaction the server:

1. locks and validates the scope root;
2. resolves membership, locks member CatalogueItems in UUID order, and rereads membership;
3. materializes any legacy fallback selection, then computes readiness from the locked member
   state;
4. compares the mandatory expected fingerprint;
5. locks the active publication, appends the immutable publication/member rows, and supersedes the
   old active publication only when the new snapshot is complete.

Catalogue item edits, merges, selection and media-moderation actions already take item locks. The
publication item locks therefore establish a coherent commit order without a global queue lock.
The locked scope FK root prevents new membership phantoms during publication. Overlapping scopes
share deterministic item-lock order. Repeating publish with the same current fingerprint returns
the existing active publication and emits no second snapshot.

The API response uses:

- `active`: active publication count/fingerprint exactly matches current readiness;
- `update_required`: an active publication exists, but current membership/readiness differs;
- `revoked`: matching publication history exists but none is active;
- `unpublished`: no publication history exists for that scope and policy.

`published` remains as a compatibility boolean and is true only for `active`.

## Public-read validation and performance

Public reads do not recompute whole-cohort readiness. They batch-load per-item events first and
historical cohort snapshot rows only for items without such an event, then verify:

- current published/non-merged item and published parent eligibility;
- current membership in the snapshot's named scope;
- exact active selection row, fingerprint and checksum from the snapshot;
- exact active `suitable` decision from the snapshot;
- approved canonical media with the same checksum;
- the requested derivative.

An item event takes precedence: a latest revoke or stale item event cannot fall back to a cohort;
a valid item publication can remain after cohort revocation. This bounded validation preserves the
established read budget and implements both contracts. Originals, storage keys, submitter/reviewer
identities, rights evidence and private Collection media remain absent from public DTOs.

## Duplicate-merge contract implemented by R2D.1

R2B.1 did not change merge execution. R2D.1 subsequently implements and tests the following
accepted policy under ADR-R2-005:

- media, selection, suitability and publication history remains attached to its original UUID;
- publication never transfers automatically from duplicate to survivor;
- a survivor change significant to image identity requires new suitability and a new publication
  checkpoint;
- unaffected historical rows and bytes remain preserved;
- stale duplicate/survivor projections fail closed.

R2D.1 tests cover duplicate-only publication, survivor-only publication, overlapping scopes,
selection on each UUID, survivor fact changes, post-merge public projection, rollback on preview
staleness, and preservation of both histories. No mass revocation or data migration is implied.

## Implementation status

| Contract part                                                    | R2B.1 status                                                                |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Layered terminology and authoritative docs                       | Implemented                                                                 |
| Explicit active selection with legacy fallback                   | Existing behavior retained; fallback materialization hardened at publish    |
| Series/manufacturer/presentation-group membership                | Implemented and regression-tested                                           |
| Mandatory optimistic fingerprint                                 | Implemented in backend and current Angular caller                           |
| Transactional scope/item locking and repeat publication          | Implemented and integration-tested, including concurrent select/publish     |
| Public current-membership/selection/decision/checksum validation | Implemented and regression-tested                                           |
| Compact management publication state                             | Implemented in API (`active/update_required/revoked/unpublished`)           |
| Independent item checkpoint and item/cohort coexistence          | Implemented in R2B.2A under ADR-R2-002                                      |
| Reviewer read-only global-media policy                           | Implemented in R2B.2A under amended ADR-R1-001                              |
| Guided manual Owner UI                                           | Deferred to R2B.2B                                                          |
| Scalable aggregate queue/history                                 | Deferred to R2C                                                             |
| Merge execution/reconciliation                                   | Implemented in R2D.1 under ADR-R2-005; no publication transfer or migration |

R2B.1 itself had no schema migration, existing-row rewrite, mass revocation, production access,
deployment or automatic publication. R2B.2A adds only the item-event table and does not backfill or
rewrite the cohort history.

## Consequences

- Technical approval can no longer be described as public publication in authoritative prose.
- An Owner-facing success state must be derived from `publication_state`, not from approval or
  suitability alone.
- Old clients that omit the expected fingerprint receive request validation failure rather than an
  unsafe best-effort publish. The R2A Angular caller is updated in the same package.
- A valid old image can remain public while its cohort says `update_required`; this is intentional,
  because new/changed members are independently withheld. New publication normally uses the
  per-item checkpoint instead of waiting for that cohort.
- OPS-01 remains active. Acceptance and repository implementation do not authorize production.

## Evidence

- runtime: `backend/src/scale_model_collection/catalogue_media_review.py`;
- API: `backend/src/scale_model_collection/api/catalogue_illustration_review.py`;
- Angular contract: `frontend/src/app/core/catalogue-media.service.ts`;
- integration/security/concurrency: `backend/tests/integration/test_catalogue_media.py`;
- focused frontend contract: `frontend/src/app/core/catalogue-media.service.spec.ts` and
  `frontend/src/app/catalogue/media-review-page.spec.ts`;
- package and run evidence:
  [R2B.1 package](../packages/R2B1-media-publication-contract.md) and
  [R2B.1 report](../reports/2026-10-27-R2B1-media-publication-contract.md);
- superseding item decision and evidence:
  [ADR-R2-002](ADR-R2-002-independent-item-media-publication.md),
  [R2B.2A package](../packages/R2B2A-independent-item-publication.md) and
  [R2B.2A report](../reports/2026-10-27-R2B2A-independent-item-publication.md).
