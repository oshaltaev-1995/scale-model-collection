# Mila design: local implementation

The public root now presents Mila's homepage. Catalogue, manufacturer and series listings use
the supplied palette, self-hosted Russo One/IBM Plex Sans, responsive cards, pagination and
the existing search/filter operations. The authenticated `/home` dashboard remains accessible.
The model-detail layout awaits Mila's next design; it has not been replaced.

Support project remains the main homepage action. Favourites is the existing Wishlist with
new RU/EN wording: no new personal entity, identifier changes, or API migration. The new web
shell has one fixed theme. The canonical monochrome logo is copied unchanged from the approved
branding assets, without CSS inversion. The exact local hero source is copied unchanged.

## Catalogue and backend

- `GET /api/v1/catalogue/discovery` includes all public manufacturers, the three presentation
  groups and up to twelve approved illustrated models. Ranking uses distinct active users'
  non-terminal, non-deleted favourites only where their list is explicitly public. Deleted
  accounts and private lists do not contribute. No individual users, notes or counters are
  disclosed. Personal states remain scoped to the current viewer.
- The researched twelve-card selection fills missing places; it is editorial selection, not
  invented visitor popularity. The bounded read examines at most 100 ranked candidates plus
  the twelve editorial identities and skips unavailable/unapproved images.
- Logo migration 0081 adds independent `default/ru/en` histories with exact locale selection
  and default fallback. Prepared English logo uploads remain separate from this code change.
- Migration 0082 reuses `CatalogueVariant` and adds explicit child colour combinations with
  evidence and exact image-review fingerprints. The read endpoint is
  `/api/v1/catalogue/items/{id}/executions`. There is no importer, frontend execution selector,
  automatic base-card merge, personal-link rewrite, or production mutation.
- Generic merges explicitly refuse the new execution evidence until a reviewed transfer path
  exists. Operational/test schema pins and migration checks agree on 0082.

## Local review stand

- RU: `http://127.0.0.1:24300/ru/`; EN: `http://127.0.0.1:24300/en/`.
- The development-only bridge at loopback port 28100 reads the actual public production API
  anonymously. At verification: 4046 cards, 28 manufacturers, three groups and twelve curated
  models. No public metadata or images are fabricated for this stand.
- All production writes and private/account routes are blocked; credentials are not forwarded.
  Real catalogue images/logos use bounded in-memory caching and refreshed grants. First image
  and logo fetches after 61.4 seconds both succeeded. The stand cannot preview account changes
  or the new backend's actual ranking. Those backend paths are checked in isolated PostgreSQL.
- The frontend runs a static localized build without an Angular watcher. PID/log files are
  under ignored `work/mila-redesign-20261209/`; the bridge documentation records restart steps.

Chrome review is complete after the Owner returned control. The stand remains open on the
Russian homepage, with temporary viewport overrides reset. The original Figma file was read
through the authorized Chrome session; no Figma design edits were made.

## Responsive browser acceptance: first pass

Actual Chrome CSS viewports: **1440×1000**, **744×1024**, **402×874**. Homepage, Catalogue,
manufacturer and series were opened at each width (12 page/viewport checks). All had document
width equal to viewport width and no broken visible images. Cards use four/two/one columns;
the last three compact manufacturer cards are centered at desktop width.

Browser review corrected the following concrete defects:

- Catalogue titles/descriptions inherited an old two-column layout and were off-center.
- Compact manufacturer cards had the series-card dark background instead of the design's
  `#D3D6DA`; hierarchy labels and footer links were also aligned with the supplied design.
- The preview adapter sent `X-App-Locale`; production and Angular require `X-OMA-Locale`.
  Both directions now preserve the selected RU/EN language. Existing shared logos remain the
  fallback until separate English assets are uploaded through the localized-logo foundation.
- Local list pagination kept the viewer at the bottom of the next page. It now focuses and
  scrolls to the corresponding results heading after the new rows render, without overriding
  Back/Forward restoration.
- The app's route-focus timer overrode the page's search-field autofocus. Search also ran before
  the manufacturer overview finished loading. The app respects explicit in-page focus, the
  search waits for the layout above it, and the scroll coordinator respects the imperative
  search intent while retaining history restoration priority.

Functional checks passed: mobile menu/closing/Escape/focus return; Catalogue → manufacturer →
series; 15/15/1 manufacturer pages; 12-card series pages and the nine-card final page; Back
restoration; both homepage carousels at all widths; English/Russian switching on the same
page; real search for «Москвич» (137 results at verification). The repaired mobile search field
was focused and visibly within y=413.8–460.6 of the 874-pixel viewport after data finished loading.

Native JPEG screenshots and DOM measurements are in
`docs/renovation-2026/evidence/MILA-RESPONSIVE-20261209/`; the ignored work folder retains all
12 screenshots. `layout-checks.json` records page widths and rendered card geometry;
`catalogue-centered-rows-1440.json` records the compact layout’s four/four/four/three rows.

## Owner review: navigation, search and presentation corrections

