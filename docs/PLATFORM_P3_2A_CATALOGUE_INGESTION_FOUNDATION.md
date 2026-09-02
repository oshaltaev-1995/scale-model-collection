# Platform P3.2a — Catalogue Ingestion / Staging Foundation

## Closure status

P3.2a is closed as the reusable source, staging, review, provenance, and per-record apply
foundation. P3.2b subsequently closed the six approved real source adapters and initial factual
datasets; see `PLATFORM_P3_2B_INITIAL_CATALOGUE_SOURCES.md`. No real dataset, live fetcher,
CollectionItem matcher, admin web API, or Angular admin surface was part of P3.2a itself.

## Durable flow and identity boundary

```text
CatalogueSource
  -> CatalogueIngestionBatch
  -> CatalogueSourceRecord (immutable observation + normalized candidate)
  -> explicit review decision
  -> approved per-record apply
  -> CatalogueMutationService
  -> Catalogue entities + CatalogueItemSourceLink + AuditEvent
```

`CatalogueSource.source_key` is stable platform identity; URL is mutable metadata. A batch is one
durable attempt and `request_key` is command idempotency. One queued/processing batch is allowed per
source. Exact snapshot bytes and deterministic parsed-record descriptors have independent SHA-256
hashes. The serialization is UTF-8 JSON with sorted keys, compact separators, preserved Unicode,
and ISO date/time values. The same source/snapshot/parser version records a closed duplicate batch;
a new parser version may reinterpret identical bytes.

Every adapter emits its own `source_record_key`, identity kind, and stability. Stable source-row
identity proves only continuity inside that source; it never proves global CatalogueItem identity.
Snapshot-only identities do not inherit an old SourceLink. Duplicate keys in one batch fail
deterministically rather than selecting a winner.

## Candidate and normalization contract

The typed adapter contract separates `SourceSnapshot`, `CatalogueSourceRecordInput`, source facts,
and `NormalizedCatalogueCandidate`. Candidate fields cover manufacturer, optional brand/Series,
scale, item name, textual article and issue, prototype, colour, exact release date, imprecise date
metadata, aliases, and source reference. Bounded source-specific facts remain in JSONB; copied
articles, scans, photographs, and page bodies are outside the contract.

P3.1 Unicode normalization is reused. Manufacturer and Brand resolution is exact; Series resolution
is exact within Manufacturer. There is no transliteration, synonym inference, or fuzzy merge.
`1:43`, `1/43`, and `scale 1:43` resolve to `1:43`; unusual values remain raw staging metadata with
an issue. Article and issue stay text. Only an unambiguous exact day may populate canonical
`release_date`; month/year/approximate values remain provenance. Omission or source null never means
clear a canonical field.

## Review, apply, and provenance

Batches use `queued`, `processing`, `review_ready`, `closed`, and `failed`. Records use `invalid`,
`unchanged`, `needs_review`, `approved`, `applied`, `rejected`, `ignored`, and `superseded`, with
proposed actions `none`, `create`, `link`, `update`, and `conflict`.

Approval binds `reviewed_candidate_sha256` to the exact candidate hash. Create, link, and update are
explicit decisions; updates name the exact allowlisted fields and capture the canonical values that
must still hold. Apply locks and handles one record per transaction, revalidates hash and target
assumptions, mutates only through `CatalogueMutationService`, writes before/after changes, advances
the SourceLink, and emits an audit event. Retrying an applied record is idempotent. A stale hash,
changed canonical value, create collision, or attempted SourceLink move returns
`CATALOGUE_APPLY_CONFLICT` and returns the record to review.

Permanent provenance is the Source, Batch, structured SourceRecord, hashes/parser version,
candidate, review decision, applied change summary, SourceLink, and audit action. Audit metadata
contains identifiers, stable codes, and operator reference—not source payloads. Raw snapshot object
metadata is provider-neutral and optional; expiring a large snapshot must never delete its
structured provenance. This package establishes no universal raw-object retention period.

Absence is derived only against a later complete successful snapshot. It never deletes an item,
unlinks a SourceLink, clears canonical facts, or changes an old record. Failed and incomplete
batches produce no absence conclusion. A changed source identity creates another provenance chain;
an operator may explicitly link both chains to one item.

## Jobs and internal operations

The existing PostgreSQL `BackgroundJob` worker handles `catalogue_ingest_batch` and
`catalogue_apply_record`. Encrypted payloads carry IDs, the reviewed candidate hash, and operator
reference only. Existing leases/fencing and bounded retries apply; terminal failure synchronizes an
active batch to sanitized failure or returns an approved record to conflict review.

`smc-catalogue` is the host/process-authorized JSON CLI. P3.2a supplied source list/show/create/
update/disable, ingestion request, batch list/show, record list/filter/show, approve create/link/
update, reject, ignore, apply one, and apply all currently approved records in a batch. P3.2b added
idempotent built-in Source bootstrap, batch data-quality summaries, and preview/explicit confirmation
for bounded clean-create approval. Review mutations require an explicit operator reference for audit
metadata. This is operational attribution, not a fabricated administrator User. Ordinary collector
APIs expose neither ingestion mutation nor raw source provenance.

## Adapter fixture and boundaries

The deterministic local adapter exercises publication identities with two small DeAgostini /
Автолегенды СССР development records and manufacturer/article identities with two small Наш
Автопром development records. It performs no network access and is fixture data only. The adapter
owns fetch/read, source-specific parsing, identity, completeness, and factual display values; it
cannot approve, fuzzy-match, mutate Catalogue, delete, translate, or link CollectionItems.

P3.2b now owns the real adapters and initial factual data for the approved six sources. P3.3 remains
responsible for CollectionItem matching, suggestions, and discovery.

P3.2c later extends the typed candidate/apply contract to Variant, ArticleCode/Assignment,
PriceEvidence, and ProductionAssignment facts for the curated Saratov source. It preserves the same
hash-bound review, per-record transaction, SourceLink, audit, and incomplete-snapshot semantics; it
does not weaken or reopen P3.2a. See `PLATFORM_P3_2C_SARATOV_CATALOGUE.md`.

P3.5 adds canonical tombstone resolution at the narrow apply/link target boundary. A stable source
identity already linked to an Item that was later merged resolves to the active survivor rather than
recreating an obvious duplicate. An explicitly reviewed link/update targeting a tombstone conflicts;
ingestion still never auto-merges candidates, and article remains non-identity. Historical
SourceRecord targets are not rewritten. See `PLATFORM_P3_5_CATALOGUE_DUPLICATE_MERGE.md`.

## Migration and verification

Alembic `20260831_0015` additively creates `catalogue_sources`,
`catalogue_ingestion_batches`, `catalogue_source_records`, and `catalogue_item_source_links` with
RESTRICT provenance foreign keys, composite batch/source consistency, stable uniqueness, review
indexes, and active-batch partial uniqueness. It changes no P3.1 canonical field and performs no
automatic Catalogue mutation. Tests cover normalization and fixtures; source/batch constraints;
snapshot/parser behavior; invalid and duplicate records; create/link/update/conflict review and
apply; hash binding and idempotency; multiple-source provenance; non-clearing semantics; terminal
failure; CLI/security boundaries; and migration upgrade/downgrade/re-upgrade preservation.
