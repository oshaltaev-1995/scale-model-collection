# R6C Collector Core & Analytics — run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Verdict:** local `PASS`; independent R6C acceptance pending

**Branch/base:** `codex/renovation-r6c` from independently accepted
`9da45167d026e9a1900563f650178a4855521ef5`

**Tested application SHA:** `0bb4dc37d4865770168a0721f9e68a72d2ef0587`

**Primary browser harness SHA-256:**
`d5aa9b5e8f21109c5425709e02f9bbb2d56f58ab3b7c18db8b96e32b95e08103`

**Interaction harness SHA-256:**
`8850bc9927afafb734682c02968ce6d5e995214286fc777235626480476c9419`

**Schema:** unchanged; isolated sole/current Alembic head `20261031_0071`, no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R6C reconciles the ordinary collector core without changing the domain model. Shared task/wide
lanes, semantic controls and calmer surface roles replace route-local geometry. The Item is
media-first with valid headings and a directly verified dark primary action. Catalogue image type,
required credit and CTA are separate; Wishlist paired states are explicit; maker/series and
NAP/Saratov existing destinations remain canonical. Analytics uses wide space and reflows after
collapse while retaining every state and currency rule. Transfers and settings gain clearer task
priority without policy changes.

## Reviewable application commits

| Commit    | Purpose                                                                                                 |
| --------- | ------------------------------------------------------------------------------------------------------- |
| `3800cc3` | collector lanes, Item/Catalogue/Wishlist/Analytics/Transfers/settings hierarchy and focused regressions |
| `0bb4dc3` | runtime contrast corrections for Home/Catalogue primary states and keyboard-scrollable Analytics tables |

No backend product or migration source changed.

## Executed gates

| Gate                                      | Result                                                                                       |
| ----------------------------------------- | -------------------------------------------------------------------------------------------- |
| behavior red baseline at exact R6B source | exit `1`, `4` failed files / `9` failed and `202` passed tests                               |
| final focused Angular                     | exit `0`, `6` files / `211/211`                                                              |
| final full Angular                        | exit `0`, `102` files / `762/762`                                                            |
| lint / changed-file Prettier / i18n       | pass / pass / `3777/3777`                                                                    |
| optimized web / native                    | pass / pass; initial `692.38 kB / 162.02 kB`                                                 |
| backend representative PostgreSQL         | `5/5` pass; Analytics scope, private media, transfer isolation, Wishlist, NAP/Saratov groups |
| backend Ruff / mypy                       | pass / `180` source files clean                                                              |
| browser visual campaign                   | `23/23` assertions, `18` captures, no overflow/broken images                                 |
| browser interaction campaign              | `4/4`: keyboard edit/return, delete-last fallback, placeholder                               |
| Axe                                       | `12` scans, `0` violations; `96` incomplete nodes inspected where relevant                   |
| Alembic                                   | sole/current `20261031_0071`; check clean                                                    |

The red run applies only the six new/changed behavior specs to the accepted base; it is a behavior
reproduction, not a claim that the old full suite failed. The final full suite is the authoritative
application regression result.

One pre-clean diagnostic invoked the reusable R5D fixture's full historical `verify` action even
though R6C used that account only for Profile/Privacy presentation; it therefore failed its
deliberate R5D-only expectation that messaging/follower mutations had occurred. This was not an
R6C gate. Exact R5D cleanup then passed with zero residual users, follows, conversations, Catalogue
items or objects. The first temporary regression-database drop also used a nonexistent default
`postgres` role and made no change; the retry used the actual isolated `smc_test` role and passed.
Both diagnostic invocations and final results are retained rather than hidden.

## Browser evidence

The 18 originals cover EN/RU, Light/Dark and 1440/768/390/320 CSS px:

1. Home EN Light 1440;
2. Home RU Dark 390;
3. Collections EN Light 1440;
4. Collections advanced filters RU Dark 390;
5. Item private photo EN Light 768;
6. Item primary action RU Dark 390;
7. Item Catalogue fallback with required credit RU Light 320;
8. Wishlist EN Light 390;
9. Catalogue paired Wishlist states RU Dark 390;
10. Catalogue prototype/maker/action EN Light 768;
11. Catalogue explicit credit RU Dark 390;
12. maker destination EN Light 768;
13. Analytics wide EN Light 1440;
14. Analytics collapsed/reflow RU Dark 768;
15. Transfer export/history RU Dark 390;
16. Account EN Light 768;
17. Profile RU Dark 390;
18. Privacy EN Light 320.

Every original was inspected at source resolution. The primary campaign used real API/routing for
normal behavior and real object processing for private media. The additional journey then made a
real harmless Item edit, verified return focus, removed the last synthetic private photo and saw
the eligible prototype illustration, and created a synthetic unlinked Item to prove the true
placeholder. The synthetic fixture cleanup owns those exact rows/keys.

Catalogue detail → maker and series → Back was exercised in the browser. Focused frontend tests
cover canonical UUID/slug links, Saratov section return and legacy group mapping. The fresh backend
test proves NAP and the exact Saratov public groups plus the 52-ID registry contract; no new domain
or alias model was needed.

## Accessibility and manual review

Dark Item Edit moved from the inherited `3.044:1` failure to `4.853:1` normal, `5.546:1` hover and
`6.562:1` disabled; Light is `13.353`, `10.259` and `5.742`. Focus has a visible outline. Item DOM
has no heading-level skip. Wishlist text/heart/`aria-pressed` provide redundant state. PhotoViewer
Escape restores its trigger. Analytics tables receive keyboard focus when scrolling is possible.

Axe has zero final violations. Its `96` incomplete nodes are retained, not promoted to automated
passes; changed controls, source/credit/CTA geometry, originals, focus, wrapping, overflow and
contrast were inspected separately. Cross-browser, screen-reader and physical-device acceptance
remains deferred.

## Bundle and warnings

Accepted R6B initial: `690.29 kB / 161.80 kB`. R6C: `692.38 kB / 162.02 kB`, delta
`+2.09/+0.22 kB`. The unchanged 500 kB initial warning and inherited component warnings remain.
Changed noteworthy compiled sizes are Home `7.99 kB`, Catalogue detail `5.88 kB`, Catalogue list
`5.52 kB`, Wishlist `5.39 kB` and taxonomy `4.16 kB`; all remain under the unchanged `8 kB` hard
limit. No style was moved globally to evade a budget.

## Executed versus inherited

Fresh evidence: changed frontend tests, full Angular, lint/format/i18n, optimized builds,
representative backend contracts, Ruff/mypy, Alembic, real browser, Axe, visual inspection and
exact cleanup. Inherited because backend query shapes/domain behavior did not change: R3 10k
Navigator/Analytics measurements, the broad R3 race/privacy matrix, R4 lifecycle/Portable
campaigns and R6B shell acceptance.

## Limitations and stop

Firefox, WebKit, physical Safari/iOS/native devices, screen readers and full 200% zoom are not
tested. A native build is not device evidence. Production remains unchanged and was not accessed.
R6D admin/social presentation and R6E/R8 cross-browser/assistive/device closeout have not started.

Evidence root: `artifacts/renovation-2026/R6C-20261101-01/`

Archive: `artifacts/renovation-2026/R6C-20261101-01.zip`, with its external SHA-256 sidecar. Stop
after exact cleanup, normal push and Git equality/cleanliness checks.
