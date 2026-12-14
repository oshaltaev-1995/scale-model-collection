# AVD Models: local preparation and selective production transfer

Date: 15 December 2026. Reviewed source commit: `01e129600fb8`.

The local AVD catalogue was prepared, independently reviewed and selectively appended to production. **624 Items are publicly available**, including **309 approved illustrations** and **315 image placeholders**, plus one shared navigation logo. The real commit receipt, exact object readbacks and independent production data verification all passed. Application UI deployment is outside this data-transfer operation; the browser observations below retain that distinction.

## Scope and identity

| Record or asset                                | Frozen scope |
| ---------------------------------------------- | -----------: |
| Reviewed SourceRecords                         |          625 |
| Canonical publication-eligible Items           |          624 |
| Approved, locally published Item illustrations |          309 |
| Canonical Items with an image placeholder      |          315 |
| Supplied illustrations independently reviewed  |          315 |
| Supplied illustrations retained on visual HOLD |            6 |
| Shared default manufacturer logo               |            1 |
| Exact original/derivative/logo storage objects |        1,238 |

`1376AVD` remains announcement-only evidence: its SourceRecord is `needs_review`, with no Item, media, reviewed candidate hash, review time or application time. A publisher advertisement confirms the announced MAZ-502 code; it does not establish that the kit was released. A different MAZ-502 SKU cannot substitute for it.

`1075KIT` is accepted as a documented early retail edition, separately from `1077KIT`. The reviewed brown packaging, physical parts, differing decals and dated discussion support that distinction. No readable factory-printed 1075 code, exact release date or complete mould equivalence is asserted. See [the independent identity report](2026-12-14-AVD-TWO-IDENTITY-CHECKS.md).

Full SKU suffixes remain significant. An SKU is not automatically a historical model number; a prototype year is not a kit release date. An illustrated assembled kit and painting scheme do not establish a factory-finished colour. Missing facts remain absent.

## Illustration acceptance and remaining HOLDs

All 315 supplied **normalized final masters**, at 1536 × 1024, received individual full-image review against selected exact-SKU references. Contact sheets and supplier PASS labels were not acceptance evidence by themselves. Original generator files were not present in the supplied package, so inspection of those originals is not claimed.

The 309 accepted assets passed the normal local media processing, rights-declaration, suitability and publication workflow. External photographs were used for factual verification; they were not copied into public artwork, and verification did not establish permission for their generation reuse. The six held images remain excluded from publication; their canonical model cards use placeholders.

| SKU                                  | Concrete visual issue requiring correction or stronger evidence                                                                                                |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `1010KIT` — MTO-AT, ZIL-157K         | The lower front side hatch is materially smaller than the hatch on the exact workshop-body reference.                                                          |
| `1177KIT` — MAZ-6422                 | The visible livery reads «РОСИЯ», with one С; the exact reference reads «РОССИЯ».                                                                              |
| `1316AVD` — MAZ-200 live-fish tanker | The illustration has three tank lids; the exact assembly instruction shows four separate cap assemblies.                                                       |
| `1370AVD` — AKT-3.25, 133GYa         | Two distinct parallel discharge barrels/openings on the miniature appear merged into one telescoping barrel.                                                   |
| `1450AVD` — AKDS-70, 200             | An extra rear axle and an extra side-window bay were added: the reference supports two axles, five upper windows and four large side windows behind the entry. |
| `4067AVD` — KA-30 aerosled           | Four passenger windows follow the triangular cab window; the exact body, instruction and glazing support three per side.                                       |

The 315 placeholders are the complete canonical image gap, including these six visual HOLDs. The separate `1376AVD` source HOLD is not an additional public card or placeholder.

## Shared logo and local UI

The AVD navigation artwork has a native SVG master made from deterministic **Russo One vector outlines**, with the font's OFL-1.1 licence recorded. The project-created «AVD / MODELS» sign uses the existing OMA VERSTAS navigation style. It is not presented as an official manufacturer mark or partnership claim. Its raster delivery files use the normal logo workflow and one language-neutral **default** slot shared by RU and EN.

The accompanying UI work is in source and the local preview only. Saratov cards now align the image with the compact maker/title group, keep execution and colour controls together, show a clear native-select chevron, retain accessible colour targets and distinguish “choose a colour” from a missing image or loading error. Shared catalogue image actions support hover and keyboard focus; touch controls remain available. No execution/colour combinations were invented for other manufacturers.

