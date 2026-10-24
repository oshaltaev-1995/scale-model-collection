# OMA VERSTAS native macOS + iOS architecture

**Decision date:** 2026-10-23
**Status:** Accepted local foundation and mobile UX contract; macOS, iOS Simulator and physical
iPhone XR acceptance passed.

## Decision

Use Tauri 2 as a thin native shell around the existing localized Angular application. The browser
PWA, macOS application and iOS application keep one UI and one local domain model. The native shell
embeds immutable Angular assets and adds only narrowly scoped system integration for file open/save,
external URLs, platform detection and desktop window state. iOS exports use the platform Share
Sheet because a user-selected Tauri document-provider path can be finalized as a zero-byte file;
macOS continues to use the native save dialog and scoped filesystem write.

Local collections continue to use the versioned `oma-verstas-local` IndexedDB database. Photos use
OPFS when the actual WebView exposes a working origin-private file system and the existing IndexedDB
`ArrayBuffer` fallback otherwise. This is an intentional reuse of the tested Portable ZIP v1.3
contract, not an assumption based on desktop Safari. A native filesystem or SQLite adapter will be
introduced only if an executable WKWebView persistence test fails on a target platform.

The native build disables Angular Service Worker registration. Assets are embedded in the app and
must start without a network connection. It writes to a separate native `dist` tree so building a
native shell cannot replace the PWA output or remove its Service Worker. Browser PWA behavior
remains unchanged. Native Angular navigation uses hash location so the physical localized
`index.html` resource remains stable across iOS scene/WebView restoration; browser routing remains
path-based.

## Storage and account boundary

- **On this device:** IndexedDB plus OPFS/fallback in the application WebView data directory. This is
  application data, not cache. Uninstalling the app can remove it, so Portable ZIP remains required.
- **In the account:** the existing HTTPS web application and server-managed Secure HttpOnly session.
- No automatic upload, merge or two-way sync exists. Portable ZIP is the explicit transfer boundary.
- Native file access is limited to user-selected open/save paths. There is no shell plugin and no
  arbitrary home-directory scope.

The first native package opens account mode in the system browser. Embedding account mode inside the
custom-protocol WebView would make the existing same-origin cookie/CSRF contract cross-origin. It is
not acceptable to weaken SameSite, CORS or CSRF globally. A future embedded account mode therefore
requires a separately tested native-session design or an isolated remote WebView with no native IPC
capabilities.

## Native mobile presentation contract

The native shell exposes one compact, persistent workspace header with two explicit destinations:
**On this device** and **OMA account**. The local destination stays inside the embedded application;
the account destination is labelled as an external handoff and opens the existing HTTPS service in
the system browser. It never implies upload or synchronization. Language and `System | Light |
Dark` remain first-class controls with touch-sized focus states.

`viewport-fit=cover` and the native root class establish one safe-area boundary for the shell. The
sticky header consumes the top inset; the main layout, footer and long-form actions consume the
appropriate side and bottom insets. Individual feature screens must not add guessed fixed status-bar
padding. The local collection workspace uses the shared mobile spacing, surface, control and action
tokens while keeping browser/PWA presentation independent.

Local storage warnings, the Portable ZIP recovery boundary and the absence of OMA application-level
encryption remain visible in compact disclosures. Item cards show a photo thumbnail when available,
human-readable identity data and localized lifecycle state; missing values do not produce technical
separator strings. Forms group identity, purchase, collection status, notes and photographs, with a
primary save action and a separately confirmed destructive action.

## Security

- Tauri CSP is enabled; scripts remain `self` only.
- The main local WebView receives only dialog, selected-file read/write, safe URL opener, OS platform
  read and desktop window-state permissions.
- No shell execution, unrestricted filesystem scope, updater, location, contacts, microphone or
  camera capability is present.
- Portable ZIP v1.3 keeps its existing size, expanded-size, member-count, compression-ratio,
  checksum, path traversal and relationship validation.
- Local collections are not encrypted by OMA. Device encryption and OMA application encryption are
  different controls.

## Feasibility evidence

The source candidate contains Angular 22.2.1, Node 24.19.0/npm 11.17.0 and the completed local
IndexedDB/OPFS/Portable ZIP implementation. Tauri CLI/API 2.12.4 and current official plugins are
pinned in the frontend lockfile. Rust stable 1.99.1 and Apple iOS Rust targets are installed locally.

The host now has full Xcode 27.1, iOS SDK/Simulator 27.1, CocoaPods 1.17.0 and the required Rust iOS
targets. `tauri ios init --ci` generated a source-controlled Xcode project and an unsigned arm64
Simulator build succeeds. Executable iOS evidence confirms IndexedDB plus OPFS/fallback persistence
across process restart and install-over-build. It also confirms a Files import and Share Sheet
export/re-import round trip for a Portable ZIP v1.3 fixture containing one collection, 30 items and
30 photos. The exported archive passes its ZIP integrity check and all data persists after a
complete relaunch. The native container remains distinct from browser and server data.

No Apple ID, certificate, provisioning profile or development team is committed. A local Personal
Team identity/profile was used to sign and install the embedded-assets build on the owner's iPhone XR
running iOS 18.7.10. Executable evidence now covers local create/edit, two Photos-picker images,
persistence across terminate/relaunch and install-over-build, search/statistics, and Share Sheet ZIP
export in Airplane Mode with Wi-Fi both on and off. The exported one-collection/two-item/two-photo
archive passes all recorded integrity checks. The subsequent mobile-polish candidate centralizes
safe-area handling, introduces the compact local/account navigation model and replaces the technical
local list/form presentation. The owner accepted signed build `0.1.0.5` on the physical XR after
confirming the compact theme picker, storage disclosure geometry, retained local data and the
system-browser account handoff. The latter required the existing URL allowlist plus the narrowly
scoped Tauri `open_url` command permission; arbitrary shell or filesystem access remains disabled.

Official references used for this decision:

- [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/)
- [Tauri Content Security Policy](https://v2.tauri.app/security/csp/)
- [Tauri dialog plugin](https://v2.tauri.app/plugin/dialog/)
- [Tauri filesystem plugin](https://v2.tauri.app/plugin/file-system/)
- [Tauri iOS code signing](https://v2.tauri.app/distribute/sign/ios/)
- [Tauri iOS document-provider zero-byte issue](https://github.com/tauri-apps/plugins-workspace/issues/1976)
- [Apple Web Share in Safari and WKWebView](https://developer.apple.com/videos/play/wwdc2019/518/?time=347)

## Rejected alternatives

- A Swift rewrite duplicates the domain/storage implementation and violates the shared-code goal.
- Capacitor is not selected while Tauri desktop feasibility remains viable; reassess only if Tauri
  iOS WKWebView storage or file transfer fails with executable evidence.
- A new SQLite domain model is premature before WebView persistence is tested.
- Remote production content inside a privileged local WebView is rejected.
