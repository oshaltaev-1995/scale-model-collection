# ADR-R2-004 — Durable Selective Catalogue Publication

**Status:** Accepted and implemented by the bounded R2C.2 repository package; production
`NOT TESTED`, migration not applied outside isolated automation

**Decision date:** 2026-10-28

**Extends:** ADR-R2-002 independent item publication and the R2C.1 exact read-only preview. It does
not change ADR-R2-001 layered readiness, ADR-R2-003 Quick Publish, the ADR-R1-001 role matrix or
historical cohort compatibility.

## Context

R2C.1 lets Owner select at most 20 Catalogue items and preview exact readiness, but intentionally
does not mutate publication. Repeating the existing one-item endpoint from Angular would make the
browser the orchestrator, lose durable progress after navigation, weaken one-command idempotency
and make mixed results difficult to represent honestly.

The approved R2C.2 workflow needs one Owner confirmation for an ordered selection while preserving
the fact that every CatalogueItem is published independently. A blocked, stale or operationally
failed model must not roll back or prevent unrelated valid models. The command may publish only the
selection/readiness state Owner saw; it cannot approve media, create selection or suitability,
publish a draft record, invoke the factory or adopt a newer fingerprint automatically.

## Decision

Add a bounded durable command over the existing per-item publication operation:

- `POST /api/v1/catalogue/review/illustrations/items/batch-publications` accepts one Owner-scoped
  UUID idempotency key and 1–20 unique ordered entries containing `item_id` and the exact
  `expected_publication_fingerprint` returned by preview;
- `GET .../batch-publications/{batch_id}` and the bounded history list expose sanitized durable
  status to Owner and read-only Catalogue Reviewer;
- Guest and Ordinary User cannot inspect the protected result, and only Owner may create it;
- one PostgreSQL `BackgroundJob` receives only the batch UUID, never Owner credentials, session
  material, rights evidence or arbitrary administrative instructions.

`CatalogueMediaBatchPublication` freezes Owner actor, idempotency key, ordered-request fingerprint,
bounded item count, aggregate status/counters and timestamps. Each
`CatalogueMediaBatchPublicationItem` freezes its item, original ordinal and expected publication
fingerprint, then records execution state, terminal result, bounded reason, attempt count and links
to the ordinary item-publication/derivative evidence. The migration is additive and does not edit
existing media, selection, suitability, publication, cohort, provenance or audit rows.

## Per-item execution

The worker processes members in request order, but each member has its own short transactions and
locks. There is no global Catalogue lock and no all-items transaction.

1. Lock the durable item attempt and batch; recheck that the authorizing account is still an active
   Owner.
2. Lock/rebuild ordinary item readiness through ADR-R2-002 and require the exact stored
   publication fingerprint.
3. Require published item/parents, exact active selection, technical approval, matching suitability,
   canonical rights/checksum and required derivative.
4. Preflight the exact derivative object and size before publication.
5. Rebuild readiness under the item/publication locks immediately before calling the existing
   one-item `publish_item` domain operation.
6. If the same exact candidate is already publicly projected, record `skipped` without creating a
   publication event. Otherwise append the normal per-item publication checkpoint.
7. Verify the actual public projector and exact derivative object before terminal `success`.

The only terminal item results are:

- `success` — a new/replacement checkpoint was appended and public projection/storage agree;
- `skipped` — the exact candidate was already publicly current and verification agrees;
- `stale` — the frozen preview fingerprint no longer matches;
- `blocked` — current mandatory readiness predicates fail;
- `failed` — an operational or postcondition failure prevents a truthful success claim.

Aggregate status never replaces these individual outcomes. A batch can complete with a mixture of
all result classes.

## Idempotency, interruption and recovery

The request fingerprint covers schema version, original order, item UUIDs and exact fingerprints.
For one Owner, the same idempotency key plus identical payload returns the existing batch; reuse
with a different payload returns conflict. Database uniqueness closes concurrent-create races.

After a checkpoint is committed, the item enters a durable `verifying` state with publication,
media and derivative identities. A worker crash or storage interruption resumes verification only;
it cannot blindly append another publication. Storage interruption on one member does not stop
later members from committing their independent results. The unfinished member remains resumable
through bounded BackgroundJob attempts; terminal retry exhaustion settles only unfinished members
as failed while preserving already completed outcomes and ordinary domain history.

A browser reload or closed tab changes nothing. Angular polls protected GET state and carries the
batch UUID in the route; it does not replay item mutations. A changed item, selection, suitability,
media status, rights/checksum, derivative or prior publication produces `stale`/`blocked`, never an
automatic authorization refresh. A new fingerprint requires a new preview and Owner confirmation.

## Safe replacement and compatibility

ADR-R2-002 remains authoritative. A valid public image A stays available while replacement B is
prepared. The batch can cut over only after B passes the exact independent checkpoint. If B becomes
stale, blocked or fails, the attempt does not revoke A. Historical complete-cohort snapshots remain
immutable fallback for untouched legacy items; new item events retain their existing precedence.

Quick Publish remains a different workflow: it begins with an exact manual upload authorization and
may orchestrate preparation steps. Selective batch publication accepts only already approved,
selected and suitable media. It never mass-approves, selects, creates suitability or publishes a
draft Catalogue record.

## Role, privacy and audit boundary

- Owner can create a batch and read results.
- Catalogue Reviewer can inspect queue, preview and sanitized batch results only.
- Ordinary User and Guest receive no protected queue/result access.
- Public Catalogue DTOs remain unchanged and expose no originals, object keys, rights evidence,
  batch/job payload, actor/session token or personal CollectionItem media.
- Authorization and completion are audited at batch level; every created publication remains the
  ordinary append-only item event with a batch linkage audit entry.

## Bounded R2C.2 realization

R2C.2 adds migration `20261028_0064`, the Owner command/read endpoints, narrow worker handler,
independent recovery states and the existing queue's confirmation/progress/result/history surface.
The UI counts actionable `new` plus `replacement` items, distinguishes already-current and blocked
members, sends exactly one command, survives reload and shows per-model outcomes. It adds no retry
button that could broaden authorization; a stale/blocked/failed item returns to exact-item review.

Production remains frozen under OPS-01. No production migration/data operation, real Catalogue
publication, factory execution, merge, R2D or R3 work is authorized by this ADR.
