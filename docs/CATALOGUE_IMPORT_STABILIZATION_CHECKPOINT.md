# Catalogue import stabilization checkpoint — 2026-10-22

Status: **FINAL LOCAL CANDIDATE VERIFIED; SELECTEL GATE PENDING**. The production baseline is application
release `34a2dddc7bb6ddf692c66939d9dfb1f1aab15208` on schema
`20261022_0060`. No production data has been changed by this package.

## Confirmed causes

- `TransfersPage.currentSheet` is a computed signal that reads `activeImport`
  but reads `sheetName` as an ordinary mutable field. Changing the worksheet
  therefore does not invalidate the computed value, so the selector can show
  `Бывшие` while the source context and suggested mapping remain cached from
  `Коллекция`.
- The backend persists the exact mapping in `ImportJob.mapping_json`, but
  `ImportResponse` does not return it. Reopening a job therefore rebuilds column
  targets from header heuristics, losing explicit `ignore`, defaults, custom
  definitions, Category choices and Catalogue decisions even though the frozen
  preview still represents the persisted mapping.
- The current import review only exposes the five deterministic shortlist
  candidates. It has no route to the existing global Catalogue search. Import
  matching indexes aliases as names, but does not consider a model-number value
  such as `A1` against aliases or production-lineage manufacturer context. Those
  omissions explain why the correct existing Saratov identity can be absent
  from a bounded shortlist; they do not justify automatic broad `A1` linking.

## Implemented fixes

1. `sheetName` is now a signal used by `currentSheet`; sheet/header changes
   rebuild the matching source context and never carry the old mapping across
   silently.
2. The owner-scoped API response now includes `mapping_json`, and reopening a
   job restores its exact columns (including `ignore`), defaults, custom
   definitions, Category choices and Catalogue decisions. Any local sheet,
   header, mapping or Catalogue-decision change removes the old preview hash
   and visible rows until a new preview is built.
3. Import review now offers bounded global Catalogue search per source row.
   Model-number aliases and historical production manufacturers make records
   discoverable, but add only low-confidence evidence and cannot auto-link on
   their own. Manual unlinked/exclude decisions remain available.
4. DOCX wording/date formatting and a compact, equal-height Catalogue overview
   grid are implemented. Overview cards now contain only the logo, title and
   one count/status line; placeholders do not repeat `0 records`, and the public
   Saratov label is `Saratov line` / `Саратовская линия`. The existing shared
   Russian plural helper already returns `52 позиции`; its regression test
   remains part of this package.

## Verification and release state

- Frontend focused tests: `25 passed` (Transfers, Catalogue overview and shared
  plural helper).
- Backend matcher unit tests: `3 passed`.
- Backend import integration assertion: authored; local run skipped by the
  repository guard because no isolated `*_test` PostgreSQL database is active.
- Localized low-memory production build: PASS for EN and RU.
- Focused Playwright browser pass: `5 passed` across the transfer workflow and
  Catalogue overview at phone/desktop viewport sizes; no tested console errors
  and no horizontal overflow.
- Catalogue grid refinement: `8 passed` focused Angular tests and `1 passed`
  focused Playwright scenario covering equal card heights, responsive column
  reduction, placeholder copy, RU/EN and light/dark rendering at 1440, 900 and
  390 px. Screenshots are in
  `artifacts/ui-review/x3a-catalogue/catalogue-overview-cards-*` and were
  inspected visually.
- The owner's `143.xlsx` was opened read-only: `Коллекция` and `Бывшие` are the
  only sheets, their populated bounds are respectively rows 1–171 / 18 columns
  and row 7 / 18 columns, and the A1 row contains `Москвич 408`, `А1`,
  `С-СО-51Д`. The workbook was not uploaded, applied or modified.
- Candidate SHA: the commit containing this checkpoint; the exact immutable SHA
  is recorded by the Selectel gate evidence before execution.
- Selectel gate: the first candidate stopped at `backend format` before tests or
  publication; the formatter finding was corrected. The next candidate exposed
  an initial-import response validation regression because persisted mappings
  are legitimately absent before mapping; the response contract and regression
  coverage were corrected before any image publication. A subsequent full
  backend run passed `1717` tests and skipped `4`, with one assertion mismatch:
  the canonical mapping response explicitly includes `category_id: null` for a
  requested new Category. The assertion now checks that normalized API contract
  instead of comparing it to the shorter request payload. The following full
  Playwright run passed `159`, skipped `1` and exposed four deterministic stale
  test fixtures: they claimed `mapping_revision=1` while returning an empty
  persisted mapping, and one still used the pre-DOCX upload label. The fixtures
  now mirror the real API mapping contract; the complete focused transfer file
  passes `11/11`. The final candidate gate is pending.
- Backup/deploy: not started.

## Deferred by scope

The compact preview redesign, production Apply of the owner's workbook, new
import formats, PWA/local storage and broad Catalogue reconciliation remain out
of this package.
