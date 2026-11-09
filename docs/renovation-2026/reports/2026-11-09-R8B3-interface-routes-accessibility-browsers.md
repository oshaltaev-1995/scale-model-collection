# R8B3 interface acceptance — run report

**Run date:** 2026-11-09 (Europe/Helsinki)

**Verdict:** `PARTIAL`; independent acceptance pending

**Materials branch/base:** `codex/renovation-r8b3` from
`213317ce0c6c0c39622c4e17f8f365d5f4d96292`

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`

**Evidence snapshot SHA:** `26e428c39c9085ee688e2ec179d3ea458f2b0802`

**Final documentation SHA:** the closeout commit containing this report, reported in the external
handoff because a Git commit cannot contain its own identifier

**Evidence ZIP:**
`artifacts/renovation-2026/R8B3-20261109-01-evidence.zip`, SHA-256
`14c41e6f8ae8150dabe6a115a6f67956dbdbc8c691a1820c63482c90cdfccc4a`; independent extraction
verified **168/168** payload hashes

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Entry and scope

Independent R8B2.1 verdict is `PASS` at the exact materials base. Original R8B2 independent
`NEEDS FIX (acceptance evidence)` remains historical. This package changes no frozen application,
backend, test, dependency, lockfile, migration, budget or release-tool file.

Source inspection confirms 51 explicit Angular route records including the empty redirect, plus
the wildcard. The working matrix closes all 52 routes and separately counts 18 action families;
it does not treat router source, a button in HTML or HTTP 200 as a user journey.

## Executed evidence

| Gate                                                                                       | Result                                                                                         |
| ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| optimized localized frontend build from RC1                                                | PASS; initial `693.18 kB`, transfer `162.10 kB`; 24 inherited warnings retained                |
| fresh isolated schema                                                                      | PASS; sole/current Alembic `20261108_0077`                                                     |
| Chromium route/action journey                                                              | PASS; 104 checks, 29 primary route visits, 9 guard/dynamic boundaries, 11 captures             |
| router denominator                                                                         | 52/52: 30 R8B3, 22 inherited, 0 FAIL, 0 NOT TESTED                                             |
| action-family denominator                                                                  | 18/18: 11 R8B3, 7 inherited, 0 FAIL, 0 NOT TESTED                                              |
| Chromium/Firefox/WebKit critical subset                                                    | PASS; 44 checks; versions 151.0.7922.34 / 153.0 / 26.5                                         |
| automated accessibility                                                                    | 9/9 axe scans; zero critical/serious and zero total reported violations                        |
| actual browser zoom                                                                        | PASS at 200%; PASS reflow at 400%; DPR 2→4→8, width 1440→720→360, horizontal range 0/0/0       |
| RU/EN, Light/Dark/System                                                                   | PASS on representative surfaces; language switch kept Support route; System reacted light→dark |
| reduced motion                                                                             | PASS; Chromium media preference observed                                                       |
| PWA/local direct/offline                                                                   | inherited exact same-RC1 R8B1.1 PASS; not rerun                                                |
| physical Safari/iPhone, Android/native, real screen reader, separate text-only enlargement | NOT TESTED; protocol supplied                                                                  |

Raw authoritative results are `results/route-action-matrix.json`,
`results/cross-browser-accessibility.json` and `results/browser-zoom-manual.json`. Final logs are
`111-route-action-matrix-final.log`, `107-cross-browser-accessibility-final.log` and
`105-browser-zoom-final-summary.log`.

## Real-stack and mutation boundary

The isolated stack used PostgreSQL, FastAPI, worker, Garage and the optimized localized Angular
build. R2D2B/R2B2C and R5B/R5D/R5E synthetic fixtures supplied Owner, Reviewer and ordinary
participants. The route runner created and published two synthetic CatalogueItem records through
the real Owner API solely to open Duplicates and exact workspace states. It selected a synthetic
Logo file and legacy Catalogue candidate file without submitting either form. Notification
preference was changed and restored to its original value.

The run did not access production, a live provider, real users, real Catalogue/media data or an
external payment flow.

## Dynamic and role boundaries

The settled journey demonstrated:

- missing and malformed Catalogue and personal-item IDs;
- invalid share token and missing public profile/Collection/item;
- wildcard not-found handling;
- Reviewer read-only Media Review and Owner-only Logos redirect;
- no Owner publication/approve/select control on the settled Reviewer surface;
- exact Owner item/workspace and Duplicates comparison with no merge.

The accepted R8B2.1 matrix remains the authority for valid publicity/revocation, current DTO
privacy, batch Reviewer POST denial, Quick recovery and exact Media Audit/Timeline linkage.

## UX observations

The visible-label pass did not identify a P0/P1. Long-form Logo submission is reachable at 390 px;
`07b-logos-final-action-en-light-390.png` shows the required rights confirmation, consequence and
disabled final CTA together. The Owner workspace, duplicate comparison, public mobile Support and
RU/Dark guest drawer were inspected at original resolution.

Existing presentation findings remain:

| ID          | Current result                                                                 | Task impact                                                               | Evidence                                                       |
| ----------- | ------------------------------------------------------------------------------ | ------------------------------------------------------------------------- | -------------------------------------------------------------- |
| R8B1-UX-001 | fixed `Results` / `Результаты` label still yields `1 Results` / `3 Результаты` | P3 copy quality; does not block finding or opening a model                | accepted R8B1.1 report/screenshots, source line cited there    |
| R8B1-UX-002 | Verify email presentation can look like a next action after success            | presentation ambiguity; verification itself passed                        | accepted R8B1 Mailpit journey + independent R8B1.1 observation |
| R8B1-UX-003 | personal-photo controls remain vertically dense on mobile                      | extra scrolling; upload/primary/delete/recovery/privacy remain functional | accepted R8B1.1 390/320 originals                              |

## Failed runner history

Logs `12`–`80` preserve selector/timing failures encountered while binding the external route
runner to actual labels, asynchronous headings, auth rate limits and nested `<main>` elements.
They are not relabelled as RC1 failures. The final runner does not weaken application assertions:
it waits for the exact item, exact form, exact role state and bounded error text. Early actual-zoom
attempt logs `89`–`103` retain the distinction between unavailable native window control, a
non-self-contained snapshot and the final UI-operated/native zoom measurement.

## Visual review

Seventeen purposeful final originals cover EN/RU, Light/Dark, 1440/768/390/320, three engines,
Owner/participant/guest and actual 100/200/400% zoom. Every final original was opened at original
resolution. No secrets, signed URLs, private originals or production data are present.

The 400% screenshot is intentionally a short visible viewport: it demonstrates 360 CSS px reflow
and vertical-only continuation, not a stitched full-page substitute.

## Inherited versus not tested

R8B1.1 same-RC1 evidence is inherited for direct nested reload, actual browser offline reload,
local IndexedDB data and Portable byte/order/primary continuity. R8B2/R8B2.1 same-RC1 evidence is
inherited for the exact two-account Post/comment/notification/discussion path and mutation-heavy
Catalogue/social journeys. Repeating them would add count, not a changed risk.

WebKit is reported as an engine, not Safari. No physical phone, Android emulator, Safari session,
packaged-native device or real VoiceOver/NVDA/TalkBack session was available. Chrome whole-page
zoom is not relabelled as separate text-only enlargement. These gaps make the overall local verdict
`PARTIAL`; they do not establish an application defect.

## Cleanup and Git closeout

Guarded cleanup ran in dependency order: R5E, R5D, R5B and R2D2B/R2B2C. Each fixture reported
zero residual rows and zero fixture storage objects; a separate post-cleanup query found zero
matching synthetic users, Catalogue items and manufacturers. The package Compose project then
removed its five containers, three volumes and network. Ports `55512`, `13962`, `18162`, `11162`,
`18062` and `14362` were free. The package's headed-Chrome process and four exact temporary
profiles were stopped and moved to the recoverable macOS Trash. The unrelated
`smc-r7g2-result-audit-postgres` container remained running and untouched.

The frozen application repository remained exactly at
`081f41ea33e1694366652384b61279c0e219fff6`, clean, equal to upstream/remote with divergence
`0/0`. Final materials-branch equality and archive identifiers are recorded by the closeout
documentation commit after archive verification.

## Phase B boundary

R8B3 leaves a physical-device/real-AT execution protocol and the later technical/security and
production-authorized gates. It does not create a new candidate, fix RC1, run dependency
remediation, merge, tag, release or deploy.
