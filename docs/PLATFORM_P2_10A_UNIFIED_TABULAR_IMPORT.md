# Platform P2.10a — Unified Tabular Import Pipeline + CSV Completion

## Closure Status

P2.10a is complete as a bounded extension of the mature Phase 6 importer. It does not close all of
P2.10: explicit private Tag import remains P2.10b. No Alembic revision was required; repository head
remains `20260829_0012`.

The 2026-10-22 reconciliation extends the same pipeline to bounded simple-table
DOCX input and explicit Catalogue-link review. It adds no alternate importer
and does not change the one-physical-item-per-row rule.

## Shared Import Contract

XLSX, CSV and simple-table DOCX use the same owner-scoped `ImportJob`, persisted `ImportRow`, mapping revision, frozen
preview hash, approval, and atomic apply service. Apply never reparses the source and never uses a
CSV-specific mutation path. Every accepted source row creates a distinct physical `CollectionItem`;
the importer does not update, merge, or infer duplicates.

Every source column in the selected area must be explicitly mapped or ignored. `item.name` remains
the only required Item field. The Angular target list now matches the existing backend targets,
including prototype brand/model, series, condition, and acquisition type. Tag is intentionally not a
target. Preview rows are fetched in bounded pages, while complete distinct Category values needed for
mapping decisions are calculated from all persisted preview rows.

## Input policy

- Formats: `.xlsx`, `.csv`, and `.docx` containing simple rectangular tables.
- Encoding: UTF-8 or UTF-8 with BOM; invalid/legacy encodings fail with a stable code.
- Delimiters: comma, semicolon, or tab. Auto accepts one coherent bounded-sample winner and otherwise
  requires an explicit choice. The selected delimiter is frozen in import metadata/mapping.
- Parsing: strict quoted fields, doubled quotes, embedded delimiters/newlines, Unicode/Cyrillic, and
  a selectable header row are supported. Populated fields beyond the chosen header width block the
  row; shorter trailing records remain valid.
- Limits: 20 MiB, 10,000 logical records, 200 columns, 250,000 cells, 32,767 characters per field,
  and 20 context records. XLSX ZIP/member/expanded-size protections remain XLSX-only.
- Formula-like CSV values are literal text. Shared date, scale, enum, money, Acquisition, Packaging,
  Category, and Characteristic normalization remains authoritative.

DOCX is parsed as bounded OOXML data, never executed. The user selects a table
and header row. Narrative text outside the table is ignored. Macro content,
external relationships, embedded objects, unsafe archive paths, excessive
expanded data, nested tables and merged cells fail closed with stable errors.
Legacy `.doc`, PDF, OCR and arbitrary prose are not supported.

## Catalogue-link decisions

Preview can consume an explicit published Catalogue UUID or calculate a
bounded candidate list from normalized name/alias plus manufacturer, series,
article, issue and scale context. Name-only and article-only similarity is
never auto-selected. Only one strictly strongest match above the conservative
threshold can be proposed automatically; ties and weaker candidates require an
explicit link, explicit unlinked choice or row exclusion. Import never creates
or edits global Catalogue records.

The frozen preview hash includes every manual Catalogue decision. Apply
revalidates that selected records remain published and unmerged, then creates
all accepted physical items and their links in one transaction. Completion
records exact created item IDs and excluded-row count. A repeated apply of the
same approved job remains idempotent; a new deliberate job using the same file
remains possible.

Money accepts a decimal point or one comma without a dot. Spaces/NBSP and decimal commas are
normalized with a visible advisory issue. Mixed punctuation is rejected rather than locale-guessed.
Historical dates use the established exact/month/year/range/approximate/unknown grammar.

## Duplicate and Failure Semantics

An identical source SHA previously applied by the same owner to the same Collection produces a
non-blocking warning. Canonical-equivalent normalized rows in one preview are all marked with a
non-blocking duplicate warning. Both cases still create separate physical Items when approved.
Same-job apply remains idempotent and all apply mutations remain one transaction.

Exhausted parse, preview, and apply workers now settle only the matching ImportJob stage and reviewed
mapping/hash with sanitized stable failure codes. Retry/backoff occurs first; stale workers cannot
fail newer reviewed work. Angular polling and preview loading use cancellation plus generation/ID
guards, so late responses cannot reopen a closed job, replace a newer job, clear newer busy state, or
win a preview-page race.

## UI, Accessibility, and Localization

The existing Transfer workspace now accepts XLSX/CSV/DOCX, exposes delimiter and detected-format
metadata, distinguishes mapped/ignored/unresolved columns, pages preview rows, shows complete issue
context, and provides actionable terminal failure copy. The actual flex mapping row stacks at narrow
widths with bounded controls and no horizontal overflow. Existing semantic labels, buttons, alerts,
and pagination navigation are preserved. All added user-facing messages have final EN/RU catalogue
entries.

## Contract Boundaries

- Tabular XLSX/CSV/DOCX import is a new-physical-item pipeline, not a merge engine.
- Human-readable XLSX export is presentation-oriented, not a guaranteed lossless import template.
- Portable backup remains the versioned relational reconstruction package; direct restore is not
  implemented here.
- Tag parsing/creation/assignment is P2.10b. Windows-1251 detection, fuzzy matching, saved presets,
  import replay, photo import, partial commits, and new queue infrastructure remain out of scope.

## Verification Evidence

- Focused parser normalization/resource tests: 48 passed.
- Focused PostgreSQL import/export integration tests: 11 passed, including CSV end-to-end apply,
  page 2, complete Category values, duplicate advisories, idempotency, stale-generation fencing, and
  terminal parse/preview/apply exhaustion.
- Hermetic backend suite: 168 passed, 1 mail-only test skipped by the backend gate; Ruff format/lint
  and strict MyPy passed.
- Angular suite: 107 passed; format, lint/type-check, 951/951 EN/RU catalogue validation, and the
  localized production build passed.
- Focused mocked phone Playwright: 6 passed for XLSX, CSV, mapping/paging, exports, and RU; the XLSX
  file-selection flow also passed three consecutive isolated repetitions after event stabilization.
- Alembic current/head is the single `20260829_0012` revision; `alembic check` reports no schema
  operations, and no migration file was added.
