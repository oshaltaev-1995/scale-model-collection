# Catalogue completion checkpoint — 2026-10-22

> **R1C governance supersession — 2026-10-27.** This checkpoint remains historical deployment
> evidence. ADR-R1-001 is the current application authorization contract: technical approval,
> canonical changes, media publication state and final publication are Owner/Admin-only;
> Catalogue Reviewers retain bounded non-publishing review and suitability decisions.

Status: **DEPLOYED AND VERIFIED**. Application release
`34a2dddc7bb6ddf692c66939d9dfb1f1aab15208` is live on schema
`20261022_0060`; this checkpoint does not close all of P7 or RELEASE-LEGAL.

## Completed in production

- Public Catalogue navigation uses the persistent `saratov-lineage` contract,
  keeps the legacy Saratov URL compatible and presents only the three populated
  top-level catalogues: De Agostini, «Наш автопром» and Saratov historical
  lineage. Empty Mossar/GAZ/UAZ cards and contradictory zero-count source
  variants are not top-level navigation or public/reviewer section filters.
  Factual model manufacturers and provenance remain unchanged; GAZ and UAZ
  remain available as prototype marques.
- Catalogue details project the authoritative section separately from factual
  maker metadata. A17 and every other member of the persisted Saratov group
  therefore navigate back to the 52-item Saratov section, while still showing
  Radon/Tantal/Agat/Mossar/Argon facts where applicable.
- Catalogue, manufacturer and series grids share 24-item pagination, 4-column
  desktop / responsive compact/mobile cards, contain media framing and Wishlist
  action/state. Reviewer issue numbers sort naturally before pagination.
- Manual Catalogue media supports unpublished drafts, technical processing,
  Reviewer approval, separate Owner candidate selection, exact item suitability
  and explicit cohort publication. Manufacturer scope covers series-less NAP.
- Review decisions bind both selected media bytes and item lock version.
  Historical reconciliation retains existing human decisions, reports
  conflicts and has no publication side effect.
- Material export provides a plan plus <=500-item archives with whole-scope and
  part metadata; a 501/505-record manufacturer scope is complete across two
  parts.
- Wishlist persists the displayed condition/variant/budget/currency fields and
  expands Catalogue and personal-item discovery beyond the former 20/50-row
  tails without changing manual wishes or acquisition price semantics.
- Owner-only logo upload/history/disable and public logo projection are
  implemented separately from vehicle/personal media. The 13 earlier external
  candidates remain file-specific fallbacks pending sufficient rights evidence;
  nine separately supplied owner-approved generated navigation artworks are
  pinned by exact target and checksum in
  `reference/catalogue/catalogue-navigation-logos-v2.json`.
- IST Models and DiP Models are explicit public `Coming soon` manufacturer
  placeholders with stable routes and zero CatalogueItems. They remain available
  in Owner authoring without entering item search filters or Catalogue pickers.
- DeAgostini overview navigation exposes its four actual series with factual
  310 / 56 / 39 / 80 totals and retains the aggregate 485-item route.
- Private tabular transfer accepts CSV, XLSX and bounded simple-table DOCX via
  the existing staged parse, mapping, preview and atomic apply flow. Catalogue
  links are fail-closed: exact reviewed matches may be selected, ambiguous rows
  remain explicit, and imports never merge merely similar physical items.
- Export and analytics retain physical-instance status, currency and series
  semantics; the versioned ten-scenario matrix freezes round-trip, ambiguity,
  duplicate, failure and analytics expectations.
- Owner Catalogue authoring uses server-side search/filtering and 24-item
  pagination rather than rendering all 1,042 rows. Long names, status chips and
  workspace links remain bounded on desktop and mobile, with exact-version
  conflict handling retained.
- Original OMA navigation artwork supports honest `own_work` or `generated`
  provenance without a fabricated external URL. Its 3:2 contain derivative
  pipeline remains isolated from Catalogue vehicle media and personal photos.
- Wishlist keeps one primary empty-state action while retaining both exact
  Catalogue selection and manual entry.
- Four evidence-backed Russian display-title corrections were applied through
  the guarded, idempotent and audited reconciliation command. Canonical source
  names, UUIDs, articles, issue values and relationships were not changed.
- Additive schema head is `20261022_0060`.

## Verification evidence

- Backend Ruff: PASS.
- Backend mypy: PASS, 162 source files.
- Focused backend unit/integration: PASS, 36 tests in the final affected slice;
  logo migration/storage and schema checks also pass in their dedicated runs.
- Frontend i18n: PASS, 2,598 EN / 2,598 RU messages.
- Focused final picker regression: PASS, 5 tests; the full final gate ran 416
  frontend unit tests.
