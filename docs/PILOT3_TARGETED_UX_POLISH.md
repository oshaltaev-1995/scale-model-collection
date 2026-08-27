# Pilot 3 — Targeted UX polish

> Historical implementation note: `PRODUCT_UX_SIMPLIFICATION.md` supersedes references to permanent Item Detail tabs while preserving Pilot 3's targeted mobile, drawer, empty-state and density improvements.

## Purpose and boundary

Pilot 3 corrects the remaining visible interaction and density issues found after the Pilot 2 app-wide review. It preserves the project-owned design system, authenticated shell, mobile drawer, Item Detail View/Edit model, domain rules, APIs, analytics calculations, media security, import/export behaviour, and RU/EN architecture.

This package does not start Phase 8 or add product scope.

## Mobile collection-state navigation

Collection, Duplicates, Former Items, Archive, and Recently Deleted remain one semantic tab list. At phone widths the list now has deliberate horizontal scrolling, scroll snapping, extra trailing space, a fading edge, and a subtle directional cue. The active tab remains visually explicit, and Left/Right/Home/End keyboard navigation selects, focuses, and reveals the destination.

The scroll is contained inside the state control. It does not create document-level horizontal overflow.

## No-photo placeholder

Collection list and gallery cards now use a quiet image-outline icon and the localised label `No photo` / `Нет фото`. The placeholder uses the same image area as real thumbnails, has an accessible image label, and is intentionally distinct from a failed image.

No decorative vehicle image or heavy asset was added.

## Wishlist density and progressive filters

At phone widths the permanent filter form is replaced by a touch-sized Filters disclosure. The collapsed state lets the first wanted item appear materially earlier while keeping Add wanted model and the active/fulfilled/dismissed state tabs visible.

Applied search, priority, and target-collection filters remain active when the panel closes. A numeric badge exposes the active-filter count, Clear filters resets only those filter controls, and changing Wishlist state does not reset unrelated filters. Desktop continues to open filters initially.

Wishlist card identity, priority, target collection, private maximum price, one primary conversion action, and overflow menu remain unchanged in meaning. Mobile spacing was tightened without adding permanent action rows.

## Mobile drawer

The mobile navigation drawer is now `min(84vw, 20rem)`, leaving substantially more of the dimmed current page visible on a Pixel 7 while remaining usable on narrower screens. The backdrop, close control, Escape handling, focus containment/restoration, Account, EN/RU, and Logout remain intact. Footer spacing and wrapping tolerate the longer Russian label.

## Analytics polish

The canonical report and all calculations are unchanged. Collection state now has a subtly differentiated summary surface, while detailed panels use lighter shadow weight. Disclosure summaries have full-row, touch-sized targets and a bordered directional control instead of a tiny isolated chevron.

The state grid remains auto-fitting on desktop and balanced for odd counts on mobile. Collection state stays visible; Acquisitions, Dispositions, Composition, Valuation, Categories, and Wishlist remain native accessible disclosure sections whose open state survives ordinary interaction.

## Item Detail and link polish

The Overview hero remains photo-first. Its desktop photo/summary proportions and gap were adjusted slightly to reduce unused identity-column space without adding fields or increasing density. Characteristics, History, and Photos retain the compact Pilot 2 context header. Back links and collection item links now use consistent underline weight, offset, hover colour, and focus treatment.

## Localisation and accessibility

New system strings cover the no-photo label, collection-state scroll hint, active-filter badge, and filter reset in EN and RU. User-entered data is never translated.

Focused regression coverage verifies:

- intentional mobile state-control overflow with no page overflow;
- arrow-key state navigation;
- accessible EN/RU no-photo placeholders;
- collapsed Wishlist filters, active-filter visibility, and persistence across state changes;
- drawer width, backdrop, Escape, and focus restoration;
- Analytics disclosure target size and interaction;
- existing Item Detail tab/action behaviour through the retained suites.

## Visual review

Headless Playwright used safe synthetic data and captured 1440×1000, 1920×1080, and the project Pixel 7 profile. No private reference-workbook values were used. The review confirmed:

- the collection-state control communicates horizontal continuation;
- no-photo cards look intentional rather than broken;
- collapsed Wishlist filters bring real content into the first phone viewport;
- the drawer reads as an overlay rather than a replacement page;
- Analytics hierarchy is stronger without making money aggressive;
- Item Detail retains the Pilot 1/2 photo-first quality and compact History header;
- none of the captured routes has document-level horizontal overflow.

Local, ignored screenshots are under `artifacts/ui-review/pilot3/`:

- `analytics-1440.png`
- `analytics-1920.png`
- `analytics-mobile.png`
- `collections-mobile.png`
- `collections-no-photo-mobile.png`
- `item-history-mobile.png`
- `item-overview-1440.png`
- `item-overview-1920.png`
- `mobile-navigation-open.png`
- `wishlist-mobile-filters-closed.png`
- `wishlist-mobile-filters-open.png`

## Deliberately deferred

- Phase 8 deployment and provider work;
- final brand, product name, commercial palette, and domain;
- cross-collection item movement and collection-scoped metadata transfer;
- new item fields, catalogue, AI, billing, marketplace, public collections, community, and native applications;
- any Analytics data-model or calculation change;
- broader visual redesign beyond the targeted Pilot 3 issues.
