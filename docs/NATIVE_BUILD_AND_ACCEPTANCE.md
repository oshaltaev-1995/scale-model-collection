# OMA VERSTAS native build and local acceptance

**Package:** native macOS + iOS local candidate

**Branch:** `codex/native-macos-ios`

**Distribution status:** local development only; no push, deployment, TestFlight or App Store work

## Catalogue illustrations in native builds

The desktop and mobile packers require a separate clean card and watermarked enlargement
for every generated catalogue cover and execution colour. New snapshots can use the
catalogue export with both rendition grants. To convert a reviewed, assembled edition
of 1536 × 1024 illustrations, pass the derived WebP directory and a new output directory
to the following command from `frontend/`. The directory contains `map.json`, which
maps each source filename to the `url` and `zoom_url` filenames produced by the
catalogue processor. All three filenames use the SHA-256 digest of their respective bytes.

```sh
node tools/prepare-catalogue-renditions.mjs "$SOURCE_PACK" "$RENDITIONS" "$NEW_PACK" YYYY-MM-DD
export OMA_CATALOGUE_DIR="$NEW_PACK"
node --test tools/prepare-catalogue-renditions.test.mjs
```

Verify the two locales and one model with multiple colours. Check that the selected colour
persists when enlarged. Personal collection photos retain their own framing and unmarked
viewer. Neither the old illustration files nor the conversion map belongs in the app.
The installed edition takes precedence over cached releases that lack separate enlargements.

## Prerequisites

The JavaScript toolchain is pinned by the repository to Node 24.19.0 and npm 11.17.0. The native
shell additionally uses the Rust 1.99.1 toolchain pinned by `rust-toolchain.toml`, plus the Tauri
prerequisites for the target platform.

macOS builds require Apple Command Line Tools. iOS generation and builds additionally require the
full Xcode application, an installed iOS SDK and Simulator, CocoaPods and a development signing
identity for a physical device. Installing Rust iOS targets does not replace Xcode.

The verified host toolchain is Xcode 27.1 (`27A9275`), iOS SDK/Simulator 27.1, CocoaPods 1.17.0,
Rust 1.99.1 and the `aarch64-apple-ios`, `aarch64-apple-ios-sim` and `x86_64-apple-ios` targets.

## Local commands

From `frontend/`:

```sh
npm ci
npm run i18n:check
npm test
npm run lint
npm run build:native
npm run tauri -- build --bundles app
npm run tauri -- build --bundles dmg
```

The native Angular build disables the browser Service Worker because application assets are already
embedded in the native bundle. The normal `npm run build` continues to build the installable PWA.

Generate the synthetic, non-production Portable ZIP used for native persistence acceptance with:

```sh
npm run fixture:native -- "/absolute/output/oma-native-acceptance-v1.3.zip"
```

The fixture contains 30 physical models, one synthetic image per model, two currencies, duplicates
and former ownership states. It contains no owner or production data.

## macOS installation

1. Build the `.app` or `.dmg` with the commands above.
2. Keep the application in a stable location before entering local data. The signed/notarized public
   distribution workflow is intentionally out of scope.
3. Launch OMA VERSTAS and choose **On this device**.
4. Import the synthetic acceptance ZIP, close the application completely and reopen it.
5. Confirm 30 models and their images remain present, edit one model while disconnected, then export
   a new Portable ZIP using the native save dialog.

The local development build is not notarized. Gatekeeper behavior on another Mac is not part of this
local package and must not be bypassed as evidence of a public distribution build.

Local artifacts created on 2026-10-23:

- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/OMA VERSTAS 0.1.0 local.app`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/OMA VERSTAS 0.1.0 local.dmg`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/oma-native-acceptance-v1.3.zip`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/oma-native-macos-export-v1.3-20261023.zip`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/oma-native-macos-offline-export-v1.3-20261023.zip`

Additional iOS Simulator artifacts created on 2026-10-24:

- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/OMA VERSTAS 0.1.0 iOS Simulator 20261024.app`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/oma-native-ios-simulator-roundtrip-v1.3-20261024.zip`

Physical iPhone XR evidence created on 2026-10-24:

- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/iPhone XR physical smoke 20261024/OMA VERSTAS 0.1.0.2 iPhone XR.ipa`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/iPhone XR physical smoke 20261024/iphone-xr-smoke-portable-v1.3.zip`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/iPhone XR physical smoke 20261024/iphone-xr-smoke-1.jpg` through `iphone-xr-smoke-9.jpg`
- `/Users/olegshaltaev/Documents/OMA VERSTAS Native Artifacts/Native Mobile UX 20261024/OMA VERSTAS 0.1.0.5 iPhone XR.ipa` (SHA-256 `93bb061d754c4cc81a44c6c483d2378a42169183c7f21dc58973d1ca3e31f13f`)

The application is arm64, has bundle identifier `com.omaverstas.client`, minimum macOS 13.0 and an
ad-hoc local signature with hardened runtime. `codesign --verify --deep --strict` passes both the
direct `.app` and the copy mounted from the compressed read-only DMG. It is deliberately not
Developer ID signed or notarized.

## iOS generation and signing

The generated Xcode project is:

`frontend/src-tauri/gen/apple/oma-verstas.xcodeproj`

Generate or refresh it only from the source candidate:

1. Select Xcode for command-line builds with
   `sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer` and accept its licence.
2. Verify `xcodebuild -version`, `xcrun --sdk iphoneos --show-sdk-path` and `pod --version`.
3. From `frontend/`, run `npm run tauri -- ios init --ci` if the project has not yet been generated.
4. Build the unsigned Apple Silicon Simulator bundle with
   `npm run tauri -- ios build --debug --target aarch64-sim --no-sign --ci`.
5. Run the Simulator target first. Do not claim physical-device evidence from this step.
6. For a personal iPhone, open the generated project in Xcode, add the owner's Apple ID under
   **Xcode → Settings → Accounts**, select the personal team under **Signing & Capabilities**,
   keep the `com.omaverstas.client` bundle identifier (or choose an explicitly approved unique
   development suffix), connect the unlocked trusted iPhone, trust the Mac and select **Run**.

For a package build with embedded assets, use:

```sh
npm run tauri -- ios build --debug --ci --export-method debugging
```

Install the exported IPA through Xcode, or extract its `Payload/*.app` and install that app bundle
with `devicectl`. A `tauri ios dev` build intentionally loads its frontend from the Mac and is not
offline acceptance evidence.

A free personal team is sufficient for development installation on the owner's device but has
limited provisioning lifetime. TestFlight and App Store distribution require the separate paid
Apple Developer Program and are not authorized by this package.

Physical-device signing and installation are complete on the owner's iPhone XR running iOS 18.7.10.
The owner selected a free Personal Team in Xcode, created the local development identity/profile,
enabled Developer Mode and explicitly trusted the profile on the device. No Apple ID, team ID,
certificate, private key or provisioning profile is committed. The Personal Team installation has
the normal limited provisioning lifetime and is not a TestFlight/App Store distribution build.

## Acceptance matrix

| Client          | Local data                                                                                          | Photos                                               | Portable ZIP                                                                     | Offline                                                                             | Account mode                                                                      |
| --------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Web/PWA         | PASS by automated regression                                                                        | PASS                                                 | PASS                                                                             | PASS                                                                                | PASS by existing web tests                                                        |
| macOS           | PASS — 30-item restore, edit, search and full-restart persistence                                   | PASS — 30/30 reopened after restart                  | PASS — native open/save round trip and 32 checksums                              | PASS — process-isolated network denial, offline edit/export                         | System-browser account boundary PASS; embedded login NOT IMPLEMENTED              |
| iOS Simulator   | PASS — native create/edit, 30-item restore and IndexedDB survival across restart/install-over-build | PASS — system picker plus 30/30 ZIP photos persisted | PASS — Files import, Share Sheet export, integrity check and re-import (1/30/30) | NOT TESTED under target-isolated network denial                                     | System-browser boundary covered by unit tests; executable handoff NOT TESTED      |
| Physical iPhone | PASS — two local items persisted across terminate/relaunch and install-over-build                   | PASS — two system-picker photos reopened             | PASS — Share Sheet export, ZIP integrity and 4/4 recorded checksums              | PASS — launch/read/write/search/stats/export in Airplane Mode with Wi-Fi on and off | PASS — owner confirmed the signed build opens account login in the system browser |

