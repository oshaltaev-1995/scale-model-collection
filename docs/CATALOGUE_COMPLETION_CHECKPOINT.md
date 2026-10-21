# Catalogue completion checkpoint — 2026-10-21

Status: **DEPLOYED AND VERIFIED**. Application release
`49a768351c862372c0e69c24b9ba96b135f207d6` is live on schema
`20261021_0058`; this checkpoint does not close all of P7 or RELEASE-LEGAL.

## Completed in production

- Public Catalogue navigation uses the persistent `saratov-lineage` contract,
  keeps the legacy Saratov URL compatible and presents only the three populated
  top-level catalogues: De Agostini, «Наш автопром» and Saratov historical
  lineage. Empty Mossar/GAZ/UAZ cards and contradictory zero-count source
  variants are not top-level navigation.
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
  implemented separately from vehicle/personal media. All 13 current external
  candidates remain file-specific fallbacks pending sufficient rights evidence.
- Additive schema head is `20261021_0058`.

## Verification evidence

- Backend Ruff: PASS.
- Backend mypy: PASS, 162 source files.
- Focused backend unit/integration: PASS, 36 tests in the final affected slice;
  logo migration/storage and schema checks also pass in their dedicated runs.
- Frontend i18n: PASS, 2,581 EN / 2,581 RU messages.
- Focused frontend unit: PASS, 37 tests across the eight directly affected specs.
- Frontend lint/build: PASS. Existing bundle-budget warnings remain warnings.
- Alembic: one head at `20261021_0058`; current isolated automation database is
  at head and `alembic check` reports no drift.
- Selectel gate: PASS for the exact release, with 1,705 backend tests passing
  (4 skipped), 408 frontend unit tests passing and 158 Playwright tests passing
  (1 skipped, no failed retry). Backend and edge scans found zero Critical/High
  vulnerabilities.
- Production browser smoke: RU/EN, dark/light and 1440/900/390 layouts passed
  in the available Chrome Owner/Admin session. Catalogue overview, both current
  and legacy Saratov links, NAP, manufacturer, series, detail, reviewer,
  owner-media, logo-management and Wishlist routes loaded without console
  errors. Opera Reviewer/Moderator, Firefox User 1 and Safari User 2 were not
  available to the automation session and are recorded as `NOT TESTED` rather
  than inferred.

## Production release

- Backend: `sha256:e37f30631c411d52c70302fd04d2f6afc153095c945aae960e4bae85f05d5afa`.
- Edge: `sha256:9dc61169db417849f58b5f17e5210293cf23c0be82eb02ebc540a4d8ec45e74a`.
- Independent backup: `20261021T164355Z-ba5cafed`, restic snapshot
  `e5128ce05a801d9d3cca7f637f1777d4c9013fa6d6ed1fa3f76dd77313c6956f`.
- Protected gate and deployment evidence:
  `/var/lib/omaverstas-builder/evidence/49a768351c862372c0e69c24b9ba96b135f207d6/gate.json`
  and
  `/var/lib/omaverstas/deployments/release-49a768351c862372c0e69c24b9ba96b135f207d6/20261021T164235Z/`.
- The `0056 -> 0058` cutover retained 1,042 Catalogue items, 1,304 media rows,
  all 64 review decisions and the one active cohort publication with identical
  pre/post timestamps and checksums. No historical reconciliation was run.
- Logo management is live but `catalogue_logos` intentionally contains zero
  active rows: each of the 13 external files remains an entity-specific fallback
  until adequate rights evidence exists.
- Closed Alpha enforcement, Community and Messaging/Exchange remained enabled.
  The fresh host monitor reports healthy app/mail/backup/TLS checks but withholds
  heartbeat because disk use (72%) and swap use cross the configured resource
  warning threshold; this operational warning was not relabelled healthy.

The next agreed package is XLSX/CSV import plus analytics verification. It does
not begin automatically. Archive/offline/synchronisation remain later work.
