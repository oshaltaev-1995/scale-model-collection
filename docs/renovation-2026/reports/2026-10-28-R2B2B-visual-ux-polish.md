# R2B.2B Visual UX Polish — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded R2B.2B Polish repository package

**Production:** unchanged and not tested; OPS-01 active

**Branch:** `codex/renovation-r2b2b-polish`

**Exact base:** `780bdf445f2990aa958abbecc2b86a4a29d27faf`

**Implementation commit:** `8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`

**Documentation closeout:** this report is part of a later ordinary documentation commit; the final
pushed HEAD, upstream equality and clean status are recorded by the Git handoff because a commit
cannot contain its own SHA.

## Executive result

The Owner now sees the image being judged and the current action before secondary diagnostics. A
candidate replaces the empty public placeholder when no image is published; an existing public
image and prepared replacement are shown together. On mobile, the action/result and image precede
the collapsed five-state summary, candidate/history detail and closed fact editor.

Published state is visibly complete: **Image published**, one secondary **Add replacement** action
and a verified public link/result. Reviewer sees one neutral read-only explanation and no mutation
controls. Candidate count/navigation, persisted explicit choice, image enlargement and truthful
empty/processing/review labels are present in RU and EN.

No backend or public contract changed. The same isolated real Owner flow still exercised file
upload, worker processing, approval, selection, suitability, stale publication conflict, exact
per-item publication, public DTO/derivative verification and safe replacement. Reviewer writes
still returned `403`, and no factory request occurred.

## Changed files

### Product and regression code