Update this matrix only from target-specific executable evidence. Chromium Playwright is not native
WKWebView evidence.

## Data recovery boundary

Local collections live in the application's WebView data container, not in cache. OMA does not
encrypt this data itself. Application removal can remove the container. Portable ZIP v1.3 is the
explicit backup and transfer mechanism; there is no automatic upload, merge or synchronization.

## Automated verification recorded for this candidate

- Angular: 86 files / 442 unit tests passed; lint passed; EN/RU parity is 2,792 / 2,792.
- Browser regression: EN and RU local collection flows plus the real network-off PWA Portable ZIP
  round trip passed (3/3 focused Playwright scenarios).
- Native/PWA isolation: both localized builds passed; PWA output retains `ngsw`, native output has
  no Service Worker; production npm dependency audit reports zero vulnerabilities.
- Rust/Tauri: `cargo fmt --check`, Clippy with warnings denied and `cargo test` passed; the release
  `.app` build passed.
- The synthetic Portable ZIP contains 1 collection, 30 items, 30 PNG photographs and 33 archive
  members. `unzip -t`, counts and checksums passed. No production or owner collection data is in it.
- The release `.app` restored that fixture through the native picker, displayed all 30 photographs,
  edited and searched an item, preserved the edit and collection after a full window close/reopen,
  and exported a new v1.3 archive through the native save dialog. The exported archive contains one
  collection, 30 items and 30 media/photo records; all 32 recorded file checksums pass.
- A custom-protocol route-loop found during this executable smoke was corrected. The root bootstrap
  now loads a physical localized `index.html` and a CSP-compatible external shim restores the logical
  Angular route before bootstrap. RU/EN switching was then verified in the release `.app` without a
  blank screen or reload loop.
- Full Xcode 27.1, iOS SDK/Simulator 27.1 and CocoaPods 1.17.0 subsequently passed project
  generation and an unsigned arm64 Simulator build. The iOS project requests no camera, microphone,
  location or contacts permission and retains the minimal Tauri capability set. In `iPhone Duo`, a
  local collection and item were created, a photo was selected through the system Photos picker and
  the WebKit container retained one collection, one item and one photo after a complete process
  restart and installation of a newer build over the existing app.
- The first iOS process-restart smoke exposed a second custom-protocol lifecycle defect: a logical
  path written into WebView history could be restored as a non-existent physical bundle resource.
  Native routing now uses Angular hash location while keeping the physical localized `index.html`
  path stable. The output-isolation check rejects a regression to physical-path rewriting.
- iOS Files imported the 30-item/30-photo v1.3 fixture, then the native Share Sheet exported a
  176,296-byte archive to Files. The archive contains 33 members, passes `unzip -t`, has SHA-256
  `60c4449e34e63fec1009b459e6d4c835c27496c3f916cec34bd3adc47ccb7402`, and re-imported as a new
  30-item/30-photo collection. Both restored collections survived a complete terminate/relaunch.
  The iOS Share Sheet is intentional: direct Tauri dialog + filesystem writes are avoided on iOS
  because the document-provider path can finalize as a zero-byte file. macOS retains its native
  save-dialog path.
- The final macOS offline smoke kept the host and Codex connection online while launching only the
  release app under a macOS sandbox profile that denies network operations. The same profile denied
  a control `curl` at DNS resolution, while the unsandboxed host returned HTTP 200 from
  `/health/live`. Under that isolation, the app started from embedded assets, reopened all 30 items
  and photographs, saved an offline edit and exported another v1.3 ZIP. That archive contains one
  collection, 30 items and 30 media/photo records, preserves the offline edit and passes all 32
  recorded checksums.
