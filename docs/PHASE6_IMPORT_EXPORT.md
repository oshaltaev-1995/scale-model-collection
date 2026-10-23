# Phase 6 — Secure Tabular Import and Portable Export

## Status and Scope

Phase 6 was implemented on 2026-08-23. Platform P2.10a extended its private quarantined XLSX ingestion into one XLSX/CSV tabular pipeline without changing frozen approval or atomic application. Platform P2.10b adds explicit private Tag planning and assignment to that same pipeline. The 2026-10-22 reconciliation adds limited simple-table DOCX and reviewed Catalogue links to this same pipeline. Platform P2.11 completes the portable contract, now version `1.3`, fixes the collector-facing readable XLSX projection, and settles exhausted export workers without adding restore, CSV export, analytics, public media, AI, billing, a distributed broker, or a new service.

The implementation reuses the modular monolith, PostgreSQL durable queue, and provider-neutral private S3 adapter. Alembic revision `20260823_0006_phase6_import_export.py` follows Phase 5 and creates only owner-scoped import jobs, frozen preview rows, and export jobs.

## Parser and Writer Decision

XLSX import uses `python-calamine` 0.8.2, a maintained Python binding over the Rust Calamine reader with current Python wheels. CSV uses Python's strict standards-compliant `csv` parser after bounded UTF-8 decoding. DOCX uses only ZIP plus defused XML parsing of bounded OOXML table data. Export uses XlsxWriter 3.2.9 in constant-memory mode. This selection was checked against the current [python-calamine package](https://pypi.org/project/python-calamine/), [python-calamine source](https://github.com/dimastbk/python-calamine), and [XlsxWriter package](https://pypi.org/project/xlsxwriter/) documentation on 2026-08-23.

