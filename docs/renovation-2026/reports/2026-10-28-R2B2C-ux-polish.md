# R2B.2C Human-Friendly UX Polish — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded repository package

**Production:** unchanged and `NOT TESTED`; OPS-01 active

**Branch:** `codex/renovation-r2b2c-ux-polish`

**Exact base:** `4ffa2a8170e3c109895278dcebc3658fd0fa7183`

**Implementation commit:** `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`

**Documentation closeout:** this report is committed afterward. The final pushed HEAD, upstream
equality and clean status are recorded by the Git handoff because a commit cannot contain itself.

## Executive result

Quick Publish now reads as an image editor rather than an orchestration console. Owner selects an
explicit photograph/illustration type and applicable source basis, sees only the relevant
rights/provenance fields, keeps both legal confirmations unselected until deliberately checked and
has one primary **Save and publish** action above the secondary **Save as candidate** path.

Optional explanations moved into accessible `(i)` disclosures. Required legal consent, validation,
blocking reasons and the material publication consequence remain visible. The supplied concept was
used only for composition; its preselected demonstration checkbox and footer caption are absent.

Processing and completion are humanized without changing server state: active transfer,
preparation, publication, completion and recovery are distinct. The normal durable path needs no
refresh click; success appears once. Existing candidate deferral, exact durable intent, Owner-only
authorization, safe A→B replacement and verified public projection are unchanged.

## Changed implementation surfaces

- `frontend/src/app/catalogue/catalogue-item-workspace-page.{ts,html}` — explicit source choices,
  conditional fields, accessible contextual help, compact legal rows and truthful state/result UI;
- `frontend/src/app/catalogue/catalogue-item-workspace.global.scss` — editor geometry, compact
  processing, narrow candidate/help behavior and stable dark secondary-control contrast;
- `frontend/src/app/catalogue/catalogue-item-workspace-page.spec.ts` — explicit defaults,
  conditional rights fields, help/Escape/focus, durable/status/error and no-privileged-chain tests;
- `frontend/src/app/core/catalogue-media.service.ts` — human-readable bounded error copy only;
- `frontend/e2e/r2b2c-owner-quick-publish-real-api.spec.ts` — real-stack viewport/evidence matrix,
  active-transfer truth, safe replacement, role denials, dark computed-style and separated visual
  recovery presentation;
- `frontend/src/locale/messages.xlf` and `messages.ru.xlf` — surgical EN/RU units.

No backend, migration, API, role, worker, public DTO, publication predicate or data model changed.
Alembic head remains `20261028_0063` from accepted R2B.2C.

## UX findings closed

| Finding                                                              | Verified result                                                                                         |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Main surface exposed bytes, derivatives, DTO and checkpoint language | Primary copy now says uploading, preparing, publishing, published or review required                    |
| Photograph/own-work defaults could encode a false claim              | Both type and source start blank; selection is explicit and type-appropriate                            |
| Rights form showed too much at once                                  | Only basis-dependent required fields appear; optional caption/attribution is disclosed                  |
| Two oversized legal panels                                           | Two compact independent rows; neither defaults to checked                                               |
| Optional explanation dominated form                                  | Existing accessible `(i)` buttons provide click/touch/keyboard help and Escape/focus return             |
| Draft permission accidentally appeared to gate candidate save        | Only Quick Publish requires the separate exact-draft permission                                         |
| Processing looked like manual review/engineering log                 | Compact spinner and durable copy; no primary refresh during automatic polling                           |
| Active transfer was labelled as interrupted                          | In-tab transfer says **Uploading file**; reload with abandoned intent says **File transfer incomplete** |
| Success repeated across several components                           | One **Image published** result with public link and optional replacement                                |
| Dark secondary action looked disabled                                | Live-theme transition is awaited and computed colors are asserted before capture                        |

## Real isolated browser/API acceptance

The final guarded run used synthetic users/items and real isolated PostgreSQL, Garage object
storage, FastAPI, the worker, localized Angular and Playwright. It passed 4/4 serial cases in 17.1
seconds:

