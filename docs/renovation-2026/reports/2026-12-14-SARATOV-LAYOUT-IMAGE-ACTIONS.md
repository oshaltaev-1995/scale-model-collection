# Saratov composition and Catalogue image actions — 14 December 2026

The Saratov detail composition now aligns the illustration and the maker/title group at the top.
The maker uses secondary body typography, the model remains the primary Russo One heading, and
the execution/colour controls form one naturally sized group. The chosen colour follows its label;
the native execution select has a visible site-style chevron. The Owner editor link retains its
authorization and destination but uses a secondary outline and pencil.

Before a colour is selected the placeholder says “Choose a model colour” / «Выберите цвет модели».
A missing exact image, a pending read and a failed image have distinct messages. Existing URL,
automatic selection, source membership, image-expiry recovery and collection gates are unchanged.

`CatalogueImageActions` provides the shared image-surface button for every Catalogue detail page.
Its complete accessible name and native keyboard semantics remain present even while the corner
affordance is invisible. Fine-pointer hover reveals the shorter label “Enlarge” / «Увеличить»;
focus inside the image also reveals it. The image itself does not move, scale or darken.

Touch/coarse-pointer devices retain a 44 × 44 icon. An `any-pointer: coarse` override keeps this
fallback available when a hybrid device reports a secondary coarse pointer. The CSS follows the
documented distinctions between [primary hover capability](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/hover),
[available pointer types](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/any-pointer)
and [focus within a container](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:focus-within).
Reduced-motion preferences suppress the opacity transition.

The surface button, favourite and future corner actions are siblings. A future personal-photo
action has a separate projection slot; no camera, upload, personal-photo switch or Collection
entry point is displayed or enabled by this change.

## Validation

- 125 targeted tests passed for the composition/placeholder change. After the shared action change,
  the final six relevant suites passed 180 tests, including image expiry, URL/locale restoration,
  actual focus-target preservation, independent sibling/favourite actions and feature gates.
  These counts overlap and are not added together.
- Targeted ESLint/Prettier, 4,368 EN/RU messages and production/localized development builds passed.
  Existing component-style warnings remain; no budget was increased. Extracting the shared action
  styles keeps the detail stylesheet below its 8 KB error limit.
- Browser review used the existing local Owner session, both locales and 390/768/1440 CSS-pixel
  viewports. M408 white Taxi preserved its execution/colour on locale change. A39 displayed the
  new choose-colour placeholder and sole execution. The long A8 execution and electrified Chaika
  title remained within the viewport. The ordinary SSM ZIL-157 card retained its layout and viewer.
- The desktop frame and right group have the same measured top. Resting/hover opacity was 0/1;
  the image retained its size, `transform: none` and `filter: none`. Tab, Enter, Escape, visible
  focus and focus restoration passed. Favourite hit testing reaches the favourite button.
- Chromium touch emulation reported coarse input and no hover at phone and tablet sizes; the icon
  remained 44 × 44 and one dispatched touch opened the viewer. A mixed touch-then-mouse sequence
  also opened the same viewer with a fine primary pointer. This is browser emulation, not physical
  phone/tablet/hybrid-device certification. Reduced motion was checked through emulated media.
- Temporary metrics/touch/media overrides were cleared. No browser errors were observed.

Native JPEG captures retain desktop/mobile before/after views and the three action states.
The separate AVD dataset/publication work is outside this UI milestone; no production code or
Catalogue/personal records were changed by these UI checks.
