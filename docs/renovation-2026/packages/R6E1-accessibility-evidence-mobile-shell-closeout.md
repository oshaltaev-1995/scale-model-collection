# R6E.1 — Accessibility Evidence & Mobile Shell Closeout

**Date:** 2026-11-01 (Europe/Helsinki)

**Status:** local `PASS`; independent acceptance pending

**Exact base:** `2374187e52dcca9ac6708c3f4122a02049d4d816`

**Package branch:** `codex/renovation-r6e1`

**Tested application:** `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Boundary

R6E.1 is the bounded corrective package requested after independent review of R6E evidence. It
fixes the mobile Menu contrast cascade and one contrast defect found while repeating the required
cross-browser Axe matrix, strengthens the evidence harnesses, repeats the PhotoViewer and Community
journeys atomically, and corrects an R6D documentation overclaim. It does not redesign the product,
change route, role, privacy, publication or persistence semantics, or start R7A.

The application diff from the exact base is four frontend files, `23` insertions and `5` deletions:

- `frontend/src/app/app-shell.global.scss` — shell-specific Menu normal, hover, focus-visible and
  open-state foreground/background/border rules, without `!important`;
- `frontend/src/app/app.spec.ts` — Escape close and exact focus restoration regression;
- `frontend/src/app/collections/collections-page.scss` — 24 CSS px minimum Collection-title
  target height;
- `frontend/src/app/admin/admin-page.scss` — active-status foreground uses the themed semantic
  success token after Firefox dark-mode Axe exposed a `2.91:1` state.

There is no backend, schema, migration, auth, product-state, dependency or lockfile change.

## Finding → correction → regression map

| Finding                                                                                                                     | Correction                                                                                                                                                                                                                                  | Direct evidence                                                                                                                                                                                          |
| --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Mobile Menu Light hover inherited the generic light button hover while retaining white text, producing about `1.0885:1`.    | Add sufficiently specific shell rules for normal, pointer hover, keyboard focus-visible and active/open foreground, background and border; no `!important`.                                                                                 | Retained red baseline `1` failure; final `44/44` Chromium, `22/22` Firefox and `22/22` WebKit assertions; minimum measured ratio `9.6002:1`.                                                             |
| The earlier theme harness could continue without ThemeSelector and named captures from requested rather than applied theme. | Missing ThemeSelector is fatal; every capture records requested/actual theme plus canvas/text/control colours; filenames use actual theme; normal captures move the pointer away.                                                           | `32` originals and raw state JSON: Chromium 320/390 and representative Firefox/WebKit 390, Light/Dark, four states.                                                                                      |
| The previous PhotoViewer evidence combined runs and described a local `img.src` replacement too strongly.                   | One retained run begins with zero matching private media, uploads through UI/Garage/worker, verifies exact derivative access and cleans the exact graph. The forced broken-source check is explicitly labelled `UI error-state simulation`. | `45/45` assertions, real ready derivative in Chromium/WebKit, UI simulation at WebKit 390, guest `401`, other user `404`, one row and `11/11` known object deletions.                                    |
| The previous Community evidence had recovery ancestry.                                                                      | One final retained run creates a new unique post through keyboard/UI and real API, then reacts, saves, opens/returns and exactly removes that graph.                                                                                        | `12/12` assertions; POST `201`; exact post/reaction/save residual counts all zero.                                                                                                                       |
| R6E called 720×450 CSS + DPR 2 a 200% equivalent, but the earlier evidence was too narrow.                                  | Keep the honest `200%-equivalent geometry` claim and add route-specific main/control/intersection/clipping/overlap/document+component overflow/keyboard/content checks to all 14 route families.                                            | `171/171` assertions and `14` distinct originals. Actual browser/text zoom remains open.                                                                                                                 |
| Axe incomplete nodes were grouped too broadly.                                                                              | Map every raw node to deterministic selectors, foreground/background or compositing endpoints, ratio, screenshot/state and disposition; dynamic Menu states are measured separately.                                                        | `240/240` nodes mapped, `240` pass, `0` unresolved; 14 scans across all three engines with zero violations.                                                                                              |
| Target classifier excluded all anchors and did not prove the short Collection title targets.                                | Separate inline text links from standalone anchors, retain checkbox/label and deterministic spacing exceptions, and give Collection titles a 24 px minimum.                                                                                 | Full `625`-target inventory; `260` anchors, `251` standalone, `9` inline, `78` checkbox boxes, `3` associated-label and `103` spacing exceptions, `0` failures; two Collection titles at minimum `24px`. |
| R6D claimed helper coverage for post/comment/result/image without source/tests.                                             | Narrow the historical package/report and current status/backlog/contract to the real full matrix: follower/profile/item/collection/saved-entry. Keep pre-existing record/variant forms separate.                                            | `localized-count.ts` and its spec; RU/EN parity `3784/3784`; no unused counters added.                                                                                                                   |

## Mobile Menu and theme contract

The final harness treats theme identity and interaction state as measured facts:

- ThemeSelector absence is a hard failure;
- `html[data-theme]` must equal the requested Light/Dark state before each sample;
- every sample stores computed foreground, rendered background, border, canvas, outline, expansion
  state and deterministic contrast;
- filenames use actual theme, and pointer hover is a separate explicitly named state;
- Escape closes the drawer and restores focus to the exact Menu opener.

Assertion counts are not combined across engines: Chromium has `44`, Firefox `22`, WebKit `22`.
The `32` measured states comprise Chromium at 320 and 390 in both themes and four states, plus
Firefox/WebKit at 390 in both themes and four states. All have text contrast at least `9.6002:1`.

## Axe incomplete disposition

The final representative matrix contains 14 scans: Chromium `8`, Firefox `3`, WebKit `3`. All have
zero violations. The raw `240` incomplete contrast nodes remain preserved and are mapped one for
one:

| Deterministic group                            | Nodes |    Minimum evaluated ratio | Disposition                                  |
| ---------------------------------------------- | ----: | -------------------------: | -------------------------------------------- |
| shell/sidebar gradient, including select cases |   146 |                 `4.5889:1` | pass                                         |
| Catalogue placeholder background image         |    16 |                 `5.4623:1` | pass                                         |
| public-profile gradient                        |     5 |                 `5.2927:1` | pass                                         |
| obscured settled node                          |     2 |                   `7.75:1` | pass                                         |
| Collections pseudo-state                       |     6 |                 `6.4249:1` | pass                                         |
| `aria-hidden` non-text glyph                   |    65 | not a text-contrast target | pass after named parent/control verification |

The separate Menu state harness closes the dynamic normal/hover/focus/open gap. During the first
Firefox dark Admin scan, the active status was a real `2.91:1` failure; the application correction
uses the themed success token, and the retained final matrix has zero violations. No raw incomplete
node is silently discarded or automatically promoted.

## Atomic retained journeys

### PhotoViewer

The exact final media ID is `2c614eb2-9404-4942-b616-bc6aa00b91ec`. The run proves zero initial
private-media rows, keyboard opening of Manage photos, a real upload/finalize, real worker
processing to ready, `display_image.source=personal`, real protected derivative bytes, named-dialog
focus entry/containment, exact Escape and visible-Close focus restoration, 390 px reflow, and real
derivative rendering in Chromium and WebKit. Guest access returns `401`; another authenticated user
gets `404`.

The narrow WebKit error capture is an explicit UI error-state simulation, not a claimed signed or
private-delivery outage. Cleanup removed the one media row and completed `11/11` exact known object
deletions; follow-up database and deterministic object checks are zero/absent.

### Community

The retained run created exact post `38a97fcb-e866-4d95-bb1e-82b9e46339a8` through keyboard
composer interaction and a real `201` API response. The reader used keyboard activation for
reaction, save and discussion navigation; Back restored the exact source focus. Cleanup removed the
exact reaction/save/post graph, including the product's redacted tombstone, and final post,
reaction and save row counts are all zero. No post from an interrupted run was reused.

## Reflow and target-size methodology

The reflow claim is intentionally limited to **200%-equivalent geometry**: a 720×450 CSS viewport,
device pixel ratio 2 and 1440×900 physical output. It is not actual browser zoom or text zoom.

All `14` route/layout families pass `171/171` assertions: Login, Register, Catalogue detail, legal
privacy, Collections, physical Item, Analytics, Community, Messages, Notifications, Saved,
Media Review Owner, Owner Admin and Media Review Reviewer. Each route checks named main content,
route-specific primary control, intersection after required scrolling, clipping/overlap, document
and component overflow, native keyboard activation, retained text/actions and settled images.

Actual 200% browser/text zoom, physical touch targets, physical Safari/iPhone and screen-reader
interaction remain deferred and are not closed by this geometry or target classifier.

## Gates and stop boundary

- focused Angular: `93/93` in `6/6` files;
- full Angular: `778/778` in `102/102` files;
- lint, scoped Prettier, application diff check and RU/EN `3784/3784`: pass;
- optimized localized web and native builds: pass at `692.87 kB / 162.13 kB`, a
  `+0.30/+0.13 kB` delta from R6E; the configured initial `500 kB` warning and component `4/8 kB`
  thresholds are unchanged;
- each build emits the same `24` warnings: one inherited initial-bundle warning and 23 inherited
  component-style warnings; no threshold was raised and no style was moved globally;
- PostgreSQL role/privacy replay: exact node IDs
  `tests/integration/test_private_media.py::test_private_upload_processing_gallery_tenant_and_delete`
  and
  `tests/integration/test_p4_7_privacy_security_audit.py::test_phase4_owner_endpoints_are_tenant_isolated_and_private_media_stays_owner_only`,
  `2 passed`;
- sole/current Alembic `20261031_0071`; `alembic check` clean; no migration;
- exact fixture/object cleanup passed; `oma-r6e1` containers, volumes and network were removed;
  ports `18110`, `13910`, `11035`, `18035`, `55442`, `14310` are absent.

Evidence is retained under `artifacts/renovation-2026/R6E1-20261101-01/`; its portable screenshot
and payload manifests enumerate all originals and files. Production, actual browser/text zoom,
VoiceOver/NVDA, physical Safari/iPhone, native-device runtime and release behavior remain
`NOT TESTED`. Cumulative R6 is not declared accepted here, and R7A did not start.
