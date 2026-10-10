# OMA VERSTAS — Brand Direction

## Brand

**OMA VERSTAS**

OMA VERSTAS is a modern digital platform for scale-model collectors, with a strong visual connection to custom automotive and garage culture.

The product should feel premium, confident, mature and visually distinctive without becoming heavy, museum-like or nostalgic for its own sake.

## Visual direction

The product combines two layers:

### Product UI

The application interface should remain:

- calm in both its warm light and deep petrol-dark environments;
- modern;
- spacious;
- functional;
- easy to navigate;
- visually calm.

The UI should use clear hierarchy, restrained semantic colour, consistent components and generous spacing.

The interface itself should not imitate a retro website, old forum, museum catalogue or garage workshop.

### Brand layer

Brand character comes from:

- custom automotive graphics;
- classic-car imagery;
- strong typography;
- restrained custom/garage-culture references;
- distinctive illustrations and brand marks.

Custom graphics should give the product personality without dominating functional screens.

## Tone

OMA VERSTAS should feel:

- premium;
- stylish;
- confident;
- custom;
- automotive;
- mature;
- enthusiast-driven.

It should not feel:

- museum-like;
- dusty;
- like an old automotive forum;
- like a generic SaaS template;
- excessively nostalgic;
- artificially distressed or aged.

## Core palette

Primary brand colours:

- deep forest / petrol green;
- warm ivory / off-white;
- muted terracotta / rust.

The light theme uses the warm ivory/off-white environment as its canvas. The dark theme uses deep
graphite-petrol surfaces with warm off-white text. Forest and terracotta remain identity accents in
both themes; their accessible semantic values may differ by theme without changing the raw brand
palette.

### First-class theme expressions

The light theme is warm, editorial and spacious. Ivory canvas, light paper surfaces and graphite
type remain the default brand expression when the device has no dark preference.

The dark theme is equally canonical: a quiet petrol-black canvas, subtly lifted green-graphite
surfaces, warm text and restrained terracotta detail. It must not look mechanically inverted,
neon, glassy or like a generic developer theme. See
[`DARK_MODE_AND_THEME_SYSTEM.md`](../DARK_MODE_AND_THEME_SYSTEM.md) for the runtime contract.

## Approved canonical assets

### Primary logo

`assets/logos/oma-verstas-primary.svg`

Main OMA VERSTAS logo master without tagline.

Source: approved asset **5.svg**.

### Primary logo with automotive tagline

`assets/logos/oma-verstas-primary-with-tagline.svg`

Alternative primary lockup including the SCALE MODEL CARS tagline.

Source: approved asset **2.svg**.

This version is secondary to the tagline-free primary logo and should not restrict the future platform identity to automobiles.

### Expressive / secondary logo

`assets/logos/oma-verstas-secondary-expressive.svg`

More expressive automotive brand lockup for selected brand contexts.

Source: approved asset **1.svg**.

### Monochrome primary logos

`assets/logos/oma-verstas-primary-monochrome-dark.svg` is the full monochrome primary logo for light backgrounds.

`assets/logos/oma-verstas-primary-monochrome-light.svg` is the full monochrome primary logo for dark backgrounds.

Use these complete logo compositions selectively in brand-led contexts. They are not default application-shell marks.

### Monochrome wordmarks

`assets/logos/oma-verstas-wordmark-dark.svg` is the compact wordmark for light public headers and other light surfaces.

`assets/logos/oma-verstas-wordmark-light.svg` is the compact wordmark for dark navigation and shell surfaces.

Wordmarks provide restrained product identification where the full logo would be visually heavy or too tall.

### Primary light illustration

`assets/illustrations/oma-verstas-illustration-primary-light.svg`

Primary brand illustration direction for light/ivory environments, onboarding, welcome and selected landing/brand areas.

Source: approved asset **3.svg**.

### Secondary dark illustration

`assets/illustrations/oma-verstas-illustration-secondary-dark.svg`

Secondary darker brand illustration for auth, promotional and occasional dark-brand contexts.

Source: approved asset **4.svg**.

### App icon / favicon master

`assets/icon/oma-verstas-app-icon-master.svg`

Canonical vector master for the approved OMA VERSTAS app icon / favicon.

Runtime PNG/ICO derivatives remain in the frontend public assets and are separate from this source master.

### Dark brand compositions

`assets/compositions/oma-verstas-dark-brand-composition-accent.svg` is the complete dark-green,
warm-light and terracotta composition for occasional brand-led dark surfaces.

`assets/compositions/oma-verstas-dark-brand-composition-muted.svg` is the quieter dark-green and
muted-light composition for restrained editorial use.

Both are unmodified canonical source artwork. They prepare auth, welcome and future onboarding
work but are not copied into the runtime until a concrete surface uses the complete composition.

## Asset policy

The SVG files under `docs/branding/assets/` are canonical source assets.

They are the source of truth. Copy only a canonical variant that the running product actually uses into runtime assets; do not duplicate the complete asset set in the frontend.

Do not automatically regenerate, trace, simplify, restyle or optimize their artwork.

Raster runtime derivatives should be produced from canonical masters only when required by the application or platform.

Do not add duplicate PNG exports to the canonical source-assets directory unless there is a specific product need.

A hard-coded rectangular wordmark variant is not needed when a transparent canonical wordmark on
a semantic theme surface produces the same result. Runtime brand marks must select the approved
dark-on-light or light-on-dark file directly; CSS inversion and recolouring are prohibited.

## UI principle

**The interface solves tasks. The brand graphics provide character.**

OMA VERSTAS should combine the clarity and lightness of a modern digital product with a distinctive custom automotive identity.
