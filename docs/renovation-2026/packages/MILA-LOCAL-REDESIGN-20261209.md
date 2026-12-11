# Mila design: local implementation, 9 December 2026

## Approved slice

Implement the supplied Figma homepage and catalogue/manufacturer/series listings in RU/EN,
including desktop, tablet and mobile. Keep Support project as the main homepage action.
Keep the existing authenticated dashboard and catalogue detail functionality. The detailed
model-page design is pending; its layout is outside this slice. No production deployment.

Favourites is the existing Wishlist entity with new interface wording: identifiers, API,
personal records and lifecycle remain intact. One web theme follows the supplied palette.
Self-host Russo One and IBM Plex Sans; do not introduce runtime font-CDN requests.

## Homepage selection

The manufacturer carousel includes every publicly navigable manufacturer and presentation
group. Popular models ranks distinct users' active, non-deleted catalogue-linked favourites
only when their Wishlist visibility is explicitly public. Private lists remain private;
fulfilled/dismissed entries and disabled users do not contribute. Counts and individual
users are not exposed. Ties use the documented editorial order, then UUID. Up to twelve
approved illustrated public models are shown. Initially, the researched twelve-card
editorial selection fills missing positions; it is not represented as measured popularity.
Observed prototype recurrence in the catalogue informed this editorial selection, not
claims about visitor activity. The current Saratov Niva is blue and RAF is orange/white;
neither is labelled as the requested yellow/Olympic execution before that binding exists.

## Backend foundations

Locale-scoped taxonomy logos select RU/EN with a legacy default fallback. Existing defaults
retain identity and replay compatibility. Add only the reviewed execution/colour schema,
provenance and read/service foundation: no Saratov import, base-card merges, personal-link
migration or frontend execution selector. Preserve existing base UUIDs and covers.

## Verification and viewing

Use isolated test PostgreSQL/storage; never reset the manual development database or media.
Check API eligibility, ranking, locale isolation, migration round trips, responsive rendering,
navigation, retry behaviour, both locale builds and translations. Leave a localhost preview
open with real public catalogue data. Its development read-through adapter must block all
production writes, strip credentials and constrain remote API/media destinations.

Docker cleanup is a separate check, documented in `work/mila-redesign-20261209/`.
Saratov illustration intake is separate: verify existing 212 masters, start with batch 1's
22, preserve HOLDs and reference uncertainty, and generate only confirmed defects/gaps.

## Design and font sources

- [Figma design](https://www.figma.com/design/cgS6fD0GW6z9ld7Rc9auFH/OMA-VERSTAS).
- [Russo One](https://fontsource.org/fonts/russo-one), OFL-1.1, Fontsource 5.3.1.
- [IBM Plex Sans](https://fontsource.org/fonts/ibm-plex-sans), OFL-1.1, Fontsource 5.3.1.

The local 2050×1292 hero source is the exact supplied 7 December screenshot, copied without
pixel edits. Browser extraction of its embedded Figma thumbnail was unavailable; the local
source avoided that limitation. Figma is read through the authorized Chrome session because
the connected Figma-tool account lacks access to Mila's file.

## Owner-approved navigation follow-up

Implement the store-style catalogue mega menu and the wide search disclosure beneath the
existing Mila header, using the Owner’s supplied Wera screenshots as the behaviour/scale
reference. Keep the existing Mila palette, fonts, cards and main-page composition.

Catalogue navigation uses real manufacturers and public manufacturer groups, with lazy series
loading only for the selected scope, normal links, explicit click/keyboard opening and mouse
hover support. Preserve the dedicated NAP/Saratov routes and DeAgostini landing identity.
The mobile drawer exposes the same manufacturer/series hierarchy. Search remains a separate
header action and routes to the existing search page. Retain RU/EN, reduced-motion support,
keyboard dismissal, focus return, error/retry states and bounded in-memory public text caches.
No backend/schema change, production mutation/deployment, Figma edit or Saratov expansion.

## Owner-approved model information follow-up, 10 December

Implement Mila's `MODEL INFORMATION - 1440` frame (`104:1496`) as the public model detail
page. Retain the existing one-line Catalogue/manufacturer/series breadcrumbs, real collection
and Favourites actions, public provenance, image attribution, and permission-gated controls.
Do not expose the new Saratov execution/colour features. Refresh only the local RU/EN stand.
Round the existing browser favicon's outer corners without changing its artwork or palette.

The Figma connector still resolves to Oleg's account after the Owner added Mila's account;
the file access check failed. The authorized Chrome Figma session supplies the visible design
and property-panel measurements instead. No Figma content or sharing settings are changed.
The sample description is placeholder text and has no corresponding public item field: omit
it rather than inventing model descriptions. Keep the model title as the semantic page H1,
and show its series or manufacturer as the larger contextual heading.

The approved desktop geometry is a warm series heading, a navy model block with a
620×343 contained image and 25px column gap, followed by a warm 1260px information panel
with 50px inner padding. Reuse the established palette and self-hosted fonts. Tablet/mobile
layouts adapt these same elements; the file's supplied smaller frames describe the homepage.

## Owner-approved interface polish, 10 December

Use the footer's Russo One face for the header's Home/Catalogue links. Replace the native
search-disclosure triangle with a chevron matching the pagination controls. Both homepage
carousels wrap from their initial position to the end when Previous is clicked, and from the
end to the beginning on Next; retain reduced-motion behaviour and ordinary intermediate steps.

Expand the twelve-card editorial fallback by ten already illustrated, published references
from the Chaika, Volga, Moskvich and Zhiguli families. The resulting maximum is twenty-two,
superseding the twelve-card limit above. Retain the public-Favourites eligibility/privacy
rules and distinguish editorial fallback from measured activity. Do not generate or publish
new catalogue images or change catalogue identities for this selection.

Manufacturer, series and public presentation-section breadcrumbs share their navy hero
background and cream text. The model detail's warm background/dark breadcrumb design remains.
Remove the technical provenance section and its request from public model details; backend
evidence, authenticated APIs and administrative workflows remain intact. Enable an accessible
full-viewport image viewer with Close/Escape, focus return and scroll restoration, reusing
the existing detail image and required public attribution. This follow-up updates the local
RU/EN stand and the educational UI snapshot, with no production deployment or Saratov expansion.

## Owner-corrected continuous carousels, 11 December

Replace the boundary-to-boundary scrolling described on 10 December with a continuous
one-card step in either direction. The initial visible first logical card sits within a
buffered, circular presentation; Previous reveals the preceding card by moving left,
without a smooth trip through the rest of the list. Rebalance offscreen entries without
changing the visible content or duplicating interactive cards. Preserve stable card
instances, image state, Favourites/collection actions, touch scrolling, reduced motion,
responsive sizing and RU/EN. Apply this to both manufacturers and popular models, refresh
the local stand and educational snapshot, and retain the established Mila commit attribution.
