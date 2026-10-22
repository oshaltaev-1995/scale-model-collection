# Catalogue completion checkpoint — 2026-10-22

Status: **DEPLOYED AND VERIFIED**. Application release
`abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe` is live on schema
`20261021_0059`; this checkpoint does not close all of P7 or RELEASE-LEGAL.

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
  implemented separately from vehicle/personal media. All 13 current external
  candidates remain file-specific fallbacks pending sufficient rights evidence.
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
- Additive schema head is `20261021_0059`.

## Verification evidence

- Backend Ruff: PASS.
- Backend mypy: PASS, 162 source files.
- Focused backend unit/integration: PASS, 36 tests in the final affected slice;
  logo migration/storage and schema checks also pass in their dedicated runs.
- Frontend i18n: PASS, 2,584 EN / 2,584 RU messages.
- Focused frontend unit: PASS, 37 tests across the eight directly affected specs.
- Frontend lint/build: PASS. Existing bundle-budget warnings remain warnings.
- Alembic: one head at `20261021_0059`; current isolated automation database is
  at head and `alembic check` reports no drift.
- Selectel gate: PASS for the exact release, with 1,708 backend tests passing
  (4 skipped), 412 frontend unit tests passing and 161 Playwright tests passing
  (1 skipped, no retries in the final run). Backend and edge scans found zero
  Critical/High vulnerabilities. GitHub Actions were not used.
- Exact-candidate browser and visual verification covered RU/EN, dark/light and
  1440/900/390 layouts in the available Chrome Owner/Admin session. Catalogue
  overview, both current and legacy Saratov links, NAP, manufacturer, series,
  detail, reviewer, owner-media, logo-management and Wishlist routes loaded
  without console errors. Post-deployment smoke was deliberately read-only and
  covered readiness, Catalogue, collection and RU/EN route availability; it did
  not repeat production write flows. Opera Reviewer/Moderator, Firefox User 1
  and Safari User 2 were not available to the automation session and are
  recorded as `NOT TESTED` rather than inferred.

## Production release

- Backend: `sha256:e0ae833cb47d2d0049bf4e10693a8a5b97622e877b605cb50a8d731852ff5760`.
- Edge: `sha256:5a492e5d2de17aab4c0ce5c2dbd0ee5c859dfaea18a8c9e1d069ad444effe34d`.
- Independent backup: `20261022T000135Z-ffeda8fe`, restic snapshot
  `53e075dfdefeb92b6e2eb862b31b03f718d2639b9fd2214f22cdc8e82dc51ce5`.
- Protected gate and deployment evidence:
  `/var/lib/omaverstas-builder/evidence/abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe/gate.json`
  and
  `/var/lib/omaverstas/deployments/release-abc9f4321d8a7dd23bc6ec1e51f3903c90d24cbe/20261022T000133Z/`.
- The `0058 -> 0059` cutover retained 1,042 Catalogue items, 1,304 media rows,
  all 64 active review decisions, all 1,042 active media selections and the one
  active cohort publication with identical cutover/post fingerprints. No
  historical media reconciliation was run. Four title edits produced four
  dedicated audit events and an idempotent follow-up found no remaining edit.
- Logo management is live but `catalogue_logos` intentionally contains zero
  active rows: each of the 13 external files remains an entity-specific fallback
  until adequate rights evidence exists.
- Closed Alpha enforcement, Community and Messaging/Exchange remained enabled.
  The host monitor reports healthy app/mail/backup/TLS checks but withholds
  heartbeat because disk use (73.68%) and swap use cross the configured resource
  warning threshold. Available memory was 6.3 GiB, so swap occupancy alone is
  not treated as current memory pressure; the warning was not relabelled healthy.

The next agreed package is XLSX/CSV import plus analytics verification. It does
not begin automatically. Archive/offline/synchronisation remain later work.
