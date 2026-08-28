# Scale Model Collection — Dataset Observations

## 1. Dataset Context

This spreadsheet is one reference collection and must not define the universal product schema for all collectors.

The workbook represents a deeply documented specialist collection with substantial Soviet/Saratov detail. It is useful evidence about real collector workflows and import shapes, but it is not a universal taxonomy. Collectors of magazine series, modern or foreign manufacturers, limited-production models, railway models, mixed scales, or theme-based collections may organise and describe their items differently.

This analysis deliberately excludes personal purchase, sale, valuation, and collection-total figures. It records structures and qualitative patterns only.

## 2. Universal Concepts Observed

The following concepts are likely useful across transport-model collections:

- one record per owned physical item, even where items look similar;
- collection membership and a user-controlled item name;
- manufacturer, scale, vehicle type, colour, article/catalogue reference, and production period when known;
- acquisition date, seller/source, price, and currency;
- packaging presence, description, provenance, and separate acquisition details;
- lifecycle and disposition history;
- current and historical valuation;
- private notes, photos, search, import, export, and analytics;
- a distinction between curated collection items and owned duplicates/reserve stock.

Only target collection and item name need explicit input when creating an item. The remaining descriptive fields may be unknown or supplied later.

## 3. Specialist Concepts Observed

Several patterns are valuable to specialist Soviet/Saratov collectors but should not be assumed universal:

- detailed factory/manufacturer distinctions and historical naming;
- production variations, mould or part differences, and period-specific construction details;
- historically specific retail-price references;
- specialist rarity/value classifications;
- exceptionally detailed provenance and condition commentary;
- distinctions between visually similar releases that require collector expertise.

These belong in extensible characteristics, private notes, or future specialist catalogue data unless broader validation establishes a stable universal field.

## 4. Candidate Custom Characteristics

The following are better candidates for custom characteristics than mandatory core columns:

- factory or workshop variant;
- material, mould, wheel, base, interior, glazing, or trim variation;
- production batch or specialist series;
- historically specific price or label information;
- collector-defined rarity/category labels;
- regional, era, prototype, or theme classification;
- magazine issue, release wave, or series-specific metadata;
- railway-specific operator, route, epoch, or gauge details.

Custom characteristics must preserve labels and values faithfully during import/export. They must not override authoritative lifecycle, money, date, packaging, or provenance fields.

## 5. Date Patterns

The workbook contains year-only, month/year, ranges, and explicitly approximate dates. Model acquisition and packaging acquisition can occur at different times. Blank or placeholder values also occur.

Relevant historical dates therefore use the common representation:

- `start`;
- `end`;
- `precision`: `exact_day`, `month`, `year`, `range`, `approximate`, or `unknown`;
- `display_text` for the collector-friendly source rendering.

Import must parse conservatively, preserve the original display text, preview uncertainty, and never invent day precision. A failed parse should remain reviewable rather than becoming an incorrect exact date.

## 6. Packaging Patterns

The dataset distinguishes model and packaging information. It shows:

- original or described packaging;
- absent or unknown packaging information;
- packaging obtained separately from the model;
- detailed packaging descriptions;
- different packaging acquisition dates and seller/source details;
- separate packaging acquisition price and currency.

This originally supported zero-or-one `PackagingRecord` per `CollectionItem`. Platform P2.3b
supersedes that implementation conclusion with approved history-preserving rows while retaining the
observed `present | none | unknown` meanings. The dataset still does not justify a general component
system, and no free text was used to infer original/replacement/damaged classifications.

## 7. Provenance Patterns

Seller/source information appears independently for the physical model and separately acquired packaging. Free text may also carry prior history, discovery context, or provenance qualifications.

The product must support optional seller/source text on `Acquisition` and `PackagingRecord`, and private provenance detail in `private_notes` or a `CustomEvent`. MVP must not require a global seller directory or normalise distinct source wording without user review.

## 8. Similar-Item and Duplicate Patterns

Repeated model identities and catalogue-like combinations are common, while physical details and notes can differ. Some rows can look duplicate to an algorithm while representing legitimate separate objects. Collector notes also show duplicate, reserve, or second-example use cases.

Consequences:

- import must never globally deduplicate items from similar names, manufacturers, colours, years, or article numbers;
- an approved import operation is applied exactly once, but each approved row may create a distinct physical item;
- `holding_role = duplicate` is useful and remains independent of collection and lifecycle;
- a user may move an owned item between `collection` and `duplicate` without a new item or acquisition.

## 9. Free-Text Patterns

Detailed collector notes carry information that would be damaged by aggressive normalisation, including:

