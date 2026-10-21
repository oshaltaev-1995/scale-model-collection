# Catalogue completion checkpoint — 2026-10-21

Status: implementation and final local verification complete; protected Selectel
gate, production backup/cutover and live visual smoke remain pending.

## Completed in the candidate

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

## Focused evidence so far

- Backend Ruff: PASS.
- Backend mypy: PASS, 162 source files.
- Focused backend unit/integration: PASS, 36 tests in the final affected slice;
  logo migration/storage and schema checks also pass in their dedicated runs.
- Frontend i18n: PASS, 2,581 EN / 2,581 RU messages.
- Focused frontend unit: PASS, 37 tests across the eight directly affected specs.
- Frontend lint/build: PASS. Existing bundle-budget warnings remain warnings.
- Alembic: one head at `20261021_0058`; current isolated automation database is
  at head and `alembic check` reports no drift.

## Remaining in this package

1. Perform real visual QA for RU/EN, light/dark, desktop/compact/mobile where an
   independent role session is actually available; record unavailable sessions
   as `NOT TESTED`.
2. Commit/push the exact candidate and run one full Selectel release gate.
3. Capture live review state, take a fresh verified independent backup, preflight
   `0056 -> 0058`, deploy digest-pinned images and verify preservation.
4. Run production route/media/logo/Wishlist/reviewer smoke and record exact
   release, digests, backup and rollback evidence here.

The next agreed package is XLSX/CSV import plus analytics verification. It does
not begin automatically. Archive/offline/synchronisation remain later work.
