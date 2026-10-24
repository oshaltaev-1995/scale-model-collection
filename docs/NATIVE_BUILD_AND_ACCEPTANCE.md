# OMA VERSTAS native build and local acceptance

**Package:** native macOS + iOS local candidate

**Branch:** `codex/native-macos-ios`

**Distribution status:** local development only; no push, deployment, TestFlight or App Store work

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

A free personal team is sufficient for development installation on the owner's device but has
limited provisioning lifetime. TestFlight and App Store distribution require the separate paid
Apple Developer Program and are not authorized by this package.

Current physical-device blocker evidence: the complete Xcode/iOS/CocoaPods toolchain and generated
project now exist, but the signing identity count is zero, no Apple development team is configured
and no physical iPhone is visible to Device Hub or `devicectl`. The iPhone XR therefore remains a
manual signing/device checkpoint, not a failed application build. The installed iOS 27.1 runtime
offers the `iPhone Duo` simulator; older simulated iPhone device types are not compatible with that
runtime. This does not imply incompatibility with the real iPhone XR on iOS 18.7.9 because the app's
minimum iOS version is 16.4.

## Acceptance matrix

| Client          | Local data                                                                                          | Photos                                               | Portable ZIP                                                                     | Offline                                                     | Account mode                                                                 |
| --------------- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Web/PWA         | PASS by automated regression                                                                        | PASS                                                 | PASS                                                                             | PASS                                                        | PASS by existing web tests                                                   |
| macOS           | PASS — 30-item restore, edit, search and full-restart persistence                                   | PASS — 30/30 reopened after restart                  | PASS — native open/save round trip and 32 checksums                              | PASS — process-isolated network denial, offline edit/export | System-browser account boundary PASS; embedded login NOT IMPLEMENTED         |
| iOS Simulator   | PASS — native create/edit, 30-item restore and IndexedDB survival across restart/install-over-build | PASS — system picker plus 30/30 ZIP photos persisted | PASS — Files import, Share Sheet export, integrity check and re-import (1/30/30) | NOT TESTED under target-isolated network denial             | System-browser boundary covered by unit tests; executable handoff NOT TESTED |
| Physical iPhone | NOT TESTED — device/signing identity unavailable                                                    | NOT TESTED                                           | NOT TESTED                                                                       | NOT TESTED                                                  | NOT TESTED                                                                   |

Update this matrix only from target-specific executable evidence. Chromium Playwright is not native
WKWebView evidence.

## Data recovery boundary

Local collections live in the application's WebView data container, not in cache. OMA does not
encrypt this data itself. Application removal can remove the container. Portable ZIP v1.3 is the
explicit backup and transfer mechanism; there is no automatic upload, merge or synchronization.

## Automated verification recorded for this candidate

- Angular: 86 files / 439 unit tests passed; lint passed; EN/RU parity is 2,771 / 2,771.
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
- The production dependency audit reports zero vulnerabilities. The transitive Zod runtime finding
  is pinned to fixed patch 4.6.7 through an npm override without upgrading Angular. Development-only
  audit findings remain separate from the shipped runtime audit: 8 total (1 low, 3 moderate and 4
  high), all under build/test tooling rather than runtime dependencies. Resolving those findings
  requires a separately reviewed Angular CLI/build and Vitest patch update.

The ordinary localized build continues to report the existing Angular bundle/style budget warnings;
the current initial bundle is 619.32 kB against the 500 kB warning budget. This is a warning, not a hidden
native build failure.
