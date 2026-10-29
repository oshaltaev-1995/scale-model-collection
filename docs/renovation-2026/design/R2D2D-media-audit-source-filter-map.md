# R2D.2D Media Audit Source, Filter and Attention Map

**Status:** implemented and verified locally on 2026-10-29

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

## Source map

| Meaning | Authoritative records | Projection rule |
| --- | --- | --- |
| candidate state | `CatalogueMedia` | exact row UUID; processing, relationship and historical use remain separate |
| rights completeness | allowlisted `CatalogueMedia` declaration fields | same basis-specific minimum used by publication; evidence values are not returned |
| selection | `CatalogueItemMediaSelection` | active only when non-superseded for the current attachment and exact media; older rows are historical |
| suitability | `CatalogueItemMediaDecision` + exact selection | current only for exact item/media/checksum/selection fingerprint; mismatches are stale |
| public image | existing fail-closed public projector | current only when its projected canonical media UUID equals this row |
| publication history | item and cohort publication/member rows | published/revoked history is not current availability |
| lineage | exact attempt, selection source, Quick intent and submitter evidence | `manual_upload`, `factory`, `migration`, otherwise `unknown` |
| orchestration | exact Quick intent/step and batch member/result | pending and terminal failure remain distinct; item-only work is not copied to arbitrary candidates |
| historical action | accepted R2D.2C immutable sources | one global SQL union; authorizer is not labelled executor; legacy basis remains qualified |
| merge identity | current item ID + immutable original target/event item | current workspace and original/tombstone history stay distinct through `D -> S -> T` |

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

Wrong type/rank/timezone/view/filter context, malformed Base64/JSON and oversized identifiers return
the bounded cursor `422`; non-finite/exponent numeric values are never converted. The cursor is live,
not snapshot isolation: inserts, deletion or a state change can alter later membership. Changing the
view/filter clears pagination; an explicit refresh starts at page one.

## Attention map

| Reason | Candidate-local predicate |
| --- | --- |
| `processing_failed` | exact row is failed |
| `rights_incomplete` | exact non-withdrawn row fails basis-specific declaration completeness |
| `review_needed` | exact row is pending review or duplicate awaiting decision |
| `missing_active_selection` | exact row is newest approved candidate and the item has no exact active selection |
| `stale_suitability` | exact active selection has no current exact suitable/replacement decision |
| `rejected_replacement` | exact active decision requires replacement, or newest rejected candidate lacks a valid published fallback basis |
| `stale_publication` | exact recorded publication exists but current selection/suitability/media/rights/derivative/public rules disagree |
| `quick_publish_pending` | exact intent is awaiting upload, processing or advancing |
| `quick_publish_failed` | exact intent is stale, blocked, failed or verification failed |
| `batch_pending` | exact recorded media member is queued/running/verifying |
| `batch_failed` | exact recorded media member completed stale/blocked/failed |

The API returns every applicable reason and orders by the first reason above. An old rejected
alternative is not an item-wide failure when a different valid image remains public. A model with no
`CatalogueMedia` remains a real no-image item in the existing Models view; no synthetic media row is
created.

## Query and preview contract

PostgreSQL applies filters, deterministic ordering and `LIMIT + 1` before page enrichment. Item,
selection, decision, publication, lineage, orchestration and derivative context are batch-loaded for
page IDs. Listing performs no storage `HEAD`, original fetch or grant generation. The protected
proxy independently revalidates a current or recorded historical item/media relationship and only
serves the permitted thumbnail derivative with private/no-store and nosniff behavior.

The measured 10,000-row run is recorded in the package report and evidence JSON. It justified sole
Alembic head `20261029_0067` for `(catalogue_item_id, created_at, id)`. No history backfill, new event
store, queue table or production migration was introduced.
