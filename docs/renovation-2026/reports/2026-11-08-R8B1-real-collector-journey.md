# R8 Phase B, block 1 — real collector journey run report

**Run date:** 2026-11-08  
**Materials branch:** `codex/renovation-r8b1`  
**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Accepted R8A.2 base:** `0dbc703424636dda8fd1289ea7e410d78f087755`  
**Application changes:** none

## Verdict

**R8 PHASE B BLOCK 1: LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING**

All six bounded collector stories completed against the real isolated application stack. No RC1
product defect was established. The original R3B and R3F scenario sources exposed two evidence
harness defects; both original failures and the exact external-runner corrections are retained and
described below rather than being attributed to the application.

This verdict applies only to block 1. It does not close R8 Phase B or authorize an RC, merge,
release or deployment.

## Stack, identities and first-pass method

The exact clean RC1 worktree ran with isolated PostgreSQL, FastAPI, Garage, worker, Mailpit and the
optimized localized Angular build. Closed Alpha was enforced. Guest and two distinct ordinary
participants performed collector actions; Owner authority only prepared an invitation and bounded
synthetic Catalogue data. Playwright used Chromium at 1440/768/390/320 CSS px. No physical device
was claimed.

Actions were located through visible navigation and labels during the first pass. Direct URLs were
used only where the journey explicitly required deep-link/reload behavior. Synthetic data and
object keys belonged to Compose project `smc-r8b1`; ports were 55508, 13958, 18158, 11158, 18058
and 14358.

## Story results

| Story                         | Preconditions and expected result                                                                                                                                                                                                    | Actual UI outcome                                                                                                                                                                                        | Data/rights proof                                                                                                                                                                                          | Primary evidence                                                                                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A — first visit               | Guest can discover Catalogue and open allowed model/manufacturer/series without sign-in; invited collector verifies through local mail, signs in and reaches an empty private Collection; no-invite path stays generic and unusable. | Public list/detail, direct load, reload, Back/Forward and contextual navigation worked. Mailpit link completed verification. The first Collection was visible in RU at 390 px with no page overflow.     | Public detail `200`, protected Exchange `401`, no guest-page offer request. No-invite registration emitted no mail and remained unauthenticated; invited account had exactly one empty private Collection. | `logs/03-story-a-guest-catalogue.log`, `logs/07-story-a-invitation-final.log`, `results/story-a-*.json`                                                     |
| B — two physical items/images | One item is manual and unlinked; one is linked to a published synthetic Catalogue image. Personal ready photo overrides fallback, delivery failure is not “no photo”, and deleting the last photo restores fallback.                 | Fallback, upload status, ready personal photo, explicit delivery failure/retry and restored fallback were visible across detail/list/search/reload. Add/manage controls remained personal-photo only.    | Real worker processed bytes in Garage. Cross-user original/private item access was denied. The unlinked physical item was created through ordinary Quick Add in story C.                                   | `logs/09-story-b-personal-image-external-runner.log`, `screenshots/01-detail-*`, `screenshots/05-promoted-*`, `screenshots/06-last-photo-*`                 |
| C — edit and return           | Open from a filtered list; edit two independent sections, save one and retain the other draft; exercise Stay/Leave, A→B, Back/Forward and explicit Collection-name navigation.                                                       | Correct item and section were displayed throughout. Stay preserved the draft; Leave and explicit Collection destination behaved differently from return-to-origin. Focus and list context were restored. | Reload showed the saved authoritative section, while the unsaved section remained only the intended draft. Two real personal-photo rows retained exact primary/order state.                                | `logs/10-story-c-edit-return.log`, `screenshots/01-list-context-*`, `screenshots/02-unsaved-stay-*`, `screenshots/03-two-server-photos-*`                   |
| D — Navigator and Analytics   | One/selected/All own Collections; natural A2/A20/A200 order, exact issue/category, zero/missing price and separate currencies; mixed foreign scope rejects wholly.                                                                   | Scope controls, canonical URL state, Back/Forward, invalid-scope recovery and inactive-category view were understandable at desktop/mobile widths. Analytics showed RUB and EUR separately.              | Foreign mixed scope returned non-disclosing `404`, without name or All fallback. Independent fixture arithmetic was `100 RUB` plus `25 EUR`; no cross-currency total was inferred.                         | `logs/11-story-d-navigator.log`, `logs/14-story-d-analytics-external-runner.log`, `results/story-d-independent-money-inputs.txt`                            |
| E — mistaken item             | Remove through normal UI, understand/cancel before confirmation, find Recently Deleted and restore the same physical item without fake disposition/archive history.                                                                  | Consequence text and Cancel were visible before mutation. Recently Deleted exposed the recoverable entry; restore and the bounded refresh-error state stayed truthful.                                   | Same UUID restored, active photo row remained, lifecycle was `owned`, holding role `collection`, archived false and disposition row count zero.                                                            | `logs/15-story-e-removal-restore.log`, `results/story-e-database-postconditions.txt`, `screenshots/01-remove-choice-*`, `screenshots/03-recently-deleted-*` |
| F — local/Portable            | Three local photos, primary is third; actual network-off reload; export/import in clean context preserves order, primary and documented identity contract.                                                                           | Offline reload and export worked with the browser actually offline. Clean-context import rendered all photos; the 320 px restored gallery had no horizontal overflow.                                    | IndexedDB order stayed first/second/third-primary. Restore created a new technical item ID and preserved the original item in `portableSource.id`, as the contract requires.                               | `logs/17-story-f-local-portable-visual.log`, `results/story-f-local-portable.json`, `screenshots/20-*`, `screenshots/21-*`                                  |