This follow-up supersedes the first pass’s centered 15-card manufacturer pages and lower-page
search entry. Manufacturer pages now contain sixteen real entries (four full desktop rows),
with a regular four/two/one-column grid and a left-aligned remainder on the final page. The live
31-entry index therefore occupies two pages, 16/15; the test fixture also covers 16/16/3.

The header magnifier opens a top-aligned search dialog without changing route or scrolling down.
Submitting opens `/catalogue/search`, where the existing URL-backed search/filter operations,
collection intent and server pagination remain available. Clearing filters stays on that search
route. The manufacturer index itself contains no search form or “All models and search” button;
legacy filtered catalogue links and dedicated section routes remain supported. The dialog’s
final visual design is pending the Owner’s next mockup; this is a working minimal panel.

Navigation, language links, breadcrumbs and card-title hover states have no underline. Text
changes to red on hover; the lighter red `#F17B7F` keeps text contrast on dark navigation/card
surfaces, while `#A8393C` is used on light cards. Footer menus use Russo One; language controls
and ordinary credits retain IBM Plex Sans. Keyboard focus indicators remain visible.

The English system label for NAP is consistently “Nash Avtoprom (NAP)” in the index, homepage,
section heading and review picker; the Russian label is unchanged. No imported model names or
production records were rewritten. Collection-action dialogs now set their own semantic surface
and text colors together, preventing light card text from being inherited on a light dialog.

Chrome verified the new search panel at 1440/744/402 CSS pixels, with its input initially focused
and no horizontal overflow. The manufacturer index has sixteen cards and no lower search at all
three widths. A real “Москвич” search returned 137 matches and twelve cards on the first page;
clearing filters retained `/catalogue/search`. The desktop second manufacturer page has fifteen
real cards and a regular left-aligned last row. Native screenshots and DOM observations are
retained in `docs/renovation-2026/evidence/MILA-NAVIGATION-20261209/`.

English index and NAP heading both show “Nash Avtoprom (NAP)”. The anonymous favourites
dialog was opened in EN at desktop width and RU at 402 pixels: both use text `rgb(25,36,49)`
on surface `rgb(254,254,251)`, with no horizontal overflow. A stale local Russian service-worker
registration was refreshed; the application automatically restored its normal active registration.
The final fresh review tab is open at `http://localhost:24300/ru/catalogue`.

## Verification

- Frontend: 114 test files, **942 tests passed**; lint, formatting, i18n completeness and both
  production locale builds passed. Existing non-blocking stylesheet budget warnings remain;
  the homepage stylesheet is also 330 bytes above the advisory 4 kB threshold, below 8 kB error.
- Discovery plus existing Catalogue integration: **16 passed** in separate `smc_discovery_test`.
  Ranking, visibility, erasure, terminal/deleted state, own/anonymous projections, image
  eligibility and more than 100 manufacturers are checked with deterministic media providers.
- Locale/execution migrations and logo regression passed in isolated PostgreSQL. Execution,
  merge and publication safety regression: **24 passed**. Domain/normalization: **29 passed**;
  schema/legacy/execution selection: **39 passed**. These overlap and are not additive totals.
- Backend full mypy passed. Scoped Ruff/check/format and `git diff --check` passed.
- Development bridge: **9 security tests passed**, including write/path/credential boundaries.

## Separate Docker check

Removed ten stopped, reproducible old test containers, one unreferenced candidate image and
six specifically identified retired test volumes. About 1.2 GB of logical Docker data was
removed. This is not a claim about exact physical APFS free-space gain. Manual database/media
volumes, unclassified data and `Docker.raw` were retained. No broad prune was used.

## Separate Saratov first batch

All three supplied ZIPs passed safe extraction, CRC and their supplied file hashes. The image
archive already contains 212 PNGs, so generating another complete set would be redundant.
The first 22 masters were compared with actual downloaded source photos: 20 are accepted and
two remain on hold. One accepted master, A26, was corrected using the previous master and two
exact miniature photographs as actual imagegen inputs. Its yellow lettering and monochrome
red emblem were checked again against the photographs; output is opaque 1536×1024, full
silhouette 68.75% wide and 51.56% high, without clipping.

Hold: A34's fitted black roof is not confirmed by the available exact photos; A35 needs an
angle/right-hand-drive decision. The earlier DiP exception is not automatically applied to
Saratov. A further 190 supplied masters have not received this independent visual acceptance.
The original violet-A5 source hold is also not silently promoted to a generation instruction.

The accepted archive is in ignored local work:
`work/saratov-variants-20261209/OMA_SARATOV_BATCH01_20_ACCEPTED_2_HOLD_20261209.zip`.
SHA-256: `aeda11acef8409ac08c82fa4249f75eba3f71cce1e34d5fb1fc43c030e15b0b3`.
It contains twenty PNGs, manifests, reference/provenance records, contact sheet, holds and
checksums; ZIP CRC and internal hashes passed. Historical transformed reference-input hashes
that could not be reproduced were retained as uncertainty, not claimed as confirmed dispatch.
The one new correction has its actual input paths, roles, hashes and prompt recorded.

No deployment, production import, cover replacement or archive deletion was performed.
