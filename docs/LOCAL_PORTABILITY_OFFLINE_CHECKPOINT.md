# Local Portability & Offline Development Checkpoint

This checkpoint records the owner-authorized local-only development sequence begun on
2026-10-23. It does not authorize a production deploy, production data access, GitHub Actions,
or a push/merge to `main`.

## Package 1 — Import UX audit follow-ups

Status: **COMPLETE locally**.

- The DeAgostini overview group now reuses its already active, reviewed manufacturer logo when no
  separate group logo is active. No logo asset, provenance record, target URL, or activation state
  is changed.
- Completed imports retain their immutable result summary. The preview API now explicitly reports
  whether row-level details still exist. When retention cleanup has removed `ImportRow` details,
  the UI preserves the real summary counters and explains that detailed rows expired instead of
  presenting an empty import. Retained completed previews are read-only.
- Personal analytics now labels manufacturer, series, and scale values as user-recorded physical
  item metadata and explicitly separates them from linked Catalogue identities and Catalogue
  series coverage.
- Export download audit: the owner-scoped download-grant endpoint issues a short-lived signed read
  URL and remains covered by integration and browser contracts. The observed
  `ERR_BLOCKED_BY_CLIENT` is a client-side navigation block (typically a content-blocking extension
  or managed browser policy), not an application HTTP/CORS/CSP response. The safe workaround is a
  clean browser profile or an allow-rule for the configured object-storage host. No authentication,
  CSP, CORS, expiry, or private-storage boundary was weakened.

Verification:

- focused Angular tests: 34 passed;
- EN/RU message parity: 2,636 / 2,636;
- backend Ruff: passed;
- isolated PostgreSQL integration tests for completed-preview retention and DeAgostini group-logo
  fallback: 2 passed.

## Package 2 — Portable ZIP v1.3 restore

Status: **COMPLETE locally**.

- The existing Portable ZIP v1.3 contract is now accepted through an authenticated, owner-scoped
  upload, strict inspection, preview, explicit checksum confirmation, background apply and result
  report. Restore creates new private collections and deterministic new technical IDs; it never
  overwrites an existing collection or coalesces duplicate physical items.
- Manifest/data versions, every declared payload checksum and size, relationship integrity,
  Catalogue identity fingerprints, member paths, encrypted members, unexpected files, archive
  member count, expanded byte budget and compression ratio are checked fail-closed. Account-data
  ZIP remains a separate unsupported input contract and is rejected explicitly.
- Catalogue links survive only when the current Catalogue identity still matches the exported
  fingerprint. A missing or changed identity becomes an unlinked personal item with a warning.
- Original personal-photo bytes, order, primary choice and duplicate filenames are preserved;
  safe derivatives are regenerated. Object writes are staged before one database transaction and
  are removed if apply fails. Repeated apply returns the existing completed result.
- The UI adds a dedicated RU/EN Restore tab with history, honest preview counts, optional naming
  for a single restored collection, privacy/ID-remapping explanation and explicit confirmation.

Verification:

- restore inspector unit tests: 5 passed (canonical input plus checksum tamper, unknown member,
  ZIP Slip, excessive compression, account-data input and the incomplete owner fixture);
- isolated PostgreSQL/object-storage round trip: 1 passed (22 physical items across two
  collections, duplicate models, RUB/EUR/unknown prices, characteristics, lifecycle records,
  Catalogue link and two same-named original photographs); export after restore preserved semantic
  values and original photo digests;
- tenant isolation and repeated-apply behavior: passed in the same integration scenario;
- focused Angular Restore tests: 20 passed; EN/RU message parity 2,689 / 2,689; localized build
  passed with only the repository's existing budget warnings;
- Ruff and mypy for the changed backend restore path: passed.

The owner-supplied `/Users/olegshaltaev/Desktop/каталог/photo/1.zip` is not a Portable ZIP: it has
no `manifest.json` or `data.json`. It contains 24 image files plus macOS metadata and is accepted
only as a bounded photo-fixture source for restore tests. The archive itself remains unchanged.

## Package 3 — Device-local collection mode

Status: **COMPLETE locally**.

- `/collections/local` is an unauthenticated on-device workspace within the existing Angular
  application and design system. `/collections` now identifies account/server storage and links to
  the local choice; the local page links back. No hidden copying or synchronization exists.
- Structured data uses versioned IndexedDB (`oma-verstas-local`, schema 1). Original local photos
  use OPFS when available and an IndexedDB `ArrayBuffer` fallback otherwise. Every record and photo
  is scoped by explicit local collection/item IDs; server UUIDs are never authoritative locally.
- Local CRUD covers collections, physical items, lifecycle/holding state, manufacturer, series,
  scale, price/currency, acquisition date, private notes and photos. Search, ownership/duplicate
  counts and currency-separated purchase totals run locally. Unknown price remains distinct from
  zero and currencies are never summed together.
- The storage explanation states that data belongs to the browser profile, is not OMA-encrypted,
  may be evicted, can be visible to another user of the same profile and needs regular backups.
  `navigator.storage.persist()` is requested only after an explicit click and current quota usage is
  displayed when available.
- Local Portable ZIP v1.3 import is checksum/path/size/ratio/relationship checked, always creates
  new local collections and preserves physical duplicates. Export produces canonical `data.json`,
  original photo payloads, a readable XLSX convenience workbook and a complete checksum manifest.
  This is the explicit transfer boundary between device and account modes.

Verification:

- IndexedDB/OPFS service tests: 3 passed, including 100 items, edit-safe reload through a fresh
  service instance, duplicate models, owned/sold states, known/unknown prices, RUB, an existing
  Catalogue reference, two same-named original photos, repeated ZIP restore, ZIP Slip and checksum
  rejection;
- phone Chromium browser flow: EN and RU passed; create collection, add/edit an item and photo,
  reload persistence, responsive overflow check and zero collection-data API mutations;
- EN/RU message parity: 2,763 / 2,763; localized production build passed.

Limitations retained deliberately: there is no automatic device/account sync, cross-browser copy,
OMA-managed encryption or guarantee against browser eviction. Catalogue lookups are not available
offline unless they are already represented in imported Portable ZIP data. Safari, Firefox and
physical mobile devices remain for the combined Package 4 compatibility pass.

## Package 4 — PWA and offline shell

Status: **NEXT**.

All four packages preserve the existing server mode and CollectionItem identity rules. Production,
Selectel, GitHub Actions, and remote object storage remain outside this local sequence.