The new layout and image-action UI have **not been deployed as an application update** in this operation. Moving catalogue data does not deploy frontend/backend application images. Collections and personal-photo upload remain closed in the new local UI; this package changes no feature gates. The currently deployed legacy production UI still shows collection actions, as observed after the data audit. It must not be described as having the new local collection gates.

Local review captures are retained under the ignored evidence directory:

- `work/saratov-layout-avd-20261214/screenshots/avd-local-desktop.jpg`
- `work/saratov-layout-avd-20261214/screenshots/avd-local-mobile.jpg`
- `work/saratov-layout-avd-20261214/screenshots/avd-local-mobile-en.jpg`
- `work/saratov-layout-avd-20261214/screenshots/zoom-desktop-hover.jpg`
- `work/saratov-layout-avd-20261214/screenshots/zoom-mobile-touch.jpg`

These are local preview evidence, not production screenshots.

## Transfer contract and safeguards

The [selective append contract](../../development/CATALOGUE_SELECTIVE_APPEND_CONTRACT.md) transfers the exact new manufacturer closure from source schema `20261213_0086` into the existing target schema `20261117_0080`. It preserves new Catalogue UUIDs and appends rows; it does not restore an older full database, merge existing releases, copy accounts or alter personal collections. Historical nullable source actor foreign keys are scrubbed. A new audit records the real authorizing target Owner and exact package.

The final v3 data bundle has file SHA-256:

`11737a795dc654b98929feafdfc19a6c90d8823d9ddecb96f76411f9a4c2a09b`

Its semantic SHA-256 is:

`9963bb0f1d218dee085a2bc145b4cebdc142afe8b0e3080ad166f2f634c84f91`

The only v3 package change is removal of source `created_at`/`updated_at` from 20 existing dependency assertions: 19 Brands and one Scale. Their UUIDs and semantic values match the target exactly. Brand assertions retain `id`, `name`, `normalized_name`; Scale assertions retain `id`, `denominator`, `display_name`. All canonical rows, objects and other bundle fields remain identical to the earlier reviewed package. All 1,238 unchanged asset hardlinks, file sizes and SHA-256 values were independently checked. Actual target reference history remains covered by the full target-state and before/after digests.

The transfer validates complete foreign-key closure, reviewed source candidates, exact current Item/media/rights/selection/suitability/publication fingerprints and allowed schema projection. It reserves **all new relational rows and uniqueness claims in one uncommitted transaction before any object PUT**. Every target object key must be absent, even if an existing object's bytes would be identical. Logo keys bind to the reserved new Logo UUID; no target write enters an unreserved logo-operation namespace.

Each intended object write is recorded in a new private, fsynced journal before PUT, followed by exact byte readback. A database rollback can leave journalled new orphan objects; there is no automatic overwrite, adoption or deletion. A matching committed audit is required for idempotent replay. The actual S3-compatible capability check showed that conditional creation could not be assumed, so the accepted path uses database reservations rather than an unproved `If-None-Match` guarantee.

Existing canonical/private rows remain in server-side invariant digests. Only operational audit/job/rate-limit/schema-version/worker-heartbeat tables are excluded. The heartbeat exclusion does not exempt catalogue or user history. Production invocation requires pinned operator modules, exact target identity, a fresh exact plan and a SHA-bound verified backup attestation. Operator guards remain active with Python optimization enabled. The backup identity binding is explicitly a host-verified operator attestation, not an invented field in native backup metadata.

The local durable journal must survive until it and the report have been copied to host evidence, on either success or failure. Container deletion/recreation or application deployment must not remove that journal first. A late verification/reporting failure is not proof of database rollback: the committed audit remains authoritative.

## Validation and evidence boundaries

| Check                          | Result and boundary                                                                                                                                                                                                                                            |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Focused UI suite               | **180 passed** in six suites. Earlier 125-test results overlap and are not added to this count.                                                                                                                                                                |
| Backend selective-append suite | **50 distinct tests passed**. The final three reference cases were rerun after test-fixture hardening; they are part of the 50, not three additional cases.                                                                                                    |
| Source checks                  | Ruff, mypy and relevant frontend formatting/lint/build checks passed in their scoped records.                                                                                                                                                                  |
| Full actual-package rehearsal  | Dedicated test database and owned disposable object bucket: 624 Items, 625 SourceRecords, 309 public media, 1,238 exact object readbacks, 127 protected hashes unchanged and 243 concurrent worker heartbeats. Receipt replay and owned-bucket cleanup passed. |
| Independent operator guards    | Nine pure guard checks passed with optimization level 2, without service calls.                                                                                                                                                                                |
| Independent v3 artifact review | Only the permitted reference-timestamp omissions; unchanged core/runner, exact semantic dependencies and unchanged asset bytes confirmed.                                                                                                                      |

