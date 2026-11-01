# R6E — Accessibility & Responsive Visual Closeout run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r6e`

**Accepted base:** `cc9422be4c3cbcd35aa51125113dc1bd959653b7`

**Tested application:** `66f8e0062c3d0b3426a389f8ddd9ffa41ea10a6b`

**Primary cross-browser harness SHA-256:**
`56464f9312ce646a2514bbe2c03e304a8b7fda26d1ec175b8cd38e19ff701e75`

**Reflow/keyboard harness SHA-256:**
`686f89d392ae830f921f8e2064409b887c7b1fbc01753cd47371fb3977834686`

**Physical-Item PhotoViewer harness SHA-256:**
`2fb85f38bce444a073adc515fd779a37debe7a53c6d82c4864d26b2380bd84e5`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

The integrated R6 system passes the required repository-level cross-browser, responsive, keyboard,
focus, semantic, localization, theme and role matrix. Testing found four bounded semantic defects:
three labelled containers needed an explicit group role, and the empty Admin invitations table
needed a real localized data cell. Each correction has a behavior-level red/green regression.
There was no reason to redesign a route, change policy or add backend/schema work.

Local Playwright-matched Firefox and WebKit binaries were installed without repository dependency
changes. Versions were Playwright `1.62.1`, Chromium `151.0.7922.34`, Firefox `153.0`, WebKit
`26.5`.

## Executed evidence

### Browser, focus and real interactions

- Cross-browser harness: `77/77` broad-matrix assertions plus `13/13` exact physical-Item
  PhotoViewer assertions.
- Original screenshots: `29` total — Chromium `16`, Firefox `5`, WebKit `8`.
- ARIA snapshots: `23`; target-size page samples: `23`.
- PhotoViewer: one personal photo was uploaded through the real physical-Item UI, Garage finalize
  and worker; the real detail DTO selected it as `source=personal`. Chromium and WebKit focus-in,
  Escape restore, visible-Close restore and narrow resize pass on `/items/:id`; WebKit unavailable
  private-derivative delivery and reduced motion pass.
- Real synthetic mutations: Followers remove, Community publish/reaction-or-save, Saved neutral
  remove, Notification mark-read/target and Message send. Return/focus/fragment assertions passed.
- All final screenshot states were settled and inspected at original resolution. No captured page
  retained a drawer, document overflow or broken final image.

### Accessibility disposition

Current local Chromium baseline: `0` violations and `579` incomplete nodes. Final Chromium:
`0` violations; prohibited-ARIA `14 → 0`; table association `1 → 0`; `575` color-analysis
incomplete nodes remain in raw evidence. Firefox/WebKit sampled scans also have zero violations.

Four distinct semantic patterns were corrected. Six text roles were measured at both shell
gradient endpoints (`12` valid measurements, minimum `4.59:1`). The four raw contrast-cause
clusters are `439` gradient, `118` decorative non-text glyph, `17` obscured and one background-
image node. Settled captures and named-control ARIA snapshots resolve the latter groups; zero
material text/control contrast pattern remains unresolved. The raw incomplete nodes are retained
to make the tool limitation visible.

### Reflow, keyboard, themes and targets

- `68/68` supplemental assertions.
- `14/14` representative routes passed documented 200% equivalent reflow at 720×450 CSS with
  device scale factor 2; no whole-page overflow, broken settled image or unreachable primary
  control.
- Six dedicated keyboard journeys passed, augmented by drawer/PhotoViewer/social return paths in
  the main harness.
- Light/Dark and System following both light and dark OS preference passed.
- `194` sampled small element boxes: category A standalone actions `0`; `43` inline links;
  `151` native checkbox boxes inside full clickable labels. Physical touch testing is not claimed.

### Frontend, schema and build gates

- red semantic baseline: `3 failed / 36 passed`; final `39/39`;
- Firefox-specific red: `1 failed / 58 passed`; final `59/59`;
- final focused: `44/44`;
- final full Angular: `778/778`, `102/102` files;
- lint: pass;
- RU/EN parity: `3784/3784`;
- scoped Prettier: pass; XLF well-formed: pass; `git diff --check`: pass;
- optimized localized web/native: pass at `692.57 kB / 162.00 kB`;
- accepted entry bundle `692.57 / 162.02 kB`; delta `+0.00 / -0.02 kB`;
- unchanged 4/8 kB budgets and inherited warnings; no error or budget relaxation;
- sole/current Alembic `20261031_0071`; no drift and no migration.

Backend source did not change. Real browser actions exercised the live isolated API and accepted
role/capability boundaries; the broad independently accepted R6D backend campaign is inherited.

## Cleanup

Exact reverse-order cleanup passed:

- R5E: `26` targeted posts, journey posts and saves absent;
- R5D: six targeted users plus conversations/follows/Catalogue rows absent;
- R5C: `19` targeted users plus profiles/Collections absent;
- R5B: two targeted users plus Items/Posts/saves absent;
- R3B: initial Catalogue fixture cleanup completed `6/6` exact object deletions; the supplemental
  physical-photo run removed its one private-media row and completed `11/11` exact object deletions;
- R2D2D: exact rows and objects removed;
- optimized frontend listener stopped;
- `oma-r6e` containers, test volumes and network removed;
- ports `18100`, `13900`, `11025`, `18025`, `55432`, `14300` absent.

No broad prefix deletion or real-data cleanup was used.

## Evidence

Evidence directory:
`artifacts/renovation-2026/R6E-20261101-01/`

Archive:
`artifacts/renovation-2026/R6E-20261101-01.zip`

The external archive SHA-256 is stored in
`artifacts/renovation-2026/R6E-20261101-01.zip.sha256`. The archive contains raw browser/Axe/ARIA,
reflow/keyboard/target, test/build/schema/cleanup logs, original screenshots and a payload hash
manifest verified after extraction.

## Limitations and stop

Actual VoiceOver/NVDA, physical Safari/iPhone, native device, production, deployment, release
email/storage/worker behavior, backup/rollback and a final release digest remain `NOT TESTED`.
WebKit automation is not physical Safari acceptance. Native build is not device acceptance.

R6 is a candidate for cumulative independent acceptance; independent acceptance remains pending.
R7 and R8 did not start. No PR, merge, production access, migration or deployment occurred.
