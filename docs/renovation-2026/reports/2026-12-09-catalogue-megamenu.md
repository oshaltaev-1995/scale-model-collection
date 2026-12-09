# Catalogue mega menu and wide header search

The public Mila shell now has a catalogue disclosure next to its existing Catalogue link.
The link still opens the manufacturer index. Its chevron opens a wide panel on click or
keyboard activation; a fine mouse pointer can also preview it after a short hover delay.
Crossing from the trigger into the panel cancels delayed dismissal. Escape returns focus to
the trigger; keyboard exit, outside click, route navigation and page scroll close the panel.
The desktop panel remains non-modal, while mobile navigation and search retain modal focus.

## Navigation data and mobile hierarchy

The live menu contains 28 manufacturers plus the three public catalogue groups. It uses
ordinary manufacturer/series links and preserves NAP/Saratov section routes and DeAgostini’s
landing identity. The distinct historical presentation group is not added as another maker.
Published placeholder-marked manufacturers with real models remain available. A manufacturer
already represented by a group landing identity is not duplicated.

Only the selected scope loads its series. Public text metadata is cached in memory for five
minutes; successful responses and shared pending requests are reused, while errors and
cancelled requests remain retryable. Signed image/logo grants and account state are omitted.
No database, API contract, production record or personal identifier was changed.

The mobile drawer provides Catalogue → manufacturer → series, with explicit return controls.
Opening a level reveals its focused control, returning restores the exact maker chevron,
and closing/navigation restores body scrolling and the main trigger. All manufacturers and
All models remain available as shortcuts. Locale links update on every completed route change.

## Wide search

The small popover was replaced by a full-width navy search panel immediately below the measured
header edge, following the Owner’s Wera screenshots in Mila’s palette and typography. It has a
centered Russo One title, a cream pill-shaped input joined to a red submit button, clear-input
and Close controls, and a focus ring around the full search bar. The rest of the page is dimmed.
Desktop panel height is 400px; mobile is 300px, bounded by the available viewport with internal
scrolling. At very narrow widths the field and button stack. Search keeps the existing URL,
query limit, empty-query and navigation-failure behaviour.

## Verification

- Full frontend suite: **117 files / 963 tests passed**. Scoped checks cover cache lifetime,
  pagination, cancellation/retry, selection races, route identity, focus return, hover crossing,
  mobile scroll restoration, locale-link updates and search clearing/submission.
- Full lint and formatting checks, **4186 EN / 4186 RU** message completeness, and both localized
  production builds passed. Existing advisory stylesheet budgets remain non-blocking.
- Actual Chrome CSS viewports: **1440×1000**, **744×1024**, **402×874**. Ten recorded responsive
  observations have no horizontal overflow. Search starts exactly below the 105/90px header;
  its input receives focus. Desktop maker links use four columns, two on tablet and one on mobile.
- Browser checks include all 31 sections, DeAgostini’s ten series, Modimio’s three series,
  mobile navigation into Our Buses, returning to the exact maker control, Escape/hover dismissal,
  clear-input behaviour, and a real Moskvitch search returning 137 results. English navigation
  into Legendary Trucks of the USSR closed the menu and preserved the corresponding RU link.
- Local preview registrations were refreshed for the new RU/EN build. Both normal service-worker
  registrations were active after review. Temporary viewport overrides were removed.

Native screenshots, measurements and hashes are in
`docs/renovation-2026/evidence/MILA-MEGAMENU-20261209/`. The remaining review screenshots/logs are
in ignored `work/mila-redesign-20261209/visual-review/`.

The stand remains open at `http://localhost:24300/ru/`, displaying the catalogue menu and real
public catalogue data through the existing anonymous read-only bridge. No deployment, Figma
write, image generation, catalogue publication or Saratov expansion was performed.