`openpyxl` was not selected as the untrusted import boundary: its package guidance warns that it does not guard against XML quadratic/billion-laughs attacks without `defusedxml`, and its release cadence/runtime support was less suitable for this pinned Python baseline. Calamine is still not treated as a security sandbox. An application-owned ZIP/OOXML preflight runs before it, following the resource-exhaustion concerns in the [Python `zipfile` security notes](https://docs.python.org/3/library/zipfile.html) and the private-storage, validation, renaming, size-limit, and CSRF controls in the [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

## Import Security Envelope

The API issues a five-minute exact-key signed POST grant for:

```text
imports/{owner_user_id}/{import_job_id}/source.{xlsx|csv}
```

The bucket remains private. Finalization confirms that the object exists and is within the input limit before queuing parsing. Worker download uses a bounded temporary file; workbook bytes and cell values are not logged.

The preflight requires a valid XLSX/OOXML ZIP and rejects:

- unsafe/archive-traversal names, encryption, unsupported compression, or invalid structure;
- macros, external workbook parts, external relationships, `DOCTYPE`, and entity declarations;
- excessive member count, expanded size, compression ratio, sheets, rows, columns, cells, or cell text;
- malformed workbook structures or a source whose size/hash changes after initial parsing.

Initial configurable limits are:

| Boundary | Default |
| --- | ---: |
| input object | 20 MiB |
| total declared uncompressed ZIP content | 100 MiB |
| archive members | 2,000 |
| sheets | 20 |
| rows per sheet | 10,000 |
| columns per sheet | 200 |
| total worksheet cells | 250,000 |
| characters per cell | 32,767 |
| expanded shared-string characters | 10,000,000 |
| header-selection context rows | 20 |
| source/frozen-preview retention | 7 days |

The signed upload grant, API finalization, worker preflight, and application settings enforce the same policy where relevant. The current direct-to-storage upload does not traverse the reverse proxy.

Formula cells are located from worksheet XML. Their cached display values may appear in source context so the user can understand the workbook, but formulas are never executed and neither the formula nor cached result is imported. Macros/external links fail the whole workbook. Embedded workbook images are counted and reported, but intentionally ignored as item media; only the separate private-media pipeline can create photos.

CSV accepts UTF-8 and UTF-8 with BOM only; legacy encodings and charset guessing are rejected. It
supports comma, semicolon, and tab. Auto detection examines bounded logical records and proceeds only
when one candidate is structurally coherent; otherwise the user must choose explicitly. Quoted
delimiters, doubled quotes, embedded newlines, Unicode/Cyrillic, shorter trailing records, and a
non-first header are supported. Malformed quoting and populated fields beyond the selected header
width fail closed. XLSX archive limits remain format-specific; common byte, logical-record, column,
cell, field-length, and context limits apply to CSV.

## Mapping and Normalization

After parsing, the user chooses a sheet and any header row within the displayed context. A deterministic, non-authoritative suggestion scores rows containing multiple recognizable EN/RU field labels; the user must confirm or override it. Every column must map explicitly to Ignore or one supported target. `item.name` is the only required mapped field; the target collection was selected before upload. The user may map:

- standard personal-item identity, description, private notes, holding role, category, and production date;
- optional acquisition type/date/seller/source/price/currency/notes;
- one legacy packaging representation per imported row, mapped to a new historical record with
  conservative `present | none | unknown` presence and unknown kind/condition;
- an existing collection-scoped custom characteristic, or an explicitly named and typed new characteristic; select types also require an explicit option list;
- explicit source category values to existing or explicitly approved new categories.
- one explicitly mapped Tags column. Each nonblank line is one personal Tag display name; comma and
  semicolon are ordinary content. The existing Tag domain performs NFC display cleanup and NFKC +
  casefold identity normalization, and equivalent lines in one row collapse with an advisory issue.

Blank cells remain absent rather than invented. Scale shorthand such as `43` or `1/43` can normalize to `1:43`. Exact day, numeric or EN/RU named month/year, year (including Russian `г.`/`год` suffixes and integral numeric Excel cells), unambiguous month/year or year ranges, and recognized approximate period text normalize to `start`, `end`, `precision`, and preserved `display_text`. Beginning/middle/end-of-year expressions retain `approximate` precision and use January–April, May–August, and September–December boundaries respectively; beginning/middle/end-of-decade expressions use years 0–2, 3–6, and 7–9. These deterministic boundaries support ordering and filtering but never replace the preserved collector-facing text. Parsing is anchored and fail-closed: malformed, reversed, or genuinely ambiguous free text blocks the row rather than being guessed. Money uses exact decimal text and requires an uppercase three-letter currency, supplied by a mapped value or explicit default. Currency conversion is never performed.

The preview is a compact 25-row page rather than a technical dump. Its primary table shows source
row, model, maker/series context, a short human status, Catalogue decision and the available action.
Whole-preview counters drive `all`, attention, error, warning, ready, unlinked and excluded filters;
they never describe only the current page. Expanding one row shows source cells, normalized values,
stable issues, Catalogue candidates with match reasons, full Catalogue search and the frozen user
decision. Raw JSON is retained only in a collapsed diagnostic disclosure.

Selected sheet, header, mapping, Catalogue decisions and supported row corrections are persisted in
the versioned mapping. A correction targets one mapped scalar field on one source row, preserves the
original cell beside the explicit override and rebuilds the complete preview. Formula execution,
silent guessing, arbitrary category/Tag edits and global Catalogue creation remain forbidden. Fields
outside this bounded correction contract must be fixed in the source file and uploaded as a new job.

Complete distinct Category source values and Tag decisions are still summarized from every persisted
preview row. Tag preview classifies owner Tags as reviewed existing IDs or planned definitions,
reports invalid names, normalized duplicates, and the 50-Tag Item limit, and creates no definitions
or assignments. Exact canonical-equivalent normalized rows and a previously applied identical source
hash are advisory warnings only: neither blocks apply, merges rows, nor changes holding role.
Blocking rows prevent approval unless the owner explicitly enables skip-invalid-rows; skipped rows
remain visible in the frozen preview and completion summary. Category, characteristic, and Tag
definition creation happens only during the approved apply transaction, never during preview.

Money normalization is shared by XLSX and CSV: a decimal point or one comma without a dot is
accepted; spaces/NBSP and decimal commas produce a visible normalization warning; mixed punctuation
such as `1,234.56` is rejected rather than locale-guessed. Historical-date parsing is likewise shared.
CSV text beginning with `=`, `+`, `-`, or `@` remains literal source text.

## Immutable Approval and Exactly-Once Apply

Each mapping update increments `mapping_revision`, deletes the prior frozen rows, and clears approval. The worker re-hashes the source and computes a canonical SHA-256 snapshot over:

```text
source digest + selected sheet + header row + complete mapping + normalized rows/issues
```

Approval must echo this exact hash. Application requires the same approved hash, locks the owner-scoped import job, and uses the existing at-least-once worker with a stable idempotency key. The handler then:

1. rechecks job state, approval hash, mapping revision, and all frozen rows;
2. creates explicitly approved categories/characteristics and resolves the frozen owner-Tag plan;
3. creates one owned `CollectionItem` per ready source row, plus optional Acquisition, PackagingRecord, custom values, and Tag assignments;
4. sets `applied_at` and the completion summary;
5. commits all rows together.

A pre-commit failure rolls back every item and supporting record. A retry after commit sees `applied_at` and returns without creating anything. Two identical-looking rows therefore create two distinct physical items; there is no model/manufacturer/year/colour identity rule or global deduplication. The MVP row limit makes one atomic transaction practical. Resumable batches are deferred until an explicit immutable row-ledger design is approved.

Import states are:

```text
awaiting_upload -> uploaded -> parsing -> mapping_required
mapping_required -> previewing -> ready_to_apply
ready_to_apply -> applying -> completed
any pre-commit processing state -> failed
retention cleanup -> expired (unless already completed/failed)
```

After seven days, the source object and frozen preview rows are deleted. Completed/failed metadata keeps a non-sensitive operational summary; cleanup never removes imported canonical records.

## Portable Export Contract

The user can request either:

- all owned collections plus all Wishlist states; or
- one selected owned collection, excluding Wishlist.

Generation uses one PostgreSQL `REPEATABLE READ READ ONLY` snapshot. It includes active, duplicate, disposed, archived, and still-recoverable soft-deleted personal items because portability is broader than the normal collection view. Purged records no longer exist and cannot be exported.

`collection-export.zip` contains:

```text
collection-export.zip
├── manifest.json
├── data.json
├── collection.xlsx
└── photos/{collection_id}/{collection_item_id}/{media_id}.{original_extension}
```

Portable `1.3` makes `data.json` the canonical lossless structured representation. It contains format/version/generated timestamp/scope plus the complete frozen relational tables: Collections, CollectionItems, CollectionItemExchangeOffers, Tags, ItemTags, Categories, CharacteristicDefinitions, CharacteristicValues, Acquisitions, Packaging, Valuations, Dispositions, CustomEvents, Media, and—only for all-data scope—Wishlist. Exchange rows contain stored Item intent/timestamps only, never derived public eligibility. UUIDs, dates and aware datetimes use stable ISO strings; Decimal values use exact decimal strings; booleans, integers and null retain JSON types; Unicode text and structured characteristic values are preserved without locale formatting or truncation. The convenience `collection.xlsx` is generated from the same snapshot and retains every structured sheet, but values beyond Excel's 32,767-character cell limit are visibly marked as having their full value in `data.json` rather than silently truncated.

The post-Phase-2 nullable `CollectionItem.colour_hex` field is included automatically in the
canonical CollectionItems table and its convenience workbook sheet. This additive nullable column
does not change portable version `1.3`. Tabular XLSX/CSV/DOCX import continues to accept only the existing
textual Colour target; visual shades are not inferred and no new import mapping target is added.

Manifest `1.3` identifies `data.json` as canonical and `collection.xlsx` as the convenience workbook, records snapshot/scope and table/sheet counts, and records exact archived byte size plus SHA-256 for both files and every original photo. Formats `1.0`–`1.2` remain historical and interpretable; they are not rewritten. An all-data export includes every owner Tag, including unused definitions, plus assignments for exported Items. A selected-Collection export includes only assignments for its Items and the Tag definitions those assignments reference. Packaging remains row-oriented with every historical row plus presence/kind/condition/void state and the legacy `status` alias equal to `presence`. Disposition rows accept `disposed` and `other`. Empty sheets remain explicit. Internal object-storage keys are excluded.

Every ready, non-deleted original photo selected by the snapshot is copied byte-for-byte; optimized thumbnails/gallery/detail derivatives never substitute for it. Generation streams objects through bounded temporary files, checks expected size, computes a digest, and enforces an initial 5 GiB total-original input ceiling. A missing original fails with `EXPORT_ORIGINAL_MISSING`; a size change fails with `EXPORT_ORIGINAL_INTEGRITY`; the ceiling fails with `EXPORT_ORIGINAL_SIZE_LIMIT`. None publishes a partial ZIP.

XlsxWriter runs in constant-memory mode with formula and URL auto-conversion disabled. Every user string is written explicitly as a string, so values beginning with `=`, `+`, `-`, or `@` do not become spreadsheet formulas or DDE payloads. Every cell-write result is checked. Portable workbook overflow is explicit while the complete value remains in `data.json`; readable XLSX uses an equivalent localized marker directing the user to the portable backup.

The finished archive is written to:

```text
exports/{owner_user_id}/{export_job_id}/collection-export.zip
```

It stays private. Each authorised download request rechecks ownership/readiness/expiry and creates a fresh 60-second signed read grant. The generated archive expires 24 hours after it becomes ready; an idempotent cleanup job deletes only the archive and clears its internal key. Source data and original photos are unaffected.

## Human-readable XLSX

The export job can alternatively produce `collection-readable.xlsx`. It uses the same owner-scoped, repeatable-read snapshot and all/selected-collection scope, but is designed for a person rather than round-trip canonical backup:

- one physical item per row on Collection and Former Items sheets;
- Wishlist sheet for all-data scope;
- EN or RU sheet/header labels from the requested export locale;
- title/header styling, frozen header, autofilter, practical widths and wrapped long text;
- collector-facing historical `display_text` where present;
- explicit amount and currency columns;
- collection-scoped custom characteristics as readable columns;
- assigned private Tag display names in a localized Tags column; this joined text is not an import grammar;
- useful first-class vehicle/prototype/series fields plus current Acquisition and Packaging details;
- deterministic namespaced custom headings (`Characteristic — <name>` / `Характеристика — <имя>`) so user definitions cannot overwrite standard columns;
- current valuations selected per currency from non-void, non-superseded rows by the canonical historical boundary/creation/ID rule;
- no internal UUID columns and no photos.

The portable ZIP remains the complete backup/data-portability output and continues to include original accepted photos. The readable workbook is presentation-oriented, explicitly marks any long-text truncation, is not described as a backup, and does not replace it. Both outputs retain formula/URL auto-conversion protection, private object storage, signed download grants, expiry, durable background execution and audit events.

These contracts remain deliberately distinct. Tabular XLSX/CSV/DOCX import creates one new physical Item
per accepted source row and is not a merge engine. The human-readable XLSX is presentation-oriented
and is not promised as a lossless import template. The versioned portable ZIP is the relational
reconstruction package, but direct portable-restore execution remains outside P2.10a.

Tag import is explicit and never inferred from Category, Characteristics, notes, or arbitrary
columns. The frozen row stores existing Tag ID plus normalized identity, or planned display plus
normalized identity. Apply locks and verifies reviewed existing Tags, permits display-only changes
that preserve identity, rejects deletion/identity changes as stale preview, and safely reuses a
planned Tag created concurrently. One transaction owns definitions, Items, assignments, and every
other imported child record. Result counts distinguish definitions created, distinct definitions
reused, and assignment rows created.

## Queue, Tenancy, and Audit

Parsing, preview, apply, generation, and expiry use the existing PostgreSQL queue: deterministic `FOR UPDATE SKIP LOCKED` claim, renewable lease, fencing token, bounded retries/backoff, terminal dead state, and idempotent handlers. Long import/export handlers renew the lease. Exhausted import parsing, preview, and apply synchronize the matching ImportJob stage/revision/hash to a sanitized failed code so polling terminates; a stale worker cannot fail newer reviewed work. Exhausted export generation likewise moves only a still-queued/running owner ExportJob to `FAILED` with `EXPORT_GENERATION_FAILED` and best-effort removes an unpublished deterministic artifact; READY/other terminal jobs are never overwritten. Import application is serialized by its locked operation row. Export generation additionally takes a transaction-scoped PostgreSQL advisory lock derived from its server-generated job UUID, preventing two recovered leases from publishing competing snapshots to the same key. Stale mapping revisions and stale expiry generations are no-ops.

Every API lookup, collection/category/characteristic/Tag selection, preview row, apply lock, export snapshot, and signed grant includes owner context. Foreign identifiers return the standard non-disclosing not-found response. Narrow audit events record import intent/finalization/mapping/approval/application request/completion and export request/completion/download-grant issuance without workbook rows, Tag names, notes, money, signed URLs, or storage keys.

## API and Responsive UI

Owner-scoped API endpoints cover import intent/finalize/list/detail/mapping/preview/approve/apply and
export create/list/detail/download-grant. Preview defaults to 25 rows, accepts the documented filter
set and returns whole-revision counters with the selected-page total. Unsafe requests reuse the
same-origin CSRF header plus Origin/Referer validation.

The EN/RU Angular workspace presents a touch-friendly phone workflow: upload progress, sheet/header
context, explicit mapping, compact filtered preview, expandable row review/correction, immutable-review
confirmation, completion report, export scope, background state, expiry, and download. Jobs continue
when the page is left. The compact table becomes readable row cards at phone width without horizontal
overflow. Playwright covers the full phone import flow, explicit row correction, all-data
export/download grant, and Russian system states.

## Validation Evidence

Synthetic unit and PostgreSQL integration coverage includes malformed/active/external/resource-exhausting workbooks, formulas, dates, duplicate-looking rows, explicit category/custom mapping, immutable preview, atomic rollback, repeated apply, cross-tenant denial, repeatable export, formula-safe output, byte-for-byte originals, manifest structure, Wishlist scoping, signed download, and missing-original failure.

The ignored private reference workbook was read structurally only. Its worksheets were selectable; the defensive inspector suggested a non-first header; title rows stayed outside the candidate range; formulas were not import-ready; historical precision, separate acquisition/packaging, preserved notes, similar physical rows, and a specialist custom-field mapping all survived a frozen preview. Embedded-media handling was checked. The operation was never approved or applied. No personal rows or financial/collection totals were copied into documentation, fixtures, logs, or reports, and `reference/private/` remains ignored and untracked.

## Portable ZIP v1.3 restore (local candidate, 2026-10-23)

The later local portability package now consumes the existing Portable ZIP v1.3 contract without
creating a second format. An authenticated owner uploads a ZIP, receives a strict manifest,
checksum, relationship and media preview, confirms its SHA-256, and restores into newly created
private collections. Physical duplicates remain distinct and all technical IDs are remapped.
Catalogue links are retained only when their exported identity fingerprint matches the current
Catalogue row. Original user-photo bytes are restored while derivatives are safely regenerated.
Account-data ZIP is deliberately rejected as a different contract. This implementation is local
and migration `20261023_0061` has not been deployed.

## Deferred Work

Phase 7 owns analytics and experience hardening. CSV export, larger resumable imports, import
templates for named collection styles, generic multi-component packaging, cross-collection item
movement, public sharing, provider selection, and production capacity tuning require separate
review. Redis, RabbitMQ, microservices, Kubernetes, AI and billing remain outside this bounded
import/export contract.

## 2026-10-23 production acceptance

The owner-authorised `143.xlsx` import used the existing staged architecture without changing its
contracts. Import job `2d8bf5d5-037c-4f6d-9a60-f1002201b0a3` applied mapping revision 12 exactly
once into private collection `6969a92a-b84e-4163-837f-5f9b2c514114`: 158 physical items, 110
existing Catalogue links, 48 explicit unlinked decisions and 8 skipped blank/totals rows. No global
Catalogue rows or user-defined metadata definitions were created. The readable XLSX output was
downloaded and independently reconciled to the production item count and RUB totals. Portable ZIP
job `e8317ea9-93f9-4038-ab9c-f638baab7cba` and account-data ZIP job
`935e7deb-ecc6-427c-b13f-52a761982aac` both passed archive and manifest-integrity checks. The
portable canonical payload has 158 CollectionItems, 158 Acquisitions, 158 Packaging rows and 36
Catalogue references. At that production checkpoint Portable ZIP restore was not deployed; export
success remains distinct from any later restore claim.
