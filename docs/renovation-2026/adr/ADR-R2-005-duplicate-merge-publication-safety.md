# ADR-R2-005 — Duplicate Merge Publication Safety

**Status:** Accepted and implemented by the bounded R2D.1 repository package; production
`NOT TESTED`

**Decision date:** 2026-10-28

**Extends:** ADR-R1-001 Catalogue governance and ADR-R2-001 through ADR-R2-004. It does not change
the layered public-image predicate, independent item checkpoints, Quick Publish authorization,
selective batch semantics or Reviewer read-only boundary.

## Context

The original Catalogue duplicate merge predates explicit media selection, item suitability,
append-only per-item publication/revocation, durable Quick Publish and selective batch publication.
Its preview hash covered canonical records and older relationship/media rows, but not every newer
identity and fingerprint that can affect the public image. A plan could therefore remain apparently
current after a relevant selection, decision, publication, Quick Publish or batch change.

Moving `CatalogueMedia` from a duplicate UUID to the survivor is an administrative relationship
change, not a grant to publish those bytes for another canonical identity. Historical selections,
decisions and publication events prove what was authorized for their original item UUID; rewriting
them would erase that meaning. At the same time, an unchanged valid publication belonging to the
survivor must not be revoked merely because another record is merged into it.

## Decision

### Exact preview authorization

The merge preview fingerprint binds both canonical item snapshots, differences, conflicts,
calculated actions and deterministic rows for all merge-relevant relationships. In addition to the
pre-existing Catalogue links, it now includes:

- Catalogue media identity, original target, processing/primary/duplicate state, checksum, review
  fingerprint and derivatives;
- explicit selection IDs, media/checksum, selection fingerprints, source and supersession state;
- suitability decision IDs, media/checksum/selection fingerprints, decision/source and
  supersession state;
- every per-item publish/revoke event and its exact media, decision, selection and readiness
  fingerprints;
- historical cohort publication membership and its item/media/decision/selection identities;
- Quick Publish intent identity, lifecycle state, exact expected/current identities and
  fingerprints;
- selective batch membership, batch/item execution state, exact request/publication fingerprints
  and resulting publication/media identity;
- CollectionItem, Wishlist, presentation-group and other existing relationship identities used by
  merge execution.

Execute locks both `CatalogueItem` rows in ascending UUID order, rebuilds the plan inside the same
transaction and requires the exact preview SHA-256. Any relevant change returns
`CATALOGUE_MERGE_PREVIEW_STALE` as HTTP `409`; the server never adopts a changed plan implicitly.
An execution-time conflict also returns `409` without a partial merge.

### Publication and history

- `CatalogueMedia` rows may move to the survivor for administration, while their immutable
  `original_target_catalogue_item_id`, rights, provenance and byte history remain unchanged.
- Selection, suitability, per-item publish/revoke, cohort publication, Quick Publish and batch
  history remain attached to their original CatalogueItem IDs and event IDs. They are not rewritten
  or transferred.
- A duplicate's publication never authorizes the survivor. Moved media requires a new explicit
  selection, current suitability and per-item publication checkpoint before it can become public.
- The survivor's own unchanged valid checkpoint remains eligible. If its exact frozen predicates
  cease to hold, the ordinary fail-closed public projector withholds it.
- Legacy `is_primary` may be reconciled for administrative fallback, but it is neither selection nor
  public authorization and cannot make media public by itself.
- Historical complete-cohort snapshots remain immutable. A tombstoned duplicate is ineligible for
  public projection; its old membership does not transfer authorization to the survivor.
- The duplicate keeps a redirect/tombstone and the merge keeps an immutable plan summary and audit
  identity. No merge invokes the factory or creates approval, suitability or publication events.

### Concurrent operations and lock order

There is no global Catalogue lock.

1. Merge execution locks the two CatalogueItem rows in ascending UUID order and then recomputes the
   preview. It reads Quick Publish and batch states without acquiring those workflow-row locks.
2. Batch command creation locks all requested CatalogueItem rows in ascending UUID order before it
   persists the command, and rejects a missing or tombstoned item. If merge commits first, the new
   batch is denied; if batch is admitted first, merge sees it as active and is blocked.
3. Quick Publish intent creation already locks the exact CatalogueItem before storing its durable
   authorization. Its worker locks the intent before the item. Because merge never waits on the
   intent row, an active intent makes the merge fail closed and releases the item lock rather than
   creating an inverse-lock cycle.
4. Batch execution locks its own batch/member state before entering the existing item-publication
   lock. Merge similarly reads active batch state without waiting on those workflow rows and exits
   with a conflict.
5. Existing selection, suitability and per-item publication operations continue to serialize on
   the CatalogueItem. A plan made before any such mutation becomes stale when execute rebuilds it.

Quick Publish states `awaiting_upload`, `processing`, `advancing` and `verification_failed` are
active for merge purposes. A batch in `queued` or `running` blocks merge while the relevant member
is unfinished. The Owner must finish or otherwise resolve that workflow and request a fresh preview.

### Personal links and privacy

CollectionItem links are rewired transactionally to the survivor. Wishlist history is preserved;
where two active rows would collide, the duplicate-side row is dismissed before rewiring rather
than deleted. The public Catalogue projection remains the only authority for a public image.

Merge search, item lookup and preview are protected Reviewer/Owner operations. Execute remains
Owner-only. Preview image URLs are short-lived grants to an eligible derivative and expose no
storage key, original, rights evidence, actor/session data or personal CollectionItem media. Guest
and Ordinary User receive no privileged merge read or write access.

## Owner workflow

The existing `/catalogue/duplicates` route uses readable search and selection for **Keep** and
**Merge** records. Preview shows their human facts, images, material differences, exact relationship
counts, public-image outcome, preserved history, required re-review and active blockers. UUIDs and
fingerprints remain in an advanced technical disclosure. Reviewer receives the same evidence
read-only; Owner supplies a reason and confirms through an accessible dialog before execute.

## Compatibility and migration

No schema migration or data backfill is required. Existing Catalogue UUIDs, tombstones, media,
rights/provenance, selections, decisions, publication/revocation events, cohort snapshots, Quick
Publish and batch ledgers remain append-only or otherwise preserved under their existing contracts.
Alembic remains at sole head `20261028_0064`.

## Deferred work

R2D.2 may audit and integrate logo administration, provenance/activity presentation and an
Owner-wide media audit. It must not reinterpret this merge contract or start without separate Owner
authorization. Production merge, migration, deployment and real-data operations remain prohibited
under OPS-01.
