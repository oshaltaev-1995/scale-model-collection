# R6E.1 — Accessibility Evidence & Mobile Shell Closeout run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r6e1`

**Exact base:** `2374187e52dcca9ac6708c3f4122a02049d4d816`

**Tested application:** `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`

**Application commits:**

- `8ee81fde083aadc53b7aa3bd4462b8090dee8a62` — mobile Menu state cascade, focus regression and
  Collection-title target size;
- `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37` — themed Owner Admin active-status contrast found by
  the repeated Firefox dark Axe run.

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

R6E.1 corrects the confirmed mobile Menu Light-hover contrast defect and replaces ambiguous R6E
evidence with retained, reproducible and honestly scoped runs. The Menu now preserves its shell
foreground/background/border across normal, pointer-hover, keyboard-focus and open states in both
themes. The final minimum deterministic text contrast is `9.6002:1`, compared with the retained red
baseline of about `1.0885:1`.

The repeated Axe matrix also found a real Firefox dark Owner Admin active-status contrast defect at
`2.91:1`; it was fixed through the existing themed success token and is absent from the final
matrix. No role, privacy, publication, route, backend or schema contract changed.

## Exact executed evidence

### Browser engines and Menu/theme

Playwright `1.62.1` used Chromium `151.0.7922.34`, Firefox `153.0` and WebKit `26.5`.

| Engine   | Assertions | Captures | Final failures |
| -------- | ---------: | -------: | -------------: |
| Chromium |       `44` |     `16` |            `0` |
| Firefox  |       `22` |      `8` |            `0` |
| WebKit   |       `22` |      `8` |            `0` |

Every capture records requested and actual `html[data-theme]`, computed canvas/text/control
background/border, state and contrast. Missing ThemeSelector is fatal. Normal screenshots move the
pointer away; hover screenshots are separately named; Escape restores exact Menu focus.

### Axe and deterministic incomplete mapping

- 14 final scans: Chromium `8`, Firefox `3`, WebKit `3`;
- violations: `0` in every engine;
- raw incomplete nodes: Chromium `136`, Firefox `53`, WebKit `51`, total `240`;
- mapped nodes: `240/240`; pass `240`; fixed-at-classification `0`; unresolved `0`;
- groups: shell/sidebar gradient `146`, Catalogue background-image placeholder `16`, public-profile
  gradient `5`, obscured settled `2`, Collections pseudo-state `6`, decorative aria-hidden glyph
  `65`;
- the raw scan, exact selectors/computed/composited colours/ratios/screenshots and classification
  remain in the archive. Menu pseudo-states are covered by the separate state harness.

### Reflow and target size

The method is **200%-equivalent geometry**, not actual zoom: 720×450 CSS, DPR 2, 1440×900 physical
output. Fourteen distinct route/layout families pass `171/171` assertions. Every route has named
main content, a route-specific control, post-scroll viewport intersection, clipping/overlap,
document and component overflow, keyboard activation, retained content/action and settled-image
checks.

The full target inventory contains `625` targets: `260` anchors (`251` standalone and `9` true
inline text links), `78` checkbox boxes, `3` associated-label exceptions and `103` deterministic
24 px spacing exceptions; failures `0`. Both Collection-title anchors are present and have a
minimum height of exactly `24px`.

### Atomic PhotoViewer and Community

PhotoViewer passes `45/45`. Exact media `2c614eb2-9404-4942-b616-bc6aa00b91ec` starts absent,
is uploaded through the UI to Garage, finalized and processed by the real worker, becomes the
`personal` display source and renders its real protected derivative in Chromium/WebKit. Named
dialog focus, containment, Escape/Close exact focus restoration and 390 px geometry pass. Guest is
`401`; another user is `404`. The WebKit narrow unavailable image is explicitly a **UI error-state
simulation**. Cleanup removes one row and `11/11` known object keys, followed by zero/absent checks.

Community passes `12/12`. Keyboard Publish creates exact post
`38a97fcb-e866-4d95-bb1e-82b9e46339a8` with response `201`; reaction, save, discussion and exact
Back focus pass. Exact cleanup leaves post/reaction/save counts `0/0/0`. No recovery post is reused.

### Repository gates

