# OMA VERSTAS UI/UX Correction RC

**Baseline:** `134c164093125989300d0ae201c650c7c75602b7`  
**Branch:** `codex/uiux-correction-rc`  
**Schema:** unchanged at `20261023_0061`  
**Scope:** one correction release for the confirmed Audit 1–7 findings, shared photo viewing,
cross-page visual consistency and footer completion.

## Implemented corrections

### Privacy and public access

- Catalogue reads use optional authentication and return only published Catalogue records to a
  guest. Ownership and Wishlist state are projected only for an authenticated viewer. A guest
  cannot request `owned` or `missing` personalization and sees an explicit sign-in action instead
  of an unauthorized Wishlist mutation.
- Public-profile publication is fail-closed. The latest append-only consent event must be a grant
  for the current document version and must cover every field actually projected. The rule is
  enforced by the backend for the direct profile URL, public collection/exchange surfaces,
  posts/feed/comments/follows/mentions, saved content, share-owner identity and messaging profile
  lookup. Revoked, stale-version and incomplete grants do not publish profile fields.
- Registration explains Closed Alpha before submission in RU and EN. Public mobile navigation
  exposes Catalogue and Apps at narrow widths without weakening registration or account gates.

### Core experience

- The reusable photo viewer uses existing protected `detail` derivatives, opens the selected
  image, supports one or many photos, Left/Right, Previous/Next, touch swipe, Escape, backdrop/X
  close, position, loading/error state, focus trapping/restoration and background-scroll lock.
  Signed URLs can be renewed without exposing original private media. Collection cards request a
  model's gallery only on demand; the model title remains the explicit detail-page link.
- Local photos retain their object-URL lifecycle while the viewer is open. The same Angular viewer
  is used by web/PWA and the shared Tauri UI.
- Starting a conversation now resolves an existing participant pair first and routes to the
  existing history rather than presenting it as a new conversation.
- The selected local collection is stored independently of the localized URL, so RU/EN switching
  in native mode preserves selection. The zero-collection screen no longer renders a disabled,
  empty selector.

### Visual system

- Catalogue and Collection cards now share 4:3 media geometry, spacing, radii and interaction
  language. User photos use `contain`, avoiding accidental crop.
- Analytics uses one responsive metric-card system instead of conflicting late overrides. The
  wide layout fills the available area and collapses coherently on smaller viewports.
- Collection filters use the existing semantic labels; browser-level accessible-name evidence
  confirms the controls are named. Tablet filter layout now stacks predictably and no longer
  creates document overflow.
- Light/dark wordmarks are selected for sufficient contrast.
- Public, authenticated and native/local modes have footer variants based on one shared content
  contract. Authenticated pages keep a compact footer after content and do not disturb the sticky
  sidebar.

### Social card

The approved original remains unchanged:

- `frontend/public/brand/oma-verstas-social-preview.png`
- `1672 × 941` PNG
- SHA-256 `a6c5e6478ecec621722b57d9f24a2f577007f574676f3e4eadb1a58398e360ab`

Crawler metadata remains in the server-delivered root/RU/EN/Apps HTML. `robots.txt` now explicitly
allows public crawling. Messenger rendering remains dependent on each provider's cache and is a
post-deployment external check, not something inferred from Angular runtime behavior.

## Data and release impact

- No database migration.
- No Catalogue manifest, UUID, media, provenance or review-decision change.
- No local/server synchronization.
- No native binary publication or signing change.
- Production data invariants must match before and after deployment; see the release report.

## Local verification

- Backend: `1726 passed, 4 skipped` in the isolated PostgreSQL/Garage automation stack; the four
  skips are the two explicitly opt-in mail tests and two container-in-container CLI checks.
- Frontend: `88` files / `455` tests passed; lint and Prettier passed.
- Localization: `2848` EN messages and `2848` RU translations.
- Browser correction suite: `23 passed` with one worker, covering 320 px through wide desktop,
  accessibility, guest Catalogue, Analytics, Collections, footer and protected photo viewer.
- Production and native Angular builds, crawler-visible social metadata and PWA/native output
  isolation passed. Existing bundle-budget warnings remain warnings and are recorded for follow-up.
- Backend Ruff formatting/check and repository whitespace validation passed.

These results are local candidate evidence. They do not replace the mandatory exact-SHA Selectel
gate, image vulnerability scans, verified backup or production acceptance.

## Known boundary

Audit 7 was a partial audit. This package closes its three confirmed IDs and records the requested
cross-page evidence, but does not convert unexecuted Audit 7 scenarios into PASS or claim formal
WCAG certification. Physical iPhone acceptance is not repeated because no native storage/runtime
contract changed; shared Angular changes are covered by native output/build validation.
