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

The application is arm64, has bundle identifier `com.omaverstas.client`, minimum macOS 13.0 and an
ad-hoc local signature with hardened runtime. `codesign --verify --deep --strict` passes both the
direct `.app` and the copy mounted from the compressed read-only DMG. It is deliberately not
Developer ID signed or notarized.

## iOS generation and signing

After the owner installs full Xcode and opens it once to install the iOS platform:

1. Select Xcode for command-line builds:
   `sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer`.
2. Accept the Xcode licence when prompted and verify `xcodebuild -version` and
   `xcrun --sdk iphoneos --show-sdk-path`.
3. Install CocoaPods with the owner-approved package manager and verify `pod --version`.
4. From `frontend/`, run `npm run tauri -- ios init --ci`.
5. Run the Simulator target first. Do not claim physical-device evidence from this step.
6. For a personal iPhone, open the generated project in Xcode, select the owner's Apple ID team,
   keep the `com.omaverstas.client` bundle identifier (or choose an explicitly approved unique
   development suffix), connect the unlocked trusted iPhone and select **Run**.

A free personal team is sufficient for development installation on the owner's device but has
limited provisioning lifetime. TestFlight and App Store distribution require the separate paid
Apple Developer Program and are not authorized by this package.

Current host blocker evidence: `xcode-select -p` resolves only to
`/Library/Developer/CommandLineTools`; `xcodebuild`, the `iphoneos` SDK and `simctl` are unavailable;
`pod` is absent; code-signing identity count is zero; and no iPhone is visible to `idevice_id`.
`xcodegen` and `libimobiledevice` are installed, but they do not replace Xcode or CocoaPods. The
available free disk fell to approximately 13 GiB during native builds, so installing full Xcode
without first freeing substantial space would be unsafe. A bounded `tauri ios init --ci` stopped at
the missing CocoaPods prerequisite before creating an iOS project.

## Acceptance matrix

| Client          | Local data                                                        | Photos                              | Portable ZIP                                        | Offline                                                     | Account mode                                                         |
| --------------- | ----------------------------------------------------------------- | ----------------------------------- | --------------------------------------------------- | ----------------------------------------------------------- | -------------------------------------------------------------------- |
| Web/PWA         | PASS by automated regression                                      | PASS                                | PASS                                                | PASS                                                        | PASS by existing web tests                                           |
| macOS           | PASS — 30-item restore, edit, search and full-restart persistence | PASS — 30/30 reopened after restart | PASS — native open/save round trip and 32 checksums | PASS — process-isolated network denial, offline edit/export | System-browser account boundary PASS; embedded login NOT IMPLEMENTED |
| iOS Simulator   | NOT TESTED — full Xcode missing                                   | NOT TESTED                          | NOT TESTED                                          | NOT TESTED                                                  | NOT TESTED                                                           |
| Physical iPhone | NOT TESTED — Xcode/signing/device unavailable                     | NOT TESTED                          | NOT TESTED                                          | NOT TESTED                                                  | NOT TESTED                                                           |

Update this matrix only from target-specific executable evidence. Chromium Playwright is not native
WKWebView evidence.

## Data recovery boundary

Local collections live in the application's WebView data container, not in cache. OMA does not
encrypt this data itself. Application removal can remove the container. Portable ZIP v1.3 is the
explicit backup and transfer mechanism; there is no automatic upload, merge or synchronization.

## Automated verification recorded for this candidate

- Angular: 86 files / 437 unit tests passed; lint passed; EN/RU parity is 2,771 / 2,771.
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
- The final macOS offline smoke kept the host and Codex connection online while launching only the
  release app under a macOS sandbox profile that denies network operations. The same profile denied
  a control `curl` at DNS resolution, while the unsandboxed host returned HTTP 200 from
  `/health/live`. Under that isolation, the app started from embedded assets, reopened all 30 items
  and photographs, saved an offline edit and exported another v1.3 ZIP. That archive contains one
  collection, 30 items and 30 media/photo records, preserves the offline edit and passes all 32
  recorded checksums.
- Full npm development-tool audit still reports six existing toolchain findings (1 low, 2 moderate,
  3 high) in Angular CLI/Vite/Vitest/MCP build tooling. They are not shipped runtime dependencies;
  resolving them requires a separately reviewed toolchain upgrade rather than a native-shell pin
  bypass.

The ordinary localized build continues to report the existing Angular bundle/style budget warnings;
the initial bundle is 617.77 kB against the 500 kB warning budget. This is a warning, not a hidden
native build failure.
