# Mila-style authentication and catalogue introductions — local work

## Authentication presentation

The Owner requested a simpler website entry, login and registration in Mila's
style. Five existing web authentication routes now use the same public header
and footer as the catalogue: login, registration, email verification, password
recovery and password reset. The forms use the existing fixed brand palette,
Russo One/IBM Plex Sans, and the unchanged approved monochrome car logo
`brand/oma-verstas-primary-monochrome-light.svg` (1536×1024).

The login/registration switch preserves a checked internal `returnUrl` without
copying verification tokens or session-status parameters. The Demo link and
secondary marketing block were removed from authentication. The separate demo
route was not deleted. Existing form handlers, API payloads, CSRF/session logic,
invitation states, password limits, two separate legal acknowledgements, explicit
email confirmation and reset behaviour remain intact. The native shell's existing
branch and web-only public-design guard are preserved.

This is a new composition using the implemented design system, not a claimed
pixel-perfect copy of an authentication frame. The visible Figma file contains
the homepage/catalogue/model layouts and style guide, without a supplied separate
authentication screen. The Figma plugin denied even read context with its current
account permissions; the Owner-authorized Chrome session was used to inspect the
style guide (`1:16`) and restore the original model-frame selection. No design
content or Figma assets were changed or exported into application code.

## Catalogue descriptions

The shared manufacturer/series/section header now displays its existing description
as an ordinary readable paragraph instead of an `i` disclosure. A genuine logo
source credit, when present, stays as a normal link. An editorial series description
is no longer concatenated with a generic release summary; the summary remains the
fallback when no editorial description exists. Section-specific copy takes
priority over the older Saratov presentation fallback.

The bilingual editorial source is
`reference/catalogue/catalogue-editorial-descriptions-v1.json`. It targets the same
28 manufacturers, three navigation groups and 14 series reviewed for English
logos. Each entry has one or two concise RU/EN sentences and source evidence.
The optional local `--editorial-manifest` projects that content into the existing
public description fields without modifying production records.

Manufacturer and series entities already have backend description fields. The
virtual `manufacturer_group` production DTO currently has no description field;
its local paragraph is a preview projection. A later production release must
provide the group read-model field and apply the reviewed source content through
an approved content workflow. This work does not claim that content has been
imported or activated in production.

## Validation and review stand

- All 119 frontend test files passed: **984 tests**. Lint, source formatting,
  both localized builds and **4196** messages/translations per locale passed.
- The anonymous preview adapter passed **17** focused tests and Ruff checks.
- Live HTTP checks matched all **90** localized descriptions to the reviewed
  45-target source and rechecked all 45 English logo hashes after the combined
  adapter restart. Manufacturer, NAP section and Modimio series descriptions
  were also reviewed in Chrome in both languages, without header buttons;
  mobile/tablet paragraphs had no horizontal overflow.
- Chrome verified login and registration in RU/EN, recovery, desktop 1440px,
  tablet 744px and mobile 390px. Recorded document width equals viewport width,
  brand images loaded at their original aspect ratio, and registration retains
  two unchecked legal controls. Temporary viewport overrides were cleared.
- No form was submitted and no account was created during visual review.
  Authentication operations remain unit-tested against the existing contracts.

Evidence is in `docs/renovation-2026/evidence/MILA-AUTH-EDITORIAL-20261210/`.
The ready browser tab was left on `http://localhost:24300/ru/login`.
The review stand stays at `http://localhost:24300/ru/` and `/en/`. It uses the
documented anonymous public-catalogue adapter: production account sign-in,
personal collections and saving favourites are unavailable there. This package
contains no production deployment or database migration.
