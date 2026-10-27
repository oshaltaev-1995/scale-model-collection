# Platform P3.5 — Catalogue Duplicate Resolution and Controlled Merge

> **R1C governance supersession — 2026-10-27.** This document retains the historical P3.5
> implementation record. ADR-R1-001 is the current authority: Catalogue Reviewers may inspect
> candidates and build non-mutating previews, while only Owner/Admin may execute a canonical merge.
> Existing tombstones, merge history, UUIDs, provenance and audit records are preserved.

## Closure status

P3.5 is closed as a reviewer-controlled canonical identity workflow. It provides deterministic
duplicate hints, a non-mutating relationship-aware preview, explicit survivor selection, stale-plan
protection, and one atomic merge. No matcher, ingestion adapter, article code, contribution, or
fuzzy signal can execute a merge.

> Catalogue merge canonicalizes two Catalogue identities already determined by a reviewer to
> represent the same object. It does not merge personal CollectionItems or personal metadata.

## Authority and lifecycle

The existing `User.is_catalogue_reviewer` capability protects candidate inspection, preview, and
execution. Preview and execution are unsafe session operations with CSRF and exact-Origin checks;
frontend visibility is not authorization. The reviewer explicitly chooses the survivor, supplies a
reason, reviews the preview fingerprint, and confirms the operation.

```text
deterministic possible duplicate
  -> reviewer chooses survivor
  -> non-mutating preview + conflicts + fingerprint
  -> explicit reason and confirmation
  -> atomic canonical merge or no change
```

An active `CatalogueItem` has no `merged_into_id` or `merged_at`. The losing Item becomes a retained
tombstone pointing to an active canonical Item and keeps its original identity fields for history.
`CatalogueMerge` records the direct survivor and duplicate, reviewer, reason, reviewed fingerprint,
affected/action summary, and time. Incoming tombstones are flattened when their active survivor is
later merged. Self-links, conflicting destinations, cycles, and an obsolete selected survivor are
rejected. Repeating the same completed pair resolves to the same merge record without another audit
event or relationship mutation.

## Candidate and conflict semantics

Candidate discovery is advisory and exact. It requires the same manufacturer plus a shared
normalized canonical/alias identity, or the same manufacturer-scoped Series and issue. Compatible
scale strengthens the explanation. Article, manufacturer, scale, and fuzzy text alone never make a
candidate and no strength authorizes a merge.

Preview compares manufacturer, Brand, Series, scale, name, article, issue, prototype, colour, and
release date. Different manufacturer and incompatible populated identity fields block execution.
An ambiguous same-designation Variant collision also blocks. The service has no override or
“best value wins” option; legitimate historical ambiguity remains two records until independently
resolved.

The SHA-256 preview fingerprint covers both Item snapshots and every relationship row represented
in the plan. Execution locks the pair, rebuilds the plan, and rejects any changed fingerprint before
rewiring. Database failure rolls back the entire transaction.

## Relationship policy

- `CollectionItem.catalogue_item_id` is rewired to the survivor. No CollectionItem is created,
  deleted, combined, or otherwise edited; all personal metadata and history remain unchanged.
- distinct `CatalogueItemSourceLink` rows move to the survivor. Historical
  `CatalogueSourceRecord.target_catalogue_item_id` remains attached to the record originally
  reviewed, preserving what ingestion did at that time.
- unique compatible Aliases move; an already-present normalized Alias is deduplicated. Canonical
  differences are not automatically converted into aliases.
- Item-local Variants, ArticleAssignments, PriceEvidence, and ProductionAssignments move together.
  Their source facts, dates, periods, codes, prices, and manufacturers are not collapsed or inferred.
- P3.6 Catalogue-media rows and derivatives move while immutable original targets and separate
  rights records survive. Survivor primary wins; duplicate-only primary is adopted only when needed;
  exact checksum collisions retain both evidence rows and publish only one image.
- dismissals against the obsolete candidate are removed so they cannot incorrectly suppress a
  materially valid survivor. Existing survivor dismissals retain their evidence-fingerprint
  behavior.
- decided P3.4 target/result references remain historical. A pending correction against a tombstone
  conflicts and requires explicit re-evaluation against the survivor; it is never silently applied.

Active Catalogue list/search, P3.3 candidate generation, contribution duplicate checks, and
ingestion apply target selection exclude tombstones. A direct Catalogue detail request retains the
old record and exposes only its canonical `merged_into_id`/timestamp. Collection linking with an old
ID resolves and stores the active survivor. Exact ingestion identities resolving to a tombstone use
the same canonical helper; this prevents an obvious resurrection without adding automatic merge.

## Reviewer experience and security

The reviewer-only duplicate workspace shows deterministic candidates, deliberate A/B survivor
selection, canonical fields side by side, conflicts, relationship counts, historical-retention
guidance, a required reason, and a separate confirmation checkbox/button. Conflict and stale-plan
responses remain visible and non-mutating. The route and navigation are hidden from ordinary users,
and the API independently returns forbidden. EN/RU parity is complete.

Audit metadata contains only global Catalogue/merge identifiers and aggregate relationship counts;
it never copies personal Collection fields. Merge reason is retained in the merge record for
reviewers and is not part of the normal Catalogue DTO.

## Migration and data boundary

Alembic `20260904_0019` additively adds `CatalogueItem.merged_into_id`/`merged_at` and
`catalogue_merges`. It makes four existing Item-local evidence composite foreign keys deferrable so
the complete graph can move within one transaction while retaining end-of-transaction integrity.
There is one head and no seed or data rewrite.

The manual development database receives only the schema migration. It remains at the intentional
990 CatalogueItems / 990 SourceLinks / 161 CollectionItems baseline; no Saratov ingestion, reviewer,
candidate, or real merge was created.

## Deferred

P3.5 did not originally add media handling. P3.6 subsequently extends its preview fingerprint,
counts/actions, and atomic rewire to cover Catalogue media without changing the merge authority or
identity decision. Automated/fuzzy/AI merge, bulk cleanup, Variant merge, user duplicate-report
type, general RBAC/admin, notifications, reputation/voting, public Catalogue UI, Saratov application,
and Phase 4 remain outside P3.5.