- Frontend lint/build: PASS. Existing bundle-budget warnings remain warnings.
- Alembic: one head at `20261022_0060`; current isolated automation database is
  at head and `alembic check` reports no drift.
- Selectel gate: PASS for the exact release, with 1,717 backend tests passing
  (4 skipped), 416 frontend unit tests passing and 162 Playwright tests passing
  (1 skipped, no retries in the final run). Backend and edge scans found zero
  Critical/High vulnerabilities. The first unchanged-SHA attempt reached the
  external npm registry timeout only; its evidence was retained and one bounded
  retry passed after the registry returned normally. GitHub Actions were not
  used.
- Exact-candidate browser and visual verification covered RU/EN, dark/light and
  1440/900/390 layouts in the available Chrome Owner/Admin session. Catalogue
  overview, both current and legacy Saratov links, NAP, manufacturer, series,
  detail, reviewer, owner-media, logo-management and Wishlist routes loaded
  without console errors. Post-deployment smoke was deliberately read-only and
  covered readiness, Catalogue, collection and RU/EN route availability; it did
  not repeat production write flows. Opera Reviewer/Moderator, Firefox User 1
  and Safari User 2 were not available to the automation session and are
  recorded as `NOT TESTED` rather than inferred.

## Real owner workbook checkpoint

- `/Users/olegshaltaev/Desktop/каталог/original logo/143.xlsx` was retained unchanged at SHA-256
  `1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081`
  (54,508 bytes). The owner later gave explicit authority to apply its current-collection sheet.
- `Коллекция` is `A1:R171`: 166 source rows produced 152 preview warnings,
  seven errors and seven skipped rows. Rows 33, 44, 45, 69 and 107 use the
  unsupported packaging-date value `Репринт`; row 163 uses `—`; row 171 is a
  totals/formula row without an item name.
- `Бывшие` is `A1:R7`: its one data row has no sheet-local header and therefore
  requires an explicit header/mapping decision rather than a guessed import.
- The same exact source was uploaded into the private production staging flow as job
  `2d8bf5d5-037c-4f6d-9a60-f1002201b0a3`. After explicit scalar corrections and conservative
  Catalogue decisions, mapping revision 12 completed atomically on 2026-10-23: 158 physical items
  were created, 8 non-item rows were skipped, 110 rows retained Catalogue links and 48 were
  deliberately left unlinked. The target `Моя коллекция` collection is private. No global
  Catalogue item, category, characteristic or Tag definition was created.
- The required `Москвич-408 / А1 / ПО «Тантал»` rows resolve to
  `b5cab3c2-412e-460e-accf-e8378aa629f2`. The Catalogue still contains exactly 1,042 records.
- `Бывшие` remains unimported: one data row without a sheet-local header and explicit disposition
  semantics cannot safely be represented as current ownership.

## Production release

- Backend: `sha256:acfad8be2bcc2c7678c1cff57701137cdabb8817272a05654f9ba065ef3f6656`.
- Edge: `sha256:a27676fb0e56c9a69e89b25ce51a7ff15bf7b0409999e03fc1566184cccd5566`.
- Independent backup: `20261022T061616Z-d292562a`, restic snapshot
  `dceadc2a0ec997269d8115bb4913cc6efee6845bc4a4e08d5b807ef2c144961e`.
- Protected gate and deployment evidence:
  `/var/lib/omaverstas-builder/evidence/34a2dddc7bb6ddf692c66939d9dfb1f1aab15208/gate.json`
  and
  `/var/lib/omaverstas/deployments/release-34a2dddc7bb6ddf692c66939d9dfb1f1aab15208/20261022T081514Z/`.
- The `0059 -> 0060` cutover retained 1,042 Catalogue items, 1,304 media rows,
  all 64 active review decisions, all 1,042 active media selections and the one
  active cohort publication with identical cutover/post fingerprints. No
  historical media reconciliation was run. Four title edits produced four
  dedicated audit events and an idempotent follow-up found no remaining edit.
- Exactly nine generated-logo rows are active. Their immutable row IDs,
  target IDs, source checksums and public routes are recorded in
  `CATALOGUE_LOGO_SOURCES.md`; all match
  `reference/catalogue/catalogue-navigation-logos-v2.json`. The earlier 13
  external candidates remain inactive. Public smoke confirmed the NAP,
  Saratov, IST and DiP overview cards and all four DeAgostini series cards.
- Closed Alpha enforcement, Community and Messaging/Exchange remained enabled.
  A bounded prune of the isolated release builder cache reduced root disk use
  from 73% to 62% without deleting production images or evidence. The fresh
  monitor cycle delivered heartbeat and reports application, mail, backup and
  TLS healthy; `swap_in_use` remains a truthful non-failing resource warning.

Archive/offline/synchronisation remain later work.
