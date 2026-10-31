# Collector Cabinet — App-wide visual system

> **Authority note (R6A, 2026-11-01):** this document preserves the historical rollout and its
> evidence. The current product name and identity are **OMA VERSTAS**. Its useful visual principles
> — museum warmth, archival precision, media first, restrained accents and operational clarity —
> remain inputs. Historical product-name references, route lists, brand wording and fixed
> compositions are not current requirements. The source-backed
> [R6 Shared Design & Accessibility Contract](renovation-2026/design/R6-shared-design-accessibility-contract.md)
> governs R6 presentation work together with current product/security/domain contracts and
> PRD-18. This note does not rewrite the historical screenshots or claim that later R6 corrections
> are already implemented.

## Direction and boundary

Collector Cabinet gives the existing private collection application a coherent identity: **modern collector’s cabinet; museum warmth, archival precision**. It is a presentation system over the Product UX Simplification information architecture. The unified Item Detail, domain operations, privacy, security, EN/RU behaviour, import/export semantics and analytics calculations are unchanged.

The system should frame real model photography rather than compete with it. It avoids generic blue SaaS styling, ecommerce conventions, ornamental luxury, literal wood-panel UI and nostalgia/propaganda motifs.

## Palette and surfaces

Project-owned CSS tokens define the palette:

- near-black green #17211E for navigation and #151D1A for primary controls;
- subdued green #293832/#40534B for rare hover and supporting accents;
- museum ivory #EFEDE5 for the workspace;
- paper #FAF9F5 and raised warm paper for cards, dialogs and forms;
- graphite/ink for text;
- walnut #65452F for restrained metadata and framing;
- brass #B58A45 with a warmer hover/focus variant for selection, thin markers and focus;
- functional red/green surfaces remain reserved for danger, error and success.

The sidebar is the darkest surface. The workspace is warm ivory, catalogue records use warm paper, and dialogs lift slightly without ornate frames. Brass and walnut remain accents: normal primary buttons are deep near-black, ordinary cards do not receive gold borders, and input fields are not brown.

## Typography

Controls, forms, tables, navigation, item/model identity and analytics use the existing system-safe modern sans stack. Literata Variable is self-hosted and used only for authentication headings, collection-level titles and the selected Home title. It is not applied to item names, gallery/table model names, navigation, buttons, settings, Wishlist, Analytics or dense operational content.

The font dependency is pinned to `@fontsource-variable/literata` 5.3.0 under OFL-1.1. Only the normal variable Latin and Cyrillic WOFF2 subsets are loaded (about 80 KiB uncompressed in total), with `font-display: swap`; no runtime CDN or third-party font request is required. PT Serif, Georgia and the platform serif stack remain progressively safer fallbacks.

## Navigation

The desktop sidebar uses near-black green, warm text, a thin brass active marker, subtle dividers and secondary account/language controls. The current Scale Model Collection name remains unchanged.

Mobile keeps the established compact header and accessible overlay drawer. The drawer uses warm paper, the same active marker vocabulary, the existing width, backdrop, Escape handling, focus containment and focus restoration.

## Authentication

Authentication now uses the approved split desktop composition:

- a clean collector display-case scene from the approved local reference on the left;
- a warm, restrained form surface on the right;
- one strong deep near-black primary action;
- existing account links and compact locale navigation.

The production asset is an unchanged copy of the approved cabinet mood image. It contains no embedded example form or copied candidate logo. The scene uses `object-fit: contain` against the near-black hero surface so the complete Volga, glass case and display plinth remain visible instead of being cropped to fill a tall panel. Desktop keeps an approximately 54/46 image/form split. On phones the same complete scene becomes a capped 24vh banner and its redundant product caption is hidden, so the form and primary action remain immediately reachable. Registration still asks only for email and password.

## Collector-facing pages

Home keeps its operational hierarchy while using warmer surfaces and restrained actions. Collections remains gallery-first: photos are the dominant colour, cards resemble catalogue exhibits, metadata stays compact, and table view remains an efficient tool.

