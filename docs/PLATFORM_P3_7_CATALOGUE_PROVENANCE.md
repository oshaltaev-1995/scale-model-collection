# Platform P3.7 — Catalogue Provenance

Status: **CLOSED**

## Purpose and authoritative requirement

P3.7 makes ordinary shared Catalogue facts traceable to the reviewed evidence that actually states
them. The roadmap requires that shared facts have traceable provenance where practical, recognizes
manufacturer documentation, packaging, collector references, user contributions, and later external
datasets as potential sources, and says that uncertain Catalogue data must not be presented as
unquestionable fact.

P3.7 does not turn the Catalogue into a knowledge graph, move private Collection facts into the
shared domain, or replace stronger evidence models delivered by earlier packages.

## Reconciliation

| Existing mechanism | Assessment | P3.7 treatment |
| --- | --- | --- |
| Source, Batch, SourceRecord, review/apply history | Complete observation and decision history; partial for field authority | Reused as ingestion evidence |
| CatalogueItemSourceLink | Complete item/source identity link; missing field/value binding | Kept unchanged; never interpreted as support for every field |
| P3.2c Variant, ArticleAssignment, PriceEvidence and ProductionAssignment | Complete specialized historical evidence | Remains authoritative and is summarized, not flattened |
| P3.4 contributions | Complete proposal/review history; missing binding from approved values to current facts | Approved results now create assertions |
| P3.5 merge ledger | Complete identity audit; missing relationship for new assertions | Assertions move to the survivor while retaining original target |
| P3.6 media rights | Complete media-specific provenance | Remains separate |
| P3.6B references, attempts and QA | Complete generation provenance | Remains separate |
| Ordinary CatalogueItem fields | Missing durable field/value support | Closed by `CatalogueFactAssertion` |

There was no conflict with approved earlier behavior.

## Production model

`CatalogueFactAssertion` is an additive, value-bound evidence relationship for manufacturer, brand,
Series, scale, name, article number, issue number, prototype model, colour, release date, and aliases.
Each assertion records the current Catalogue target, immutable original Catalogue target, fact key,
JSON value snapshot, SHA-256 value fingerprint, evidence origin, evidence status, and exactly one
durable evidence reference: an ingestion SourceRecord or an approved contribution.

The current-value relationship is computed by comparing the assertion snapshot with the current
canonical projection. A later edit therefore makes older support stale without deleting it or
falsely applying it to the new value.

### Evidence origins and status

Origins are `external_dataset`, `manufacturer_documentation`, `packaging`, `collector_reference`,
`reviewed_user_contribution`, `curated_historical_evidence`, `operator_curation`,
`derived_from_existing_source`, and `other`. Publication lists map to external datasets,
manufacturer catalogues to manufacturer documentation, and reviewed structured historical files to
curated historical evidence. This is classification, not automatic source scoring.

Evidence status is `verified`, `strong`, `supported`, `uncertain`, or `conflicting`. `unsupported`
is derived for a populated canonical fact with no assertion supporting its current value; no fake
assertion is stored. The labels describe reviewed evidence, never AI probability. P3.7 records
reviewed ingestion and approved contributions as `supported`; it does not promote them based on
popularity or source count. Compatible and conflicting sources remain separate assertions and do
not automatically change canonical truth.

## Trusted mutation integration

Reviewed P3.2 application creates assertions only for fields present in the normalized candidate.
Matching claims support the current value; differing linked claims remain conflicting. SourceLink
existence alone is never expanded into field authority.

P3.4 approval creates assertions only for proposed fields and aliases after the locked mutation
succeeds. Pending, rejected and withdrawn contributions create none. Contribution evidence text and
contributor/reviewer identities are absent from the normal projection.

There is no collector provenance editor. The host-authorized
`smc-catalogue provenance-backfill --operator ... --yes` command reconstructs relationships from
already reviewed durable evidence and records an audit event. It cannot edit canonical values.

## Specialized boundaries

Saratov ArticleAssignments, PriceEvidence, ProductionAssignments and Variants keep their
SourceRecord/fact keys, historical dates, relative sequence, and conflict semantics. The API reports
their counts but does not flatten them into citations. Catalogue media rights provenance and
prototype-illustration generation provenance remain the P3.6/P3.6B sources of truth.

## Merge behavior

P3.5 preview fingerprints and reports assertions. Execute moves active `catalogue_item_id` to the
survivor while preserving `original_catalogue_item_id`. Tombstones therefore resolve to current
provenance without claiming that historical evidence originated on a different record. Assertions
and evidence rows are not cascade-deleted by merge.

## API and UI

Authenticated `GET /api/v1/catalogue/items/{id}/provenance` resolves tombstones, returns at most 200
assertions in deterministic order, and provides each populated fact and current value, its status,
safe source metadata, source counts, specialized Saratov evidence counts, and an explicit
media-provenance boundary.

Only credential-free, public-network HTTP(S) links are rendered. Raw ingestion payloads, filesystem paths,
credentials, identities of contributors/reviewers, private notes, seller/acquisition/valuation data,
and CollectionItem data are absent.

The linked Catalogue reference on the private Item page now shows a compact status and collapsed
Sources disclosure. Unsupported and conflicting facts have textual labels, keyboard-native
`details` behavior, mobile layout, and EN/RU system translations. Source titles remain untranslated.
No public Catalogue browser was added.

## Development backfill

Migration `20260916_0023` added the assertion table. The deterministic development backfill audited
990 CatalogueItems and created 4,829 ingestion-derived assertions across all 990. Breakdown:
manufacturer 990, name 990, scale 990, Series 485, issue number 485, article number 505, and release
date 384. There are zero contribution-derived assertions because the development database has no
contributions, zero multiple-source facts, zero conflicts, and zero populated ordinary facts without
provenance. A second run inserted zero rows.

The development database intentionally has no applied Saratov entities, so specialized historical
evidence is zero there; isolated P3.2c coverage remains authoritative. Backfill did not rewrite
canonical values. Counts stayed at 990 CatalogueItems, 990 SourceLinks, 161 CollectionItems, and nine
private Media. All 177 approved prototype illustrations and their 252 covered CatalogueItems remain.

## Security, non-goals, and deferrals

The endpoint is authenticated and bounded. It exposes shared evidence only, performs no URL fetch,
and rejects non-HTTP(S), credential-bearing, local/private-network, and oversized links. Evidence attachment is restricted
to trusted ingestion/contribution paths.

P3.7 does not add automated source ranking or truth arbitration, numeric confidence, a universal
knowledge graph, a generic collector editor, full public Catalogue pages, live web verification,
Saratov flattening, or media-rights migration. A future authorized operator workflow may attach
evidence to genuinely legacy unsupported production facts if those appear; none exist in the current
990-item development baseline.

P3.8 remains the next explicit Phase 3 exit gate. Phase 4 has not started.
