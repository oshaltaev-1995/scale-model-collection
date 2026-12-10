# English catalogue logos — local implementation

## Scope

The Owner requested prepared English manufacturer and series logos in the English
version during the local Mila redesign. Production remains on its existing release;
this package does not deploy the redesign, run production migrations or activate
production artwork.

The backend foundation already exists at migration `20261209_0081`. Each target has
independent `default`, `ru` and `en` slots. Public reads use `X-OMA-Locale` and select
the exact locale before `default`. Existing logo IDs, originals, rights evidence and
history remain intact. Migration `0082` and Saratov execution expansion are unrelated
to this package.

## Administration

The logo page now explicitly selects General, RU or EN. This selection scopes its
active logo, history, upload and recovery; it does not follow the administration
page's language implicitly. Switching scope clears file selection and operation
state, and late responses cannot populate a different scope. Resume and disable
actions validate the selected target and scope. Empty and disabled states explain
that the general logo can remain as fallback.

## Asset intake and review stand

The prepared folder contains 44 English PNGs, mapped to 45 published targets:
28 manufacturers, three catalogue groups and 14 series. Eleven originals are
byte-identical to their shared RU assets; 33 files have localized lettering.
The Soviet remakes file is mapped independently to its manufacturer and series.
All 44 files were visually reviewed and have exact source SHA-256 values recorded
in `reference/catalogue/catalogue-english-logos-v1.json`. No binaries are committed.

The local anonymous preview accepts an optional checked manifest and explicit
asset directory. A preparation script verifies the original hashes and reuses the
backend's image processing and logo normalization to trim transparent margins.
Its PNG display copies preserve that processor's output, with separate original
and display hashes; original files remain unchanged. The preview serves these
copies from memory through opaque same-origin URLs, overriding only their exact
EN manufacturer/series/group projections. RU and unmatched targets retain the
upstream projection. This is a local visual preview, not evidence that the
production API or stored assets changed. Account/private endpoints and every
write method remain blocked.

The Owner supplied the English Dosug original during acceptance. Its checksum and
visual review are included; no source gaps remain in this inventory.

## Validation

- Backend: 20 focused integration/migration tests passed against an isolated
  `smc_logo_locale_test` database, including new series/group exact-locale coverage.
- Source PNGs: exact hashes, dimensions and target mapping checked; 44 files used,
  no unmapped files or duplicate target entries.
- Frontend: 23 focused tests, lint, formatting, 4194 translations per locale and
  both localized production builds passed. Existing warning budgets remain;
  hard error budgets were not increased.
- Preview adapter: 15 tests passed, including path/checksum boundaries, scope
  isolation, immutable local bytes and entity-kind matching.
- Live preview HTTP checks verified all 45 EN display hashes and confirmed that
  none of the 45 RU projections used an EN override. Manufacturer/series details,
  three nested Modimio series and home groups passed. `/auth/me` remains anonymous
  401, as documented for this stand.
- Chrome: EN/RU catalogue (16 loaded logos per page), Dosug and Modimio series
  reviewed. Modimio logos loaded at mobile 390px and tablet 768px without horizontal
  overflow; temporary viewport overrides were reset. English catalogue left open.

Acceptance evidence is in
`docs/renovation-2026/evidence/EN-CATALOGUE-LOGOS-20261210/`. The source originals
are still byte-identical to their manifest hashes. Display-copy preparation reused
the existing backend processor; a representative repeat produced the same hash.

## Deployment boundary

A read-only production check found the deployed database at `20261117_0080`.
Scoped uploads require migration `0081` and its matching API/worker release before
activation there. An old production logo form still writes the general slot:
do not upload English files through it. The current development branch also
contains the local redesign and execution/colour work, so it must not be blindly
deployed for this feature alone. English originals remain in the Owner's folder.

The preview remains available at `http://localhost:24300/ru/` and `/en/` without
login. Its anonymous adapter does not support production account sign-in,
favourites or personal collections.
