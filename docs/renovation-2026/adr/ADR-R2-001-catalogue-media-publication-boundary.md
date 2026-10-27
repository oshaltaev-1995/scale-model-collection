# ADR-R2-001 — Catalogue Media Publication Boundary

**Status:** proposed

**Proposal date:** 2026-10-27

**Decision owner:** Owner Admin / product owner

**Scope:** terminology, selection, cohort membership, publication atomicity and post-change behavior

**Implementation status:** none; this ADR records a contract conflict and questions for decision

## Context

R2A mapped the actual Catalogue administration lifecycle before joining its existing screens into a
clearer workspace. The audit found five independent state axes:

1. Catalogue record editorial state;
2. CatalogueMedia processing/moderation state;
3. current illustration selection;
4. item suitability decision;
5. complete-cohort publication snapshot.

The layered runtime is described in the
[R2 workspace blueprint](../design/R2-catalogue-workspace-blueprint.md). R2A does not need to alter
it. R2B, however, cannot safely present a new end-to-end publish flow until the Owner decides what
"approved" and "published" mean and which consistency guarantees the cohort action must provide.

ADR-R1-001 remains accepted and authoritative for roles: only Owner Admin may approve/select shared
media and publish/unpublish a cohort; a Catalogue Reviewer may inspect, reject, route bounded
non-publishing illustration actions and record suitability. This proposal does not reopen or expand
that permission matrix.

## Authoritative wording and runtime conflict

Two older source-of-truth passages describe `CatalogueMedia.approved` as publication:

- `docs/DOMAIN_MODEL.md:445-464` says publication is exactly `approved` and all other media states are
  absent from normal Catalogue projections;
- `docs/ARCHITECTURE.md:301-304` says a direct approved primary wins and Owner approval remains the
  media publication decision;
- ADR-R1-001 relied on that wording when it made media approval Owner-only.

The current public runtime is more restrictive:

- `approved` is required for the canonical media row but is not sufficient for public delivery;
- an exact current selection must have an active matching `suitable` decision;
- an Owner must publish a complete manufacturer, series or presentation-group cohort;
- the active immutable publication snapshot must contain that exact item/media/decision/checksum;
- the requested derivative must still exist, and public projection fails closed if any check fails.

`docs/CATALOGUE_OWNER_WORKSPACE.md:95-122` already describes this layered gate accurately. The
conflict is therefore primarily the authoritative meaning of publication, but resolving it may also
require a runtime decision. R2A must not silently choose which document is correct.

## Observed runtime contract (not a new decision)

At checkpoint `428cda5dcd8da03759fa3ec8e95c85ae76981d37`:

- media state `approved` means the bytes, rights declaration, current review fingerprint and three
  derivatives passed Owner technical moderation;
- `is_primary` is a mutable property of approved direct media and is not always the current explicit
  item selection;
- current selection resolution prefers a persisted active selection, then a selected attempt of a
  published illustration job, then an approved primary;
- suitability is an append-only item decision bound to selection fingerprint, content checksum and
  item lock version;
- cohort readiness requires every current member to have selection + matching `suitable` decision +
  approved canonical media + thumbnail/gallery/detail derivatives;
- cohort publish appends an Owner-attributed publication and immutable membership snapshot;
- public Catalogue reads use that snapshot and current active-decision/media checks to issue a
  signed derivative grant.

This explains why an item can display **Suitable** in review while remaining publicly withheld and
why a Reviewer does not see an enabled publish action.

## Unresolved question 1: terminology and authority boundary

The Owner must choose one contract and update all authoritative documents consistently.

### Option A — retain the layered runtime and distinguish terms

- `CatalogueMedia.approved` becomes **technical media approval** or **eligible candidate**;
- `CatalogueItemMediaDecision.suitable` remains **item suitability**;
- `CatalogueMediaCohortPublication` remains the only **public image publication** checkpoint;
- public image delivery continues to require all layers.