## Harness findings, not RC1 defects

1. The original R3B privacy sentinel searched serialized output with `/generation/`, which also
   matches the safe identifier `deletion_generation_id`. The original failure is in
   `logs/08-story-b-personal-image.log`. The external Git-archive runner narrows only that sentinel
   to `generation_prompt`; its exact diff/hash and passing real-stack log are retained.
2. The original R3F final URL assertion assumed a generated UUID sorted after a fixture UUID. The
   application correctly canonicalized the selected set. `logs/13-story-d-analytics-isolated.log`
   retains the original failure; the external runner compares the normalized sorted ID set only.
3. Running R3E and R3F fixtures without isolation reused a synthetic owner and changed the expected
   All count. `logs/12-story-d-analytics.log` is retained as orchestration evidence; the final R3F
   run used clean exact fixtures.
4. Early invitation-runner attempts used a rejected `.test` email and then a hidden tablet nav
   assumption. Logs 04–06 preserve that runner iteration. The final visible-UI journey passed.

None changed RC1, and none is reported as a product failure.

## Executed evidence

- Optimized Angular build: exit `0`; inherited component/bundle warnings remain visible.
- Six real-stack Playwright scenario tests passed (`1/1` each): guest Catalogue, image priority,
  physical-item continuity, Navigator, Analytics and recoverable removal.
- Direct invitation runner: `16/16` explicit checks.
- Direct real-offline Portable runner: `17/17` explicit checks.
- Application Alembic head: `20261108_0077` in the isolated stack.
- The broad backend/Angular/unit/build campaign was intentionally not repeated for this bounded
  journey block; Phase A/R8 inherited evidence remains separate.

Overlapping runs are not added into a fake aggregate test total. The two direct runners report 33
explicit checks; the six spec-level scenarios each have their original Playwright result.

## Visual and UX observations

Originals were inspected at source resolution. Visible actions were discoverable without test IDs,
critical errors remained visible, focus indication was present in the removal flow, and sampled RU/EN
Light/Dark layouts did not overflow horizontally. Candidate evidence includes desktop, 768, 390 and
320 CSS widths.

Non-blocking observations:

- the 320 px Analytics controlled-error/recovery state is truthful but vertically dense;
- one captured invitation Collection image settled during a loading state and is retained as raw
  evidence but excluded from the representative settled-visual claim;
- synthetic local photos are intentionally minimal fixture pixels, not visual artwork evidence;
- Chromium viewport emulation is not a physical-device test.

No significant collector-journey product defect was found, so there is no RC1 correction proposal.

## Cleanup and remaining Phase B

Fixture cleanup removed 2 private-media rows and 18 exact object keys with 18 completed delete
calls. Package containers, volumes and network were removed. All six package ports were free. The
unrelated `smc-r7g2-result-audit-postgres` container was not touched.

Still open after this block:

- social/admin and R7 operator journeys;
- complete route/action traversal;
- overall visual and accessibility acceptance;
- physical devices and the technical release gate, including disposition of 23 npm advisories.

Production was unchanged and is **NOT TESTED / NOT DEPLOYED**.

## Evidence archive

The Git-derived evidence snapshot is
`9e4126790a000c52fff9b169fd8dd020aaaa616c`. The sanitized archive is
`artifacts/renovation-2026/R8B1-20261108-01-evidence.zip`, SHA-256
`623f1082256d2dd549812f60724068aa74abc7f3ef0c43f4a789adf9528af91f`; all `78/78`
payload hashes passed after separate extraction. The final documentation commit adds only this
snapshot/archive binding after the tested evidence snapshot.
