# Product UX Simplification — Collector-facing UI

## Outcome

This package simplifies established MVP workflows without changing lifecycle, holding-role, archive/delete, media, import or valuation semantics. The item page now behaves like a collector’s model record rather than a technical aggregate inspector, collection browsing prioritises model identity, and export choices distinguish an everyday spreadsheet from a complete portable backup.

## Item record

The permanent Overview / Characteristics / History / Photos navigation has been removed. Normal view now presents one coherent record:

1. photo-first gallery and identity;
2. acquisition, packaging and current valuation facts;
3. model and collector-specific facts;
4. description and visibly private notes;
5. disposition facts for former items;
6. optional collector events and valuation history.

Ordinary `owned + collection` items do not display redundant internal-state badges. Duplicate,
disposed, archived and deleted states remain explicit. Current Acquisition, Packaging, Valuation,
and Disposition facts remain directly visible. The collapsed Additional area also presents one
chronological owner timeline, in authoritative backend order, across Acquisition, PackagingRecord,
Valuation, Disposition, and CustomEvent. Current cards answer what is true now; the timeline explains
what happened over time without becoming a second source of truth. `CustomEvent` remains available
for restoration, repair, defect, provenance and similar collector history, but Add event is a
secondary contextual action.

Photo upload, reorder, primary selection, type and deletion are unchanged. They now open in a focus-managed management dialog (a bottom-sheet-like surface on phones) instead of replacing normal gallery viewing.

Colour is always presented as the collector’s original text plus a small swatch. A conservative allowlist maps common EN/RU colour names; unknown or specialist colour names receive a neutral swatch, never a misleading generated colour.

## Registration

Registration visibly asks only for email and password. The locale route supplies `preferred_locale`; the backend’s existing account default supplies preferred currency, which remains editable/visible in account settings. This removes two setup choices without weakening the stored account model.

## Collections

Gallery is the default browse mode. Table remains available. Browse metadata now prioritises name, colour, production date/period, manufacturer and model/article number. Scale and condition remain supported fields and filters but no longer dominate cards or the core table. “Newest” is labelled accurately as “Recently added”, and production date is an explicit generic sort.

Desktop and mobile row operations use overflow menus; moving an item to/from duplicates is no longer a permanent high-emphasis table column.

Collection Settings presents collection details first. Collection-scoped categories and custom-characteristic definitions are under **Advanced / Дополнительно**. An empty, non-default collection can be deleted after confirmation. Backend ownership checks reject the default collection and every collection containing any item, including former, archived or recoverable deleted items. No item cascade is exposed.

## Collector-order audit

The private reference workbook confirms that source row order and model/catalogue numbers can carry specialist meaning, but neither is a safe universal collector order:

- spreadsheet order is presentation state and was not persisted as canonical item data during import;
- model-number shapes are not guaranteed to be sortable across manufacturers, variants or collecting styles;
- category order is collection-scoped but does not define order among physical items;
- hardcoding a Saratov-specific parser would incorrectly universalise one collection.

A dedicated collector order is therefore deferred. The smallest safe future design requires an explicit collection-scoped item order (manual rank, importable only by deliberate mapping) plus owner-reviewed placement/reordering semantics. This package adds no hidden ordering field or manufacturer-specific rule.

## Export language

The existing background ZIP is now described as **Full backup / portable backup ZIP**. Its versioned manifest, structured canonical workbook and original accepted photos are unchanged.

A separate background **Human-readable XLSX** output is available for all collections or one collection. It uses the requested EN/RU export locale for sheets, headings and domain-state labels, one physical item per row, readable current/former/Wishlist sheets, title/header styling, frozen headers, filters, practical widths, wrapped notes, preserved historical date display text and explicit amount/currency columns. Internal UUIDs and photos are excluded from this workbook. Strings remain formula-safe.

## Reference use

The Volga hero reference supplies current structure, not its colour, navigation or permanent tabs. The three owner references in `docs/ui-reference/collector-cabinet/` are committed unchanged as future auth/mood/brand direction and do not trigger a rename or brand rollout.

## Accessibility, localisation and responsive behaviour

Context menus and photo management keep keyboard focus and Escape/return-focus behaviour. Model states remain textual, not colour-only. Long names, notes and imported text wrap within the record. The unified page stacks photo, identity, facts and actions at phone widths. New collection, export and item-record strings have complete EN/RU catalogue entries; user data is never translated.

## Visual review

The final isolated Playwright review uses synthetic records only. Captures are generated locally under `artifacts/ui-review/product-ux-simplification/` and remain untracked. The set covers the unified record with photos, without photos and in a sold state; gallery browsing; simplified collection settings; RU registration; the two export choices; 1440/1920 desktop widths; and Pixel 7 layouts.

The review confirmed that acquisition, seller, packaging and collector facts scan as one record; exceptional sold state remains explicit; photo management is discoverable without a Photos tab; the neutral no-photo treatment does not resemble a broken asset; settings hide schema tools behind Advanced; registration reaches its two required fields directly; and tested pages have no document-level horizontal overflow. The page intentionally remains information-rich when optional collector events, valuation history and many photos exist, but those regions follow the primary model record instead of acting as permanent technical navigation.

## Deliberately deferred

- persisted manual collector ordering and import mapping for it;
- cross-collection movement;
- catalogue relationships or manufacturer-specific ordering;
- final brand, logo, product name and commercial palette;
- public collections, AI, billing, marketplace or community features;
- any deployment/provider package from the platform roadmap.