The unified Item Detail remains one page with no permanent tabs. It keeps the Volga reference’s photo-first gallery and compact identity, with a strong modern sans item name and grouped definition-list-like facts instead of a grid of unrelated SaaS widgets. Acquisition, packaging, one compact current valuation, description and private notes form the main record. Specialist model fields and recorded custom characteristics use a collapsed Additional fields disclosure. Custom history is rendered only when present, and valuation correction/history remains available in a compact disclosure. Private notes use a warm private surface, not a warning colour. Photo management and lifecycle actions remain contextual and keyboard accessible.

Wishlist, Analytics, Import & Export, Account and Collection Settings use the same paper surfaces, deep primary actions, restrained selections, input system, menus and dialogs. Analytics remains light and legible; its data model, functional colours and currency separation are unchanged.

## Shared controls and interaction

Shared tokens cover surface, border, radius, shadow, spacing, typography, control height and focus. Primary controls are near-black; secondary controls are warm paper with a restrained border; danger remains muted red. Inputs have warm light surfaces. Keyboard focus uses the warm brass ring with a darker walnut outer edge so it remains distinct on both paper and bottle-green surfaces. Menus and dialogs use raised warm paper with the established focus directive.

Hover lift is limited to browse cards and remains subtle. States retain text labels and are never communicated by colour alone.

## Accessibility and responsive behaviour

- Near-black green, ivory, graphite and brass combinations are used with readable text contrast.
- Visible focus uses a strong warm-gold outline plus a dark walnut outer edge; the edge supplies at least 3:1 contrast on dominant light surfaces.
- Existing semantic navigation, buttons/links, touch targets, dialog/drawer focus management and Escape behaviour are preserved.
- Touch-oriented compact/icon actions use an approximately 44×44 CSS px hit area. Reduced-motion preference removes nonessential lifts, zooms and continuous spinner animation while retaining textual loading state.
- Mobile auth uses a compact banner; collection cards, the unified item record, Wishlist, Analytics, transfers and account settings stack without document-level horizontal overflow.
- EN and RU use the same layout and complete Angular message catalogues; user-entered data remains unchanged.

This is accessibility hardening and visual review, not a certification claim.

## Reference roles

- reference-item-hero-layout.png supplies photo-first Item Detail hierarchy and museum-label restraint, not its blue palette, fictional fields or old tabs.
- collector-cabinet/auth-layout-reference.jpeg supplies authentication composition.
- collector-cabinet/collector-cabinet-mood.jpeg supplies the production auth scene plus material and lighting mood.
- collector-cabinet/brand-direction-reference.jpeg remains reversible typographic/brand exploration only.

The reference word “Collector” and its logo are not adopted. The product is not renamed.

## Visual review

Isolated synthetic Playwright captures are generated locally under:

artifacts/ui-review/collector-cabinet/

The set covers authentication, Home, gallery/table collection browsing, unified item variants, Wishlist, Analytics, Import & Export, Account, Collection Settings and the mobile drawer at 1440×1000, 1920×1080 and Pixel 7 widths. Screenshots remain untracked.

## Correction pass

The post-rollout correction keeps the Collector Cabinet composition and interaction model while tightening its visual hierarchy:

- Literata replaces the previous generic system serif for display roles because its Cyrillic is calmer and more contemporary at the large sizes used by Russian authentication and item titles. RU headings use slightly lighter weights and more forgiving line-height than their Latin equivalents.
- Serif use is narrower. Operational page titles, navigation, settings, Analytics, Wishlist, controls and metadata remain sans-serif so the product reads as a modern application rather than an editorial theme.
- The sidebar and primary controls move from conspicuous bottle green to near-black green. Mid-green is reserved for low-frequency hover and real item-colour cues; brass is reserved for focus, active markers and selected media.
- The authentication split remains unchanged, while its active CTA has stronger dark authority. The compact mobile header keeps the EN/RU switch on one line, and the banner/form composition remains usable with long Russian copy.
- Item information beneath the hero uses dividers and typographic grouping inside the existing record sections instead of nesting every description/history block in another box. Private notes keep their distinct warm treatment.
- Gallery cards retain warm paper and allow real photographs to provide colour. Analytics uses neutral paper, graphite figures and subdued bars rather than competing green and gold surfaces.

