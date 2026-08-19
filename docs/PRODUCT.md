# Scale Model Collection — Product Definition

**Status:** Draft v1  
**Implementation status:** Not started  
**Primary market:** Russia / CIS  
**Languages:** Russian + English from day one

## 1. Product Summary

`Scale Model Collection` is a web application for collectors of scale models of transport: cars, trucks, buses, motorcycles, trains, trams and similar models in any scale.

The application helps a collector digitize a personal collection at the level of the **individual physical item**, not merely tick items in a fixed catalogue. Each item can have its own photos, characteristics, provenance, packaging, acquisition history, valuation history, notes and lifecycle.

Primary promise:

> **Digitize your collection.**

Core product principle:

> **The application adapts to the collector's collection; the collector should not have to adapt the collection to a rigid catalogue.**

## 2. Target Users

Initial users are collectors of scale transport models, primarily in Russia and the CIS, including Russian-speaking collectors living abroad.

Typical profiles include:

- specialist collector focused on one manufacturer, factory or production period;
- collector of limited or small-series models;
- collector of magazine series;
- mixed collector with models from many manufacturers and eras;
- collector currently using Excel, Google Sheets, notes, folders of photos or paper catalogues.

The product must support both simple collections and deep specialist collections where visually similar items differ by mould, base, wheels, interior, markings or other collector-relevant details.

## 3. Problem

Existing workflows often fall into two extremes:

1. rigid catalogue/tracker applications with few fixed fields;
2. fully custom spreadsheets with flexibility but weak photo management, history, mobile use, workflow integrity and long-term maintainability.

For many collectors, acquisition is a lifecycle:

```text
want -> find -> buy/exchange/receive -> document -> photograph -> describe
     -> add packaging/components -> revalue -> restore/repair -> keep/sell/exchange
```

The product should preserve this lifecycle.

## 4. Value Proposition

- one structured home for the collection;
- individual card for every physical item;
- up to 10 photos per item in MVP;
- standard + custom characteristics;
- acquisition and seller/source history;
- packaging information;
- valuation history;
- sale/exchange history;
- wishlist;
- gallery and spreadsheet-like table views;
- search and filters;
- Excel import;
- user-owned export;
- responsive desktop/mobile use;
- private-by-default storage;
- RU + EN interface.

## 5. What the Product Is Not

MVP is not:

- a marketplace;
- a social network;
- a chat;
- a universal catalogue of every scale model;
- an auction-price aggregator;
- an AI-first product;
- a native iOS/Android app;
- a general collectible platform for unrelated categories.

## 6. Core Product Concepts

### Collection
User-owned collection.

### Collection Item
One physical collectible owned or historically owned by the user. This is the central object.

### Characteristics
Standard and user-defined data describing the item.

### Acquisition
How the item entered the collection.

### Packaging
Information about box/packaging, including separate acquisition where relevant.

### Valuation
Historical value estimate.

### Event
Meaningful point in item lifecycle.

### Wishlist Item
Desired item not yet owned.

### Future Catalogue Release
Shared record describing a specific commercial scale-model release. Personal items may optionally reference it, but never depend on it.

## 7. Product Principles

1. **Physical item first.** Similar/identical owned items remain independent.
2. **Catalogue optional.** Missing global catalogue record never blocks collection management.
3. **Flexible, not chaotic.** Common schema + custom characteristics.
4. **History is valuable.** Do not overwrite history that should be preserved.
5. **Privacy by default.** Photos, financial data, seller info and notes stay private unless explicitly shared.
6. **User data is portable.** Import/export are first-class.
7. **Mobile access matters.** MVP must work meaningfully from a phone.
8. **AI assists; collector decides.** Future AI suggestions require user confirmation for authoritative fields.

## 8. Initial User Journeys

### Start from Excel

```text
Register -> Create collection -> Upload Excel -> Map columns -> Preview -> Import -> Review
```

### Add a newly acquired model

```text
Open app on phone -> Add item -> Identity -> Acquisition -> Photos -> Optional details -> Save
```

### Record valuation

```text
Open item -> Add valuation -> Amount/date/source -> Save -> Old valuations remain
```

### Sell item

```text
Open item -> Mark as sold -> Sale details -> Confirm -> Leaves active-owned view -> History remains
```

### Wishlist to collection

```text
Create wishlist item -> Later acquire -> Convert to CollectionItem -> Record acquisition
```

## 9. Collection Item UX Direction

Preferred high-level layout:

- left app navigation on desktop;
- large main photo with thumbnails;
- compact identity/summary block;
- status and meaningful actions;
- tabs: Overview / Characteristics / History / Photos / Notes;
- compact cards for collector-relevant data;
- large description/notes area.

Candidate overview fields:

- production date/period;
- acquisition date;
- seller/source;
- acquisition price;
- current valuation;
- category;
- article number;
- historical retail price;
- packaging.

Avoid fields such as physical length/weight simply because they are technically possible.

## 10. Languages and Market

The product is RU-first, not RU-only.

Requirements:

- Russian and English from first implementation;
- stable machine codes in API/database;
- no hardcoded Russian business states;
- user-entered text stored as entered;
- per-user preferred locale;
- per-user preferred currency;
- actual transaction currency remains attached to transaction.

Preferred commercial TLD: `.com`. Final brand/domain TBD.

## 11. Mobile Strategy

MVP requires responsive web for:

- search;
- checking whether an item is already owned;
- item details;
- camera/library photo upload;
- quick edit;
- acquisition;
- valuation;
- sale;
- wishlist.

Post-MVP: PWA installability, limited offline cache, deferred sync, optional local-only media mode.

## 12. Future Catalogue Role

Future catalogue should accelerate collection management, not gate it.

```text
Vehicle Prototype -> Catalogue Release -> Wishlist -> Acquired -> Personal Collection Item
```

Automatic external-source parsing is not MVP.

## 13. Future AI Role

Potential AI:

- model/manufacturer suggestion from photos;
- OCR article numbers and markings;
- photo classification;
- colour suggestion;
- structured extraction from packaging/base;
- similar-item search;
- description draft;
- catalogue-release draft extraction.

AI output is always a suggestion until user confirmation.

## 14. Commercial Hypothesis

Potential freemium model later:

- useful free tier;
- paid tier for larger collection/storage, advanced analytics/exports and AI.

Exact pricing/limits are not fixed before validation. Billing is not MVP.

## 15. Product Validation

Important validation questions:

- Can a new collector understand the item model?
- Can a specialist record meaningful details without fighting the schema?
- Is adding/updating items better than a spreadsheet?
- Does Excel import remove migration friction?
- Is mobile access useful during real collecting activity?
- Do users trust private cloud photo storage?
- Do users return after acquisitions, valuations and sales?
- Which features would they actually pay for?

## 16. Product Non-Negotiables

1. Personal items work without a global catalogue.
2. User A can never access User B's private data.
3. Important history is preserved.
4. Photos are private by default.
5. Users can export their own data.
6. RU and EN are architectural requirements.
7. Mobile web is part of MVP quality.
8. AI never silently overwrites authoritative collection data.
9. Important UI actions map to real domain operations.
10. Product remains focused on scale transport models until validated.
