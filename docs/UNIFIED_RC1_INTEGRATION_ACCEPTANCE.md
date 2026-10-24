# OMA VERSTAS RC-1 independent integration acceptance

Status: **BLOCKED — CORRECTIONS REQUIRED**

Tested application candidate: `56eefb067b3a7389a3706c1691767e614d97b6f0`

Branch: `codex/oma-unified-rc1`

Acceptance date: 2026-10-25

Scope: local QA only; no production access, push, merge, Selectel gate or deployment

The executable source tree was kept unchanged during acceptance. The verdict is blocked by one
critical evidence gap, not by an observed migration or application failure: the newest available
local Catalogue database snapshot predates the 52-record Saratov publication and the first nine
managed navigation logos. It is therefore impossible to independently prove the exact current
`52 published / 15 active logos` runtime state from that snapshot. A current protected snapshot or
the bounded read-only production preflight below is required before the Selectel release gate.

## 1. Candidate and environment

The audit started from a clean worktree at the exact requested SHA. Generated build output and this
QA document/evidence are separate from the tested application candidate.

| Component | Verified environment |
|---|---|
| Host | macOS 26.6.2, Apple Silicon, 8 GiB RAM |
| Node / npm | Node 24.19.0 / npm 11.17.0 |
| Rust | rustc/cargo 1.99.1 |
| Apple toolchain | Xcode 27.1, iOS SDK/Simulator 27.1 |
| Isolated data | PostgreSQL 18.6, Garage 2.3.0, Mailpit 1.31.0 in the dedicated `scale-model-collection-rc1-acceptance` Compose project |
| Schema | `20261023_0061` |

No production endpoint, database, storage bucket or user collection was accessed.

## 2. Acceptance matrix

| Area | Result | Evidence / limitation |
|---|---|---|
| Exact RC SHA and clean executable tree | PASS | Application source remained at `56eefb067b3a7389a3706c1691767e614d97b6f0`. |
| Migration `0060 -> 0061` | PASS | Isolated upgrade, downgrade to `0060`, and re-upgrade to `0061` completed cleanly. |
| Backend regression | PASS | 1,731 passed, 4 skipped, 0 failed in 573.42 s. |
| Frontend format / lint / i18n | PASS | Format and lint passed; RU/EN keys `2,829 / 2,829`. |
| Frontend unit | PASS | 87 files, 446 tests. |
| Production Web/PWA build | PASS | Initial bundle 636.78 kB; existing warning-only bundle/style budgets remain. |
| Browser regression | PARTIAL | Effective final result: 169 passed, 1 skipped, 1 failed. The remaining failure is RU public header overflow only at 320 px; 390/900/1440 pass. |
| Public routes / legal / login | PASS | `/`, localized roots, Catalogue, Apps, terms, privacy and login returned initial HTML under production CSP. |
| Apps page | PASS | Guest/auth RU/EN, light/dark, 390/900/1440, direct load/reload and real Web action passed; no IPA/DMG/TestFlight/App Store URL is rendered. |
| Catalogue `1042 -> 1198` | PASS | Counts, UUID reuse, media relations, idempotence, rollback and reapply verified on an isolated restored snapshot. |
| Exact current Saratov 52-publication state | NOT TESTED — BLOCKER | Available snapshot is schema `0046`, before the current publication records. |
| Exact current 15-active-logo runtime state | NOT TESTED — BLOCKER | All 15 source checksums match the v3 manifest; only the six new logos can be activated against the old snapshot. |
| Portable ZIP v1.3 round-trip | PASS | 22 physical items, duplicates, two collections, photos/checksums, prices/currencies/dates, restore, re-export, repeat apply and tenant isolation. |
| Portable ZIP negative validation | PASS | Tampered/unknown manifest entries, checksum mismatch, ZIP Slip, compression bomb, account-data ZIP and incomplete photo ZIP rejected. |
| Low-disk restore simulation | NOT TESTED | No deterministic quota/full-disk runtime fixture exists; see follow-up. |
| Local Collections / PWA offline | PASS | True Playwright offline context: local CRUD, photo, reload, edit, search/state, export and restore; zero collection mutations to API. |
| Service Worker isolation | PASS | No data groups; `/api/**` and `/health/**` excluded from navigation/cache; PWA test found neither in Cache Storage. |
| Community cross-account UI contract | PASS | Follow/feed/post/comment/notification/message/exchange/block/report/moderation browser regressions passed. |
| Server authorization / privacy | PASS | Exact-source backend suite covered tenant isolation, guest/private boundaries, role denial, ZIP isolation and social/messaging authorization. |
| Frontend runtime dependency audit | PASS | `npm audit --omit=dev --audit-level=high`: zero vulnerabilities. |
| macOS native | PASS | Fresh debug `.app` build, ad-hoc signature verification and process launch passed without deleting its data container. |
| iOS Simulator build/install | PASS | Fresh unsigned arm64 Simulator bundle built, installed over the existing app container and launched; embedded assets returned HTTP 200 in WKWebView logs. |
| iOS detailed CRUD / Files / Share | PASS (reused evidence) | Runtime/storage/file contracts did not change after the accepted iPhone XR and Simulator milestones; no destructive repeat was performed. |
| Physical iPhone | NOT RETESTED | Accepted iPhone XR / iOS 18.7.10 evidence is reused as allowed; this QA package did not reinstall the physical device. |
| Social metadata and image | PASS | Initial HTML, canonical/OG/Twitter, CSP, absolute HTTPS image, root public PNG and Web/native isolation verified. |
| External Telegram/WhatsApp/LinkedIn/VK card | NOT TESTED | Requires the future public deployment and cache refresh. |

