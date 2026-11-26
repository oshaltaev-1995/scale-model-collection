# Product direction and privacy boundaries

Verified/read on 26 November 2026, Europe/Helsinki. This handoff records current approved direction; it does not implement a redesign. Labels: **CONFIRMED** means inspected evidence, **ACCEPTED DECISION** means the Owner's explicit instruction, **PROPOSAL/DEFERRED** is not permission to implement, and **REQUIRES VERIFICATION** marks a gap.

## Next design stage — accepted decisions

The product remains **OMA VERSTAS**. The Catalogue is the main entry point. Guest and member are states of one interface, not independent applications. The primary journey is Home → Catalogue → Manufacturer → Series → Model details. The next design removes the left dashboard navigation and uses a shared shell. Wishlist and My collection share a visual language while retaining different functions and states.

The eight primary pages are Home, Catalogue, Manufacturer, Series, Model details, Wishlist, My collection, Account/settings. Include sign-in, registration, password recovery, email confirmation, sign-in-required dialog, filters/sorting, add/remove feedback, necessary confirmations, and empty/loading/error/no-results states. Legal/contact and system pages must fit the common shell. A short introduction and support belong on Home; no separate About page is automatically added.

A header heart/collection icon navigates to the corresponding personal list. A model card's heart/collection action changes that particular model's personal state. A guest's save action opens sign-in/registration and retains the model and intended action. TypeScript/routing/API implementation belongs to Oleg.

Mila owns UX/UI research/review, sitemap/flows, style guide/components, Figma layouts/prototype, HTML/SCSS, responsive/accessibility/visual review, and documentation of her own work. Oleg owns TypeScript/Angular logic, backend/database/API integration, catalogue datasets/image factory, CI/infrastructure/deployment. Preserve existing Angular templates, bindings, control flow, i18n, and backend contracts. Do not create a different frontend or duplicate business logic for mockups.

Analytics, community, messenger and other expanded prototype features are outside the new design scope. Preserve their code, data and existing permission contracts; the planning decision is not a production removal. The real November release remains a November release; December is the planned next product/study stage.

Sources: Owner's current collaboration request and the four documents at `codex/mila-collaboration-setup-20261126`, commit `a969f767ed002ac3af734c9b733a63c330484592`, especially `docs/collaboration/README.md`. This commit is absent from main and the historical UX branch at the setup baseline. See MILA-WORKFLOW.md before creating any work items.

## Preserved public showcase contract — confirmed source and November release evidence

| Context                                        | Safe result                                                                                                                         |
| ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| A new public profile                           | Does not automatically publish collections, items or old photos.                                                                    |
| Public collection + private item               | The private item and its photos remain absent from the public collection.                                                           |
| Private collection + independently public item | Existing safe catalogue-based item projection may remain available; private collection name and personal photos remain closed.      |
| Public collection/item + catalogue_only        | Show catalogue illustration or placeholder; own photos remain closed.                                                               |
| Public collection/item + selected_photos       | Only exact explicitly selected ready photos in that owner/item/collection context may be served; fallback is catalogue/placeholder. |
| Existing token share link                      | Keep its original limited projection, which may include permitted private items; do not add personal photos via a shared DTO.       |
| Owner-only media/export                        | Preserve owner checks and original-photo export; another account/guest does not gain access.                                        |

Normal current account/profile/legal and item admission still applies. Own public photos additionally require a public non-archived parent collection, selected_photos mode, a public non-archived/non-deleted item, explicit selection tied to the current collection context, correct ownership, ready/non-deleted media and an validated processed derivative. New uploads are not selected automatically. Public cover selection is independent of the personal primary. A move invalidates the old context and requires deliberate reconfirmation; changing personal primary never publishes an unselected image. Hiding a collection must not falsely claim that separately public items and old token links were silently revoked.

Public DTOs exclude purchase price/date, seller, acquisition history, private notes and documents. Production/manufacturing date is a model characteristic, not a purchase date. Do not loosen owner-only APIs, publish private originals or expose original filenames/storage keys. The guest photo endpoint serves validated metadata-free WebP, not a permanent signed S3 original URL. It checks current permission again before response. Actual cache policy is `private, no-store, max-age=0` (zero permitted cache TTL), with nosniff; the route itself has no separately promised bearer expiration. Revocation blocks newly authorized delivery, not a copy already received by a visitor.

Migration `20261117_0080` defaulted old/new collections to catalogue_only and did not publish old selections. Portable export/import does not silently restore public-photo permissions. Do not rewrite prior legal acceptance receipts for copy edits. Registration email confirmation remains an explicit safe POST; a scanner GET does not itself confirm an account. Open signup retains an independent reversible close flag and existing invitations/accounts.

Sources: UX branch `774a5452cc09d2a3b69161aec2494c080d256a3e`, `backend/src/scale_model_collection/public_showcase.py`, `api/public_collection_views.py`, `privacy.py`, `api/share_links.py`, `docs/renovation-2026/design/RKN-PASS1_1-public-showcase.md`, and the 17 November Pass1.1/Pass2 reports. Source was read today; the report's runtime tests are dated 17 November and are not new whole-system tests.

## Images, downloads and watermark decision

**ACCEPTED DECISION:** The explicit Pass1.1 version 3 instruction cancelled watermarks everywhere: catalogue, demo, collector photos and saved copies. No watermark download endpoint, marked derivatives, bulk task or publication of private originals is authorized. Do not add image/photo download or save actions on catalogue, personal/public item cards, gallery, viewer or overflow menus. Keep ordinary browser save/long-press/screenshots and the owner's existing collection/original-photo export and necessary technical Owner operations. A user's own pre-existing signature is not to be removed.

The handoff request recalls a small corner watermark as a historical deferred proposal. Preserve that fact only as **PROPOSAL/DEFERRED**, not as an implementation decision. It does not supersede the explicit cancellation or authorize a central watermark. The deployed November report confirms no watermark/download-button addition. No new watermark choice was approved in this migration pass.

## Existing Figma material — confirmed partial pilot

The saved 18 November receipt is `artifacts/figma-pilot-20261118/pilot-status.json` in the canonical repository. File: https://www.figma.com/design/JEgoKWdFZb6D5n5ZKWTspB . Recorded desktop node `10:3`, mobile `10:146`, empty search `13:164`; source-capture nodes `3:2` and `5:2` were retained. The pilot used synthetic demo data, editable collection screens and selected reusable components. It is **PARTIAL**, not a complete accepted design system: final organization/post-fix visual acceptance and other page templates were not completed after the then-observed Starter MCP quota. The composition PNGs are pre-final-fix previews. Recheck current plan/quota only if future work needs it; the 18 November limit is not a claim about today's entitlement. Do not pay, upgrade or resume importing during handoff. The Owner later specified English for future designs. No automatic continuous Figma↔Angular synchronization is promised.

## Remaining checks

The exact course brief, GitLab obligation, final report/demo requirements and personal review completion dates remain unverified. Verify supplied source requirements before declaring course compliance. Future design issues stay open; actual time is not inferred from Codex runtime, commit count or code size.
