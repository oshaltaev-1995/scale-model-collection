# Catalogue illustration review workspace

## Purpose and boundaries

The Catalogue review workspace treats a decision as a relationship between one stable
`CatalogueItem` and the exact currently selected media bytes. It does not reinterpret legacy media
moderation (`approved`, `hidden`, factory QA) as an owner suitability decision, and it does not
delete originals, derivatives, attempts, provenance, or historic decisions.

Ordinary collectors can submit text proposals for a missing item, a missing series, or a factual
correction. They cannot create or finalize shared Catalogue image uploads. Personal
`CollectionItem` photographs remain a separate aggregate and workflow.

## Reviewer workflow

Open `/ru/catalogue/media-review` (or `/en/catalogue/media-review`). The route is available to
Owner/Admin and Catalogue Reviewer accounts; Community Moderator alone does not grant access.

1. Select a manufacturer/publisher and Series. For the historical Saratov lineage, select the
   exact 52-record presentation group rather than inventing a Series.
2. Filter by review state or search by visible title, issue number, or article.
3. Review the 24-item server-paginated grid. Every release appears once, including releases with no
   selected image.
4. Open a release for the large selected image, archived alternatives, related releases, evidence,
   QA and decision history.
5. Choose **Suitable for this release** or **Replacement required**. A replacement decision needs a
   comment. The request includes the exact selection fingerprint; a stale browser card receives a
   conflict and cannot approve a replacement file accidentally.
6. Return to the grid. Filters, page and focused release remain in the URL.

The decision is independent for each release even where several releases reuse the same media.
“Replacement required” never rejects or deletes that shared media.

## Complete-cohort publication

Readiness is computed over the full cohort, not the visible page. It reports total, suitable,
requires review, replacement required and missing image counts. A Catalogue Reviewer may complete
decisions; only Owner/Admin may explicitly publish or unpublish a cohort.

Publication uses `complete-reviewed-series-v1` and is fail-closed. At read time the server verifies
the exact cohort membership, current selected media/version, active suitability decision, approved
media state, required derivative and stored readiness fingerprint. Membership or media changes,
or a later replacement decision, invalidate the publication instead of silently exposing a
different file.

The migration/reconciliation package imports the 52 exact Saratov decisions and its existing
publication, plus the 12 documented cross-series suitability decisions. The 12 cross-series
decisions do not publish their destination series. No other production cohort is activated by this
package.

## Russian display titles

Canonical source titles remain unchanged for provenance, import identity and English presentation.
Russian presentation is stored separately and uses a conservative reviewed domestic-maker/product
vocabulary; it is not general transliteration. Search covers canonical source spelling, the Russian
display form, aliases, issue and article. Re-running ingestion does not clear the display field.
Ambiguous titles remain unchanged pending evidence, independently of unresolved prototype-brand
relationships.
