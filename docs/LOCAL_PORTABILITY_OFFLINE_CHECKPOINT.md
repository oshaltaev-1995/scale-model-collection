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
- The combined acceptance updates the bounded browser ZIP implementation to `fflate` 0.8.3 after
  the package audit identified the malformed-ZIP64 infinite-loop advisory affecting 0.8.2.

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

Status: **COMPLETE locally**.

- The localized Angular production build now emits an installable Web App Manifest, approved-brand
  192 px, 512 px and maskable icons, and an Angular Service Worker for each locale scope. The
  installed start route is the existing `/collections/local` workspace; this remains one OMA
  VERSTAS codebase rather than a separate local application.
- The service worker prefetches only the versioned application shell, static fonts and approved
  brand assets. It has no API data group, excludes `/api/**` and `/health/**` from navigation
  fallback, and therefore does not persist authenticated/private API responses in shared Cache
  Storage. IndexedDB/OPFS remain the only local-collection data stores.
- Connectivity is fail-closed against the uncached same-origin `/health/live` endpoint instead of
  relying only on `navigator.onLine`. When the server cannot be reached, a global RU/EN status
  keeps the on-device route available and identifies account/server features as unavailable.
- Angular's version-ready event exposes an explicit update action. Activation reloads only after a
  new shell is ready; installation failure remains visible instead of silently presenting stale
  state.
- The localized development server serves manifests with the correct MIME type and the same
  production CSP source. No CSP relaxation or inline executable content was added.

Verification:

- PWA status unit test: passed (real reachability failure/recovery and ready-version signal);
- installable localized production build: passed; both `en` and `ru` outputs contain `ngsw.json`,
  `ngsw-worker.js`, manifest and icons, with zero configured API data caches;
- real-network-off Playwright flow on mobile Chromium: passed. A controlled browser profile created
  a collection, model, zero-valued RUB price and original photo, loaded twice with network disabled,
  edited the model, exported Portable ZIP offline, then restored it into an isolated second browser
  profile while still offline. The restored values and photo were compared in the UI;
- RU/EN message parity: 2,768 / 2,768; lint and localized build passed. Existing bundle/style budget
  warnings remain unchanged release risks rather than errors.
- production-dependency audit: zero known vulnerabilities after the focused `fflate` 0.8.3 update;
  separate development-tool findings remain outside the shipped browser dependency set.

Compatibility status: Chromium automation **PASS** at a mobile viewport. Firefox, Safari, installed
iOS/Android devices and browser-specific install prompts are **NOT TESTED** because the available
Playwright installation contains Chromium only and Playwright does not provide a valid substitute
for native Safari PWA lifecycle testing. Package 3's RU/EN mobile browser tests remain valid for the
local workspace itself.

## Combined local acceptance

Status: **PASS for the bounded local candidate**, subject to the browser limitations above.

- Online/server collection mode remains separate and its routes were not replaced.
- Portable ZIP v1.3 server restore and device-local restore preserve physical duplicates, exact
  decimal money semantics, currencies, unknown prices, Catalogue fingerprints and original photos.
- Local CRUD, persistence, search/statistics, offline edit and ZIP backup/restore are covered across
  unit, isolated backend integration and browser tests.
- The compatible schema head is `20261023_0061`; it has not been applied to production.
- Migration/head assertions and the isolated PostgreSQL/backup/Cloud.ru restore-drill contracts now
  track `20261023_0061`. The combined backend sweep reached 1,723 passing tests and 4 expected skips;
  its only three failures were the stale `0060` smoke constants. After correcting those constants,
  the focused deployment/database contract set passed 23/23 together with Ruff and mypy. The full
  10-minute suite was not repeated a third time because no backend runtime logic changed.
- The supplied incomplete photo archive remains unmodified and is not represented as restorable.
- No Selectel gate, production smoke, deployment, production data access, GitHub Actions, push or
  feature activation was performed.

All four packages preserve the existing server mode and CollectionItem identity rules. Production,
Selectel, GitHub Actions, and remote object storage remain outside this local sequence.

## Follow-up — Tauri 2 native client candidate

Status: **macOS candidate built locally; iOS target execution blocked by missing Apple toolchain**.