The correction was reviewed with synthetic EN/RU data at desktop 1440×1000, desktop 1920×1080 and Pixel 7 dimensions. The local review set is stored under:

artifacts/ui-review/collector-cabinet-correction/

It includes RU login and registration, collection gallery, photo-rich item, Wishlist, Analytics, Account and open mobile navigation, plus the corresponding required English authentication view. The captures remain ignored by Git.

## Final targeted cleanup

The final cleanup corrects the remaining hierarchy issues without changing the established navigation, domain behaviour or unified record:

- `auth-layout-reference.jpeg` is treated strictly as a composition reference. Its embedded cabinet artwork, example logo and form are never used as production assets. `collector-cabinet-mood.jpeg` remains the sole auth hero source, with containment rather than destructive cover cropping.
- Literata is restricted to the approved display roles. Item identity and gallery model names now use the modern UI sans stack.
- Gallery cards retain full semantic link text while visually clamping model names to two lines. Permanent heavy underlines are removed; underline returns on hover, with the existing visible focus ring for keyboard users. Metadata follows photo, name, colour/date, then manufacturer/model number.
- The item hero removes internal record jargon. The lower record begins directly with meaningful facts, reveals descriptions and private notes only when present, and moves specialist model fields/custom characteristics into one secondary disclosure.
- The current valuation stays in the main facts. Its correction and historical records remain available without presenting a second permanent accounting-style panel. Custom event history is omitted when empty.
- The warmer canvas is one luminance step darker than paper surfaces, improving workspace/card separation without bright white cards or stronger borders.

Final synthetic visual-review captures are generated locally under:

artifacts/ui-review/collector-cabinet-final-cleanup/

They cover RU/EN authentication, short and long item identities, photo/no-photo records, gallery, Analytics and mobile navigation at 1440×1000, 1920×1080 and Pixel 7 dimensions. They remain ignored by Git.

## UI-freeze hotfix

The final hotfix establishes Collector Cabinet as the frozen collector-facing baseline:

- On desktop the unchanged `collector-cabinet-mood.jpeg` hero uses a left-anchored cover crop that removes the non-essential dark wall while keeping the complete Volga and display case recognizable. Below 58rem the auth layout stacks into an editorial banner; phones cap that banner at 18vh so the form appears promptly without stretching the scene.
- Narrow authenticated and anonymous headers use the localized short identity **Collection / Коллекция**. Desktop continues to show the full working product name; this is responsive presentation, not a rename.
- Gallery model links retain their complete semantic text and title while their visible label is fixed to two sans-serif lines. Photos remain the dominant card element.
- Advanced model fields, recorded custom characteristics, custom events and valuation history share one collapsed **Additional / Дополнительно** disclosure. It is omitted when no secondary information exists. Acquisition, packaging, category, article and compact current valuation remain in the primary record.

The final isolated review set is stored locally under:

artifacts/ui-review/collector-cabinet-ui-freeze/

It covers RU/EN authentication, gallery, Item Detail with and without secondary information, the open mobile drawer, 1440×1000, 1920×1080, Pixel 7 and an 820px tablet check. Screenshots remain ignored by Git. Future broad visual changes require real user evidence or new roadmap functionality; this freeze does not prevent focused usability or accessibility fixes.

## Deliberately deferred

- final commercial brand, product name, logo and domain;
- additional display type styles, italic display treatment or a larger font payload;
- persisted collector ordering and cross-collection movement;
- Platform P2 and every later roadmap package;
- catalogue, profiles, social, marketplace, billing and AI work.
