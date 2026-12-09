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