This option best matches the current fail-closed runtime and complete-cohort behavior, but it changes
the old written definition rather than treating approval itself as public publication.

### Option B — make media approval directly public

- an approved direct primary or selected approved media could appear without cohort publication;
- suitability/cohort would need to become advisory, limited to generated illustrations, or be
  removed from the public projector.

This matches the oldest wording but weakens the current complete-cohort gate and changes public
behavior. It requires explicit Owner acceptance, migration/compatibility analysis and security
regression work; it is not an R2A change.

### Option C — add a durable Reviewer recommendation and Owner countersignature

- Reviewer records a recommendation distinct from both technical approval and suitability;
- Owner countersigns the candidate and later publishes a cohort.

This makes delegation explicit but adds a new state, migration, API, history and UI contract. It was
deferred by ADR-R1-001 and must be a separate authorized package if selected.

**Proposed direction for Owner review:** Option A, because it documents the already implemented
fail-closed boundary without broadening public access or roles. This is a recommendation only; no
option is accepted by this ADR in `proposed` status.

## Unresolved question 2: primary versus selected candidate

The current resolver intentionally supports legacy/factory fallback, but two Owner actions can
diverge:

- `/primary` changes the approved direct-media `is_primary` flag;
- `/select` appends the authoritative active selection and supersedes suitability for old bytes.

Once an explicit selection exists, changing only primary does not replace it. The Owner must decide
whether the target contract is:

1. keep both concepts and label them separately in R2;
2. make `/select` the only R2 replacement action while retaining primary as compatibility state;
3. redefine primary/selection together with an explicit migration and compatibility plan.

R2A may explain the current distinction. R2B must not combine the actions or infer that one implies
the other until this is decided.

## Unresolved question 3: authoritative cohort membership

The three runtime scopes do not currently apply identical membership rules:

| Scope                | Current membership behavior                                                                                                                                                                                                 | Question requiring Owner decision                                                                                                       |
| -------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `series`             | Published, non-merged items whose `series_id` equals the supplied UUID. The service does not first require that the series exists and is itself published; an unknown/draft series can appear as an empty not-ready cohort. | Must a cohort require a published Series row and return unknown for an invalid/draft scope?                                             |
| `manufacturer`       | Requires a published manufacturer, then includes every published, non-merged item for it, including items that belong to series.                                                                                            | Is this intentionally a whole-manufacturer cohort, or only the no-series manufacturer catalogue described in some Owner-facing wording? |
| `presentation_group` | Requires a published group, then includes all membership rows in ordinal order without filtering draft/archived/merged items.                                                                                               | Must it use the public eligible membership, or intentionally block publication until every historical membership row is ready?          |

The public Catalogue list always filters item/Manufacturer editorial state and merge tombstones.
Therefore cohort readiness and public membership can disagree, especially for presentation groups.
R2B must not hide that mismatch with client-side filtering. The Owner must choose the membership
contract, after which backend tests and authoritative wording can be aligned in one reviewable
package.

Also unresolved: when a published item is added to or removed from a scope after a cohort snapshot,
should the previous snapshot remain publicly valid for its original members, fail closed for the
whole scope, or be explicitly revoked? Current management `published` status becomes false when the
recomputed count/fingerprint changes, while the public projector evaluates matching snapshot rows
individually.

## Unresolved question 4: publish-time concurrency and public validation

`publish_cohort` currently:

1. calculates readiness without locking all member items, selections, decisions and media;
2. locks only the existing active publication for the scope;
3. rereads current selections/decisions while creating snapshot rows;
4. stores the readiness fingerprint calculated in step 1;
5. accepts no client-supplied expected readiness fingerprint.

A concurrent selection or suitability change can therefore occur between readiness and snapshot
creation. Depending on timing it can fail the transaction or create a snapshot whose stored
readiness fingerprint no longer describes the rows reread for the snapshot. The cohort response
then recomputes readiness and may report `published=false`; the public projector does not compare
the cohort readiness fingerprint on every read and may still accept an individually matching
snapshot row.