| Gate                       | Result                                                                                    |
| -------------------------- | ----------------------------------------------------------------------------------------- |
| retained Menu red baseline | `1` failure; Light hover measured about `1.0885:1`                                        |
| final Menu matrix          | Chromium `44/44`, Firefox `22/22`, WebKit `22/22`; minimum `9.6002:1`                     |
| focused Angular            | `93/93`, `6/6` files                                                                      |
| full Angular               | `778/778`, `102/102` files                                                                |
| lint / formatting / diff   | pass; scoped Prettier and `git diff --check` clean                                        |
| localization               | RU/EN `3784/3784`                                                                         |
| optimized web/native       | both pass; `692.87 kB / 162.13 kB`; delta from R6E `+0.30/+0.13 kB`                       |
| build warnings             | `24` per build: one initial-bundle plus 23 component-style warnings; thresholds unchanged |
| PostgreSQL privacy         | exact two node IDs, `2 passed in 2.27s`                                                   |
| Axe                        | 14 scans, zero violations, `240/240` incomplete mapped, zero unresolved                   |
| reflow                     | `171/171`, 14 routes; equivalent geometry only                                            |
| target inventory           | 625 targets, zero failures                                                                |
| schema                     | sole/current `20261031_0071`; no drift; no migration                                      |
| cleanup                    | exact rows/keys absent; stack/volumes/network removed; six ports absent                   |

The exact PostgreSQL command was:

```text
docker exec -e SMC_RUN_DATABASE_TESTS=1 oma-r6e1-backend-1 uv run pytest -q \
  tests/integration/test_private_media.py::test_private_upload_processing_gallery_tenant_and_delete \
  tests/integration/test_p4_7_privacy_security_audit.py::test_phase4_owner_endpoints_are_tenant_isolated_and_private_media_stays_owner_only
```

The application patch touches only:

- `frontend/src/app/admin/admin-page.scss`;
- `frontend/src/app/app-shell.global.scss`;
- `frontend/src/app/app.spec.ts`;
- `frontend/src/app/collections/collections-page.scss`.

## Screenshots

There are `63` inspected originals. The portable manifest gives every archive-relative path,
dimensions and SHA-256. The groups are:

- `32` Menu originals — Chromium 320/390 and Firefox/WebKit 390; Light/Dark; normal, pointer
  hover, keyboard focus-visible and active/open;
- `14` Axe viewport originals — Chromium `8`, Firefox `3`, WebKit `3`;
- `14` Chromium reflow-equivalent route-family originals;
- `3` PhotoViewer originals — real Chromium/WebKit derivatives at 768 and one WebKit 390 UI
  error-state simulation.

Contact sheets are supplementary only. All acceptance assertions use the original PNGs. The exact
list is `metadata/screenshot-manifest.json` in the evidence archive.

## R6D documentation correction

`OWNER-UX-022` now states only what source and tests prove. The complete R6D matrix covers
follower/profile/item/collection/saved-entry. `record` and `variant` are pre-existing helper forms
with separate coverage. Post/comment/result/image are not implemented or claimed as affected
counters. No unused application counter was added to make the old prose true.

## Cleanup and evidence

The final fixture verifier removed the exact two role-test users, one media row and 11 audit rows,
and found zero synthetic users, posts, reactions, saves, private media and storage objects. The
retained atomic PhotoViewer cleanup separately proves one private row plus `11/11` object-key
deletions. The R5E/R5D/R5C/R5B/R2D2D fixture cleanup logs prove their exact graphs absent.

The optimized frontend was stopped. `docker compose -p oma-r6e1 ... down -v` removed only the
isolated package containers, volumes and network. Ports `18110`, `13910`, `11035`, `18035`,
`55442` and `14310` are all absent.

Evidence directory:
`artifacts/renovation-2026/R6E1-20261101-01/`

Archive:
`artifacts/renovation-2026/R6E1-20261101-01.zip`

The external archive SHA-256 is stored in
`artifacts/renovation-2026/R6E1-20261101-01.zip.sha256`. The archive contains the exact application
patch, commands/exit codes, raw logs/JSON, harnesses, originals, browser inventory, portable
screenshot manifest, full payload manifest, cleanup proof and repeat extraction verification.

## Limitations and stop

Actual browser zoom and text zoom, VoiceOver/NVDA, physical Safari/iPhone, physical touch targets,
native-device runtime, production, deployment, release email/storage/worker behavior,
backup/rollback and exact release-candidate digests remain `NOT TESTED`. WebKit automation is not
physical Safari acceptance; a native build is not a native-device test.

R6E.1 is a local `PASS`; cumulative R6 is not declared independently accepted. R7A did not start.
There was no PR, merge, production access, production migration or deployment.