The full-package rehearsal preceded the v3 dependency projection. The v3 implementation has the full 50-test scoped result plus three exact-final-file reference-case reruns; that distinction is retained rather than claiming another unperformed full-package rehearsal. The reference tests demonstrate that different source/target dates are accepted without replacing target history, a wrong semantic identity is refused, and a target timestamp edit after preflight still invalidates the plan.

Earlier failed fixture runs remain evidence of test preparation, not successful validation. The final tests choose dates relative to actual fixture history and unique renamed identities, so repeated focused runs still exercise a real intervening change.

Ignored local evidence includes `hover-tests.log`, `selective-append-final-tests-v3b.log`, `semantic-reference-final-fixture-tests.log`, `actual-package-0080-reservation-rehearsal-v2.json` and the independent review receipts under `work/saratov-layout-avd-20261214/avd-intake/`. They contain the detailed fingerprints and boundaries. Credentials, account identifiers, private row contents, backup secrets and absolute user paths are intentionally omitted from this tracked report.

## Production execution — committed and independently verified

The exact v3 target preflight passed. The authorized operation committed all **6,832 new rows** and installed **1,238 exact storage objects**, after checking the bound verified full-bucket backup and the pinned target plan. No schema migration, account import, existing-row update or application deployment was performed. The committed audit matches the semantic package fingerprint.

The fsynced journal records all 1,238 verified object writes. The operator report, journal and baseline were copied to persistent host evidence immediately after success; private local copies were then fetched and checked. Their SHA-256 values are:

| Evidence                            | SHA-256                                                            |
| ----------------------------------- | ------------------------------------------------------------------ |
| Full successful target preflight    | `c9be761ffa3d93e4a894a81345a9c3b3fd6e615277645a8f615c9a579f12a02d` |
| Successful apply report             | `a4891971ea96614dc771cbde85ce18b72f32ecc98a56ddfb08bddd5e2f922120` |
| Durable object journal              | `c19557909e6aa24ff4dfc9b10d7aff45906ba0fa823737a3787e18b3db713e17` |
| Independent production verification | `937de15f3e0ec6c2e988143bea120ffebcdec89e9f12cdf1a9b4fe122fbd179c` |

The independent verifier used read-only SQL, storage GETs and public HTTP, without login or mutations. Before the later Owner browser review, all **127 protected pre-existing table hashes** matched the exact preflight baseline. All 6,832 imported rows matched the allowed target-schema projection, and all 20 existing semantic dependencies matched. Source status is exactly 624 applied records plus the held `1376AVD` record with no Item or media.

All 1,238 production storage objects passed SHA-256, byte-size and full raster decoding, including the 309 pinned normalized PNG masters and 928 public WebP derivatives/logo files. All **1,248 RU/EN Item HTTP responses** succeeded; all **309 public illustrations** fully decoded, all **315 image placeholders** matched the approved gap, and the shared default logo was active. The verifier returned **PASS with zero failures**. This is data/publication verification, not a claim that every legacy production feature passed a browser audit.

The subsequent Owner browser review visibly confirmed the AVD maker count, logo and sample `1001KIT` illustration. RU desktop and EN 390 × 844 layouts showed no horizontal overflow; no JavaScript console errors were observed. The existing production UI also displayed **Add to collection** actions and an **exchange availability could not be loaded** notice. Those are material observations from the legacy deployed application, not features enabled by this data append. The exchange error's cause was not established in this bounded readback. The new local UI was not silently deployed to hide or repair them, and no collection action was clicked.

Production browser captures and the scoped readback receipt are retained under `work/saratov-layout-avd-20261214/screenshots/`. Ordinary Owner navigation and locale changes happened only after the independent protected-data comparison, so its preservation result is not misrepresented as a promise that later legitimate session activity cannot change account metadata.

The user delivery folder contains the exact frozen v3 data/assets, the PNG/SVG logo, a model index, a sanitized publication receipt and checksums. Research photographs, account/session files, operator credentials and private preflight contents are excluded. The local UI before/after captures remain a separate deliverable.
