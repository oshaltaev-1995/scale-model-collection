# Auth illustration, browser icons and social preview — 10 December 2026

The sign-in illustration now sits directly on the warm page background. The supplied sedan artwork was edited into the grey/red palette, preserving its composition; the duplicate boxed project logo was removed from the auth hero. Header and footer marks are unchanged. The shared auth layout retains its existing forms and authentication contract.

The browser/PWA icon preserves the front-view white car and red sun on grey. ICO, 16/32 px favicons, Apple touch and 192/512 px app icons were derived by resizing the accepted generated master. The maskable variant adds safe-area padding. The manifest theme colour follows the new grey palette.

The social preview uses a grey sedan and red sun on a light background. The exact tagline is **«Каталог · Коллекции»**, centred underneath the OMA VERSTAS wordmark in the left text block. Community wording was also removed from RU/EN sharing descriptions and alt text. The 1672 × 941 PNG dimensions remain accurate in Open Graph metadata. Favicon and preview URLs carry `v=20261210` to distinguish the new assets from cached versions.

## Saved assets and generation provenance

- `frontend/public/brand/oma-verstas-auth-car-grey-red-v1.png` — transparent auth artwork.
- `frontend/public/brand/oma-verstas-app-icon-grey-red-v1.png` — accepted square master.
- `frontend/public/brand/oma-verstas-social-preview.png` — accepted sharing card.
- [Prompts and mode](../evidence/AUTH-CAR-FACTORIES-20261210/branding-prompts.json), [auth prompt](../evidence/AUTH-CAR-FACTORIES-20261210/image-edit-prompt.txt), [asset dimensions and SHA-256](../evidence/AUTH-CAR-FACTORIES-20261210/brand-assets.json).

Built-in image generation/editing was used. Source images and generated originals were preserved; technical icon derivatives use resizing/ICO packaging only.

## Validation

- Localized production build and crawler-visible social metadata checks: PASS.
- Focused auth component tests, scoped lint and formatting: PASS.
- Fourteen served asset hashes match source files across RU/EN; icon/preview URL versions are present in both localized HTML shells.
- Visual review: 1440 px desktop, 768 px tablet, 390 px mobile; no horizontal overflow. Auth hero background is transparent and the outer frame is absent. English mobile labels and the image load correctly.
- [Desktop](../evidence/AUTH-CAR-FACTORIES-20261210/login-ru-desktop.jpg), [tablet](../evidence/AUTH-CAR-FACTORIES-20261210/login-ru-tablet.jpg), [mobile](../evidence/AUTH-CAR-FACTORIES-20261210/login-ru-mobile.jpg), [English mobile](../evidence/AUTH-CAR-FACTORIES-20261210/login-en-mobile.jpg).

## Mila repository boundary

The existing local Mila branch belongs to the private application repository and has diverged from the active application branch. It was not overwritten. The authorized educational upload uses a separate `oma-verstas-ui` branch in `mila-1995/lut-web-programming-1`, with the Angular frontend in its own folder and the original course files preserved. This includes the TypeScript required for the implemented interface; it is not an HTML/CSS-only mockup. Private Git history, backend, infrastructure, environment files, databases, local work and build output are excluded. The standalone dev-server adapter copies the existing public CSP unchanged and adjusts only its local file path.

Published branch: [oma-verstas-ui](https://github.com/mila-1995/lut-web-programming-1/tree/oma-verstas-ui), commit `873ccbba689d5db179530c0727feeda6efb6ca57`. The application source snapshot is `47bc7cf5f56aad0aca51015aa4e726d98613d9db`; 578 allowlisted source/configuration/asset files were exported, with two standalone integration documents. The three original coursework files remain byte-identical to the course main commit `5bda252`. Normal Git identity was retained; no authorship or dates were rewritten. Both remote branch hashes were verified after ordinary pushes.

The independent exported frontend passed `npm ci`, both localized builds, all **984 unit tests in 119 files**, lint, **4196/4196** RU/EN message checks, social metadata and scoped formatting. Secret scanning found no keys; the three absolute-path findings are synthetic `/Users/test` unit fixtures. Generated dependencies/build/cache are excluded from Git.

No production deployment is part of this change. WhatsApp/Telegram will receive the new preview after release and their cache refresh; the local stand already serves the updated files.

## Factory-navigation UI follow-up

The later navigation update is also in Mila’s `oma-verstas-ui` branch, ordinary commit `1eafd9f33e29022cba85f5d090ab25ebf89b539d`, verified on the remote. The export contains 584 allowlisted source/configuration/assets and preserves the course files, standalone CSP adapter and prior history. All 584 exported hashes match; no backend, private Git history, credentials or build output was copied.

The canonical frontend passed 1002 tests in 120 files, lint, 4200 EN/RU messages and localized builds. The final mega-menu link correction additionally passed 11 focused tests and a fresh localized build. This source update is a local application/educational-branch change, not a production deployment.

The bounded model-pagination follow-up is also published, commit `5588e474d6f9bf5ef1b9022aeb7f34bca6e468f1`, verified on the remote. Explicit pager actions now focus the rendered models heading after loading; initial deep links and browser history keep their scroll behaviour. Eight scoped tests, lint and EN/RU builds passed. The final 584-file export has zero hash mismatches and no high-risk scan findings.

## Separate homepage-photo comparison

The owner-provided `production/PNG/6.JPG` is the same photographic scene as the current homepage hero and looks sharper in grille, window and wheel details. It is 900×600 and 395,315 bytes, versus 2050×1292 and 2,356,904 bytes for `mila-home-hero.png`: 83.2% smaller in bytes, but lower native resolution and a different aspect ratio. The unrelated `concepts/6.png` is an illustration, not this photograph. No asset was replaced; wide-screen cover cropping should be checked before adoption. [Comparison metadata](../evidence/SOVIET-FACTORY-NAVIGATION-20261210/hero-image-comparison.json).
