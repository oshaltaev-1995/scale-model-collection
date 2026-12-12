# Support, account and Favourites — local UI follow-up

The Support project page now uses the shared navy/cream public shell, a compact text hero, a transfer card and three short cost summaries. The hand/car illustration is no longer rendered. The reviewed bank URL, QR asset, recipient disclosure, external-link protections, voluntary/no-privileges wording and payment privacy remain intact. A disabled channel still renders no payment link or QR. No transfer was initiated.

Account password change and logout-all now share a wrapping action row, with logout-all in red. Compact action sizing accommodates both Russian labels in the desktop panel. Text-field focus uses a 1px red border and outline without the previous broad global shadow; keyboard focus remains visible. The duplicated Terms/Privacy/Contacts navigation row was removed from legal pages while footer links, document content and acceptance versions remain unchanged.

Favourites now shows active Catalogue-linked records only. Management, manual addition, manual entries and card overflow menus are absent from this interface. The fixed square SVG heart opens a confirmation dialog; Cancel and Escape preserve the record. Confirmation calls the existing owner-scoped dismiss command, so the model can be added again from the Catalogue. Pending requests cannot issue duplicate mutations, and the focusable confirmation control keeps keyboard focus inside the modal while waiting. Errors remain retryable.

The additive `GET /api/v1/wishlist?catalogue_only=true` filter applies `catalogue_item_id IS NOT NULL` before count, offset and limit. Omitting it preserves the legacy API, including manual records. The account count uses the same active/catalogue-only scope. Stored manual records and existing CRUD/conversion capabilities remain available through their existing API contracts; no records were deleted by this presentation change. The simplified component no longer loads unused collection and Catalogue-filter lists.

Validation details and bounded local browser observations are recorded in the accompanying receipt. Tests and visual review use the dedicated isolated test and synthetic visual environments. This package includes no schema migration, production deployment, real-account credential change, payment execution or irreversible erasure. Mila supplied/reviewed the design; Codex assisted with implementation and verification.

## Verification

- Complete Angular suite: **1118 tests in 127 files PASS**; lint, changed-code formatting, 4260 EN/RU messages and both localized builds: **PASS**. Six new/changed message sources match Angular extraction.
- Focused isolated PostgreSQL suite: **4 PASS**, including mixed manual/linked pagination, legacy default, state/owner boundaries, public preview and existing conversion/CRUD; Ruff and changed-API mypy: **PASS**.
- Chrome: Support in RU/EN and at402px; Contacts without the top link row; account RU buttons at the same vertical coordinate with red logout and1px input focus; Favourites12+6 pages/count18, square28px hearts, Cancel18→18, confirmed dismiss18→17 and normal Catalogue re-add17→18. RU/EN mobile dialogs fit the screen. The default viewport was restored and the synthetic account remains signed in.
- The allowlisted frontend export contains611 files and no high-risk findings. Three unchanged native-runtime test fixture paths remain explicitly reviewed. Backend/private workspace files are excluded.

See the [combined validation receipt](../evidence/MILA-UI-POLISH-20261212/validation.json) and [backend filter receipt](../evidence/MILA-UI-POLISH-20261212/backend-filter-validation.json).