The four backend skips are bounded and explicit: two live-mail integration cases require
`SMC_RUN_MAIL_TESTS=1`, and two infrastructure unit cases require a Docker CLI inside the read-only
backend test container. Mail delivery and Docker orchestration were not changed by RC-1. The full
suite otherwise ran against exact current source mounted read-only over the existing automation
image.

## 3. Black-box Web/PWA results

The production-like localized build was served with the repository production CSP and an
exact-source backend. The first 171-test browser run produced six failures. Five were caused by the
test gateway having no health upstream: `GET /health/live` returned 502, which deliberately mounted
the offline banner and added console errors. After starting the isolated backend those five exact
tests passed without changing code.

The one remaining reproducible failure is:

- RU anonymous registration header at **320 CSS px**: page `scrollWidth=348`, with the public `nav`
  and compact theme selector extending 28 px beyond the viewport;
- the same route at **390, 900 and 1440 px** has `scrollWidth == clientWidth`;
- English at all tested widths passes;
- the RC acceptance requirement named 390 px, so this is an important compatibility follow-up,
  not a data/security blocker.

Evidence:

- [320 px overflow screenshot](../artifacts/unified-rc1/integration-acceptance/ru-register-dark-320-overflow.png)
- [390 px bounded screenshot](../artifacts/unified-rc1/integration-acceptance/ru-register-dark-390.png)
- [browser matrix](../artifacts/unified-rc1/integration-acceptance/browser-matrix.json)

The full browser set independently exercised collection management, item/photo editing, Catalogue,
Wishlist, analytics, imports/exports, profile/public views, follows, Feed, Community posts,
comments, notifications, messages, Exchange, blocking/reporting/moderation and accessibility. These
UI tests use controlled HTTP fixtures; their corresponding server-side authorization and
persistence contracts were independently exercised by the real PostgreSQL backend suite.

## 4. Apps page

`/ru/apps` and `/en/apps` are public and remain reachable with Closed Alpha enforcement. The page
is bounded at 390/900/1440 px, works in both themes and locales, keeps native platforms in the honest
`testing` state, and exposes no fictitious native download URL. “Open Web version” enters the normal
localized authentication boundary. The page states that local and account data do not synchronize
automatically and that Portable ZIP is the explicit transfer path.

Screenshots:

- [Acceptance mobile light](../artifacts/unified-rc1/integration-acceptance/apps-390-light.png)
- [Acceptance desktop light](../artifacts/unified-rc1/integration-acceptance/apps-1440-light.png)
- [RC mobile dark](../artifacts/unified-rc1/apps/apps-en-mobile-dark.png)
- [RC desktop dark](../artifacts/unified-rc1/apps/apps-ru-desktop-dark.png)

## 5. Catalogue integrity

The source snapshot
`artifacts/catalogue-recovery-v2r4-correction/local-catalogue/pre-import-smc-local-20261014.dump`
was restored to a disposable database. It contained 1,042 items at schema `20261006_0046` and was
migrated with the current source to `20261023_0061`.

The versioned six-series manifest then produced:

| Check | Result |
|---|---:|
| Before apply | 1,042 items |
| Series created | 6 |
| New deterministic item UUIDs | 156 |
| Existing UUIDs reassigned | 157 |
| Provenance/source records | 313 |
| After apply | 1,198 items |
| DeAgostini | 641 items / 10 series |
| Duplicate `(series_id, issue_number)` groups | 0 |
| New item media/publication memberships | 0 / 0 |
| Second apply | 313 already applied; zero changes |
| Rollback | 1,042 items |
| Final reapply | 1,198 items |

All 228 media relations attached to moved existing UUIDs retained the same canonical relation hash
(`667af33f5d80b338fb38bb40ddad25fb`). A controlled `CollectionItem` link to one moved UUID retained
the same hash (`78a5a1d6a56138b5ac0872798e23f634`) through apply, rollback and reapply. The
six new logo originals were activated append-only in isolated Garage, and all 15 current source logo
files match the checksums pinned by `catalogue-navigation-logos-v3.json`.

