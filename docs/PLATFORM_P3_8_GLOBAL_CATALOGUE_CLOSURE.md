# Platform P3.8 — Global Catalogue Exit Audit and Phase 3 Closure

> **R1C governance supersession — 2026-10-27.** This document preserves the historical P3.8
> closure evidence and counts. ADR-R1-001 is the current authorization authority: new ordinary-user
> and Catalogue Reviewer contributions/corrections are closed; Reviewers retain bounded
> non-publishing review; only Owner/Admin may approve into canonical data, execute a merge, or
> change Catalogue-media publication state. Existing records and history remain preserved.

Status: **CLOSED**

## Purpose and exit criteria

P3.8 is the integrated closure audit for Platform Phase 3. It adds no product feature and does not
begin Phase 4. The authoritative roadmap defines completion by these eight criteria:

1. shared catalogue records exist;
2. physical items can optionally link to them;
3. catalogue does not replace personal ownership data;
4. search/discovery works;
5. contribution/correction flow exists;
6. duplicate strategy exists;
7. catalogue media is separated from private media;
8. privacy is preserved.

All eight criteria pass. Closed packages remain closed; this audit does not reinterpret later
enhancements as missing Phase 3 requirements.

## Exit evidence

| Criterion | Result | Integrated evidence |
| --- | --- | --- |
| Shared Catalogue records | PASS | P3.1 supplies global Manufacturer, Brand, Series, Scale, Item and Alias entities, bounded authenticated reads, controlled mutation services, and 990 current development Items with 990 SourceLinks. |
| Optional physical-Item link | PASS | `CollectionItem.catalogue_item_id` is nullable. The owner-scoped link/unlink operation canonicalizes merge tombstones while leaving unlinked Items valid and preserving personal fields and portable snapshots. |
| Personal ownership remains separate | PASS | Catalogue operations do not own or overwrite acquisition, seller, condition, packaging ownership, valuation, notes, lifecycle, tags, custom characteristics, private Media, Wishlist history, or Collection membership. |
| Search and discovery | PASS | P3.3 provides deterministic explained suggestions, explicit owner confirmation, fingerprinted dismissal/resurfacing, and bounded manual Catalogue search. Article alone is not identity, merged tombstones are excluded or canonicalized, and no automatic link occurs. |
| Contributions and corrections | PASS | P3.4 retains evidence and snapshots, restricts canonical writes to a distinct reviewer, blocks self-review and stale approval, audits approve/reject/withdraw, and routes approval through the typed mutation service without relinking private Items. |
| Duplicate strategy | PASS | P3.5 provides deterministic hints without auto-merge, non-mutating fingerprinted preview, explicit survivor choice, atomic merge, traceable tombstones, chain/retry safety, and preservation of private links, source history, contributions, media, and P3.7 provenance. |
| Shared and private media separation | PASS | P3.6/P3.6B use `CatalogueMedia` and Catalogue-only storage/projections. Moderation and rights evidence are required; inactive, rejected, hidden, pending, and superseded candidates do not enter approved projections. Prototype illustrations retain exact/base/family and illustration semantics and never become private physical-model photos. |
| Privacy | PASS | Catalogue reads expose shared data only. Collection, matching, contribution, merge, media-review and provenance operations enforce authentication, ownership or reviewer authorization server-side; tests cover foreign identifiers and direct API access. |

## Package reconciliation

P3.1–P3.7 integrate without a blocking contradiction. P3.2 preserves Source, Batch, SourceRecord,
review and apply history rather than treating imports as canonical truth. P3.2c retains specialized
Saratov Variant, ArticleAssignment, PriceEvidence and ProductionAssignment semantics and explicit
conflicts. P3.4 approvals and reviewed P3.2 applications feed P3.7 value-bound provenance. P3.5
merges retain original provenance targets and redirect active relationships. P3.6 media-rights
provenance and P3.6B generation provenance remain deliberately separate from factual provenance.

The core invariants pass: shared Catalogue is not a physical Item; linkage is optional; personal
facts remain personal; source records are not automatic truth; contributions require review;
duplicate hints never auto-merge; private Media is not CatalogueMedia; a prototype illustration is
not a scale-model photo; factual and media provenance remain distinct; uncertainty and conflicts
remain explicit; tombstones preserve traceability; only system labels are localized; ordinary
collectors have no broad canonical write path.

## Integrated regression evidence

Existing suites already exercise the requested cross-package scenarios, so no ceremonial test was
added:

- an unlinked physical Item can receive a suggestion, be explicitly linked and unlinked, and retain
  every personal value;
- reviewed contribution approval mutates only allowed canonical facts, records provenance, and does
  not change an Item link;
- duplicate merge canonicalizes linked Items while preserving personal data, sources,
  contributions, Catalogue media, provenance, and the tombstone redirect;
- Catalogue-media moderation produces only approved shared projections and never projects private
  Media;
- changing a canonical value makes the old value-bound assertion stale rather than support the new
  value.

The closure baseline is 359 backend tests passed with the one Mailpit case skipped in the normal
suite, that Mailpit delivery case passed separately, 165 frontend unit tests passed, and 71
Playwright tests passed. Ruff format/check, strict MyPy, frontend format/lint, both localized
production builds, 1,358/1,358 EN/RU message parity, Markdown links, Alembic head/check, and Git
whitespace validation also passed.

## Development-data integrity

The audited development state contains 990 CatalogueItems, 990 CatalogueItemSourceLinks, 161
CollectionItems, nine private Media rows, 260 CatalogueMedia rows, 750 CatalogueMediaDerivatives,
and 4,829 CatalogueFactAssertions. All 990 CatalogueItems have ordinary provenance-backed facts.
There are no development contributions or merges; those workflows are covered against isolated
fixtures. Zero currently linked CollectionItems is valid use of the optional relationship, not a
missing capability.

The current illustration state is 177 approved/published prototype illustrations covering 252 of
990 CatalogueItems (25.45%). The remaining CatalogueMedia comprise 67 hidden, ten rejected, and six
pending evidence-only rows. Private Media stayed at nine. No Catalogue facts, personal data,
contribution/merge history, Saratov evidence, or illustration history changed during P3.8.

## Privacy and security conclusion

Authorization is enforced by the API rather than frontend visibility. Foreign CollectionItem and
private-media access fails closed; reviewer-only contribution, merge, and media operations require
the narrow reviewer capability; self-review and stale fingerprints fail closed. Provenance is
authenticated, bounded, contains no CollectionItem data or contributor/reviewer identity, and
renders only validated credential-free public-network HTTP(S) links. Existing upload, object-key,
content-validation and no-server-side-URL-fetch boundaries remain intact.

No critical, high, or Phase 3 exit-blocking security or privacy defect was found.

## Deferred Catalogue work

The broader public Catalogue browser, more illustration coverage, unresolved prototype identities,
additional lawful-reference discovery, optional operator evidence attachment, automated truth
arbitration, reputation, discussions, notifications, marketplace work, and broader Catalogue UX are
legitimate later enhancements. They do not negate any exit criterion and are not Phase 3 blockers.
The intentionally unapplied Saratov source remains an explicit incomplete data operation rather than
bootstrap state; its isolated P3.2c verification remains authoritative.

## Closure

No code or schema change was required. Alembic remains `20260916_0023` with one head and a clean
autogeneration check. Platform Phase 3 — Global Catalogue is complete. The next explicit roadmap
boundary is P4.1 — Public profile identity; P4.1 and Phase 4 were not started here.
