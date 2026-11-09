# R8B3.1 interface recheck and technical acceptance preparation — run report

**Date:** 2026-11-09, Europe/Helsinki

**Local verdict:** `PARTIAL`; independent acceptance pending

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`

**Materials base:** `3ad0b6320e5de2e8485373833b3e72f1b9e2d314`

**Historical R8B3 snapshot/ZIP:** `26e428c39c9085ee688e2ec179d3ea458f2b0802` /
`14c41e6f8ae8150dabe6a115a6f67956dbdbc8c691a1820c63482c90cdfccc4a`

**Evidence snapshot:** `d5838ddb3a17ed611be39362114a025436236ba0`

**Delta ZIP:** `R8B31-20261109-01-evidence.zip`, SHA-256
`49b2d3a6097e3fd52349c80615c90f520ae2190984034c8be65569ab6fb5dff2`; all `57/57`
payload hashes passed after extraction to a separate directory. The final documentation SHA is
reported in the external handoff because this report is part of that final commit.

## 1. What was executed

The exact RC1 ran in an isolated PostgreSQL, Garage, FastAPI, worker, Mailpit and localized Angular
stack. The main delta runner passed **44 assertions**. The three-engine runner passed in Chromium
`151.0.7922.34`, Firefox `153.0` and WebKit `26.5`; each engine clicked Appreciate on the same
post, observed `aria-pressed=false→true`, clicked again and observed restoration to `false`.

The route/action ledger now distinguishes outcome evidence from page identity and inherited
journeys: **52 routes = 28 ACTION + 4 OPENED + 20 INHERITED**; **18 action families = 11 ACTION +
1 OPENED + 6 INHERITED**. The denominator is unchanged; the evidentiary labels are more precise.

Specified weak rows passed:

- `/verify-email` and `/reset-password` without a URL token retained a blank required token and a
  disabled primary action;
- the visible Terms link opened Privacy;
- Contacts exposed working support and configured privacy `mailto:` links;
- real Tab/Enter opened Home through the mobile drawer, then the visible Home Community link opened
  a settled `/feed`;
- Reviewer loaded exact Media Audit candidate
  `media-audit-media-72d2d000-0000-4000-8000-000000000005`, saw human facts and had zero Owner
  mutation buttons;
- Admin capture waited for the exact one-account result and no loading text;
- Owner workspace capture waited for the loaded visual panel and a detached mobile menu.

## 2. Exact two-account story

The isolated login setup used the real session API. All story content actions were UI-operated:

- A created post `27c48a26-57c9-477d-9e8e-9427b0487071`;
- B created comment `b7b62b33-eb5d-423a-bb94-7d92b68d0a50`;
- A loaded notification `f9ffe809-9114-4abd-bdb7-54dd80bbc21a`;
- its exact link was
  `/en/community/posts/27c48a26-57c9-477d-9e8e-9427b0487071#discussion`;
- the destination contained B's exact unique comment; browser Back returned to Notifications.

The only direct API operation in this story runner was authentication/session setup. The post,
comment, notification link and Back checks used the UI. The cross-engine comparison then used that
exact post and UI-operated Appreciate/restoration in all three engines.

## 3. Keyboard, focus and contrast

From a natural Account entry, real Tab/Shift+Tab, Enter and Escape traversed:

- Menu → drawer → Home;
- authenticated drawer close → initiator focus → next Tab outside the removed drawer;
- logout-all dialog → Escape → initiator focus → next Tab;
- guest drawer → Escape → Menu focus → next Tab outside the removed drawer.

The historical screenshot filename `01-owner-menu-close-en-dark-390.png` is imprecise: the actual
role was an **ordinary authenticated participant**, not Owner Admin. At 390 px Dark after the
transition settled:

| Surface                    | Foreground / background              | Contrast | Geometry/name                | Result        |
| -------------------------- | ------------------------------------ | -------: | ---------------------------- | ------------- |
| authenticated drawer close | `rgb(243,239,229)` / `rgb(30,55,48)` |  11.12:1 | 44×55.19, `Close navigation` | PASS          |
| guest drawer close         | `rgb(31,41,38)` / `rgb(30,55,48)`    |   1.17:1 | 44×55.19, `Close navigation` | **P2 DEFECT** |