1. **Save as candidate** stays deferred; a separate draft Quick Publish uses one Owner action,
   survives reload, processes real bytes/derivatives and verifies the real public DTO and image.
2. Public A remains visible while B is intentionally paused during transfer; B cuts over only after
   verified publication, and history contains both candidates.
3. Five recovery/error states are rendered against the real loaded item with only the protected
   intent-read response intercepted. This is labelled presentation-only, not domain E2E.
4. Reviewer/Ordinary direct create/status attempts return `403`, Guest create returns `401`, and
   Reviewer receives no Quick Publish mutation UI.

The real successful path still observes one intent creation, no browser-side approve/select/
suitability/publication chain and no factory request. Fixture cleanup passed. Axe found no serious
or critical issue in the checked Owner surface; narrow layouts had no horizontal overflow.

## Verification results

| Check                                         | Result                                            |
| --------------------------------------------- | ------------------------------------------------- |
| Focused workspace/context-help suite          | `PASS` — 26 tests                                 |
| Full Angular unit suite                       | `PASS` — 90 files / 518 tests                     |
| Prettier format check                         | `PASS`                                            |
| Angular lint                                  | `PASS`                                            |
| i18n parity                                   | `PASS` — 3,091 EN / 3,091 RU                      |
| Localized production build                    | `PASS`; existing warning budgets only             |
| Real isolated API/storage/worker/browser gate | `PASS` — 4/4 / 17.1 s                             |
| Axe, keyboard, Escape/focus return            | `PASS`                                            |
| Live Dark theme computed secondary colors     | `PASS` — `rgb(24, 51, 44)` / `rgb(243, 239, 229)` |
| 320/390 horizontal overflow                   | `PASS`                                            |
| Original-resolution visual inspection         | `PASS`                                            |
| `git diff --check`                            | `PASS` before implementation commit               |

The source XLIFF diff is `+152/-29` and Russian XLIFF is `+222/-58`; the change is new/changed
Quick Publish units rather than wholesale formatting. Message IDs remain stable and parity passes.

## Visual review

Original files were inspected rather than merely generated. The review confirmed:

- desktop preview/fields/action hierarchy and visible unselected legal boxes;
- 390/320 CTA context without horizontal overflow;
- the source `(i)` popover fits 390 px and closes by Escape with focus returned;
- processing uses a compact non-percentage indicator and no large review placeholder;
- completion has one result; Light and settled Dark controls are visually available;
- active replacement shows A plus **Uploading file**, then B after cutover;
- RU 390/320 completion wraps naturally;
- interrupted/stale/blocked/storage/verification states retain their specific reason and safe
  action. The last five are presentation evidence only and are separated accordingly.

## Visual evidence SHA-256

Ignored evidence root:
`artifacts/renovation-2026/R2B2C-UX-POLISH-20261028-01/`.

