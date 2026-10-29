# R2D.2D Media Audit Source, Filter and Attention Map

**Status:** implemented in R2D.2D and corrected/verified by R2D.2D.1–D.3 on 2026-10-29;
final independent acceptance pending

**Normative context:** ADR-R1-001, ADR-R2-001–005,
`R2D2-catalogue-administration-contract.md` and `R2D2C-timeline-source-map.md`.

## Projection boundary

`GET /api/v1/catalogue/review/media/audit` projects one real `CatalogueMedia` UUID per row.
`GET /api/v1/catalogue/review/media/audit/history` projects recorded global-media actions and
outcomes. Both use `ReviewerAuth`: Owner and Catalogue Reviewer read; Ordinary receives `403` and
Guest `401`. Neither endpoint mutates state.

The projection excludes `CatalogueLogo`, private `Media`/`CollectionItem`, originals, storage keys,
signed grants, legal evidence bodies, raw audit/worker payloads, tokens and collector data. A
protected exact item/media thumbnail path is the only media URL returned.

## Fingerprint compatibility

The audit SQL preserves the existing persisted byte contracts rather than defining a fourth
serializer:

- `item_facts_fingerprint` and the derivative manifest use sorted compact Python JSON with default
  `ensure_ascii=True`;
- the media-review fingerprint intentionally uses sorted compact JSON with `ensure_ascii=False`.

The PostgreSQL item/derivative expressions therefore ASCII-escape Unicode exactly as Python does,
including DEL (`U+007F`) and paired surrogate escapes for supplementary-plane code points. The
media-review expression continues to hash raw UTF-8 JSON. Direct SQL-expression versus actual
Python-oracle tests cover ASCII and Unicode text containing DEL, Cyrillic, accented Latin, Unicode
punctuation, supplementary Unicode, JSON escapes, null/empty and dates. Filtering remains in
PostgreSQL before order and `LIMIT + 1`.

## Source map

| Meaning             | Authoritative records                                                                    | Projection rule                                                                                                                                                                                                |
| ------------------- | ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| candidate state     | `CatalogueMedia`                                                                         | exact row UUID; processing, relationship and historical use remain separate                                                                                                                                    |
| rights completeness | allowlisted `CatalogueMedia` declaration fields                                          | same basis-specific minimum used by publication; evidence values are not returned                                                                                                                              |
| selection           | `CatalogueItemMediaSelection`                                                            | active only when non-superseded for the current attachment and exact media; older rows are historical                                                                                                          |
| suitability         | `CatalogueItemMediaDecision` + exact selection + current media row                       | current only when item/media/checksum/selection fingerprint agree with each other and the row's current bytes; mismatches are stale                                                                            |
| public image        | existing fail-closed public projector plus the equivalent bounded SQL evidence predicate | current only when the projector returns this exact media UUID and current item facts, review/derivative fingerprints, selection, decision, checksum, canonical media and source-specific parent scope validate |
| publication history | item and cohort publication/member rows                                                  | an item event takes precedence over older cohort state; a superseded cohort basis is historical; recorded invalid effective basis is stale; effective revoked and never remain distinct                        |
| lineage             | exact attempt, selection source, Quick intent and submitter evidence                     | `manual_upload`, `factory`, `migration`, otherwise `unknown`                                                                                                                                                   |
| orchestration       | exact Quick intent/step and batch member/result                                          | pending and terminal failure remain distinct; item-only work is not copied to arbitrary candidates                                                                                                             |
| historical action   | accepted R2D.2C immutable sources                                                        | one global SQL union; authorizer is not labelled executor; legacy basis remains qualified                                                                                                                      |
| merge identity      | current item ID + immutable original target/event item                                   | current workspace and original/tombstone history stay distinct through `D -> S -> T`                                                                                                                           |

## Filter map

Candidate views accept localized human search; manufacturer and series; exact item/media; evidenced
lineage; technical state; rights completeness; selection, suitability and publication state;
attention reason; Quick/batch state; and timezone-aware inclusive date instants. History accepts
human/item/media/source/date context plus an allowlisted event-type list. Candidate-only filters on
History and attention-only filters on Images return `422`.

Page size is 1–50. Cursors carry a fixed version, projection kind, SHA-256 filter digest and exact
SQL order tuple. Static traversal is deterministic with unique tie-breaks:

- Images: `(created_at DESC, media_id DESC)`;
- Needs attention: `(reason_rank ASC, created_at DESC, media_id DESC)`;
- History: `(occurred_at DESC, source_rank DESC, event_id DESC)`.

Wrong type/rank/timezone/view/filter context, malformed Base64/JSON, oversized identifiers and UTC
normalization overflow return bounded `422`; non-finite/exponent numeric values are never converted.
The cursor is live, not snapshot isolation: inserts, deletion or a state change can alter later
membership. Changing the view/filter clears pagination.

The Angular client keeps a rolling filter-bound path for at most 12 previous cursors. That bound
never stops forward traversal. When a valid later-page URL has no retained predecessor, the control
truthfully offers **First page**. Applied filter chips and requests derive from URL state; draft form
edits do not change them until Apply. Candidate focus uses `media:<UUID>` and History focus uses
`event:<event_id>`.

