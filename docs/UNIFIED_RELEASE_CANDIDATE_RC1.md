# OMA VERSTAS unified release candidate RC-1

Status: **LOCAL RELEASE CANDIDATE — NOT DEPLOYED**  
Branch: `codex/oma-unified-rc1`  
Prepared: 2026-10-24

RC-1 combines the completed import, portable restore, local/offline Web/PWA, six-series Catalogue
expansion and Tauri macOS/iOS work in one linear source tree. It also adds crawler-visible social
metadata and the public Apps information page. RC-1 has not been pushed, merged, passed through the
Selectel release gate or deployed.

## Integrated history

The branch is based on `a017a7cdd0b5517f594331be5c75fd779e8d8be1`. The following accepted
milestones are direct ancestors; no synthetic merge or cherry-pick was required:

- `e2216e7` — Web/PWA local storage and offline workspace;
- `a5e44ee5406dfcdef2a1456e00921d823c5b8178` — six DeAgostini series;
- `c4e7cfe84495bc8db37d48a61009ae6f969d7ee8` — physical iPhone XR acceptance;
- `a017a7cdd0b5517f594331be5c75fd779e8d8be1` — Native Mobile UX polish.

The combined tree retains IMPORT-UX, Portable ZIP v1.3 restore, IndexedDB plus OPFS/fallback local
collections, the static-only PWA shell, native macOS/iOS shells and the explicit **On this device / In
your OMA account** boundary. Native account mode continues to open the web application in the
system browser. There is no automatic sync or implicit photo upload.

## Public Apps page

The public routes are `/en/apps` and `/ru/apps`. They are outside the authentication and Closed
Alpha guards and work for both guests and signed-in users. Compact entries were added to the public
header, every public footer, authenticated management navigation and the existing final onboarding
screen. The onboarding link is optional and does not introduce a step or alter completion state.

The centralized release contract is
`frontend/src/app/apps/apps-platform.config.ts`:

| Platform | RC-1 public state | Action |
|---|---|---|
| macOS | `testing` | No public download; `.app`/`.dmg` remain private test artifacts. |
| iPhone | `testing` | No IPA, Personal Team, TestFlight or App Store link. |
| Web/PWA | `available` | Opens the existing localized `/login` route; normal access controls apply. |

A native download action is rendered only when the status is `available` **and** a stable verified
public URL is present. Future activation therefore requires both fields to be deliberately changed,
the URL to be tested, and the relevant distribution/signing requirements to be complete. No Apple
credential, certificate, provisioning profile, local path or temporary signed URL is bundled.

The page explains local and account storage, offline operation, Portable ZIP and the absence of
automatic synchronization. Screenshots are under `artifacts/unified-rc1/apps/` for EN light desktop,
RU dark desktop, EN dark mobile and RU light mobile. The page was visually reviewed at 1440, 900 and
390 CSS pixels without horizontal overflow.

## Social link preview

The owner-provided source is preserved byte-for-byte at
`docs/branding/assets/compositions/oma-verstas-social-preview-source.png`. The public
asset is an exact byte-for-byte copy at `frontend/public/brand/oma-verstas-social-preview.png`
(PNG, 1672 × 941; SHA-256
`a6c5e6478ecec621722b57d9f24a2f577007f574676f3e4eadb1a58398e360ab`). It uses the approved
green field, OMA wordmark, existing car illustration and one Russian tagline; RU/EN titles and
descriptions remain localized HTML metadata rather than duplicated inside the image.

The build emits crawler-readable metadata directly in the initial HTML for `/`, `/en/`, `/ru/`,
`/en/apps` and `/ru/apps`: canonical, description, Open Graph title/description/image/type/url/site
name/locale/image dimensions/alt, and Twitter/X `summary_large_image` title/description/image/alt.
The image uses the stable absolute URL
`https://omaverstas.com/brand/oma-verstas-social-preview.png`, is copied to the web output root and is
excluded from native output. Angular JavaScript is not required for crawlers to read it.

After a future deployment, verify the final HTTPS responses with `curl` before asking Telegram,
WhatsApp, LinkedIn or VK to refresh their cached previews. External cache refresh is intentionally
not claimed by this local package.

## Catalogue integrity evidence

The reconciliation was repeated against a fresh isolated restore of the local 1,042-item Catalogue
snapshot, migrated to schema `20261023_0061`:

