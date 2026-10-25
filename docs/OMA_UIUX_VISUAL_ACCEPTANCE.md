# OMA VERSTAS UI/UX Visual Acceptance

**Candidate branch:** `codex/uiux-correction-rc`  
**Evidence root:** `artifacts/uiux-correction-rc/after/`

## Before evidence

The owner supplied production screenshots on 2026-10-25 for Analytics, Catalogue manufacturer
views, the 158-item Collection grid, Home and item detail. They demonstrate the conflicting
Analytics metric treatment, dense filter overlay, inconsistent Collection/Catalogue media blocks,
missing authenticated footer and the absence of a fullscreen photo surface. The source files stay
outside Git because they contain live-account UI evidence; no user data was copied into fixtures.

## After evidence

| Surface | View / theme | Evidence | Result |
|---|---|---|---|
| Analytics | wide desktop / dark | `artifacts/uiux-correction-rc/after/analytics-desktop-dark.png` | Uniform responsive metric cards use the width without the former random transparent cells. |
| Collections | wide desktop / dark | `artifacts/uiux-correction-rc/after/collections-desktop-dark.png` | 4:3 non-cropping cards, progressive filters and stable content grid. |
| Authenticated footer | desktop / dark | `artifacts/uiux-correction-rc/after/authenticated-footer-desktop-dark.png` | Compact footer follows content and does not alter sticky sidebar geometry. |
| Photo viewer | desktop / light | `artifacts/uiux-correction-rc/after/photo-viewer-desktop-light.png` | Protected detail image, overlay controls, position and theme-independent contrast. |
| Guest Catalogue | mobile / dark | `artifacts/uiux-correction-rc/after/catalogue-mobile-dark.png` | Public content and explicit sign-in Wishlist action without overflow. |
| Public footer/navigation | 320 mobile / light | `artifacts/uiux-correction-rc/after/public-footer-mobile-light.png` | Menu exposes Catalogue/Apps and expressive footer remains readable. |

## Responsive and accessibility acceptance

- Required widths exercised by targeted browser checks: 1440, 900/820, 768, 390 and 320 px.
- RU and EN direct routes, light/dark preference and public/authenticated shells are covered.
- No document-level horizontal overflow was found in the corrected Catalogue/Collections paths.
- Public menu closes with Escape. Photo viewer supports Escape, Left/Right, Previous/Next, touch
  swipe, focus trap/return and background-scroll lock.
- Collection filter controls expose their visible text as actual accessible names. No redundant
  decorative labels were added merely to satisfy a selector.

## Acceptance boundaries

This is targeted release evidence, not a claim of exhaustive product-wide visual regression or
formal accessibility certification. The existing Audit 7 `PARTIAL` status is retained for
unexecuted areas. Social-card provider rendering and a new physical iPhone pass require the public
deployment/provider or device respectively and are recorded as NOT TESTED.
