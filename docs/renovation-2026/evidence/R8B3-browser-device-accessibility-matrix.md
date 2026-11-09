# R8B3 browser, device, zoom and accessibility matrix

Application under test: frozen RC1 `081f41ea33e1694366652384b61279c0e219fff6`.

## Browser engines and responsive layouts

| Environment                 | Actual level                                                      | Critical subset                                                                              | Result / evidence                                                                     |
| --------------------------- | ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Chromium `151.0.7922.34`    | Playwright browser engine, headless; 1440 plus R8B3 390/320 views | maker → Series → Back, Support, Account dialog keyboard/focus, participant shell             | PASS; `cross-browser-accessibility.json`, `route-action-matrix.json`                  |
| Firefox `153.0`             | Playwright browser engine, headless; 768                          | same public navigation, Support layout and authenticated Account dialog/focus                | PASS; `cross-browser-accessibility.json`                                              |
| WebKit `26.5`               | Playwright WebKit engine, headless; 390                           | same public navigation, Support mobile layout and authenticated Account dialog/focus         | PASS; `cross-browser-accessibility.json`, `11-support-webkit-390.png`                 |
| Chromium 320/390            | browser viewport, not a physical device                           | public/participant/Owner mobile shell, drawer, Notifications, Logo form/final CTA, workspace | PASS; route runner and originals `02`, `04`, `05`, `07`, `07b`, `10`                  |
| Chromium 1440 / Firefox 768 | browser viewport                                                  | public navigation, Owner Admin/Media/Duplicates and Support                                  | PASS; route/cross-browser results and originals                                       |
| Safari desktop              | Native Safari application                                         | —                                                                                            | **NOT TESTED**; Playwright WebKit is not labelled Safari                              |
| iPhone/iOS Safari           | Physical device or simulator                                      | —                                                                                            | **NOT TESTED**                                                                        |
| Android Chrome              | Physical device or emulator                                       | —                                                                                            | **NOT TESTED**                                                                        |
| packaged native application | Native build/device session                                       | —                                                                                            | **NOT TESTED**; optimized native build is inherited build evidence, not a device test |

## Actual browser zoom and text scaling

The zoom source was the settled frozen-RC1 Support DOM and its same-origin styles/assets, exported
as `support-rendered-zoom-snapshot.html`. Images were embedded as data URLs. The isolated headed
Chrome for Testing window was operated through its native macOS accessibility zoom control; CDP
was used only after each settled UI value to read layout metrics and capture the page. This is not
a viewport substitution or DevTools device emulation.

| Native UI value | DPR | CSS viewport | Root scroll width / horizontal range | Result                                              |
| --------------: | --: | -----------: | -----------------------------------: | --------------------------------------------------- |
|            100% |   2 |   1440 × 672 |                             1440 / 0 | control                                             |
|            200% |   4 |    720 × 336 |                              720 / 0 | PASS, no loss or horizontal scroll                  |
|            400% |   8 |    360 × 168 |                              360 / 0 | PASS reflow; mobile header, vertical scrolling only |

Evidence: `browser-zoom-manual.json`, screenshots `12-support-chrome-real-zoom-{100,200,400}.png`,
snapshot hash log `104`, final summary log `105`.

Separate text-only enlargement is **NOT TESTED**. Chrome for Testing has whole-page zoom but no
independent text-only mode in the tested control. It would be inaccurate to relabel browser zoom or
CSS viewport emulation as text-only enlargement.

## Keyboard and automated accessibility

| Check                           | Actual method                                                                          | Result                                                                        |
| ------------------------------- | -------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| menu/drawer                     | Tab/Enter/Escape in Chromium at 320; focus and closed-drawer state asserted            | PASS                                                                          |
| invalid form                    | real Login/Register DOM; malformed email; disabled submit and native validity          | PASS                                                                          |
| dialog                          | Enter/Escape and opener focus restoration in Chromium, Firefox and WebKit              | PASS                                                                          |
| photo controls                  | exact personal-photo/viewer/delete journeys                                            | INHERITED PASS from independently accepted R8B1.1                             |
| Owner action                    | local synthetic file selection, comparison and fully reachable mobile Logo final CTA   | PASS; no mutation submitted                                                   |
| focus visibility/ownership      | active element assertions for drawer/dialog/onboarding; R6/R8 inherited focus evidence | PASS for tested controls                                                      |
| names/states/landmarks/contrast | axe-core `4.13.0` on public maker, Support and Account in all three engines            | 9/9 scans: zero critical/serious violations; in fact zero reported violations |
| announced result                | forgot-password neutral status and notification-preference status                      | PASS                                                                          |
| reduced motion                  | Chromium `prefers-reduced-motion: reduce` plus System theme light→dark reaction        | PASS                                                                          |
| screen reader                   | real VoiceOver/NVDA/TalkBack session                                                   | **NOT TESTED**; accessibility tree/axe are not a screen reader session        |

## PWA/local contract

The independently accepted R8B1.1 evidence runs the same RC1 and remains the direct source for:

- nested local route reload;
- browser network-off reload rather than a mocked offline label;
- local IndexedDB item/photo availability;
- Portable export/import with original bytes, order and third-photo primary state;
- 320 px restored gallery without horizontal overflow.

R8B3 did not rerun those unchanged journeys only to increase counts.

## Remaining physical/AT protocol

The following short protocol is required before a final physical-device/AT claim:

1. **iPhone Safari:** current supported iPhone, current iOS; open Catalogue → model → public
   profile/item; use Back; open authenticated drawer and photo viewer; rotate once; capture screen
   recording plus OS/browser versions and any clipped/focus-lost state.
2. **Android Chrome:** current supported Android phone; repeat the same navigation plus Logo/long
   collector form with on-screen keyboard; capture version, viewport, keyboard-open final CTA and
   Back behavior.
3. **Desktop Safari:** current macOS Safari; maker → Series → Back, Account dialog keyboard and
   200/400% page zoom; record Safari/macOS versions and settled screenshots.
4. **VoiceOver:** macOS Safari or iOS Safari; traverse landmarks, drawer, invalid form, Account
   dialog and one photo control; record spoken names/states, focus return and announcements.
5. **Packaged native:** install the exact candidate build on one supported device; nested launch,
   account/session, collection/local data and offline/reconnect; provide build hash and device log.

Until that evidence exists, these rows remain `NOT TESTED`; WebKit, AX trees and native build output
must not be renamed as physical Safari, VoiceOver or native-device acceptance.