The old snapshot contains neither the later publication rows nor the first nine managed logo rows.
Applying the versioned Saratov review manifests to it does not reproduce the exact current selected
media state (20 of 64 selected relationships match the later reviewed checksums). This is evidence
that the old snapshot is not a valid surrogate for current production, not evidence that RC-1
changed or damaged production. It is the reason for the blocked verdict.

`complete-reviewed-series-v1` remains fail-closed in source and regression tests. The six-series
manifest creates no media and no public cohort membership.

## 6. Production read-only preflight required to clear the blocker

Run this only in the later protected release process, after a fresh verified backup. No query below
was executed against production in this QA package.

1. Start a read-only transaction and record schema, totals and publication/logo counts:

   ```sql
   BEGIN TRANSACTION READ ONLY;
   SELECT version_num FROM alembic_version;
   SELECT count(*) FROM catalogue_items;
   SELECT count(*) FROM catalogue_media_cohort_publication_items;
   SELECT count(*) FROM catalogue_logos WHERE status = 'active';
   ```

2. Export the owner collection relation tuples client-side, sorted and without changing the DB:

   ```sql
   \copy (
     SELECT id, COALESCE(catalogue_item_id::text, 'NULL')
     FROM collection_items
     WHERE collection_id = '6969a92a-b84e-4163-837f-5f9b2c514114'
     ORDER BY id
   ) TO STDOUT WITH CSV
   ```

   Hash the exact exported bytes locally. Require 158 rows, 110 non-null Catalogue links and 110
   resolvable foreign targets. Record the tuple hash before any reconciliation.

3. Export all 52 Saratov cohort tuples `(catalogue_item_id, catalogue_media_id, decision_id,
   selection_id, content_sha256, selection_fingerprint)` in ordinal order and compare them to the
   versioned owner-reviewed manifests. Require the expected active cohort policy
   `complete-reviewed-series-v1`, no missing/extra item and no changed checksum.

4. Export all active Catalogue logos and require exactly the expected 15 target/checksum tuples.
   Verify their immutable storage objects and public derivatives without modifying status.

5. Run the six-series CLI in dry-run mode only and require exactly `6 / 156 / 157 / 313`:

   ```text
   smc-deagostini-six-series \
     --manifest reference/catalogue/deagostini-six-series-v1.json \
     --operator-ref <protected-release-id>
   ```

6. Stop before Selectel gate/apply if schema, the 158/110 tuple set, any Saratov checksum, logo
   checksum, UUID or dry-run count differs. Do not repair associations by prototype-name matching.

7. After the future confirmation-gated apply, repeat every export and require the identical owner
   tuple hash, 1,198 total items, 641 DeAgostini items, ten DeAgostini series, 52 exact publication
   tuples and 15 exact logo tuples before application promotion.

## 7. Portable ZIP and local/offline storage

The focused real-PostgreSQL round-trip uses 22 physical instances across two collections, including
duplicates, linked/unlinked Catalogue items, RUB/EUR/unknown prices, dates, characteristics, tags,
states and two same-named JPEG originals. Export -> restore -> re-export preserves item semantics,
photo SHA-256 values and duplicate cardinality. Repeating apply is idempotent and a second tenant
cannot inspect or apply the archive.

Unit validation additionally rejects manifest tampering, missing/unknown media, wrong checksums,
ZIP Slip, excessive compression ratio, account-data ZIP and the incomplete ordinary photo archive
`/Users/olegshaltaev/Desktop/каталог/photo/1.zip`. A deterministic quota/full-disk failure was not
simulated; this remains a bounded follow-up because normal and malformed-archive atomicity passed.

The PWA test used Playwright context-level network isolation, not host Wi-Fi. Local CRUD, photo,
reload, edit, export and restore continued offline. No local collection mutation was sent to an API.
The Service Worker configuration has no `dataGroups`; `/api/**` and `/health/**` are excluded and no
such URL appeared in Cache Storage.

## 8. Native compatibility

Fresh checks against the exact RC source:

- `cargo fmt --check`: PASS;
- `cargo clippy --all-targets -- -D warnings`: PASS;
- Cargo unit/doc tests: PASS (no Rust test cases are defined);
- native Angular build and Web/PWA output-isolation check: PASS;
- macOS debug `.app`: built at
  `frontend/src-tauri/target/debug/bundle/macos/OMA VERSTAS.app`, strict ad-hoc code signature PASS,
  bundle ID `com.omaverstas.client`, process launch PASS;
- unsigned arm64 Simulator build: PASS at
  `frontend/src-tauri/gen/apple/build/arm64-sim/OMA VERSTAS.app`;