`R8B3-UX-004` affects visual discoverability of an essential close control. Keyboard Escape,
accessible name and focus restoration still pass, so this is not relabelled P0/P1. No product fix
was authorized on the frozen candidate.

## 4. Native-browser evidence

Native macOS Firefox `158.0.1` used the actual View/Zoom controls:

- text-only 200% on Terms: long text remained readable and vertically scrollable;
- text-only 200% on Login: Email/Password labels, visible invalid-credential error and primary
  action remained reachable;
- normal browser zoom 200% on Login: email was changed and Sign in invoked; the expected local
  error remained visible;
- the test-origin zoom was returned to 100% after capture.

Desktop Safari `26.6.2` loaded the live local Privacy page and its full heading/content. This is a
short Safari smoke only. VoiceOver was not already running; changing the owner's macOS assistive
technology setting was outside this automated package, so VoiceOver remains `NOT TESTED`.

Reproducible Owner-device handoff, with the isolated stack running:

```text
Open http://127.0.0.1:14363/en/terms in Safari.
Enable VoiceOver manually.
Traverse the header/main/footer landmarks and visible Privacy/Contacts links.
Open the guest mobile drawer, announce its close control, close it and verify focus return.
No fixture account or password is needed for this public route.
```

Physical iPhone, physical Android and packaged native runtime remain precisely `NOT TESTED`.

## 5. Visual evidence review

Thirteen final originals were inspected at original resolution. Filename theme labels match the
rendered surface: captures `01`, `02` and `06` are Dark; `03`, `04` and `05` are Light; engine
captures show the settled post; native Firefox/Safari captures retain their actual browser chrome
and page theme. Notifications contains the loaded exact notification; Admin contains the exact
settled user card; Owner workspace has no open menu or loading card. All Playwright viewport
captures report no horizontal overflow on the claimed surfaces.

The earlier transient Admin/workspace captures were overwritten by the settled versions and are
not distributed. The original historical R8B3 ZIP remains untouched.

## 6. Technical acceptance preflight

The plan identifies 0071 as the repository-supported accumulated migration rehearsal source and
0077 as the sole target. It explicitly does not infer the deployed database revision. It uses the
existing isolated PostgreSQL/Garage restore drills and requires restored DB/media/R7 trigger
verification, optimized builds, full test/audit output, immutable image/SBOM/provenance/scan and
exact cleanup.

The recorded 23 npm advisories are ordered as 4 High, production Moderate, development/build
Moderate, then Low; any dependency/lockfile remediation creates a new candidate. `audit fix
--force` is prohibited. The plan separately marks commands that read external registries, require
current `origin/main`, publish GHCR images or touch a host/production environment.

## 7. Cleanup and provenance

Three exact package posts (two retained failed-run records and the final story post) were deleted
by exact UUID before fixture teardown. R5D cleanup then reported zero users/conversations/follows
and R2D2D cleanup reported zero rows/objects. Final exact residual queries returned `0 / 0 / 0`.
The `smc-r8b31` containers, three volumes and network were removed; ports `55513`, `13963`,
`18163`, `11163`, `18063` and `14363` were free.

The frozen application remained clean and equal to its upstream/remote. Only materials runners
and documentation changed. Historical R8B3 retained its independent `PARTIAL` verdict and
original archive hash.

## 8. What still separates web RC1 from a closed-deployment decision

1. Owner disposition of `R8B3-UX-004`; a fix requires a new candidate and targeted/full
   applicability gates.
2. Independent acceptance of this R8B3.1 delta and its corrected evidence levels.
3. Technical acceptance on the exact approved candidate: isolated verified backup/restore,
   migration/media/R7 checks, builds, tests, 23-advisory disposition, immutable images, SBOM,
   provenance and vulnerability scans.
4. Separate authorization for `origin/main` integration, registry publication and the closed
   deployment workflow.
5. Protected environment backup, digest-pinned deploy, bounded smoke and rollback decision.

Production is unchanged: `NOT TESTED / NOT DEPLOYED`.