- The native candidate is a thin Tauri 2 shell around the same RU/EN Angular application. It embeds
  a Service-Worker-free native build while preserving the independent browser PWA output.
- On-device collection records keep the existing versioned IndexedDB model; photographs continue
  through OPFS when WKWebView exposes it and the established IndexedDB `ArrayBuffer` fallback
  otherwise. Native open/save dialogs grant access only to paths selected by the user.
- Portable ZIP v1.3 remains the only explicit transfer mechanism. There is no automatic account
  upload, merge or two-way sync. Account mode opens the ordinary HTTPS application in the system
  browser so the native shell does not weaken the existing cookie/CSRF/CORS contract.
- A 30-item synthetic Portable ZIP with 30 raster PNG photographs, RUB/EUR values, duplicates and
  former ownership states was generated outside the repository and passed archive/checksum checks.
- The macOS arm64 `.app` is ad-hoc signed for local execution with identifier
  `com.omaverstas.client`; it is not notarized and is not a public distribution build.
- The available host has no full Xcode, `xcodebuild`, iOS SDK, Simulator, CocoaPods, Apple signing
  identity or connected iPhone. Rust Apple targets alone are insufficient. Simulator and physical
  iPhone rows therefore remain **NOT TESTED** until the owner installs the missing prerequisites.

Verification for the shared candidate: 437 Angular unit tests, lint, 2,771/2,771 EN/RU messages,
Rust fmt/clippy/test, ordinary PWA build, isolated native build, PWA/native output check, three
focused Chromium local/offline flows, zero production npm vulnerabilities and strict macOS code
signature verification all passed. The release macOS application additionally restored 30 models
and 30 photographs from a native file picker, preserved an edited model through a full close/reopen,
searched it, switched RU/EN and theme, and exported a checksum-valid v1.3 ZIP through the native save
dialog. Target-specific evidence and the local DMG are recorded in
`NATIVE_BUILD_AND_ACCEPTANCE.md`. A process-isolated macOS smoke then denied network operations only
to the release app while preserving host connectivity; offline startup, edit and a second
checksum-valid ZIP export passed.

No production access, deployment, migration, backup, Selectel gate, GitHub Actions, push, merge,
TestFlight, App Store operation or feature-flag change is authorized or performed by this follow-up.

## 22 December 2026 — Web baseline for the next desktop client

Use the current RU/EN catalogue, model pages and personal collection as the design and behaviour
reference for the desktop port. Keep the existing local store and portable ZIP compatibility as
migration constraints. The earlier macOS acceptance results above apply to the earlier build.

### What was verified

- Localized production web and native frontend builds passed the output isolation check. The
  shared routes still emit an admin page chunk in both native locales. The output check covers
  web worker separation only.
- In WebKit with the native runtime marker and no application API, a new local item persisted
  across reload and an RU to EN language switch. Native startup no longer requests the PWA
  service worker. This check used the built browser assets. A new Tauri application and installer
  were not built or tested.
- The native route still opens the earlier local collection at `/collections/local`. The new web
  shelf depends on the authenticated server for collection data, reporting and restoration.

### Source boundary on 23 December 2026

The `native` configuration now replaces the web staff route module before bundling. Both
locales pass the updated output check against the web production build. Administrative
screens, review, archive, publishing and moderation pages are excluded. This supersedes
the earlier observation about the admin chunk. Shared catalogue services are still used.
No packaged application or installer was produced for this checkpoint.

### Acceptance criteria for a desktop release

1. Compose a desktop route tree without account administration, review or publishing code. Check
   the emitted chunks and navigation in both locales.
2. Connect the new shelf to local storage and an offline catalogue snapshot. Preserve existing
   item identities, custom models, selected catalogue variants, photographs and collection states.
3. Exercise upgrades from an existing local store and portable ZIP v1.3 round trips. Check five
   photos with custom order and cover, partial dates, separate currencies and archive sales.
   Document and address any missing fields before relying on a backup for migration.
4. Verify search, progress, PDF output, analytics, ZIP restoration and persistence after a full
   close and reopen in the packaged Tauri application with networking disabled.
