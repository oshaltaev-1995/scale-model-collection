# OMA VERSTAS Audit 1–7 Closure Matrix

This matrix covers the eight confirmed findings preserved by the post-release audit summary. Audit
7 was partial; untested observations outside these IDs remain untested rather than being promoted
to defects or PASS.

| ID | Before | Correction | Verification | Status after |
|---|---|---|---|---|
| AUD1-001 (P1) | Guest Catalogue behavior was inconsistent and the root could lead to login. | Root and localized Catalogue routes are public; backend read endpoints use optional auth, published-only filters and anonymous-safe projections. Guest Wishlist prompts sign-in. | Isolated backend Catalogue tests; unit tests; Playwright direct URL, guest search/list, 320/390 navigation and no personalized query. | CLOSED in RC. |
| AUD1-002 (P2) | Registration did not clearly explain invite-only Closed Alpha. | Short RU/EN explanation appears before registration actions and distinguishes invitation, registration and email verification. | i18n parity, unit/build and browser rendering. | CLOSED in RC. |
| AUD1-003 (P2) | Catalogue/Apps were hard to reach on narrow public pages. | Accessible mobile dialog navigation with focus management, Escape and primary public destinations. | Playwright at 320 and 390 px, keyboard close and overflow assertion. | CLOSED in RC. |
| AUD3-001 (P2) | Wordmark contrast could fail in light mode. | Theme-appropriate existing wordmark assets are selected without changing branding. | RU/EN light/dark visual evidence and frontend regression. | CLOSED in RC. |
| AUD3-002 (P2) | Photos had no enlarged viewer. | Shared protected-derivative viewer with selected-photo start, carousel, keyboard, swipe, focus, body lock, loading/error and URL refresh. | Component tests plus browser opening, navigation, protected `detail` source, Escape and focus return; web/local/native shared build checks. | CLOSED in RC. |
| AUD4-001 (P1) | Public fields could remain visible while UI showed no current publication consent. | Backend requires the latest current-version grant covering every exposed field, including stale/legacy active-profile states and related public projections. | Isolated DB tests for direct GET, revoked/stale consent and public surfaces; privacy/tenant regression in the full gate. | CLOSED in RC, security gate required. |
| AUD4-002 (P2) | Existing pair was presented as a new conversation until send. | Read-only pair lookup resolves the existing conversation and the UI routes to its history before composition. | Backend integration and frontend service/profile tests. | CLOSED in RC. |
| AUD5-001 (P3) | Native RU/EN switch could lose local collection selection. | Stable local selection key is independent of the locale route and validates the stored ID against current collections. | Local Collections unit tests, localized native build/output check. | CLOSED in RC; no new physical-device claim. |
| AUD7-001 (P2) | Analytics metric layout mixed two conflicting card systems and wasted width. | One responsive grid and card treatment across all state metrics. | Unit/build, wide desktop visual and responsive browser checks. | CLOSED in RC. |
| AUD7-002 (P2) | Filter controls were reported as lacking accessible names. | Existing semantic labels were retained; explicit stable IDs were added where useful and responsive form layout was corrected. | Playwright verifies real combobox/textbox roles and accessible names plus keyboard reachability. | CLOSED in RC; report cause was not missing visible text. |
| AUD7-003 (P3) | Empty local storage showed a disabled blank collection selector plus onboarding. | Selector is omitted at zero collections; one concise first-collection action is shown. | Local Collections unit and browser/native shared-template checks. | CLOSED in RC. |

## Security closure boundary

`AUD4-001` is considered releasable only after the exact candidate passes the full Selectel gate,
including all backend integration, privacy/tenant-isolation and dependency/image security checks.
The matrix does not authorize deployment independently of backup and production integrity checks.

## Remaining audit status

- Audit 7 overall: **PARTIAL**, because the source audit did not execute every product surface.
- Formal screen-reader product-wide and WCAG conformance audit: **NOT TESTED**.
- Physical iPhone regression for this RC: **NOT REPEATED**; native storage/runtime contracts are
  unchanged.
- External Telegram/WhatsApp/LinkedIn/VK social-card rendering: **NOT TESTED until public deploy**.