- A signed embedded-assets build was installed on an iPhone XR with iOS 18.7.10. The owner created
  one collection with two physical models and two photographs, then confirmed persistence after a
  complete terminate/relaunch. Search and local statistics worked. Share Sheet export succeeded in
  Airplane Mode both with Wi-Fi left on and with Wi-Fi disabled; the Mac remained online throughout.
  The resulting Portable ZIP v1.3 contains one collection, two items and two photographs, passes
  `unzip -t`, and all four recorded byte-size/SHA-256 checks pass. Its archive SHA-256 is
  `3eed66c3af4723f8249b860d474bf024482c3f0da7627bf585f60d24cebd7b5e`.
- Installing build `0.1.0.2` over the accepted iPhone build retained the same application data
  container and both test items. The stale generated iOS icon set was replaced with the approved OMA
  app-icon master; all 18 source/generated PNGs are synchronized, contain no alpha channel, and the
  corrected home-screen icon was confirmed by the owner. The signed IPA passes strict `codesign`
  verification and has SHA-256
  `170e2b33357afacdaee9b6d527b67a2b485ffc90a5a768705e7106a7b74a1a8f`.
- The native mobile UX candidate adds a compact local/account header, localized theme control,
  collapsed storage/restore/create disclosures, balanced statistics, photo-aware human-readable
  item cards and grouped editing actions. `viewport-fit=cover` plus a centralized native root
  contract protect the status bar, landscape side insets, footer and home indicator without
  per-screen fixed padding. The arm64 Simulator bundle launched from embedded assets in portrait
  and landscape; the release-like macOS `.app` rebuilt, passed strict code-signature validation and
  reopened its existing 30-item collection. Signed physical builds were installed over the
  accepted iPhone application without uninstalling it; the final owner-accepted polish build is
  `0.1.0.5`.
- Physical XR review found and closed three final presentation/integration defects: the theme
  control is now one accessible circular glyph whose transparent native select opens the three iOS
  choices; the storage disclosure no longer acquires a column-axis flex basis; and the OMA account
  button opens the existing login route in the system browser. The account failure was traced to a
  missing Tauri `opener:allow-open-url` command permission while the URL scope was already present.
  The fix retains `opener:allow-default-urls`, so only the existing `http`, `https`, `mailto` and
  `tel` schemes are allowed. The owner confirmed all three corrections and retained models/photos
  on build `0.1.0.5`.
- Focused mobile Playwright passed EN and RU at 390 px, including create, edit, photo persistence,
  localized cards, theme switch, a real offline reload, delete confirmation, no API mutations and
  no horizontal overflow (2/2). Browser-native visual surrogates for RU/EN and light/dark plus the
  Simulator capture are stored outside Git in the dated Native Mobile UX artifacts folder under the
  owner's Documents directory.
- The production dependency audit reports zero vulnerabilities. The transitive Zod runtime finding
  is pinned to fixed patch 4.6.7 through an npm override without upgrading Angular. Development-only
  audit findings remain separate from the shipped runtime audit: 8 total (1 low, 3 moderate and 4
  high), all under build/test tooling rather than runtime dependencies. Resolving those findings
  requires a separately reviewed Angular CLI/build and Vitest patch update.

The ordinary localized build continues to report the existing Angular bundle/style budget warnings;
the current initial bundle is 635.74 kB against the 500 kB warning budget. This is a warning, not a
hidden native build failure.

The dedicated native mobile UX/safe-area polish package is implemented and accepted by automated
mobile regression, embedded-assets Simulator execution, macOS native regression and owner review on
the physical iPhone XR. Build `0.1.0.5` retained local data and photographs, kept content clear of
the status bar and home indicator, exposed a working theme picker and opened account mode in the
system browser. No synchronization, embedded native login or public distribution was introduced.
