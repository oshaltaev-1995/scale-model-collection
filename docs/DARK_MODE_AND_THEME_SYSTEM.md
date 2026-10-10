# Dark Mode and Theme System

**Status:** COMMUNITY-6 implementation contract

OMA VERSTAS supports exactly three preferences: `system`, `light`, and `dark`. The effective theme
is always `light|dark`; it is applied through the single root contract `html[data-theme]`. There is
no backend preference, migration, authenticated request, or route-specific theme implementation.

## Runtime architecture

`ThemeService` owns preference validation, `localStorage` persistence under
`oma-verstas.theme`, live `prefers-color-scheme` observation, effective-theme state, the root DOM
attribute, native `color-scheme`, and `theme-color`. Missing, unreadable, or invalid storage falls
back to System. An explicit Light or Dark choice ignores later operating-system changes; System
continues to follow them. The preference intentionally survives logout on the same browser and
contains no personal data.

`public/theme-init.js` is a small self-hosted blocking script in the document head. Before Angular
or the body renders, it validates the same key, resolves System locally, and applies the root
theme, native colour scheme and browser theme colour. It performs no network request and contains
no dynamic inline code. The Angular service then becomes the reactive owner without changing the
startup decision.

The visible selector is a labelled native select, not an unexplained cycling icon. It is present in
the desktop shell, mobile drawer, public header, and Account appearance card. EN and RU use
`Appearance / Оформление`, `System / Как в системе`, `Light / Светлая`, and `Dark / Тёмная`.

## Token boundary

Raw `--ov-*` brand values describe stable artwork and palette ingredients. UI code consumes
semantic values:

| Category | Semantic tokens |
| --- | --- |
| Surfaces | `--surface-canvas`, `--surface-primary`, `--surface-subtle`, `--surface-raised`, `--surface-overlay` |
| Type | `--text-primary`, `--text-secondary`, `--text-muted`, `--text-inverse` |
| Edges | `--border-subtle`, `--border-strong`, `--focus`, `--focus-edge` |
| Controls | `--control-background`, `--control-hover`, `--control-active` |
| Brand | `--brand-primary`, `--brand-primary-hover`, `--brand-link`, `--brand-accent*` |
| Elevation | `--shadow-subtle`, `--shadow-raised` |
| State | `--success*`, `--warning*`, `--error*`, `--info*` |

Existing `--smc-*`, `--ov-border*`, and bounded workspace aliases resolve to this layer so the
change does not require a destructive stylesheet rename.

The light canvas is warm ivory with graphite text, forest actions and restrained rust accents. The
dark canvas is `#0c211d`, with progressively lighter petrol surfaces, warm `#f3efe5` primary text,
subdued green-grey supporting text, softened green identity actions and warm terracotta focus.
Native form controls, browser UI, selection, scrollbars, placeholders and autofill follow the
effective theme. Shadows are independently tuned rather than copied from the light palette.

## Accessibility and media rules

Core token pairs were checked independently of Axe. Representative contrast ratios are: light
primary text/canvas 13.62:1, light muted text/primary surface 6.19:1, light link/primary surface
9.91:1, light focus/raised surface 4.12:1, light strong border/raised surface 3.16:1; dark primary
text/canvas 14.62:1, dark muted text/primary surface 7.09:1, dark link/primary surface 8.44:1, dark
focus/primary surface 7.06:1, and dark strong border/control surface 3.35:1. State text uses
theme-specific surfaces rather than light pastel reuse; dark primary-button text is 4.85:1 and
dark error text/error surface is 11.84:1. Focus, semantic labels and status text do not rely on
colour alone.

Catalogue illustrations, approved prototype artwork, Collection photos and user uploads are never
inverted, recoloured, filtered, or swapped by theme. Their ivory paper background may remain a
deliberate light object within a dark editorial surface. Fixed light labels on imagery use a
dedicated media-label token rather than inheriting the surrounding theme.

## Surface and mobile rules

Canvas, cards, controls, tables, dialogs, popovers, error/empty/loading states and dense workspaces
all resolve through semantic tokens. The mobile header remains a dark brand anchor; the drawer,
account area, utilities, scrim and controls now form one coherent dark experience when selected.
Theme changes have no page-wide colour animation and preserve reduced-motion behavior.

Visual checks cover public/auth, shell, Account, Collection/Item, Catalogue, Community, Public
Profile, Messaging, Privacy and moderation representatives at a bounded 320/390/768/1440/1920
matrix. Screenshot evidence is runtime-only under ignored test output and is not a repository
baseline.

## Monochrome archive decision

The operator archive contained SVGs `1.svg` through `9.svg`, plus PNG previews and macOS metadata.
Checksums proved exact identity for 1 (primary monochrome dark), 4 (primary monochrome light), 8
(wordmark dark), and 9 (wordmark light). Files 2 and 3 are genuinely distinct complete dark brand
compositions and were accepted unchanged under semantic canonical names. Files 5, 6 and 7 are
boxed wordmark compositions; they are intentionally not added because the existing transparent
wordmarks on theme surfaces produce the required result without redundant hard-coded rectangles.
No PNG, archive, `.DS_Store`, or `__MACOSX` data is retained. No new runtime SVG was necessary.

Future onboarding may use the canonical light illustration in ivory contexts and an approved
inverse composition in petrol-dark contexts. Onboarding itself remains deferred.
