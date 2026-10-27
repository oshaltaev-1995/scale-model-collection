# Platform P3.4 — Catalogue Contributions and Review

> **R1C governance supersession — 2026-10-27.** This document retains the historical P3.4
> implementation record. ADR-R1-001 is the current authority: ordinary users and Catalogue
> Reviewers cannot create new contributions/corrections; owners may still read and withdraw their
> own pending historical rows; Reviewers may inspect and reject; only Owner/Admin may approve into
> canonical data. Existing rows, evidence, provenance, UUIDs and audit events are preserved.

## Closure status

P3.4 is closed as the first bounded collector contribution workflow. A user contribution is a
proposal, not a direct Catalogue edit. P3.1–P3.3 remain closed and unchanged; Catalogue remains
optional for every physical Item.

## Trust boundary and types

```text
authenticated collector proposal
  -> pending CatalogueContribution
  -> distinct authorized reviewer
  -> approved or rejected
  -> canonical Catalogue mutation only after approval
```

`missing_item` captures manufacturer and model name plus optional Brand, Series, scale, article,
issue/catalogue number, prototype, colour, release date, alias, execution description, explanation,
and evidence. `correction` targets one CatalogueItem and stores only proposed basic display fields
plus their current submission-time values. Fields may be incomplete; the workflow does not infer
historical facts or treat article as identity.

States are `pending`, `approved`, `rejected`, and `withdrawn`. A collector may withdraw a pending
proposal and resubmit; editing pending JSON in place is deliberately omitted. Terminal proposals
remain visible in contribution history with the appropriate review outcome.

## Evidence and provenance

Explanation is required. Evidence may be a bounded HTTP(S) URL, publication/catalogue reference,
physical packaging/manual reference, collector explanation, or private archival reference. URLs are
untrusted metadata and are never fetched automatically. The contribution row retains contributor,
typed payload, correction snapshot, evidence, reviewer, decision time/note, and resulting
CatalogueItem. Security audit events retain actor, target, contribution ID, action, time, and request
ID without copying the evidence payload.

Contribution provenance is deliberately distinct from trusted P3.2 Source/Batch/SourceRecord
ingestion provenance. Approval does not fabricate a Catalogue SourceLink.

## Authorization

All contributor mutations use the established session, CSRF, and exact-Origin controls. Normal
users may create, list/read their own, and withdraw their own pending proposals. Cross-user reads and
withdrawals use non-disclosing not-found behavior.

Reviewer routes require `User.is_catalogue_reviewer`, the smallest explicit capability needed for
this package. There is no API allowing a collector to grant it. Reviewers can list/inspect pending
proposals and approve or reject with a reason; they cannot review their own proposals. This is not a
generic RBAC platform or broad admin console.

## Approval and conflict semantics

Approval runs in one transaction and locks the contribution. Stored JSON is revalidated through the
same type-specific schemas. Missing-item approval resolves ordinary Catalogue reference entities,
checks exact identity and likely candidates without using article alone, creates through
`CatalogueMutationService`, records the result, and becomes repeat-safe through the locked terminal
state and resulting Item reference.

Correction approval locks the target and recomputes only the fields represented in the submission
snapshot. Any mismatch returns a stale conflict and leaves the proposal pending. Only allow-listed
basic fields and additive Alias are supported; arbitrary JSON, clearing, IDs, provenance internals,
Variant, ArticleAssignment, PriceEvidence, and ProductionAssignment changes are rejected. Previous
and proposed values remain in the contribution.

If the correction target is later merged, the pending proposal conflicts and remains pending for
explicit re-evaluation against the canonical record. Decided target/result references remain
historical and are never rewritten to imply that the original review concerned a different Item.

Approval never links or mutates a CollectionItem. An approved missing entry merely becomes available
to later P3.3 suggestions/manual search; the collector still explicitly confirms any personal link.

## User experience

The authenticated Catalogue contributions page contains a compact missing-entry form, correction
mode linked from an existing Catalogue reference, private contribution history/status, and a
reviewer-only queue. Corrections render `current -> proposed`; missing proposals show likely exact
Catalogue candidates as warnings. The Item page offers “Suggest a correction” for a linked reference
and “Catalogue entry missing? Suggest one” from the unlinked search area. EN/RU strings, labels,
non-colour-only states, keyboard-native controls, and a single-column mobile layout are included.

## Migration and data boundary

Alembic `20260903_0018` additively adds `users.is_catalogue_reviewer` and
`catalogue_contributions` with type/status/review-shape checks, restrictive foreign keys, and
contributor/status/target indexes. It seeds neither reviewers nor proposals. The manual development
Catalogue remains at its intentional 990 CatalogueItems / 990 SourceLinks baseline; P3.2c Saratov
ingestion remains explicit and was not run by P3.4.

## Deferred

P3.4 does not implement duplicate merge/delete, bulk editing/import by collectors, historical
evidence-table editing, every decoration/variant, direct personal linking, public profiles, voting,
reputation, discussions, notifications, social feeds, media publication/scraping, automated URL
verification, AI moderation, marketplace behavior, or a general administration platform.