This is an audit finding, not a claim of observed production corruption. The Owner must approve the
desired guarantee before implementation. Candidate contracts are:

### Concurrency option 1 — optimistic publication token

Client submits the exact readiness fingerprint it reviewed. The server locks/rechecks all members
and rejects with a stale-cohort conflict if the fingerprint changed before snapshot commit.

### Concurrency option 2 — server-serialized publish

The server takes a scope-level lock plus deterministic locks on all relevant member state, computes
readiness and writes the snapshot in one serialized transaction. The client token may remain
optional but is weaker evidence of what the Owner saw.

### Concurrency option 3 — retain current write path, strengthen read validation

Public projection recomputes or verifies the publication's whole readiness/count fingerprint before
serving any member. This fails closed but may add query cost and still gives the Owner no stale-view
conflict at mutation time.

These options can be combined only after query-cost, deadlock order, retry, overlapping-scope and
audit requirements are specified. No concurrency option is accepted here.

## Unresolved question 5: merge effects

Duplicate merge preview fingerprints canonical rows and the affected graph, then execution rewires
media and preserves the duplicate tombstone. The preview fingerprint does not cover active media
selection, suitability decision or cohort publication rows, and execution does not rewire those
histories. The Owner must decide whether a merge should:

- leave histories on their original UUIDs and require explicit post-merge re-selection/review/
  republication;
- migrate only active state to the survivor while retaining historical ownership;
- revoke every overlapping cohort publication and force a fresh complete review.

Until decided, R2 should show the existing preview truth and must not promise that merge execution
automatically resolves public media.

## What R2A may do while this ADR is proposed

R2A is unblocked to:

- provide one navigation shell over the existing routes;
- improve record-editor visibility, required-field guidance, focus and responsive behavior;
- label the five observed axes separately;
- explain current blocking reasons and Owner/Reviewer capabilities;
- retain the current API calls, route guards and fail-closed public behavior.

R2A must not:

- rename an authoritative backend state or change its semantics;
- combine approval, primary, selection, suitability and cohort publication into one mutation;
- add item-level publication or bypass complete-cohort readiness;
- change cohort membership, public projection or merge rewiring;
- add a Reviewer recommendation/countersignature state;
- expand Reviewer or ordinary-user authority.

## Decision and implementation stop

There is **no accepted backend decision in this ADR**. R2A UI work may finish against the observed
runtime. R2B domain changes are explicitly stopped until the Owner:

1. selects the publication terminology/contract;
2. selects the primary-versus-selection contract;
3. defines membership for all three cohort scopes and post-membership-change behavior;
4. selects the required publish-time concurrency/public-validation guarantee;
5. defines merge effects on active and historical media-publication state.

After that decision, the ADR status can change to `accepted`, authoritative documents can be updated,
and any backend work must arrive as a separately tested, reviewable package. Changing this file's
status must not itself be treated as implementation.

## Evidence map

- media approval and Owner-only guard: `backend/src/scale_model_collection/api/catalogue_media.py:1276-1341`;
- primary and selection actions: `api/catalogue_media.py:1587-1665`;
- selection resolution/fingerprint: `backend/src/scale_model_collection/catalogue_media_review.py:63-181`;
- suitability write and invalidation: `catalogue_media_review.py:200-328`;
- cohort membership/readiness/publish: `catalogue_media_review.py:331-556`;
- public snapshot projection: `catalogue_media_review.py:587-660`;
- cohort response and role guards: `backend/src/scale_model_collection/api/catalogue_illustration_review.py:653-753`;
- public list/detail image projection: `backend/src/scale_model_collection/api/catalogue.py:640-939`;
- merge preview/execution: `backend/src/scale_model_collection/catalogue_merges.py:613-1152`;
- suitability-without-publication regression: `backend/tests/integration/test_catalogue_media.py:320-365`;
- full cohort publication regression: `backend/tests/integration/test_catalogue_media.py:938-1147`.
