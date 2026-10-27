# R2B.1 — Catalogue Media Publication Contract & Safety

**Status:** `PASS` at repository/package level; not merged or deployed

**Authorized:** 2026-10-27

**Exact base:** R2A `c5598b8b06297ea28855534eef9887ff67fe43f2`

**Branch:** `codex/renovation-r2b1`

> **Supersession notice (2026-10-27):** this file records the R2B.1 result. The Revised Owner
> Contract and ADR-R2-002 subsequently made independent per-item publication the normal path and
> amended Reviewer global-media access to read-only. Historical cohort behavior remains compatible;
> use the R2B.2A package for current requirements.

## Objective

Accept ADR-R2-001 Option A and harden the existing public-media boundary without building the R2B.2
guided UI, R2C queue, R2D merge workflow or any image factory. The package must preserve old valid
public images while ensuring that new, changed or removed members cannot borrow stale publication.

## Accepted product contract

- Catalogue editorial state, technical media approval, active selection, suitability and cohort
  publication are five independent states.
- `CatalogueMedia.approved` is a technically eligible candidate, never sufficient publication.
- Explicit active selection is authoritative; legacy `is_primary` and resolver fallback remain for
  compatibility and are not aliases for `/select`.
- Series, whole-manufacturer and presentation-group membership use the exact rules in ADR-R2-001.
- The Owner publishes the readiness fingerprint they inspected; stale state conflicts atomically.
- Old unchanged members may remain visible through an active snapshot; new, changed and removed
  members fail closed.
- Merge history/publication does not transfer automatically; R2D implements that accepted policy.

## Implemented slice

### Membership and public projection

- Series requires a published Series and published Manufacturer.
- Manufacturer remains whole-manufacturer, including items that belong to a series.
- Presentation group filters draft, archived, merged and invalid-parent members.
- Public projection batch-validates current scope membership, active selection, active suitable
  decision, snapshot checksum, approved canonical media and requested derivative.
- The public path does not recalculate a whole cohort for each request.

### Publication concurrency

- `POST .../publish` requires `expected_readiness_fingerprint`.
- Scope roots and member items are locked/rechecked in one transaction; overlapping members use UUID
  lock order.
- Legacy resolved selection is materialized before final readiness.
- Fingerprint mismatch returns `CATALOGUE_ILLUSTRATION_COHORT_STALE` (`409`) before any snapshot or
  revocation.
- Repeat publish of unchanged readiness returns the current publication; explicit unpublish and
  later republish preserve both history rows.

### Management API and current caller

The cohort response retains `published` for compatibility and adds:

- `active` — current fingerprint/count matches the active snapshot;
- `update_required` — an active snapshot exists but readiness/membership changed;
- `revoked` — history exists but no active snapshot;
- `unpublished` — no history exists for the scope/policy.

The existing Angular caller sends the displayed fingerprint. No combined mutation or new
administrative screen is introduced.

## R2B.2 API/UI contract

R2B.2 consumes the existing item/media/review APIs and this exact cohort contract:

1. Load the item and cohort preview; retain `readiness_fingerprint` with that rendered state.
2. Present one plain-language **Next step** action based on role and the first blocking layer.
3. Keep a compact five-row summary: Record, Technical media, Selected candidate, Suitability,
   Public image. Each row shows state and an optional disclosure for IDs/checksums/history.
4. Owner publish sends the retained fingerprint. A stale `409` reloads and explains what changed;
   it is never silently retried.
5. Success is shown only when the returned `publication_state` is `active`; `update_required` says
   that existing valid images may remain but the cohort needs a fresh checkpoint.
6. Reviewer sees review/suitability next steps, never a disabled Owner publish control suggesting
   authority.
7. After active publication, verify the real public projection and show **Public image available**
   or the exact fail-closed reason; do not infer it from technical approval.

Recommended layout: a single sticky/near-title **Next step** card, followed by a one-line five-state
rail on desktop and five compact stacked rows on mobile. Technical details belong in one
**Details and history** disclosure, not in the default action surface.

## Verification contract

- direct API role boundary for Reviewer versus Owner publication;
- invalid/draft parent and group membership filtering;
- mandatory/stale fingerprint and no partial snapshot;
- concurrent selection/publication serialization;
- idempotent repeat publish, explicit revocation and historical republish;
- existing snapshot survives a new member, while new and removed members have no public image;
- active selection/decision/checksum/approval/derivative fail-closed checks;
- focused Angular request/interaction tests for the changed payload;
- R1A/R1B/R1C/R2A representative regressions; no production release gate.

## Preserved state

No migration or data rewrite is included. Existing Catalogue UUIDs, media, derivatives, rights,
`is_primary`, selections, decisions, cohort publications/member rows, provenance, audit events and
merge histories remain intact. Personal `CollectionItem` media and all R1A/R1B/R1C controls are
unchanged.

## Excluded and stopped

- no guided R2B.2 media UI beyond the required current API caller update;
- no R2C aggregate queue/history endpoint;
- no R2D merge execution change;
- no mass revocation, reconciliation, migration, generation or real-data mutation;
- no main merge, production access, release gate or deployment under OPS-01.

## Rollback

There is no schema rollback. A normal Git revert restores the old API/runtime. Because the new
request fingerprint is a safety boundary, rollback must revert backend and Angular caller together.
No existing history row requires reversal.
