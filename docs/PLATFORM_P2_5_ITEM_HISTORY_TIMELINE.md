# Platform P2.5 — Item Detail and History Timeline Completion

## Status and boundary

Complete on 2026-08-28. P2.5 is a focused Item-detail/history vertical slice. It does not change
CollectionItem identity, Packaging/Valuation/Disposition semantics, the database schema, Alembic
history, private-media storage, or the frozen Collector Cabinet visual system. P2.6 and P2.7 remain
separate.

## Authoritative timeline

The private owner Item page consumes `GET /api/v1/items/{item_id}/timeline` through the existing
typed Angular service. The backend dynamically assembles the read model from exactly five
authoritative sources:

1. Acquisition;
2. PackagingRecord;
3. Valuation;
4. Disposition;
5. CustomEvent.

No `ItemEvent` table or second mutable event truth exists. Angular preserves the order returned by
the backend: known historical dates first, then start/end boundary, creation time, deterministic
source-kind order, and source UUID. It does not reconstruct or re-sort chronology.

Voided CustomEvents remain stored, are omitted from the normal active editable list, and now appear
as read-only timeline entries with `status = voided`. Valuation supersession, Packaging and
Disposition void state, current Packaging, and current Valuation-per-currency remain derived by
their existing domain rules.

## Current facts and chronology

The established photo-first Item record remains intact. Current Acquisition, Packaging, Valuation,
and Disposition summaries answer what is true now. The Additional disclosure contains one semantic
ordered owner timeline explaining what happened over time, including source-specific private
seller/source, money, notes, correction, supersession, and void context where the existing DTOs
provide it. Different currencies remain separate.

The header resolves the actual owned Collection, including non-default and archived Collections,
and links back through the private Collections route with the correct item-state view. These DTOs
remain private-owner projections; future public Item pages must define separate safe projections.

## Interaction reliability

Timeline and source-detail loading have scoped busy, failure, and retry states, so history failure
does not destroy the Item page or masquerade as an empty record. Successful history mutations
refresh the authoritative timeline. Valuation correction, CustomEvent editing, and Disposition
drafts reset on close and before a fresh Add action; dialog headings describe Add, Edit, or Correct
mode accurately. Pending controls prevent duplicate history commands, and errors remain visible and
announced within the active history surface or dialog.

The user-facing CustomEvent removal action is named Void event / Аннулировать событие because it
preserves the row. Sparse items retain a concise, non-pressuring history empty state.

## Verification boundary

Coverage includes five-source timeline composition and owner isolation, voided/active CustomEvent
status, deterministic cross-source ties, exact frontend order consumption, rich source details,
all six Disposition labels, current Packaging fallback, currency separation, Collection context,
dialog reset, scoped failure/retry, mutation refresh, EN/RU catalogues, and representative phone
history behavior. The formerly failing Valuation Playwright fixture now returns `[]` from the
multi-row Packaging endpoint and treats unexpected browser console exceptions as failures.

No migration was created. Photo upload/gallery behavior and its separately known mocked failure
remain deferred to P2.7; P2.5 does not begin P2.6.
