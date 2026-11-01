# Catalogue illustration review workspace

## Purpose and boundaries

The Catalogue review workspace treats a decision as a relationship between one stable
`CatalogueItem` and the exact currently selected media bytes. It does not reinterpret legacy media
moderation (`approved`, `hidden`, factory QA) as an owner suitability decision, and it does not
delete originals, derivatives, attempts, provenance, or historic decisions.

ADR-R1-001 makes the global Catalogue centrally administered. Ordinary collectors and Catalogue
Reviewers cannot submit a missing item, missing series, factual correction, or shared Catalogue
image. Historical proposal rows remain available under their owner/review scopes. Owner/Admin can
author canonical records and upload a prepared photograph or prototype-illustration candidate for
an exact Catalogue item from `/catalogue/media`. Personal `CollectionItem` photographs remain a
separate aggregate and workflow.

## Reviewer workflow

Open `/ru/catalogue/media-review` (or `/en/catalogue/media-review`). The route is available to
Owner/Admin and Catalogue Reviewer accounts; Community Moderator alone does not grant access.

1. Select a manufacturer/publisher and Series. For the historical Saratov lineage, select the
   exact 52-record presentation group rather than inventing a Series.
2. Filter by review state or search by visible title, issue number, or article.
3. Review the 24-item server-paginated grid. Numeric issue ordering is applied to the complete
   filtered set before pagination (`1`, `2`, `10`, then deterministic special/unknown values).
   Every release appears once, including releases with no selected image.
4. Open a release for the large selected image, archived alternatives, related releases, evidence,
   QA and decision history.
5. A Catalogue Reviewer inspects evidence and current state read-only. In R7 the Reviewer may append
   a bounded recommendation, but it cannot change technical approval, selection, suitability or
   publication.
6. Owner/Admin may select a technically approved alternative and then choose **Suitable for this
   release** or **Replacement required**. A replacement decision needs a comment. The request
   includes the exact selection fingerprint and Catalogue item lock version; a stale browser card
   receives a conflict after either bytes or image-significant facts change. Prior selections and
   decisions remain in history; technical primary status is not silently reused as Owner selection.
7. Return to the grid. Filters, page and focused release remain in the URL.

The readiness strip is a server-computed summary for the selected Catalogue, manufacturer,
series, or Saratov historical group. It includes the search query but deliberately precedes the
review-status filter; the result count beside it includes every active filter. Counts therefore do
not change merely because the reviewer opens page 2 or the final partial page. Publication
readiness remains a separate full-cohort calculation and is never narrowed by search, status, or
pagination.

Returning from release detail restores actual keyboard focus to the originating card after the
grid has rendered. If that card no longer belongs to the filtered result, focus moves to the
readiness summary. An already focused search or filter control is not overridden. The same filter,
grid, detail, history, action, and return flow is supported in the 390-pixel mobile layout.

The decision is independent for each release even where several releases reuse the same media.
“Replacement required” never rejects or deletes that shared media.

## Complete-cohort publication

Readiness is computed over the full cohort, not the visible page. It reports total, suitable,
requires review, replacement required and missing image counts. Catalogue Reviewer is read-only;
only Owner/Admin may complete product-effect decisions and explicitly publish or unpublish a cohort.

Publication uses `complete-reviewed-series-v1` and is fail-closed. Real manufacturer scope supports
catalogues such as «Наш автопром» whose records do not have `series_id`; no fictitious journal
series is introduced. At read time the server verifies
the immutable published cohort membership, exact selected media/version, active matching
suitability decision, approved media state and required derivative. Adding unrelated drafts does
not rewrite an already published cohort. A later replacement decision, changed selected version,
or image-significant factual edit withholds the affected media until a new exact review and Owner
publication instead of silently exposing different bytes.

Schema `20261021_0055` persists both Catalogue content revisions and exact media-publication
memberships. It also lets Owner download a bounded ZIP containing verified original/derivative
bytes and a provenance/checksum manifest. See `CATALOGUE_OWNER_WORKSPACE.md`.

The migration/reconciliation package imported the 52 exact Saratov decisions and its existing
publication, plus the 12 documented cross-series suitability decisions. Its current implementation
is safe to re-run only as a conflict-preserving repair: any already active decision, especially a
later owner/reviewer rejection, is retained and reported; only truly missing historical decisions
are created. Reconciliation has no publication side effect. The 12 cross-series decisions do not
publish their destination series. No other production cohort is activated by this package.

## Russian display titles

Canonical source titles remain unchanged for provenance, import identity and English presentation.
Russian presentation is stored separately and uses a conservative reviewed domestic-maker/product
vocabulary; it is not general transliteration. Search covers canonical source spelling, the Russian
display form, aliases, issue and article. Search-only normalization treats supported Unicode dash
characters and repeated whitespace consistently; it does not rewrite canonical names, aliases,
UUIDs, articles, or issue values. Re-running ingestion does not clear the display field.
Ambiguous titles remain unchanged pending evidence, independently of unresolved prototype-brand
relationships.

## Production activation checkpoint — 2026-10-20

Release `a90e9c544aecb001c0fd7e5ccd0789e9ddf627d3` deployed the release-centric review workspace and
Russian display-title projection on schema `20261020_0054`. Production runs backend digest
`sha256:bbb79ec140e9d9932fbaec3bdfa6db60d0ce2d66c24f529ef1993ae0820a24e5` and edge digest
`sha256:76077d8596b66e1783335e1d3ef4efbbeacc336d892ede7e340b1094da54a1ac`.

The reconciliation matched all 64 versioned targets without substitution: 52 Saratov decisions
and 12 cross-series decisions. Only the complete 52-record Saratov cohort is published. The
cross-series decisions remain recorded but their destination series remain unpublished. The title
projection populated all 1,042 active Catalogue records: 297 receive a reviewed Russian display
form and 745 intentionally retain their source title. A second dry run found all 1,042 rows already
matching, which records idempotency without rewriting canonical source names or identities.

The fresh independent rollback point is backup `20261020T000437Z-c071c928`, restic snapshot
`f15fbf6a6acd1c945c70314fedafd34fff7bfdce293921f922733ab73b01bb1a`. Root-only gate, backup,
preflight, reconciliation, deployment, post-state and smoke evidence is retained under
`/var/lib/omaverstas/deployments/catalogue-review/a90e9c544aecb001c0fd7e5ccd0789e9ddf627d3/`.

The direct owner-review entry point for the first unpublished journal series is:

`/ru/catalogue/media-review?maker=b9f200e2-d4dd-4b82-801b-09b131384cfc&series=9247bf3c-4983-4377-9e6b-b305c685d627`

For later deployments, run the display-title and review-reconciliation commands from the backend
runtime service, which owns the application database credential; the migration-only service is
deliberately least-privileged. Validate a candidate edge image in a disposable container attached
to the application network before replacement so the active edge's fixed address is not claimed by
two Compose containers at once.