- install-over-build and launch retained the existing Simulator data container; WKWebView resource
  logs show embedded assets served with HTTP 200.

The browser Service Worker is excluded from native output. Local mode remains embedded/offline,
account mode remains a separate system-browser handoff, and no sync engine or automatic photo upload
was introduced. The accepted physical iPhone XR / iOS 18.7.10 evidence remains applicable because
the RC changes after that milestone are Web metadata/Apps-page integration and do not change native
storage, picker/share, routing or signing contracts. Physical-device execution is not newly claimed.

## 9. Social preview

The approved file is unchanged:

- `frontend/public/brand/oma-verstas-social-preview.png`;
- PNG, 1,672 x 941;
- SHA-256 `a6c5e6478ecec621722b57d9f24a2f577007f574676f3e4eadb1a58398e360ab`.

Root, RU, EN and localized Apps initial HTML contain crawler-readable canonical, description,
Open Graph and Twitter/X `summary_large_image` metadata without Angular execution. URLs are absolute
HTTPS and contain no localhost. The root public asset is emitted at
`/brand/oma-verstas-social-preview.png`, returns `image/png`, and is excluded from the native output.
Production CSP keeps `script-src 'self'` and the root locale bootstrap is external.

Visual inspection at full size, 600 px width and a centered 1.91:1 crop keeps the wordmark, tagline
and vehicle readable with safe margins. Telegram, WhatsApp, LinkedIn and VK cache behaviour is
necessarily deferred until public deployment.

## 10. Privacy and authorization

The combined real-database backend suite and browser regression verified:

- anonymous and cross-tenant denial for private collections/media;
- User 2 cannot read User 1 private records or Portable ZIP restore jobs;
- user routes cannot self-assign Owner/Admin capabilities;
- moderator/reviewer/owner actions are authorized by the backend, not only hidden in the UI;
- import preview/apply never creates global Catalogue items;
- local photos and local collection mutations are not uploaded automatically;
- blocking/reporting/moderation and Exchange/message visibility remain separated;
- private API and health responses are absent from PWA Cache Storage;
- native support did not weaken browser CSRF, CORS or server authorization.

Community and Messaging/Exchange were enabled only in the isolated test environment. No production
feature flag changed.

## 11. Findings

### BLOCKER

**RC1-QA-001 — exact current Catalogue publication/logo runtime state cannot be independently
reconstructed from the available local snapshot.**

Reproduction: restore the newest repository-local pre-import dump; it is schema `0046`, has 1,042
items but predates cohort publication and managed logos. Applying later review manifests cannot
reconstruct all current selections and yields only 20/64 later-reviewed checksum matches.

Required next action: obtain a fresh protected production backup/sanitized snapshot and execute the
read-only preflight in section 6. If it produces exact 52/15 and stable 158/110 owner links, no code
change is implied and the same application SHA may proceed to the Selectel gate.

### IMPORTANT FOLLOW-UP

**RC1-QA-002 — RU public header overflows at 320 px.**

Open `/ru/register`, select dark theme and set viewport to 320 px. The theme selector makes the
document 348 px wide. At the required 390 px and wider it is bounded. Minimal corrective package:
adjust only the compact public-header wrapping/selector width and rerun the failing test plus the
390/900/1440 matrix; do not redesign the header.

**RC1-QA-003 — low-disk restore failure is not deterministically exercised.**

Normal, repeated and malformed ZIP transactions pass, but no local/OPFS quota exhaustion fixture
exists. Add a storage-adapter failure injection in a later bounded resilience package.

### NON-BLOCKING UX POLISH

- Existing Angular bundle/style budget warnings remain warning-only (636.78 kB initial bundle,
  below the 1 MB error threshold).
- Native list/form density remains intentionally deferred; owner already accepted functional native
  behaviour and this QA package did not redesign it.

## 12. Post-deployment checks (future package only)

After a later approved deployment, verify exact image digests/schema, health/live/ready, the
158/110 owner tuple hash, 52 publication tuples, 15 logo tuples, Catalogue 1,198/641/10 counts,
public Apps routes, root/RU/EN metadata and public PNG. Then perform one bounded account collection,
photo, import/export/restore and privacy smoke; check Telegram/WhatsApp/LinkedIn/VK previews with
cache refresh where available. Preserve current Closed Alpha and feature flags unless a separate
activation package explicitly changes them.

## Verdict

**BLOCKED — CORRECTIONS REQUIRED**

The executable candidate passed migrations, the complete backend/frontend regression, Catalogue
reconciliation, Portable ZIP, PWA offline and fresh native builds. It is not released to the
Selectel gate because the exact current 52-publication/15-logo runtime state has not yet been
independently proven from a current protected data snapshot. The 320 px RU overflow and low-disk
fixture are important but do not independently block the declared 390 px release surface.
