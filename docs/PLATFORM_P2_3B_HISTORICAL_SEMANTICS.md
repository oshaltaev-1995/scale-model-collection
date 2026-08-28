# Platform P2.3b — Historical Semantic Reconciliation

## Status and boundary

Complete on 2026-08-28. P2.3b changes only PackagingRecord historical semantics and the approved
Disposition terminal taxonomy. P2.3a lifecycle/purge/Wishlist behavior is unchanged. Collection
movement, physical cloning, first-class variants, Catalogue linkage, and P2.4/P2.5 redesign remain
deferred. With P2.3a and P2.3b complete, Platform P2.3 is closed.

## Packaging history

`PackagingRecord` is an owner-scoped, multi-row child of one `CollectionItem`. Each row retains the
shared optional historical date, description, seller/source, exact price/currency, private notes,
created/updated timestamps, and optional paired `voided_at`/`void_reason`.

Structured dimensions are orthogonal:

- `presence = present | none | unknown`;
- `kind = original | replacement | unknown`;
- `condition = normal | damaged | unknown`.

When presence is not `present`, kind and condition must both be explicit `unknown`. PostgreSQL and
the API reject contradictory input rather than coercing it. `original + damaged` and
`replacement + normal` are both valid present states.

A real state change appends a row. Correction or enrichment of the same event uses `PATCH` and
keeps its ID; textual edits do not manufacture history. Wrong events are voided and retained. No
hard-delete endpoint or mutable current-packaging column exists.

Current packaging is the maximum non-void row ordered by:

1. `acquired_end`, otherwise `acquired_start`, otherwise the minimum date;
2. `created_at`;
3. UUID text as a deterministic final tie-break.

Thus an unknown/no-date row cannot override a known dated row. The owner timeline includes every
packaging row and exposes void status; the Cabinet shows current state plus bounded history
add/correct/void controls without changing its frozen visual system.

## Migration and legacy data

Alembic `20260828_0011` follows `20260828_0010`. It removes the singleton item uniqueness,
renames `status` to `presence`, adds kind/condition and void state, installs constraints/indexes,
and expands lifecycle/disposition checks. Preflight aborts on unexpected legacy enum values.

Every legacy row keeps its ID, owner/item relationship, date, seller/source, amount/currency,
description, notes, and timestamps. Backfill is deliberately conservative:

```text
present -> presence present, kind unknown, condition unknown
none    -> presence none,    kind unknown, condition unknown
unknown -> presence unknown, kind unknown, condition unknown
```

No free text is inspected. Downgrade works only while data remains representable by the singleton
legacy schema; it aborts before discarding multiple rows, structured kind/condition, void state, or
new lifecycle/disposition values.

## Disposition semantics

Canonical kinds are `sale`, `exchange`, `gift`, `lost`, `disposed`, and `other`. `exchange`
remains the stored trade/exchange value. Lifecycle mapping is:

```text
sale -> sold                 disposed -> disposed
exchange -> exchanged        other -> disposed
gift -> gifted
lost -> lost
```

The existing transactional engine remains authoritative: one active disposition, owner/item row
locking, history-preserving correction, and void restoration of `owned`, prior holding role, and
unarchived state. Filters, timeline, analytics, portable export, typed Angular controls, and EN/RU
labels accept the additive values.

## Import, export, and privacy

Legacy XLSX input still accepts only `present | none | unknown` packaging and creates one valid
historical row with unknown kind/condition. It does not infer semantics. Portable export already
used a row-oriented Packaging sheet, so version `1.0` remains valid and now includes all packaging
rows plus structured dimensions and void state; `status` remains as a compatibility alias equal to
`presence`. Human-readable export remains intentionally flattened to current packaging and does
not claim full reconstruction.

All packaging/history endpoints enforce authenticated owner predicates. Packaging prices,
seller/source, notes, disposition details, valuation history, and other ownership metadata remain
inside private DTOs; future public projections must remain separate.

## Verification boundary

Focused coverage includes multiple states, deterministic current selection, valid/invalid
dimension combinations, correction, void/reveal-previous, timeline, tenant isolation,
disposed/other lifecycle/correction/filter behavior, conservative legacy migration, downgrade
refusal, legacy import, multi-row portable export, typed frontend requests, Cabinet history actions,
and RU/EN catalogues. Acquisition, Valuation, CustomEvent, archive/delete/purge, media, and P2.3a
Wishlist behavior remain regression-gated by the full suites.
