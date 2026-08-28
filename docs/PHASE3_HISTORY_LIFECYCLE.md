# Phase 3 — History, Lifecycle, Archive, and Controlled Delete

## Status

Implemented on 2026-08-23. This delivery stops before Phase 4 private media.

## Migration and Scope

Alembic revision `20260823_0003` follows, and does not alter, revisions `20260822_0001` and `20260823_0002`. It adds:

- `valuations` with append-only correction links and explicit void state;
- `dispositions` with one-active-record enforcement and pre-disposition holding role;
- `custom_events` for collector history without a specialised source;
- `archived_at`, `deleted_at`, and `purge_after` on `collection_items`;
- owner/item composite foreign keys, state checks, partial uniqueness, and query indexes.

It adds no media, wishlist, import/export, analytics, catalogue, AI, billing, marketplace, or community persistence.

## Valuations

Valuations are historical rows, never a mutable current-value field. Money uses exact decimal amount plus uppercase currency, and dates use the shared historical-date representation.

Correction locks the source valuation and item, marks the source void with its reason, and appends one replacement linked through `supersedes_valuation_id`. A database uniqueness rule prevents competing replacements. A plain void retains the row and its explanation.

Current valuation is computed independently per currency. Eligible rows are neither void nor superseded; selection orders by valuation boundary, then `created_at`, then identifier. Unknown-date rows remain historical but cannot outrank a dated row. The API marks current rows for presentation; it does not persist a duplicated current pointer.

## Disposition and Ownership Restoration

An owned item can receive exactly one active disposition:

```text
sale     -> sold
exchange -> exchanged
gift     -> gifted
lost     -> lost
disposed -> disposed
other    -> disposed
```

The transaction locks the item, stores its prior `holding_role`, appends the disposition, changes lifecycle, and writes an audit record. Requests require explicit confirmation. Sale-only amount/currency fields are not applied to other disposition types.

Disposition never auto-archives. A terminal item remains visible in Former Items until explicit archive. Voiding the active disposition locks both records, preserves the voided history, restores `lifecycle_status = owned`, restores the recorded `holding_role`, clears `archived_at`, and audits the correction. A later corrected disposition may link to the voided record without replacing history.

## Archive, Delete, Recovery, and Purge

Archive is accepted only for terminal items: `sold`, `exchanged`, `gifted`, `lost`, or `disposed`.
It changes only `archived_at`; unarchive clears only that field. Owned items cannot be archived.

Normal delete is available only for an archived terminal item. It sets `deleted_at` and `purge_after` 30 days later and inserts a PostgreSQL durable job in the same transaction. Until the deadline, the item appears in Recently Deleted and can be restored. Restore clears deletion/purge state, leaves the item archived, and makes the matching queued purge intent harmless.

The worker decrypts the minimal owner/item/deletion-generation payload, locks that exact owner-scoped item, and purges only when the generation still matches and the deadline has arrived. Restored, replaced, early, or already-purged work is retry-safe. Existing queue claim, renewable lease, fencing, retry/backoff, and terminal-dead semantics remain authoritative.

Platform P2.3a verified the final purge against the complete item aggregate, including history,
characteristics, private media/derivatives, and Wishlist fulfilment. The aggregate is removed after
durable media cleanup; a fulfilled Wishlist row survives with its timestamp intact and its direct
item link set to `NULL`. The same package database-enforced the existing historical-date shapes for
valuations, dispositions, and custom events without changing their semantics.

## Timeline and Custom Events

`CustomEvent` supports restoration, repair, discovered defect, replaced part, provenance, collector note, and other collector-specific history. It has the shared historical date plus optional title/notes. Edit updates that source; remove retains a void marker rather than creating a second business authority.

Platform P2.3b extends the original Phase 3 taxonomy without renaming stored values: `exchange`
remains canonical, while `disposed` and `other` both use the broad `disposed` lifecycle. Existing
void/correction, one-active-record, locking, prior-role restoration, and archive separation apply
unchanged to all six kinds.

The timeline is an owner-scoped read model assembled at query time from exactly five authoritative source types:

1. `Acquisition`;
2. `PackagingRecord`;
3. `Valuation`;
4. `Disposition`;
5. `CustomEvent`.

It displays correction status and uses deterministic date/creation/source ordering, with unknown dates last. Packaging contributes every historical event rather than a singleton; voided packaging remains persisted. No `ItemEvent` table or duplicated derived business-history row is persisted.

Platform P2.5 completed the owner-facing consumption of this read model. The Item page renders all
five sources in the exact order returned by the API, while preserving separate current-fact cards.
Voided CustomEvents remain excluded from the active editable event list but now appear read-only in
the authoritative timeline with `status = voided`.

## API and Responsive UI

Owner-scoped endpoints provide valuation list/add/correct/void, disposition list/create/void, archive/unarchive, soft-delete/restore, custom-event CRUD, and the assembled timeline. Default item reads hide soft-deleted records; collection queries expose explicit `current`, `former`, `archive`, and `deleted` views plus lifecycle, disposition-type, and valuation-presence filters.

Angular provides EN/RU item navigation, valuation/correction forms, disposition confirmation and restoration, custom-event history, and separate Collection, Duplicates, Former Items, Archive, and Recently Deleted views. Phase 3 controls use responsive stacked layouts and touch-sized actions. No photo or media placeholder was converted into Phase 4 functionality.

## Security, Concurrency, and Tests

Every private history/state endpoint includes authenticated `owner_user_id`; composite foreign keys require every child to agree with its item owner. Cross-user resource identifiers return the same not-found boundary as other private resources. Audit records cover disposition, correction, archive, delete, and recovery without copying notes or financial values.

Integration coverage includes:

- multi-currency current valuation, same-date tie-breaking, unknown dates, correction races, and voids;
- all six disposition kinds and their lifecycle mappings, one-active concurrency, audit rollback,
  archive restrictions, and role restoration;
- archive-first deletion, restore-within-window, stale purge cancellation, and worker purge;
- custom-event CRUD, approximate dates, five-source deterministic timeline, and absence of `ItemEvent`;
- two-user isolation for valuations, dispositions, corrections, archive, deletion/recovery, custom events, and timeline;
- Angular request shaping, EN/RU production localization, and a phone E2E lifecycle/history/delete/restore scenario.

## Deliberately Deferred

Phase 4 owns private photos, S3-compatible grants, quarantine/decoding, derivatives, original retention, and HEIC/HEIF gating. Wishlist, import/export, analytics, production provider selection, global catalogue, AI, billing, marketplace, and community remain in their reviewed later boundaries.
