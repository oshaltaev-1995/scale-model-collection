# Import, export and analytics control matrix

Status: implemented fixture contract, automated verification required by the release gate.

The independent expectations live in
`reference/import/import-analytics-control-matrix-v1.json`. The manifest uses stable Catalogue
identities taken from a read-only production snapshot; tests validate the manifest independently
of the importer implementation. Production is never populated with synthetic Catalogue records for
this matrix.

| # | Input and independent expectation | Automated evidence |
|---|---|---|
| 1 | XLSX: 3 physical items, 2 unique Catalogue IDs, coverage 2 | `test_import_preview_atomic_exactly_once_export_and_tenant_isolation`; Catalogue progress distinct-ownership coverage |
| 2 | CSV: 2/2; semicolon, quotes, decimal comma and leading-zero article preserved | CSV parser unit cases and exactly-once integration flow |
| 3 | DOCX: exactly 2 selected-table rows; narrative outside the table ignored | `test_docx_imports_only_selected_simple_table`; `test_docx_simple_table_links_only_strong_catalogue_matches_atomically` |
| 4 | XLSX: preview creates 0; explicit exclusion leaves exactly 2 imports | preview/apply integration assertions for `catalogue_decisions` |
| 5 | CSV: 3 physical copies; response retry stays 3; a new job may produce 6; no automatic duplicate status | exactly-once operation-key integration flow and duplicate-row assertions |
| 6 | XLSX: 3/2; only 100 RUB purchase spend; 2 missing prices | canonical analytics money/status integration fixture |
| 7 | XLSX: publisher/series context separates article collisions; context-free row requires review | `test_article_collision_requires_context_and_never_silently_selects` |
| 8 | DOCX: invalid preview writes 0; corrected apply writes 3; forced commit failure writes 0 | DOCX validation plus `test_import_apply_rolls_back_fully_and_retry_after_commit_is_idempotent` |
| 9 | CSV: overall 4/3; NAP 3/2; Saratov 1/1; export and filters agree | import/export row fixture plus distinct Catalogue-ID analytics assertions |
| 10 | XLSX: User A 5/3, 320 RUB + 5 EUR, one missing price; User B invisible | `test_canonical_analytics_scope_money_dates_categories_and_tenant_isolation` and import/export tenant isolation |

## Contract boundaries

- A source row represents one physical collection item. Repeated rows are not merged.
- Preview is read-only. Apply is atomic for the accepted bounded job and records exact created IDs.
- Retrying an accepted operation key cannot create more items; a deliberate new job remains possible.
- Strong automatic Catalogue links require a unique contextual score. Similar names or colliding
  article codes remain visible candidates and require a user decision.
- A user may explicitly import a row without a Catalogue link or exclude it. Silent exclusion is not
  permitted.
- Purchase price, current estimate and currencies remain separate. Missing is not converted to zero.
- Portable collection ZIP, readable XLSX and account-data ZIP retain their existing separate scopes;
  a successful export is not described as a restore test.

The large fault/retry matrix runs only in the isolated release environment. Production smoke is
limited to private, precisely identified test collections and does not include synthetic worker
failures.

## IMPORT-UX extension — 2026-10-22

The matrix remains the same independent ten-scenario contract. IMPORT-UX adds focused evidence
without changing its expected fixture data:

- the compact preview paginates at 25 rows and exposes whole-preview counts for every filter;
- reopening a job restores sheet, header, mapping, Catalogue decisions and explicit row overrides;
- changing any of those inputs creates a new mapping revision and invalidates the old preview hash;
- a supported scalar correction preserves the original source value, records the override and
  rebuilds the preview before approval;
- manual Catalogue search remains global while auto-linking stays conservative and contextual;
- the `Москвич-408 / A1 / ПО «Тантал»` spelling variant resolves to existing identity
  `b5cab3c2-412e-460e-accf-e8378aa629f2`, while service variants and article collisions remain
  review decisions;
- frontend interaction coverage checks filters, details, correction submission, reload, desktop and
  390-pixel mobile layout rather than only DOM/CSS presence.

The owner workbook `143.xlsx` is a separate acceptance input, not a replacement for the synthetic
fixtures. Its `Коллекция` sheet has 166 source rows: 158 physical-item rows, seven blank rows and one
totals/formula row. Six explicit packaging-date corrections plus eight skipped non-item rows yield
158 imported physical items. The `Бывшие` sheet has no sheet-local header/status contract and is not
applied as current ownership.

The final Selectel run executed the full unchanged ten-scenario contract: 1,719 backend tests passed
with 4 skipped, 423 frontend unit tests passed, and 164 Playwright tests passed with 1 skipped. The
production owner run is additional evidence, not a substitute for the isolated failure, retry and
cross-tenant fixtures.
