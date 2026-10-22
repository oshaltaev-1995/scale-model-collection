# IMPORT-UX — import and analytics acceptance

Status: **implementation complete; final release gate and production apply pending**.

## Scope

This package keeps the existing XLSX/CSV/DOCX staging, mapping, background preview, Catalogue
decision and atomic exactly-once apply architecture. It adds a compact collector-facing preview,
whole-preview filters/counts and bounded versioned scalar row corrections. It does not create global
Catalogue entries, infer ambiguous data, implement portable ZIP restore or add a currency service.

## Real owner workbook

- Source: `/Users/olegshaltaev/Desktop/каталог/original logo/143.xlsx`.
- SHA-256: `1ef54aecb407e299ee22efb44632e83f195285306f0043d1c9fa8bb984bca081`.
- Source is retained unchanged.
- `Коллекция`: 166 source rows; six invalid packaging-date cells are explicitly
  overridden, preserving `Репринт` as packaging description where needed; the totals/formula row
  171 is explicitly excluded. Intended result: 159 physical items.
- `Бывшие`: one data row without a sheet-local header or reliable historical status contract.
  It is not imported as current ownership. Safe history-preserving import is a separate decision.
- Control identity: `Москвич-408 / A1 / ПО «Тантал»` must resolve to
  `b5cab3c2-412e-460e-accf-e8378aa629f2` and survive preview rebuild/reopen.

## Acceptance boundaries

- Two identical source rows remain two physical `CollectionItem` rows.
- Unlinked personal items remain valid but never increase Catalogue/series completeness.
- `owned`, duplicate holding role, terminal dispositions and archive remain independent.
- RUB and EUR are never combined; explicit zero is known and blank is unknown.
- Exact dates, month/year, year and unknown remain distinguishable without timezone day shift.
- Readable XLSX is one physical item per row. Portable ZIP is a checksum-bearing export, not a
  restore claim. Account-data ZIP remains user isolated.
- The DeAgostini navigation logo is separate from Catalogue vehicle media and personal photos.

## Verification checkpoint

Before final gate, the isolated focused slice passes Ruff, mypy (164 source files), 81 backend
import/analytics tests and the affected frontend unit/i18n/lint/build/Playwright regressions. The
final Selectel gate, exact image digests, backup, production object IDs, export inspection and
rollback reference are appended after deployment; absent evidence is not represented as PASS.