The page-path JSON is encoded as UTF-8 bytes before URL-safe Base64 and decoded symmetrically.
Cyrillic, accented Latin and Unicode punctuation remain exact. The encoded path is limited to
40,000 characters in addition to the existing per-field/cursor and 12-entry bounds. Malformed,
oversized or context-mismatched paths are discarded without weakening the server cursor.

Workspace transitions preserve compatible `q`, manufacturer, series and source. Models'
`manufacturer:<UUID>` is normalized to the audit API's bare UUID and restored on return. Candidate
filters survive Images <-> Needs attention; `reason` is removed when leaving Needs attention;
candidate-only filters are removed on History; `event` is removed on candidate views. Unsupported
Models group scope is cleared on entry to audit rather than represented by a misleading URL/chip.
Every incompatible transition clears cursor/page/path/focus/item/batch context atomically.

## Effective publication precedence

On a static projection, the five states are mutually exclusive and cover the intended candidate
set:

1. `current`: valid effective item publication, or valid active cohort only when no item event has
   taken precedence;
2. `stale`: the effective recorded basis exists but current fail-closed evidence is invalid;
3. `revoked`: effective item revocation, or cohort revocation before any item event supersedes it;
4. `historical`: publication history exists but is not the effective current/stale/revoked basis;
5. `never`: no item or cohort publication history exists.

History keeps every immutable source event regardless of the effective candidate state. Thus a
cohort publish -> cohort revoke -> valid item publish for the same media is `current` in Images,
excluded from `revoked`/`stale`, and still shows the cohort revocation in History.

Parent eligibility is source-specific and matches the established public projector:

- every source requires a published, non-merged item and published manufacturer;
- independent item publication additionally requires no linked series or a published linked
  series;
- a manufacturer cohort retains its whole-manufacturer meaning and does not become stale solely
  because the item is later linked to a draft series under that same manufacturer;
- a series cohort requires the exact current published series;
- a presentation-group cohort requires current membership in the published group and no linked
  series or a published linked series.

Item-event precedence, exact selection/suitability, rights, checksums, review and derivative
evidence remain unchanged. This is read-projection parity, not a change to publication execution or
authoring policy.

## Attention map

| Reason                     | Candidate-local predicate                                                                                                                                                                                          |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `processing_failed`        | exact row is failed                                                                                                                                                                                                |
| `rights_incomplete`        | exact non-withdrawn row fails basis-specific declaration completeness                                                                                                                                              |
| `review_needed`            | exact row is pending review or duplicate awaiting decision                                                                                                                                                         |
| `missing_active_selection` | exact row is newest approved candidate and the item has no active selection; an unselected alternative does not copy this item-wide absence                                                                        |
| `stale_suitability`        | exact active selection has no current exact suitable/replacement decision                                                                                                                                          |
| `rejected_replacement`     | exact active decision requires replacement, or newest rejected candidate lacks a valid fail-closed item/cohort public fallback; an unselected rejected alternative does not break valid published A                |
| `stale_publication`        | exact recorded current basis exists but current item facts, selection, suitability, media review/checksum, rights, derivative, scope or public projection disagrees; superseded cohort media is historical instead |
| `quick_publish_pending`    | exact intent is awaiting upload, processing or advancing                                                                                                                                                           |
| `quick_publish_failed`     | exact intent is stale, blocked, failed or verification failed                                                                                                                                                      |
| `batch_pending`            | latest exact recorded media member is queued/running/verifying, independent of a running sibling/parent                                                                                                            |
| `batch_failed`             | latest exact recorded media member completed stale/blocked/failed; older failures stay only in History                                                                                                             |

The API returns every applicable reason and orders by the first reason above. An old rejected or
approved alternative is not an item-wide failure when a different valid image is selected/public.
Quick Publish has one durable intent per exact media UUID by schema. A model with no
`CatalogueMedia` remains a real no-image item in the existing Models view; no synthetic media row is
created.

## Global History identity

The stable cursor tuple is unique per projected member. Cohort events keep the source publication
UUID but use `cohort_publication:<publication>:item:<item>:published|revoked` as event identity.
Angular tracks and restores this event identity, not merely the shared media UUID. A 28-member
cohort now exercises 140 interleaved submitted/selection/suitability/published/revoked events,
including tied timestamps, at page sizes 1, 2 and 25. Both mixed and cohort-filtered traversal assert
the complete expected event identity sets, stable order, exact item/media/source attribution, no
duplicates or omissions, and termination. Accepted event-time/original merge identity and C.2
legacy qualifications are unchanged.

## Query and preview contract

PostgreSQL applies the same exact validity filters used for DTO/public-state classification,
deterministic ordering and `LIMIT + 1` before page enrichment. No mismatching row is discarded after
the limit. Item,
selection, decision, publication, lineage, orchestration and derivative context are batch-loaded for
page IDs. Listing performs no storage `HEAD`, original fetch or grant generation. The protected
proxy independently revalidates a current or recorded historical item/media relationship and only
serves the permitted thumbnail derivative with private/no-store and nosniff behavior.

The final R2D.2D.3 10,000-row run records non-empty Unicode, current, stale and revoked samples in
addition to default/attention/history plans. The exact current/stale/revoked predicates are planned
with the endpoint's `SET LOCAL jit = off` transaction setting. The existing measured index and sole
Alembic head remain `20261029_0067`; D.3 adds no migration. No history backfill, new event store,
queue table or production migration was introduced.
