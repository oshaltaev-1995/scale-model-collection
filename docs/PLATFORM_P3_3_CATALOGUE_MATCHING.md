# Platform P3.3 — CollectionItem ↔ CatalogueItem Matching

P3.3 is **CLOSED** as the deterministic advisory matching package. Catalogue remains optional:
every physical `CollectionItem` can be created, edited, imported, archived, restored, searched, and
exported with `catalogue_item_id = NULL`. Matching never writes a link. Only the collector's
explicit link action changes that nullable relationship, and it changes no personal metadata.

## Matching architecture

The owner-scoped suggestion endpoint calls a dedicated domain service and calculates a bounded
shortlist on demand. It reads canonical Catalogue identity, aliases, relational article codes,
production-manufacturer history, and the applied Saratov source record. The route does not contain
matching rules and neither suggestions nor numeric implementation scores are persisted or exposed.

The public result vocabulary is `strong`, `possible`, or `weak`, plus structured reason codes. A
candidate is marked ambiguous when another candidate occupies the same strength tier. Results are
ordered deterministically by tier, an internal rule weight, normalized Catalogue name, and UUID;
the internal weight is only a stable ordering device, not a probability.

Strong candidates require one of:

- exact Saratov A-number plus matching primary or production-history manufacturer context;
- exact manufacturer, Series, and issue number;
- exact manufacturer, identity, and scale; or
- exact manufacturer, non-reused article, and scale.

Possible candidates require manufacturer plus identity, Series plus identity, identity plus scale,
or manufacturer plus article plus scale. Exact identity alone, or manufacturer plus article, is
weak. Identity means exact normalized Item name, exact prototype-model identity, or exact Catalogue
alias. Normalization is Unicode-safe trim/NFKC/casefold; no transliteration or approximate edit
distance is used. Manufacturer, scale, brand, article, or decoration alone creates no candidate.

Article reuse is calculated across both the legacy `CatalogueItem.article_number` and relational
`CatalogueArticleAssignment` graph. Reuse is returned as an explanation, prevents the non-reused
article strong path, and never establishes identity. The known Saratov conflict records stay staged
and therefore cannot be regularized by matching.

## Confirmation, unlink, and dismissal

The existing owner-scoped `PUT /api/v1/items/{id}/catalogue-link` remains the sole confirmation and
unlink operation. It validates the Catalogue target, is repeat-safe, uses existing CSRF/origin and
audit controls, and changes only `catalogue_item_id`. Custom title, descriptive fields, acquisition,
condition, packaging, photos, Tags, characteristics, timeline, valuation, disposition, archive
state, and other personal facts remain authoritative.

`GET /api/v1/items/{id}/catalogue-suggestions` returns no candidates for linked or archived Items.
`PUT /api/v1/items/{id}/catalogue-suggestions/{catalogue_item_id}/dismiss` stores one owner/item/
candidate rejection. `catalogue_match_dismissals` has a composite Item/owner foreign key, a
candidate foreign key, a unique Item/candidate pair, and a 32-byte evidence fingerprint. A matching
fingerprint suppresses repeated prompting; a relevant personal or Catalogue evidence change
produces a new fingerprint and lets the candidate surface again. Confirming that pair removes its
dismissal. Catalogue deletion cascades only its dismissals; Item deletion cascades only that Item's
dismissals.

Foreign Item identifiers return the standard non-disclosing not-found response. Dismiss and link
remain unsafe authenticated operations protected by the platform session, CSRF, and origin policy.
Catalogue display data follows the existing authenticated global read policy and suggestions expose
no owner aggregates, provenance payloads, private fields, or internal score.

P3.5 subsequently makes matching active-canonical-only. A merged tombstone is never suggested.
During an explicit reviewed merge, dismissals against the obsolete duplicate are removed so they do
not suppress the survivor; a dismissal already recorded against the survivor retains this section's
evidence-fingerprint semantics. Linking by a retained old Catalogue ID stores the active survivor.

## Collector experience

An active unlinked Item shows a quiet no-result state or a compact shortlist with the Catalogue
identity, strength, ambiguity note, and human-readable evidence. The collector can link or dismiss a
candidate. A lightweight manual search uses the existing authenticated bounded Catalogue search and
still requires explicit link confirmation. A linked Item shows its separate reference and can be
unlinked without changing the physical record. No image is fabricated: the current Catalogue has no
rights-proven media projection.

Imports are unchanged and never invoke matching. Portable exports retain the existing optional link
and reference snapshot behavior; they do not export suggestions, dismissals, or the Catalogue graph.
Personal Collection search remains based on personal fields.

## Closure verification

- Alembic `20260902_0017` is the single clean head. Isolated tests cover `0016 → 0017`, fresh-base
  upgrade, downgrade/re-upgrade, constraints, and preservation; the manual development upgrade kept
  exactly 990 Catalogue Items, 990 SourceLinks, and 161 CollectionItems.
- Backend: 253 passed and the normal Mailpit opt-in test skipped; Ruff format/lint and strict MyPy
  pass.
- Frontend: 141 passed; formatting, lint, 1039/1039 EN/RU parity, and localized build pass.
- Playwright: 67/67, including explicit suggestion confirmation, linked state, unlink, and physical
  Item preservation.

## Deferred

P3.3 itself adds no auto-linking, bulk matching, fuzzy similarity, embeddings, LLM service, vector search,
background matcher, Catalogue-media ingestion, advanced Catalogue browser, Variant-level personal
link, P3.4 contribution workflow, or duplicate/merge behavior; the separate reviewed P3.5 package
later supplies the controlled merge boundary.