- manufacturing variations;
- defects and damage;
- restoration, repair, and replaced parts;
- provenance and historical context;
- rarity/value observations;
- the history of a particular physical item.

MVP must preserve long text and line breaks. `description` describes the physical item; `private_notes` holds private working notes, provenance, history, and comments. Both are private in MVP and remain distinct in import/export. Dated history without a specialised entity belongs in `CustomEvent`.

## 10. Import Edge Cases

The workbook demonstrates or strongly suggests these risks:

- blank cells and placeholder symbols;
- dates with different precision and formatting;
- long or multiline text;
- terminology that differs from product labels;
- special characters and non-English text;
- duplicate-looking rows that must remain separate;
- packaging acquired separately;
- formulas and presentation-oriented summary cells;
- computed totals that must not be mistaken for source facts;
- secondary sheets organised differently from the primary item table;
- inconsistent formatting within otherwise related values.

Import preview must identify the selected table, map fields explicitly, show parse warnings, keep source text, and exclude formulas or summary areas unless the user deliberately maps them. Application is atomic in MVP and guarded by an immutable import-operation identifier.

## 11. Analytics Opportunities

Without exposing private figures, the dataset supports analytics for:

- curated items, duplicates, lifecycle outcomes, and archives;
- acquisitions and acquisition spending by period and currency;
- seller/source distribution and acquisition counts;
- dispositions and recorded proceeds by period and currency;
- composition by manufacturer, scale, vehicle type, value/rarity category, lifecycle, holding role, and collection;
- current valuations and valuation trends, separated by currency;
- packaging presence and separately acquired packaging;
- missing-data and collection-documentation completeness.

These should be derived from canonical records. Different currencies must never be combined without an explicit exchange-rate source; MVP has no automatic FX conversion.

## 12. Domain Gaps

### MVP blockers resolved by this reconciliation

| Gap | Why it matters | Smallest coherent change |
|---|---|---|
| No default-collection invariant | Quick Add, import, and wishlist conversion need a deterministic target | Support multiple collections, require exactly one default, and create a locale-named default during onboarding |
| Duplicate stock conflated with lifecycle | Duplicate/reserve items are still owned and may rejoin the curated collection | Add `holding_role` with `collection` and `duplicate` |
| Archive conflated with lifecycle | Hiding historical items must not rewrite ownership history | Add orthogonal `archived_at`; never add `archived` to lifecycle |
| Ambiguous notes | Descriptive copy and permanently private working notes have different publication risks | Keep `description` and `private_notes` distinct |
| Inconsistent historical dates | Approximate model, packaging, and disposition dates otherwise lose meaning | Apply the shared date representation where relevant |
| Duplicated event authority | Derived event rows can drift from acquisitions, valuations, packaging, or dispositions | Build the timeline from authoritative records plus `CustomEvent` |
| Unsafe correction semantics | Editing or deleting valuations/dispositions can erase material history | Add explicit void/supersede/correction operations |
| Import retry ambiguity | Retries can duplicate legitimate physical items | Apply each immutable approved import operation exactly once |
| Incomplete portability | A data-only export would omit original user photos and multiple collections | Generate a background ZIP export with workbook, manifest, and originals |

### Post-MVP improvements, not blockers

| Candidate | Why it may matter later | MVP treatment |
|---|---|---|
| General item components | Some collectors track certificates, stands, inserts, or magazines separately | Keep only `PackagingRecord`; revisit from evidence |
| Normalised provenance parties | Users may eventually want seller histories and identity merging | Store seller/source text without global normalisation |
| Multi-episode ownership | Reacquired objects may need linked ownership episodes | A new `CollectionItem` may represent reacquisition in MVP |
| Specialist catalogue taxonomy | Expert release relationships may aid identification | Use characteristics/notes; catalogue is post-MVP |
| FX conversion | Cross-currency reporting can be useful | Show totals by currency until an explicit rate source is approved |

## 13. Unnecessary Complexity

The following spreadsheet-specific structures should not become core application fields merely because they exist in the reference:

- a historical retail-price column tied to one market or era;
- a valuation column named for one particular year;
- spreadsheet-calculated purchase totals;
- specialist factory or rarity vocabularies treated as universal enums;
- separate worksheets as the lifecycle model;
- merged summary areas, formulas, presentation order, or colour formatting;
- one collector's preferred column ordering;
- every packaging insert, magazine, stand, or certificate as a first-class entity.

The product should preserve such information through mapped standard fields, custom characteristics, or private notes without hardcoding one collector's workbook design.
