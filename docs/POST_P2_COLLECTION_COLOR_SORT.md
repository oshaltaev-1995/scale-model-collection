# Post-Phase-2 Collection Colour Shade and Model-Number Sort

## Status and boundary

Complete on 2026-08-29 as one bounded Collection UX enhancement after Platform Phase 2 closure.
Platform Phase 2 remains closed. This package does not create Catalogue concepts, normalized colour
taxonomy, import mappings, search infrastructure, or any other Phase 3 scope.

## Optional visual shade

The existing `CollectionItem.colour` field remains optional arbitrary collector text and keeps its
British repository spelling. Alembic revision `20260829_0013` adds only nullable
`CollectionItem.colour_hex VARCHAR(7)`. The API accepts exactly `#RRGGBB` with case-insensitive input,
normalizes it to uppercase, and PostgreSQL enforces the canonical uppercase representation. Existing
rows receive `NULL`; there is no inference or backfill from textual colour names.

The Item editor places a native labelled colour input beside Colour, previews the effective shade,
and provides a Reset shade action. Reset stores `NULL` and returns rendering to automatic behavior.
The control remains optional and at least 44 by 44 CSS pixels. EN/RU labels describe automatic and
custom states without exposing the hexadecimal code as the collector-facing colour name.

The shared Angular resolver is authoritative for Collection table, mobile cards, gallery cards, and
the Item hero:

1. explicit `colour_hex`;
2. the pre-existing conservative EN/RU known-colour-name map from `colour`;
3. the neutral swatch.

Textual Colour continues to render when present. An explicit shade can exist without Colour text;
the UI then uses the localized “Custom shade” description. Owner-scoped create, detail, and update
APIs expose the field under the existing authorization and transaction boundaries.

Portable export remains version `1.2`. Its generic relational snapshot includes the nullable column
in CollectionItems and preserves explicit or null values. Readable export and the shared XLSX/CSV
tabular importer remain unchanged: there is no shade inference and no visual-shade import target.

Migration downgrade removes the optional field and therefore discards any explicit shades created
after upgrade; it does not affect textual Colour or any other Item data. Upgrade/downgrade testing
verifies legacy row counts, IDs, Unicode Colour text, and the null backfill.

## Natural model-number sorting

The Collection list API adds the allowlisted `sort_by=model_number` option; sorting remains owner and
Collection scoped, composes with all existing filters and Tags, and runs in PostgreSQL before
pagination. The Angular selector labels it “Model number” / “Номер модели” and defaults its direction
to ascending.

Ordering first trims only for comparison and recognizes the anchored ASCII-digit shape
`prefix + integer + suffix`. Parsed values sort by lower-cased prefix under deterministic `C`
collation, arbitrary-precision integer, lower-cased suffix, lower-cased full value, then Item UUID.
The requested direction applies to that natural tuple. Parsed values remain first in both
directions, unparseable nonblank text follows, and null/blank values remain last. Equal values always
use ascending Item UUID as the final tie-break, so offset pagination is stable.

Examples:

- `A1, A2, A10`;
- `1, 2, 10`;
- `А1, А2, А10`;
- `A10, A10a, A10b`.

Latin and Cyrillic prefixes remain distinct; there is no transliteration, punctuation rewriting, or
stored-value normalization. “Special” and similar free text remain usable but sort after parsed
model numbers. No index was added: this is an on-demand bounded personal-Collection sort, and the
existing owner/Collection predicates constrain the working set. Index or generated-key work remains
measurement-driven.

## Verification

Coverage includes API validation and owner isolation, database constraints, additive migration and
round-trip behavior, portable `1.2` preservation, resolver precedence, editor save/reset behavior,
all Collection visual surfaces, natural Latin/Cyrillic/numeric/suffix cases, parsed/free-text/missing
buckets in both directions, deterministic duplicate tie-breaking and pagination, composed search and
metadata filtering, EN/RU labels, focused responsive Playwright flows, and the normal full repository
quality gates.
