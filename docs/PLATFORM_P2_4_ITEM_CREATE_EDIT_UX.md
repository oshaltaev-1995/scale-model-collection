# Platform P2.4 — Item Create/Edit UX Completion

## Status and boundary

Complete on 2026-08-28. P2.4 is a frontend-only completion package. It does not change the
CollectionItem domain, backend API shapes, database schema, Alembic history, Packaging/Disposition
semantics, or the frozen Collector Cabinet visual system. P2.5 and later packages remain deferred.

## Fast capture

Quick Add deliberately continues to require only an active Collection and item name. It uses the
authoritative default Collection without a first-row fallback, rejects unavailable targets, and
navigates to the stable CollectionItem ID returned by the create command.

The dialog now owns its pending and error state, prevents duplicate submission, preserves a failed
draft for retry, and resets after success. It reuses the shared dialog-focus behavior for initial
focus and Tab containment, supports Escape, returns focus to its trigger, and keeps visible announced
errors above the modal scrim.

## Independent enrichment drafts

Overview, Acquisition, Packaging, and characteristics have independent reset and mutation
boundaries. Saving Packaging refreshes only Packaging history/current state; it cannot replace an
unsaved Acquisition draft. Acquisition adopts its returned canonical record without resetting
Packaging or characteristics. Characteristic writes adopt the returned normalized values without
changing either historical-data draft.

Acquisition, Packaging, and characteristics expose explicit Cancel/reset behavior. Closing the
overall editor restores all supporting drafts from their authoritative persisted state, so cancelled
input does not reappear on the next edit session. Supporting-data load failures are visible and
retryable instead of silently hiding metadata.

## Contracts, validation, and action state

Acquisition and Packaging mutations use explicit TypeScript input interfaces matching the existing
FastAPI contract. Lifecycle, holding-role, condition, Acquisition, and Packaging code sets are
bounded where the current API already defines them.

Practical frontend bounds mirror existing API text limits without truncation. Currency requires
three letters when money is supplied, amount/currency pairing is checked before submission, and
stable field-oriented validation messages reduce generic 422 feedback while the backend remains
authoritative. Holding-role changes now prevent duplicate commands and expose success/failure state
without changing the physical item ID.

## Verification boundary

Focused component coverage includes Quick Add success/failure/retry/focus, malformed default state,
section pending/error behavior, authoritative response adoption, section cancel/reset, supporting
data recovery, holding-role commands, and cross-section draft isolation. Mocked P2.4 Playwright
coverage exercises desktop retry/navigation and Pixel 7 focus/overflow behavior.

The pre-existing valuation-dialog timeout remains deferred to P2.5, and the pre-existing private
photo file-input timeout remains deferred to P2.7. P2.4 does not repair or redesign those workflows.