- dry run: six series, 156 creates, 157 UUID-preserving reassignments, 313 provenance records;
- apply: 1,198 total Catalogue items and 153 records remaining in the original main series;
- second apply: 313 already applied, zero creates or reassignments;
- rollback: 1,042 items restored;
- reapply: 1,198 items, 641 DeAgostini items and ten DeAgostini series;
- all 228 existing media relationships to moved UUIDs survived;
- a controlled private `CollectionItem` link to a moved UUID survived apply, rollback and reapply;
- the 156 newly created identities have zero media and zero publication memberships;
- the six managed logo definitions and checksums remain pinned in the v3 logo manifest;
- the two conflicting UAZ colour rows remain deferred.

`complete-reviewed-series-v1` remains fail-closed. The import does not activate vehicle media,
change review decisions or run the illustration planner.

## Production data preflight contract

Production is not accessed by RC-1. Before the later release, use the protected operator account and
run this read-only gate after a fresh verified backup:

1. Resolve the permanent owner account by the already recorded exact user ID **and** exact email; do
   not infer it from spelling or use a smoke account.
2. Record a sorted tuple for every one of its physical items:
   `(collection_item_id, catalogue_item_id)` including `NULL`, plus a SHA-256 of the canonical tuple
   list. Require 158 physical rows, 110 non-null links and 110 resolvable Catalogue UUIDs.
3. Confirm that every linked UUID exists before reconciliation and that none of the 157 reassigned
   UUIDs is replaced by a new identity. Record the six-series dry-run result and require exactly
   `6 / 156 / 157 / 313`.
4. Stop before apply if any count, UUID, tuple hash, FK or manifest checksum differs. Do not repair
   production links heuristically.
5. After the confirmation-gated reconciliation, repeat the same tuple export. Require the same 158,
   110, the identical tuple hash, 1,198 Catalogue items, 641 DeAgostini items and ten DeAgostini
   series. Validate FK integrity and sample the owner-visible linked releases before application
   promotion.

The versioned manifest, logo files and public social asset are repository inputs. No future deploy
depends on `/Users/olegshaltaev/...` or another untracked owner path.

## Migration and release boundaries

Schema head is `20261023_0061`. Migration `0060 → 0061` adds the tenant-owned
`portable_restore_jobs` table and indexes; isolated downgrade/upgrade returned cleanly to head. The
six-series reconciliation itself is confirmation-gated data work and adds no migration.

Future release order:

1. freeze the reviewed RC commit and run the full Selectel gate without GitHub Actions;
2. create and verify the required database/object-storage backup and protected deployment record;
3. run the 158/110 read-only preflight above;
4. publish digest-pinned backend/worker and edge images and require zero Critical/High findings;
5. migrate `0060 → 0061`, run the bounded six-series dry run, then confirmation-gated apply and
   checksum-pinned logo activation;
6. deploy the exact images, verify health and the 158/110 tuple hash, then smoke changed routes,
   social metadata, Catalogue, import/restore and existing user data.

Application rollback may use the prior image while retaining the additive 0061 schema. Catalogue
data rollback is a separate explicit operation: it must stop if a newly created identity has gained
user or media dependencies. A database restore is reserved for a proven integrity failure and uses
the normal protected restore/quarantine runbook. Native applications are not distributed by this
release, so they have no production rollback surface.

## Local acceptance summary

The final local candidate produced these results:

- backend: 1,729 tests passed in the full run and the two mount-dependent repository-source checks
  passed when rerun with the required read-only `/backend` mount; four expected skips and no
  application failure;
- frontend: formatting and lint PASS, RU/EN parity `2,829 / 2,829`, 87 unit files and 446 tests
  PASS, production Web/PWA build PASS and production dependency audit reports zero vulnerabilities;
- browser: all 15 Apps/import/export scenarios PASS; the bounded authentication, Catalogue,
  analytics, Wishlist and local/offline regression set also PASS after addressing two integration
  harness gaps (mock isolation from the production Service Worker and the restored-job endpoint);
- PWA: EN/RU local persistence, true offline CRUD/photo/export and offline Portable ZIP restore
  PASS. The localized Service Worker manifest is regenerated after crawler metadata injection and
  its final `index.html` hashes match exactly;
- social metadata: crawler-visible HTML, absolute image URL, `image/png`, original `1672 × 941`
  dimensions and Web/native output isolation PASS;
- native: Rust formatting, Clippy with warnings denied, Cargo tests and native Angular output PASS;
  unsigned local macOS `.app` build PASS at
  `frontend/src-tauri/target/debug/bundle/macos/OMA VERSTAS.app`;
