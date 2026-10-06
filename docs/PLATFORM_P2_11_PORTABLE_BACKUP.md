# Platform P2.11 — Export + Portable Backup Completion

## Closure status and boundary

P2.11 is complete as a focused reconciliation of the existing private export system. It adds no
database migration, restore endpoint, CSV export, new storage provider, public export, or P2.12
analytics work. Repository Alembic head remains `20260829_0012`.

## Portable format 1.2

New portable archives contain:

```text
collection-export.zip
├── manifest.json
├── data.json
├── collection.xlsx
└── photos/{collection_id}/{collection_item_id}/{media_id}.{original_extension}
```

`data.json` is the canonical lossless structured source. It and `collection.xlsx` are generated
from the same frozen owner-scoped repeatable-read table set; export never requeries between them.
The JSON contains format/version/generated timestamp/scope and the complete selected relational
tables. UUID, date and aware-datetime values are strings using stable ISO representation; Decimal is
an exact decimal string; booleans, integers and null remain native JSON values; ordinary Unicode
text and structured characteristic JSON retain their complete structure and content.

The manifest identifies the canonical JSON and convenience workbook, retains table/sheet and photo
metadata, and gives exact archived byte size and SHA-256 for `data.json`, `collection.xlsx`, and each
original photo. Deterministic table/row/key ordering and UTF-8 serialization make the structured
snapshot suitable for a separately designed future restore implementation. Formats `1.0` and `1.1`
remain historical contracts; they are not rewritten or claimed to contain `data.json`.

### C1 additive format 1.3

C1 advances the current format to `1.3` by adding only a `CollectionItemExchangeOffers` intent
table (`collection_item_id`, `created_at`, `updated_at`). No derived eligibility, public-profile
state or transaction data is stored. The P2.11 `1.2` contract above remains historical and
interpretable; all other archive, integrity, media and private-delivery rules are unchanged. See
`PREPRODUCTION_C1_DATA_PRIVACY_SECURITY_CLOSURE.md`.

## XLSX and readable projection

All XLSX string writes are checked. A value up to 32,767 characters is written completely. A longer
portable-workbook value becomes a bounded preview with the stable marker
`… [full value in data.json]`; the full value remains unchanged in canonical JSON. Readable EN/RU
workbooks use a localized marker that directs the collector to the portable backup and remain
explicitly presentation-oriented rather than reconstruction authority.

Readable current valuations now exclude voided and superseded records, select deterministically per
currency by historical boundary then creation time and ID, and never combine currencies. Custom
characteristics always use localized `Characteristic — <name>` namespacing so a user definition
cannot overwrite a standard column. Vehicle type, prototype brand/model, series, Acquisition
type/notes, and current Packaging seller/source/notes are included without flattening history into a
second authority.

## Jobs, UX, privacy, and retention

Generation retains bounded retry/backoff, fenced leases, the per-export advisory lock, private
storage, owner scope, and the existing 24-hour artifact expiry. When a `generate_export` job exhausts
retries, only its still-queued/running owner ExportJob becomes `FAILED` with the sanitized
`EXPORT_GENERATION_FAILED` code; READY and other terminal rows are not overwritten. An unpublished
deterministic archive/workbook is deleted best-effort. Missing originals, changed original size,
the 5 GiB original-photo ceiling, and terminal generation failure have distinct safe UI messages.

The Transfer workspace distinguishes loading, empty, and failed export-history states with Retry,
reattaches polling to queued/running jobs loaded after reopening, keeps one cancellable poll per job,
rejects stale status regression by authoritative update timestamps, stops at terminal state, formats
timestamps for the active locale, and announces completion/failure accessibly. EN/RU system copy is
synchronized; filenames and private user data remain untranslated and wrapping-safe.

Portable JSON remains reachable only through the existing owner-authorized private export and
short-lived download-grant boundary. It excludes sessions, credentials, internal queue/audit state,
provider storage keys, derivatives, and unrelated selected-scope Tags/Wishlist data. Cleanup removes
only the generated artifact; source rows and original photos remain intact.

Platform P3.1 later extended portable `1.2` additively: `CollectionItems` carries nullable
`catalogue_item_id`, and `CatalogueReferences` contains a small display snapshot only for linked
Catalogue records in that export. It does not export the shared Catalogue wholesale. The stable ID
plus snapshot preserves understandable reconnection context without changing the historical `1.2`
reconstruction envelope or implying that portable restore is implemented.

## Deliberate deferrals

- CSV export is not part of P2.11. Readable XLSX serves human tabular use; portable `1.2` serves
  lossless structured portability.
- Portable restore, ZIP upload, schema migration on restore, ID remapping, and conflict resolution
  require a separate product and security package.
- Multipart delivery above the existing 5 GiB original-photo ceiling, archive signing, persisted
  media checksums, permanent hosting, public exports, and P2.12 analytics are unchanged/deferred.

## Verification evidence

Focused tests cover canonical JSON scalars and long text, explicit XLSX overflow, characteristic
header isolation, current valuation selection, manifest hashes, complete all/selected scope,
byte-for-byte originals, terminal worker synchronization, expiry, frontend reload/polling, locale
timestamps, EN/RU messages, and mocked phone export workflows. Full backend/frontend regression,
static checks, Alembic no-op/head checks, and final repository hygiene are recorded in the P2.11
handoff.

Closure verification completed with 184 backend tests passed and one intentional mail-only skip, 112
frontend tests passed, four focused mocked Playwright export flows passed, Ruff format/lint and strict
MyPy clean, localized production build successful, and synchronized catalogues containing 982 EN and
982 RU messages. Alembic remains at the single head `20260829_0012` with no pending model operations.