| Class        | Capture                                                     | SHA-256                                                            |
| ------------ | ----------------------------------------------------------- | ------------------------------------------------------------------ |
| real         | `01-candidate-saved-en-light-390-first-viewport.png`        | `126c24ddcfbddbe9cdc4e6fbe77c2489983e60eba5fcf4797722a2c2e03781d4` |
| real         | `02-rights-required-en-light-1440-cta.png`                  | `09fd81ae262f7f070d7da30345bdf72f154f88fba499e88f96e7dcbe9b89cfe3` |
| real         | `03-quick-publish-ready-en-light-1440-first-viewport.png`   | `cf954ef443dac24dd87cd79b9e341782393b9a7c2d4e4c1ced398fcb2afede57` |
| real         | `04-quick-publish-ready-en-light-1440-full.png`             | `05c9799d2c610f7dd549f0ec50ffbd7c67b891d27767b5055dfc20b856a10a35` |
| real         | `05-quick-publish-ready-en-light-1440-cta.png`              | `d164daf209649490fb7d35f7eb9c5936446507eeb9f15dfab28d2cdab2aedb88` |
| real         | `06-quick-publish-ready-en-light-390-first-viewport.png`    | `b65af3f33a851a33a4409b82a52531e16412fb36670522fb8859f1faf0423dd7` |
| real         | `07-quick-publish-ready-en-light-390-cta.png`               | `0f54c4efb0381d48d74f89cc7fb601fdc52039c3897e7676fade072fc18691b4` |
| real         | `08-image-source-help-en-light-390.png`                     | `158e81f393ebcf5a2ae9ccb64295203a911c24cca008735076049f4c4ab62eb7` |
| real         | `09-quick-publish-ready-en-light-320-cta.png`               | `a81ede4b1b686652e3b6fcda96f00ecb1580a564bd9a14f572dc20aedfbac8b1` |
| real         | `10-durable-status-after-reload-en-light-1440.png`          | `13502c29f4d183e53211b69bf0c4021adefee3dd8b4a3d03942a5ebea14f005c` |
| real         | `11-quick-published-en-light-1440-first-viewport.png`       | `3b8977357bacea30ab32f149038eb2dd8747c0b2ddf1b3f928c1f873b98343c5` |
| real         | `12-quick-published-en-light-1440-full.png`                 | `3b19ad66fc53c50f5690581dac5a32fa134b15f9dce4fc3498d29208320eb0ae` |
| real         | `13-quick-published-en-dark-768-first-viewport.png`         | `c3069fbe6b161b17093be6460e17bfac1d7ea1b853d0ca4c52337168d5be1e59` |
| real         | `14-replacement-uploading-a-still-public-en-light-1440.png` | `84ca06236037120360cda0aeb3d219ad569c049759b08ab144c9ab04cc3a4317` |
| real         | `15-replacement-published-en-light-1440.png`                | `db06fe0941f6747385663c179f334064f840381c9a13e7ab0c0cd8c6889734b0` |
| real         | `16-replacement-published-ru-light-390-first-viewport.png`  | `5bd261f1710d0b2d025df02667ba7ae456f3d781abf929de0b01a4ae73f626a4` |
| real         | `17-replacement-published-ru-light-320-first-viewport.png`  | `c28731dcd53ebb61e2aa275e59645f80defe41b3195779c273a0b4af816c9bae` |
| simulated UI | `18-upload-interrupted-en-light-390.png`                    | `db019bf069c59d36daf578b9ad158e0ac1f1b6fbb0ee989abce23044c4312c37` |
| simulated UI | `19-stale-item-changed-en-light-390.png`                    | `f8488c7c92d52d08dc6a7e07e671cd3e05ea6f5f87542beba6240775b06089e0` |
| simulated UI | `20-blocked-not-ready-en-light-390.png`                     | `f96ed53c125982dd6af11d6c23114b8e17c0621e578b3ec844dfdeaff5becc3a` |
| simulated UI | `21-failed-storage-en-light-390.png`                        | `10f0d1a2e74b1cea5d20ba59dc3797f2b0c2fd55f66d459f0fa23118a1b74c7f` |
| simulated UI | `22-verification-failed-en-light-390.png`                   | `07f5891529e976e35d4a1d0c690b22bbb42e5b95f53ee6c898165c1a852bbf01` |

The ignored `manifest.json` records the same hashes, runtime, privacy statement and real/simulated
classification.

## Limitations and stop

- Production, real CatalogueMedia and production migration/runtime remain `NOT TESTED`.
- Recovery screenshots validate presentation; the accepted R2B.2C backend integration suite,
  rather than those intercepts, remains the execution/concurrency proof.
- Existing Angular warning budgets were not raised; no broad design-system refactor was started.
- R2C batch queue, R2D merge, R3 personal-photo fallback and R7 factory work remain unstarted.

`PASS` is justified for this bounded polish: the named UX defects are corrected, all legal and
publication predicates remain explicit, the complete frontend and real isolated Quick Publish
path pass, evidence was visually inspected, and no security or publication guarantee was weakened.
