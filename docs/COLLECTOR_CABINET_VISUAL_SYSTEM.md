# Collector Cabinet — App-wide visual system

## Direction and boundary

Collector Cabinet gives the existing private collection application a coherent identity: **modern collector’s cabinet; museum warmth, archival precision**. It is a presentation system over the Product UX Simplification information architecture. The unified Item Detail, domain operations, privacy, security, EN/RU behaviour, import/export semantics and analytics calculations are unchanged.

The system should frame real model photography rather than compete with it. It avoids generic blue SaaS styling, ecommerce conventions, ornamental luxury, literal wood-panel UI and nostalgia/propaganda motifs.

## Palette and surfaces

Project-owned CSS tokens define the palette:

- bottle green #102B26 and deep green-black #17211E for navigation and primary controls;
- museum ivory #F3EFE5 for the workspace;
- paper #FAF8F2 and raised warm paper for cards, dialogs and forms;
- graphite/ink for text;
- walnut #65452F for restrained metadata and framing;
- brass #B58A45 with a warmer hover/focus variant for selection, thin markers and focus;
- functional red/green surfaces remain reserved for danger, error and success.

The sidebar is the darkest surface. The workspace is warm ivory, catalogue records use warm paper, and dialogs lift slightly without ornate frames. Brass and walnut remain accents: normal primary buttons are bottle green, ordinary cards do not receive gold borders, and input fields are not brown.

## Typography

Controls, forms, tables, navigation and analytics use the existing system-safe modern sans stack. A system serif stack is used selectively for authentication headings, collection/page titles and item/model titles. Serif is not applied to dense operational content.

## Navigation

The desktop sidebar uses bottle green, warm text, a thin brass active marker, subtle dividers and secondary account/language controls. The current Scale Model Collection name remains unchanged.

Mobile keeps the established compact header and accessible overlay drawer. The drawer uses warm paper, the same active marker vocabulary, the existing width, backdrop, Escape handling, focus containment and focus restoration.

## Authentication

Authentication now uses the approved split desktop composition:

- a clean collector display-case scene from the approved local reference on the left;
- a warm, restrained form surface on the right;
- one strong bottle-green primary action;
- existing account links and compact locale navigation.

The production asset is an unchanged copy of the approved cabinet mood image. It contains no embedded example form or copied candidate logo. On phones it becomes a short, carefully cropped banner so the form and primary action remain immediately reachable. Registration still asks only for email and password.

## Collector-facing pages

Home keeps its operational hierarchy while using warmer surfaces and restrained actions. Collections remains gallery-first: photos are the dominant colour, cards resemble catalogue exhibits, metadata stays compact, and table view remains an efficient tool.

The unified Item Detail remains one page with no permanent tabs. It keeps the Volga reference’s photo-first gallery and compact identity, now with a museum-catalogue title and grouped definition-list-like facts instead of a grid of unrelated SaaS widgets. Acquisition, packaging, valuation, notes and collector facts keep their approved semantics. Private notes use a warm private surface, not a warning colour. Photo management and lifecycle actions remain contextual and keyboard accessible.

Wishlist, Analytics, Import & Export, Account and Collection Settings use the same paper surfaces, bottle-green actions, brass selections, input system, menus and dialogs. Analytics remains light and legible; its data model, functional colours and currency separation are unchanged.

## Shared controls and interaction

Shared tokens cover surface, border, radius, shadow, spacing, typography, control height and focus. Primary controls are bottle green; secondary controls are warm paper with a restrained border; danger remains muted red. Inputs have warm light surfaces and brass/green focus. Menus and dialogs use raised warm paper with the established focus directive.

Hover lift is limited to browse cards and remains subtle. States retain text labels and are never communicated by colour alone.

## Accessibility and responsive behaviour

- Bottle green, ivory, graphite and brass combinations are used with readable text contrast.
- Visible focus remains a strong warm-gold outline.
- Existing semantic navigation, buttons/links, touch targets, dialog/drawer focus management and Escape behaviour are preserved.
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

## Deliberately deferred

- final commercial brand, product name, logo and domain;
- a bespoke webfont or larger font dependency;
- persisted collector ordering and cross-collection movement;
- Platform P2 and every later roadmap package;
- catalogue, profiles, social, marketplace, billing and AI work.