- `frontend/src/app/catalogue/catalogue-item-workspace-page.ts`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.html`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.scss`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.spec.ts`
- `frontend/e2e/r2b2b-owner-real-api.spec.ts`
- `frontend/src/locale/messages.xlf`
- `frontend/src/locale/messages.ru.xlf`

The existing `frontend/src/app/ui/photo-viewer.ts` was reused unchanged and its existing tests were
included in the focused gate.

### Programme documentation

- `docs/renovation-2026/packages/R2B2B-visual-ux-polish.md`
- `docs/renovation-2026/reports/2026-10-28-R2B2B-visual-ux-polish.md`
- `docs/renovation-2026/adr/ADR-R2-003-owner-quick-publish.md`
- `docs/renovation-2026/adr/ADR-R2-002-independent-item-media-publication.md`
- `docs/renovation-2026/design/R2B2B-screen-and-interaction-contract.md`
- `docs/renovation-2026/design/R2-catalogue-workspace-blueprint.md`
- `docs/renovation-2026/STATUS.md`
- `docs/renovation-2026/BACKLOG.md`
- `docs/renovation-2026/DECISIONS.md`
- `docs/renovation-2026/ROADMAP.md`
- `docs/renovation-2026/README.md`

There is no backend, migration, API, role or public DTO diff. Migration head remains
`20261027_0062` from the accepted R2B.2A foundation.

## Defects closed

| Finding                                     | Verified result                                                                                        |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Candidate hidden below empty public image   | With no public projection, `.public-stage` is absent and the real candidate image is the primary stage |
| Mobile five-state wall before action        | Existing-item CTA/result is the first workspace card; technical states are disclosed on mobile         |
| Mandatory-task tone after publication       | Completed card says **Image published** and replacement is explicitly optional                         |
| Duplicate replacement CTA                   | Automated assertion finds exactly one **Add replacement** button (`2 → 1`)                             |
| Repeated Reviewer warnings                  | Exactly one read-only explanation; direct backend mutations remain `403`                               |
| Bare candidate count / hidden second option | **Images: N**, previous/next controls, scroll snapping and one-card narrow viewport affordance         |
| Lost selection on refresh                   | `?candidate=` persists the explicit choice through direct reload without another upload                |
| No detailed inspection                      | Existing `PhotoViewer` opens the candidate/public image; Escape closes and restores focus              |
| False “under review” empty state            | Separate no-image, upload, processing, pending, approved, replacement and published copy               |
| Technical labels and glued canonical text   | Short task labels and a grid gap between canonical label and explanation                               |

The before archive showed the empty placeholder and permanently expanded statuses. Fresh viewport
captures show the current action in the first mobile workspace screen, immediately followed by the
candidate/public image. Selection at 320 px exposes the CTA at the viewport edge without a fact
editor or diagnostic block in between; 390 px approval, suitability and publish actions are fully
visible. No tested page overflows horizontally.

## Real isolated browser/API evidence

The final guarded run used synthetic users/items, isolated PostgreSQL, Garage object storage, the
real worker, real auth/CSRF/API calls and the localized Angular gateway. It completed 3/3 tests in
24.2 seconds:

1. Owner create/upload/process/approve/select/suitability/record publish/stale conflict/item
   publish/public verification/replacement cutover — 19.2 s.
2. Reviewer read-only presentation plus real direct approval/publication denial — 1.7 s.
3. Existing factory-linked canonical selection resumes without re-upload — 1.8 s.

The third case reuses the real isolated published item and route-projects factory lineage into its
protected review response. It validates the UI contract and creates no factory job; it is not
claimed as factory end-to-end acceptance. Fixture cleanup passed after the run.

The final screenshots are viewport captures rather than stitched full-page images. Original files
were inspected visually, including candidate-first pending/ready states, published/replacement,
Reviewer read-only, factory lineage, RU, Light/Dark and 1440/768/390/320 layouts.

## Verification results

| Check                                                   | Result                                         |
| ------------------------------------------------------- | ---------------------------------------------- |
| Focused workspace + PhotoViewer unit suite              | `PASS` — 2 files / 19 tests                    |
| Full frontend suite                                     | `PASS` — 90 files / 507 tests                  |
| Prettier format check                                   | `PASS`                                         |
| Angular lint                                            | `PASS`                                         |
| i18n parity                                             | `PASS` — 3,025 EN / 3,025 RU                   |
| Localized development build used by browser gate        | `PASS`                                         |
| Real isolated Owner/Reviewer/factory-lineage Playwright | `PASS` — 3/3                                   |
| Axe serious/critical                                    | `PASS` — none in tested Owner/Reviewer screens |
| Keyboard/focus/Escape and candidate refresh persistence | `PASS`                                         |
| 320/390 horizontal overflow assertions                  | `PASS`                                         |
| Visual inspection at original resolution                | `PASS`                                         |
| `git diff --check`                                      | `PASS` before implementation commit            |

No expensive full production release gate or production runtime check was run.

## XLIFF audit

The previous large `messages.ru.xlf` diff was investigated between `e23b8096` and `1a188dff`:

- raw line diff was `+28,505 / -2,892`;
- semantic units changed from `2,882` to `3,006` (`149` additions, `25` removals);
- among IDs present in both revisions, only eight RU targets changed, all the intended R2B.2B
  rights/media labels listed in the package record.

The expansion was therefore mostly extraction/source/location synchronization and formatting, not
an uncontrolled rewrite of existing translations. Polish was patched minimally: its XLIFF diff is
`messages.xlf +63/-6` and `messages.ru.xlf +88/-12`, IDs remain stable, and parity passes.

## Visual evidence SHA-256

Evidence directory:
`artifacts/renovation-2026/R2B2B-POLISH-20261028-01/browser/real/` (ignored by Git).

| Capture                                          | SHA-256                                                            |
| ------------------------------------------------ | ------------------------------------------------------------------ |
| `01-create-model-light-1440.png`                 | `318d223f2fe2b6a35325ed8b764e332a107f9fa66d0304cd911e0ad4e1193ec3` |
| `01a-create-model-light-320-viewport.png`        | `0f415ac6bd5e7d7e32b3aaab7865ccf6bcb3f78086730fbd4b6cf94591c8b117` |
| `01b-empty-model-light-390-viewport.png`         | `af182e2f90a7517ced003757f7d47fae375d62426e8e377b99ec25ce05ada1b9` |
| `02-manual-upload-light-1440.png`                | `c800a49c24891274c15f977b6efeb3f58a562cec281b7e6a80a597ebe0b3760a` |
| `02a-manual-upload-light-390-viewport.png`       | `6157ab4fab37c39054b56dbbccb47d912c905ab5d440314d3100d1c513bfa590` |
| `03-processing-light-1440.png`                   | `4441a5fc0f759065db737ae14ec824fe7ce7af0b69ea8bef5e0dbd3fb32d0029` |
| `04-pending-review-light-1440.png`               | `bbe318259c053667d9e39b669bc7f53cc7f37eb3264ffe4da0c6be7ca8427ffb` |
| `04a-pending-review-light-390-viewport.png`      | `c0a6a8f396b8d0fead13fdd69bbfccfaae18bd644d642824ef8f89600729482d` |
| `05-approved-existing-candidate-light-1440.png`  | `49fcfa472c6900bfdbe2ab065ef2335fecae009b44824f3c01ad893602b74984` |
| `05a-candidate-selection-light-320-viewport.png` | `a9ce1a40a30db408a2faddf538f62587633b3b117a830733794d6114d74c7c83` |
| `05b-suitability-light-390-viewport.png`         | `15e80abcff340d7cc7aec21863d84d0a4c6d11a8bb836ab0624bb1b580c3fb03` |
| `06-suitable-record-draft-light-1440.png`        | `9967e2bee8bdc41c7a5fe36daeb53c3623bd26488bc588b45e246ce83a0ae40f` |
| `07-ready-to-publish-light-1440.png`             | `8345bc007fa833f88714d619ac1324d874a47c27665472e82fbf6db692eb9fde` |
| `07a-ready-to-publish-light-390-viewport.png`    | `e421809f12f4c34448c87d84bf7fec69597d15e57fff80b36e1b780d52cdc7f8` |
| `08-stale-conflict-light-1440.png`               | `b3d1a35b74513755acfee83d03095715e5e2c96ff1d8e09e38c1ac9802ca4b5a` |
| `09-published-light-1440.png`                    | `766e5738784fb076cf239f05a4aca60a5d6ff3bd1edcd51ead93f749b539bc87` |
| `10-replacement-staged-light-1440.png`           | `0e1d1f7f265fb57ebb241660518a37c1db431839e3e16053f82821d4b3d23411` |
| `10a-replacement-staged-light-390-viewport.png`  | `2b922512de41e6705475bddfc97687a26335fbb9b461a3d70dbb01e53c7b8ece` |
| `11-replacement-published-light-1440.png`        | `4cd935df5f4ddc713772e802be30e948cba37a47f9aa219c5e2f8e6ff682d95b` |
| `12-replacement-published-dark-1440.png`         | `f25b84d2da6c235403bcc309419a3ee9586993494f2a6e8e90b312576d8ebcb3` |
| `13-replacement-published-dark-768.png`          | `93f56a5bb08049f7993c8365dd91c353af633857052da16adcc79f6d45667920` |
| `14-replacement-published-ru-390-viewport.png`   | `f6df8eb63951f16aad826b94ba9725885cc24f286e541983bd3ff77db31c64e8` |
| `16-reviewer-read-only-light-1440.png`           | `619bb7524d4097f56fc64abdd6054d78bf6b0cb909c5e24474ff6aa7bb22ab97` |
| `16a-reviewer-read-only-light-390-viewport.png`  | `2b99070e94d0dcd71ab2b3832b4de32df2d2e218f7870088dcb9328aedcd17a9` |
| `17-factory-lineage-light-1440.png`              | `3b37300e94e11e174230bdc2995b4c128874baa246f026ec9e3c61edc47d26dd` |

## Quick Publish addendum and deferred work

The Owner-approved future interaction is documented in ADR-R2-003: **Save and publish** creates one
durable Owner authorization, then a narrow server worker completes the same independently audited
approval/selection/suitability/item-publication steps after technical processing. Fingerprints,
rights, concurrency, old-image preservation, idempotency, privacy and public DTO/derivative
verification remain mandatory. **Save as candidate** retains the ordinary deferred path.

No part of that orchestration is implemented here. The recommended next bounded package is
R2B.2C, subject to separate authorization. R2C remains after it and was not started.

## Remaining limitations and verdict

- Factory lineage is UI-contract coverage over a canonical candidate, not a factory pipeline run.
- Production, real Catalogue media and production migrations remain `NOT TESTED`.
- Broader batch queue/selection belongs to R2C; specialist-page polish remains later scope.

`PASS` is justified for this Polish slice: every named visual defect is corrected in the guided
workspace, the full frontend and real isolated security/publication path pass, screenshots were
visually inspected, and no role, privacy or publication guarantee was weakened. The package stops
here without Quick Publish or R2C implementation.