- iOS: unsigned `aarch64-sim` Tauri/Xcode build PASS at
  `frontend/src-tauri/gen/apple/build/arm64-sim/OMA VERSTAS.app`.

The production Web build retains pre-existing warning-only bundle/style budgets (initial bundle
636.78 kB, below the 1 MB error threshold). The already accepted physical iPhone XR evidence is
reused because this package does not change the native storage, file, routing or signing contracts;
another physical-device run is not inferred or claimed.

During integration, the PWA connectivity probe was also corrected from unsupported `HEAD` to the
backend's documented `GET /health/live`; without that correction a healthy server was displayed as
offline. No backend, schema or production state was changed.

## Findings at RC-1 handoff

### Blocker

None known after the local acceptance gates.

### Important follow-up

- Run the independent pre-release integration review before any Selectel gate.
- Public macOS distribution still requires a stable download channel plus suitable Developer ID
  signing/notarization; iPhone distribution still requires an approved TestFlight/App Store or
  another supported channel.
- External social-preview caches can be validated only after the public edge is deployed.

### Non-blocking UX polish

- Continue native list/form visual refinement only after the independent RC review; it is not part
  of this stabilization candidate.

## Security gate recovery checkpoint

The first immutable release selection,
`720afba7741b70183f2613883e4e52fde3f0dbd8`, stopped safely during the Selectel gate before any
backup, staging, migration, Catalogue apply or production deployment. The completed backend
portion reported 1,731 passing tests and four expected skips, while the mandatory Python
dependency audit rejected transitive development dependency `filelock==3.32.3` for
`CVE-2026-112940`, `CVE-2026-112913` and `CVE-2026-112907`.

The bounded recovery pins the first fixed release, `filelock==4.2.1`, in the development dependency
group used by `pip-audit[filecache]` and regenerates `backend/uv.lock` through `uv`. No production
runtime dependency, application code, schema, Catalogue manifest or media asset changes as part of
this correction. A locked installation resolves `filelock==4.2.1`, and the repeated dependency
audit reports no known vulnerabilities. The failed gate evidence is retained under its original
SHA and is not reusable by the successor immutable release candidate, which requires a complete
new Selectel gate.

The successor candidate `2fd58bbc98315f0db1964cef5c2b6c9786c9ba9d` passed the dependency audit
and every backend/static/frontend check reached before Playwright, then stopped without publishing
images or changing production when the browser matrix reported 13 failures. The bounded correction
replaces three global `networkidle` waits with page-specific readiness, makes the import/export
fixture cover URL suffixes deterministically, and removes the confirmed 320/360 px public-header
and collection-filter overflow. No API, database, Catalogue or native-storage contract changes.
After a fresh localized production-like build, the affected browser matrix reports 40 PASS and one
expected skip. This correction creates another immutable SHA and requires a complete new Selectel
gate; neither earlier gate result is reusable.

The next candidate, `b9aed3c7dfc7464e0b204026aac910b6115a8336`, again passed the backend,
static-analysis, dependency, localization, unit and production-build stages, but its Playwright
stage stopped on three remaining Linux/Chromium regressions. Production was still unchanged and no
image was published. A gate-equivalent local container established the bounded causes: the account
storage notice retained a no-wrap desktop layout at 320/360 px, and one export fixture could reach
an unmocked live endpoint and remount its page. The correction stacks that notice vertically on
phone widths, constrains the Collections host to the available width, and gives the product-UX
fixture a fail-closed fallback API route. The overflow assertions now retain route and offending
element diagnostics without rejecting intentionally scrollable internal tab controls. The exact
three previously failing scenarios pass in the Debian/Chromium gate image. This creates a further
immutable candidate; no evidence from `b9aed3c7dfc7464e0b204026aac910b6115a8336` is reusable for its
full gate.

Candidate `2c8b59e84e23c89fc48156635ccc9785136a7950` closed the browser regressions and
passed the complete backend suite (`1,731 passed`, four expected skips), Python dependency audit,
frontend formatting/lint/localization/unit/build checks, frontend dependency audit and the full
Playwright matrix (`170 passed`, one expected skip). The gate then stopped before image publication
at the P7.5 edge foundation smoke because that legacy smoke still required the pre-RC literal
`<title>OMA VERSTAS</title>`. The built root and localized shells correctly contain the RC-1
crawler-visible Social Preview titles already covered by the dedicated metadata tests. The bounded
correction updates only the edge smoke's exact EN/RU title expectations; it does not change runtime
HTML, application code, schema, Catalogue data or production. A successor immutable SHA and full
gate remain mandatory.

