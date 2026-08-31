# Platform P3.1 — Catalogue Foundation

## Closure status and product rule

P3.1 is complete as the normalized shared Catalogue foundation plus the safe optional link from a
private physical `CollectionItem` to one global `CatalogueItem`.

The canonical rule is:

> Catalogue enriches a CollectionItem; Catalogue never gates creation of a CollectionItem.

Manual creation, Quick Add, Wishlist conversion, XLSX/CSV import, personal search/filter, and every
Collection Core feature continue to use the user's own fields and work with
`catalogue_item_id = NULL`. Linking and unlinking never copy or replace personal metadata.

## Domain foundation

The global, non-owner-scoped entities are:

- `CatalogueManufacturer`: maker or publisher of the collectible product;
- `CatalogueBrand`: optional marque/brand of the prototype object;
- `CatalogueSeries`: optional publication series or manufacturer product line, scoped to its
  Catalogue manufacturer;
- `CatalogueScale`: canonical positive `1:N` identity;
- `CatalogueItem`: one identifiable collectible release or variant;
- `CatalogueAlias`: alternate spelling/name for one Catalogue item.

Names retain Unicode display spelling. Shared normalization uses NFC display cleanup, Unicode
whitespace collapse, then NFKC plus `casefold` for identity. It does not transliterate, strip
punctuation, merge Latin/Cyrillic lookalikes, or fuzzy-match.

The model supports both:

```text
DeAgostini -> Автолегенды СССР -> issue 1 -> Москвич-407 -> 1:43
```

and ordinary manufacturer catalogues:

```text
Наш Автопром -> article/SKU -> ГАЗ-21 Волга -> 1:43
```

Series, issue, article, brand, and scale are individually optional on a Catalogue item except that
every item has a Catalogue manufacturer and display name. A composite foreign key prevents an item
from naming a Series owned by another manufacturer. `(series_id, issue_number)` is unique only when
both values exist; article numbers are deliberately not globally or manufacturer-uniqued because
the evidence is not yet strong enough. Stable UUID is authoritative. There is no automotive
Prototype knowledge graph and no source/provenance table in P3.1.

## Physical-item linkage and privacy

Alembic `20260831_0014` adds nullable, indexed `collection_items.catalogue_item_id`. Existing rows
backfill to `NULL`; the migration performs no inference. Its foreign key uses `ON DELETE SET NULL`,
so Catalogue maintenance cannot delete a user's physical Item.

The owner-private `PUT /api/v1/items/{item_id}/catalogue-link` accepts one Catalogue UUID or `null`.
It uses the established authenticated unsafe-request/CSRF boundary, locks and scopes the Item by its
owner, rejects a missing Catalogue item, and audits only identifiers/action. A foreign Item remains
the ordinary non-disclosing 404. Personal name, manufacturer, model/article, prototype, Series,
scale, colour/shade, condition, Category, Characteristics, Tags, notes, histories, and photos are
unchanged.

Private Item DTOs add only `catalogue_item_id`. Collection lists therefore add no joins and no
Catalogue N+1 behavior. The Item detail page retrieves the one linked global reference when needed,
shows a compact summary, and supports unlinking. P3.1 intentionally has no final Catalogue browser
or link-search dialog.

## Read and write boundaries

Authenticated global read endpoints provide bounded deterministic pagination for Catalogue items,
manufacturers, Series, and scales, plus item detail. Simple item search covers name, article,
prototype model, and aliases; optional manufacturer/Series/scale filters remain small and indexed.
Catalogue DTOs contain reference metadata only—never owners, owner counts, prices, valuations,
notes, Tags, acquisition data, or personal photos.

There is no ordinary-user Catalogue write API. `CatalogueMutationService` is the controlled
transaction-composable service boundary used by tests and reserved for future reviewed ingestion or
admin tooling. The repository has no robust general admin-role product, so P3.1 does not invent one
or weaken shared data integrity for convenience.

## Import, search, and portable data

Tabular import remains completely independent of Catalogue and has no Catalogue mapping target.
Personal Collection search remains authoritative over personal fields and does not silently join or
substitute Catalogue values.

Portable export remains format `1.2`. Its generic `CollectionItems` row now contains the nullable
stable global ID. A `CatalogueReferences` table includes one small understandable snapshot for each
linked Catalogue item present in that export: display names, scale, issue/article, prototype, colour,
and release date. It exports neither normalized matching keys nor the whole global Catalogue. This
is the same safe additive-nullable evolution already used in portable `1.2`; direct restore remains
separately deferred, so no version bump is justified.

## Approved future ingestion targets

Wave 1 is documented but not imported:

1. Автолегенды СССР
2. Автомобиль на службе
3. Автолегенды СССР. Грузовики
4. Автолегенды. Новая эпоха
5. Автолегенды СССР. Лучшее
6. Наш Автопром

The first five exercise publication/issue structure; Наш Автопром exercises an ordinary
manufacturer catalogue. IST Models, ICV, SSM, Start Scale Models, and others remain demand-led
future candidates.

An unknown-manufacturer workflow is preserved: an imported `IST043` physical Item is created
unlinked today; a later Catalogue record can be proposed and explicitly linked without re-import or
personal data loss.

## Deliberate deferrals

P3.1 does not implement ingestion/staging, scrapers, source records, fuzzy/automatic matching,
suggestions, public Catalogue browsing, candidate submissions, community editing, merge tooling,
shared media, owner aggregates, social features, marketplace, or OpenSearch. Likely later matching
signals are exact manufacturer/article/scale and exact Series/issue at high confidence, with
aliases/name similarity requiring lower-confidence review. Approximate name similarity alone must
never auto-link.

P3.2a subsequently delivered the reviewed external Catalogue ingestion/staging foundation:

```text
external source -> raw source record -> normalized candidate -> validation/review -> Catalogue
```

Its source/provenance design remains separate from canonical Catalogue item fields. P3.2b is the
next package and owns the real source adapters and initial factual data.
