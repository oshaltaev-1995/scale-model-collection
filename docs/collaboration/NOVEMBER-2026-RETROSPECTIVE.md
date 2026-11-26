# November 2026 retrospective contribution registry

Recorded on **26 November 2026**. User-facing dates use **Europe/Helsinki**; original Git timestamps are preserved separately below. Current issue creation is not backdated.

**Branch in use by 15 November 2026; exact creation date not verified.** The original common `.git` reflogs survive. Their first remote-tracking observation is `update by push` at 15 November 17:50:04+02:00; the local branch was created from that already-existing origin ref at 20:16:40+02:00. These local events do not independently prove server-side branch creation.

## Attribution and review status

The Owner confirms Mila’s participation in UX/UI discussion/review and her independent HTML/SCSS contribution. This is **Owner-reported retrospective attribution**, recorded today. The individual proposer of each decision, exact per-line coding attribution, separate review date and Mila’s final acceptance were not independently recovered. All registry directions therefore have **review date: not verified; review completion: not verified; duration: Time pending**.

The eleven commits below all already belong to `origin/main` and the UX/UI branch. Their recorded author and committer are **Oleg Shaltaev**. Nine mix presentation with TypeScript/backend/tests; only `36ece7e` and `ad64f59` are SCSS-only. Shared Git history is preserved. Backend, migrations, API/TypeScript logic, datasets, image generation/publication, CI and deployment are not attributed to Mila by these issue links.

## Implementation dates

| Commit and implementation                                                                                                                                                                           | Original author timestamp   | Original committer timestamp | Helsinki display                   | Scope                       |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------- | ---------------------------- | ---------------------------------- | --------------------------- |
| [84cf0bc](https://github.com/oshaltaev-1995/scale-model-collection/commit/84cf0bcb8440953297bc18e955bc6ea06ad0d589) — fix(ux): align web navigation and demo entry                                  | `2026-11-15T20:34:41+02:00` | `2026-11-15T20:34:41+02:00`  | 15 Nov 2026, 20:34:41 EET (+02:00) | Mixed UI and technical work |
| [4b4473b](https://github.com/oshaltaev-1995/scale-model-collection/commit/4b4473b6e798c29a83bfaa074911d9be629c73d2) — fix(wishlist): show exact public previews in matching model cards             | `2026-11-15T20:34:42+02:00` | `2026-11-15T20:34:42+02:00`  | 15 Nov 2026, 20:34:42 EET (+02:00) | Mixed UI and technical work |
| [9ee3ae4](https://github.com/oshaltaev-1995/scale-model-collection/commit/9ee3ae48685280f919dfb3c5572db43f3ea02397) — fix(items): consolidate model actions and compact colour editing              | `2026-11-15T20:34:42+02:00` | `2026-11-15T20:34:42+02:00`  | 15 Nov 2026, 20:34:42 EET (+02:00) | Mixed UI and technical work |
| [d570c57](https://github.com/oshaltaev-1995/scale-model-collection/commit/d570c57bd2261edbae59cd200224de4c491593ac) — fix(analytics): compact reports and preserve historical statuses              | `2026-11-15T20:34:42+02:00` | `2026-11-15T20:34:42+02:00`  | 15 Nov 2026, 20:34:42 EET (+02:00) | Mixed UI and technical work |
| [2b010f1](https://github.com/oshaltaev-1995/scale-model-collection/commit/2b010f11b367f3dd906eb08a7c13c772d910bccf) — fix(catalogue): page image submissions and compact browsing panels            | `2026-11-15T20:34:42+02:00` | `2026-11-15T20:34:42+02:00`  | 15 Nov 2026, 20:34:42 EET (+02:00) | Mixed UI and technical work |
| [36ece7e](https://github.com/oshaltaev-1995/scale-model-collection/commit/36ece7eb395ce13a6af5566e53b54c51130ca566) — fix(demo): keep the same workspace width across views                         | `2026-11-15T20:57:13+02:00` | `2026-11-15T20:57:13+02:00`  | 15 Nov 2026, 20:57:13 EET (+02:00) | SCSS only                   |
| [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a) — fix(web): refine Catalogue workspaces, transfers and messages                 | `2026-11-16T13:11:21+02:00` | `2026-11-16T13:11:21+02:00`  | 16 Nov 2026, 13:11:21 EET (+02:00) | Mixed UI and technical work |
| [ad64f59](https://github.com/oshaltaev-1995/scale-model-collection/commit/ad64f590bf5ce3a277e9a44f1c0d1b72bfb3dfd6) — fix(catalogue): give model labels space on narrow screens                     | `2026-11-16T13:41:04+02:00` | `2026-11-16T13:41:04+02:00`  | 16 Nov 2026, 13:41:04 EET (+02:00) | SCSS only                   |
| [c63656d](https://github.com/oshaltaev-1995/scale-model-collection/commit/c63656ded6b39ccb4c6120d809aca7bb996af66e) — fix(catalogue): align actions across the three editors                        | `2026-11-17T10:11:53+02:00` | `2026-11-17T10:11:53+02:00`  | 17 Nov 2026, 10:11:53 EET (+02:00) | Mixed UI and technical work |
| [decabc8](https://github.com/oshaltaev-1995/scale-model-collection/commit/decabc859099bd8b3e14e9d09c4fc392acac0a87) — fix(auth): make email confirmation deliberate and clear                       | `2026-11-17T11:47:06+02:00` | `2026-11-17T11:47:06+02:00`  | 17 Nov 2026, 11:47:06 EET (+02:00) | Mixed UI and technical work |
| [9e9da8e](https://github.com/oshaltaev-1995/scale-model-collection/commit/9e9da8e085cd73d3fcca01d64459e95e4ab98170) — feat(web): add collector showcase settings and a private-safe visitor gallery | `2026-11-17T11:51:11+02:00` | `2026-11-17T11:51:11+02:00`  | 17 Nov 2026, 11:51:11 EET (+02:00) | Mixed UI and technical work |

## Screens, findings and decisions

Each row links implementation evidence, not a proven dated personal acceptance. The HTML/SCSS paths below identify the relevant presentation scope; the full per-file lists and source hashes remain in the local evidence registry. Cross-cutting QA/style directions do not create extra worked hours.

### NOV-UX-01 — Navigation and demo shell

**Screen:** Public navigation, sign-in entry, demo header, sidebar and collection tabs.

**Finding → decision:** Crowded demo explanations, inconsistent public-link order, long sidebar identity and unequal demo content widths. Use a compact Demo explanation disclosure, secondary actions, visible focus and wrapped sidebar text; apply one workspace width across demo views.

**Related files:** `frontend/src/app/app-shell.global.scss`, `frontend/src/app/app.html`.

**Evidence:** [84cf0bc](https://github.com/oshaltaev-1995/scale-model-collection/commit/84cf0bcb8440953297bc18e955bc6ea06ad0d589), [36ece7e](https://github.com/oshaltaev-1995/scale-model-collection/commit/36ece7eb395ce13a6af5566e53b54c51130ca566). [#14](https://github.com/oshaltaev-1995/scale-model-collection/issues/14). Review date/completion: not verified. **Time pending.**

### NOV-UX-02 — Wishlist

**Screen:** Wishlist card, exact linked preview, acquisition action and action menu.

**Finding → decision:** Wishlist presentation differed from model cards and acquisition action naming was unclear. Use an image/body/action card hierarchy, contain image frames and a neutral placeholder; make Add to collection the main action, with secondary operations in a compact menu.

**Related files:** `frontend/src/app/wishlist/wishlist-page.html`, `frontend/src/app/wishlist/wishlist-page.scss`.

**Evidence:** [4b4473b](https://github.com/oshaltaev-1995/scale-model-collection/commit/4b4473b6e798c29a83bfaa074911d9be629c73d2). [#14](https://github.com/oshaltaev-1995/scale-model-collection/issues/14). Review date/completion: not verified. **Time pending.**

### NOV-UX-03 — Personal model details

**Screen:** Item header, six-operation menu, tags, Quick Add and colour control.

**Finding → decision:** Repeated actions competed with model details; colour and collection feedback occupied excessive space. Consolidate item operations behind a persistent accessible menu, retain existing dangerous-action confirmation, compact the colour shade/reset row and show a clear target-collection result.

**Related files:** `frontend/src/app/collections/item-page.html`, `frontend/src/app/collections/item-page.scss`.

**Evidence:** [9ee3ae4](https://github.com/oshaltaev-1995/scale-model-collection/commit/9ee3ae48685280f919dfb3c5572db43f3ea02397). [#15](https://github.com/oshaltaev-1995/scale-model-collection/issues/15). Review date/completion: not verified. **Time pending.**

### NOV-UX-04 — Analytics and collection status presentation

**Screen:** Analytics overview, detailed panels, recent additions, historical collection filters.

**Finding → decision:** Nested panels, verbose copy and unscoped styles reduced clarity; historical lost/disposed states needed truthful display. Show six compact top-level metrics, independent full-width details, four recent additions before disclosure, proper plural copy and scoped local-collection styles; retain historical state values in presentation.

**Related files:** `frontend/src/app/analytics/analytics-page.html`, `frontend/src/app/analytics/analytics-page.scss`.

**Evidence:** [d570c57](https://github.com/oshaltaev-1995/scale-model-collection/commit/d570c57bd2261edbae59cd200224de4c491593ac). [#14](https://github.com/oshaltaev-1995/scale-model-collection/issues/14). Review date/completion: not verified. **Time pending.**

### NOV-UX-05 — Home and catalogue cards

**Screen:** Home recent/progress/catalogue panels, exact-series metadata and image placeholder.

**Finding → decision:** Panels shared unsuitable heights, lists were long, thumbnails cropped models and exact-series cards repeated the series label. Allow independent panel heights and Show more/fewer, contain thumbnails, reduce repetitive metadata and use a neutral placeholder.

**Related files:** `frontend/src/app/daily/home-page.html`, `frontend/src/app/daily/home-page.scss`.

**Evidence:** [2b010f1](https://github.com/oshaltaev-1995/scale-model-collection/commit/2b010f11b367f3dd906eb08a7c13c772d910bccf). [#15](https://github.com/oshaltaev-1995/scale-model-collection/issues/15). Review date/completion: not verified. **Time pending.**

### NOV-UX-06 — Catalogue image workspaces

**Screen:** My submissions, image library, moderation queue and audit history.

**Finding → decision:** Wide rows and repeated technical explanations obscured status/actions; queue, library and history roles were hard to distinguish. Use adaptive preview tiles with a stable title/status/action hierarchy, move technical detail to disclosures, keep exact target filters/pagination, distinguish queue/library/history.

**Related files:** `frontend/src/app/catalogue/media-page.html`, `frontend/src/app/catalogue/media-page.scss`.

**Evidence:** [2b010f1](https://github.com/oshaltaev-1995/scale-model-collection/commit/2b010f11b367f3dd906eb08a7c13c772d910bccf), [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a). [#16](https://github.com/oshaltaev-1995/scale-model-collection/issues/16). Review date/completion: not verified. **Time pending.**

### NOV-UX-07 — Catalogue record editors

**Screen:** Manufacturer, series and model list/editor; narrow-screen labels.

**Finding → decision:** Simultaneous list/form layout, inconsistent Save actions and constrained narrow-screen labels impeded authoring. Use a full-width list and separate editor, three record tabs, consistent Save/Save and create another/Open in Catalogue/Back to list hierarchy, grouped sources/version details and wrapped stacked labels at narrow widths.

**Related files:** `frontend/src/app/catalogue/catalogue-manage-page.html`, `frontend/src/app/catalogue/catalogue-manage-page.scss`.

**Evidence:** [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a), [ad64f59](https://github.com/oshaltaev-1995/scale-model-collection/commit/ad64f590bf5ce3a277e9a44f1c0d1b72bfb3dfd6), [c63656d](https://github.com/oshaltaev-1995/scale-model-collection/commit/c63656ded6b39ccb4c6120d809aca7bb996af66e). [#16](https://github.com/oshaltaev-1995/scale-model-collection/issues/16). Review date/completion: not verified. **Time pending.**

### NOV-UX-08 — Import and export

**Screen:** Mapping samples, review/edit choices, file/paste input and template action.

**Finding → decision:** Import controls, mapping examples and recoverable states were not sufficiently clear for varied collection files. Improve mapping headings/sample text, editable review controls, paste-format guidance and the template action; keep import/export presentation consistent with manual-entry terminology.

**Related files:** `frontend/src/app/transfers/transfers-page.html`, `frontend/src/app/transfers/transfers-page.scss`.

**Evidence:** [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a). [#17](https://github.com/oshaltaev-1995/scale-model-collection/issues/17). Review date/completion: not verified. **Time pending.**

### NOV-UX-09 — Community and messages

**Screen:** Public-profile invitation, conversations, loading/error/retry/back states.

**Finding → decision:** The public-profile gate and message workspace consumed unnecessary space and lacked consistent state headings. Use a compact public-profile prompt and shared conversation shell with clear loading/error labels and return/focus structure.

**Related files:** `frontend/src/app/community/community-page.html`, `frontend/src/app/messages/messages-page.html`.

**Evidence:** [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a). [#18](https://github.com/oshaltaev-1995/scale-model-collection/issues/18). Review date/completion: not verified. **Time pending.**

### NOV-UX-10 — Administration and audit logs

**Screen:** User/invitation summaries, audit details/paging and Apps title.

**Finding → decision:** Administrative cards and verbose repeated details made lists difficult to scan; audit context needed an accessible disclosure. Use compact expandable summaries, grouped administrative details, an audit code/actor/target/JSON disclosure, a latest-three/all pattern and a clearer two-part Apps header.

**Related files:** `frontend/src/app/admin/admin-page.html`, `frontend/src/app/admin/admin-page.scss`.

**Evidence:** [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a). [#19](https://github.com/oshaltaev-1995/scale-model-collection/issues/19). Review date/completion: not verified. **Time pending.**

### NOV-UX-11 — Registration and email confirmation

**Screen:** Ordinary registration → verification link → deliberate confirmation → sign-in; expired/used link and resend.

**Finding → decision:** Initial copy implied an email was already sent; technical token entry competed with the normal email-link route. Promise the email before submission, show a deliberate Confirm email action, replace the completed form with Sign in, distinguish rejected/expired/reused states, and retain a collapsed manual fallback where needed.

**Related files:** `frontend/src/app/auth/auth-page.html`, `frontend/src/app/auth/auth-page.scss`.

**Evidence:** [decabc8](https://github.com/oshaltaev-1995/scale-model-collection/commit/decabc859099bd8b3e14e9d09c4fc392acac0a87). [#20](https://github.com/oshaltaev-1995/scale-model-collection/issues/20). Review date/completion: not verified. **Time pending.**

### NOV-UX-12 — Public collector showcase

**Screen:** Collection showcase mode, photo selection/cover, guest preview, public item gallery and return route.

**Finding → decision:** Public image choices and their impact needed to be understandable without exposing private photo galleries or purchase details. Place catalogue/selected-photo modes beside visibility settings, show actual impact, use explicit photo choice and a separate public cover, keep proportional previews and provide the real guest projection with a clear return route.

**Related files:** `frontend/src/app/collections/collection-showcase-settings.html`, `frontend/src/app/collections/collection-showcase-settings.scss`.

**Evidence:** [9e9da8e](https://github.com/oshaltaev-1995/scale-model-collection/commit/9e9da8e085cd73d3fcca01d64459e95e4ab98170). [#20](https://github.com/oshaltaev-1995/scale-model-collection/issues/20). Review date/completion: not verified. **Time pending.**

### NOV-UX-13 — Responsive design and accessibility

**Screen:** RU/EN, light/dark, desktop/390/320px, keyboard and 200% browser zoom across the prototype.

**Finding → decision:** Long labels, small viewports, focus order and expanded/empty/error states needed a coherent visual check. The reports record browser validation at these sizes/states; source includes wrapping, flexible grids, visible focus, accessible disclosures and contain image frames. This is implementation/technical-test evidence, not a dated personal acceptance by Mila.

**Related files:** `frontend/src/app/catalogue/catalogue-manage-page.scss`, `frontend/src/app/collections/collection-showcase-settings.scss`.

**Evidence:** [84cf0bc](https://github.com/oshaltaev-1995/scale-model-collection/commit/84cf0bcb8440953297bc18e955bc6ea06ad0d589), [36ece7e](https://github.com/oshaltaev-1995/scale-model-collection/commit/36ece7eb395ce13a6af5566e53b54c51130ca566), [ad64f59](https://github.com/oshaltaev-1995/scale-model-collection/commit/ad64f590bf5ce3a277e9a44f1c0d1b72bfb3dfd6), [c63656d](https://github.com/oshaltaev-1995/scale-model-collection/commit/c63656ded6b39ccb4c6120d809aca7bb996af66e), [decabc8](https://github.com/oshaltaev-1995/scale-model-collection/commit/decabc859099bd8b3e14e9d09c4fc392acac0a87), [9e9da8e](https://github.com/oshaltaev-1995/scale-model-collection/commit/9e9da8e085cd73d3fcca01d64459e95e4ab98170). Cross-cutting review; no additional hours. Review date/completion: not verified. **Time pending.**

### NOV-UX-14 — Visual system

**Screen:** Reusable spacing, control size, radii, surfaces, disclosure and card hierarchy.

**Finding → decision:** Independent page styling and competing actions needed a shared interface vocabulary. The inspected HTML/SCSS changes reuse existing OMA tokens and standard action/disclosure/card structures. A separately accepted complete Figma library/style-guide deliverable is not proved by these commits.

**Related files:** `frontend/src/app/design-system.global.scss`, `frontend/src/styles.scss`.

**Evidence:** [84cf0bc](https://github.com/oshaltaev-1995/scale-model-collection/commit/84cf0bcb8440953297bc18e955bc6ea06ad0d589), [4b4473b](https://github.com/oshaltaev-1995/scale-model-collection/commit/4b4473b6e798c29a83bfaa074911d9be629c73d2), [2b010f1](https://github.com/oshaltaev-1995/scale-model-collection/commit/2b010f11b367f3dd906eb08a7c13c772d910bccf), [fb716c8](https://github.com/oshaltaev-1995/scale-model-collection/commit/fb716c818307fc6aaa1ef223b241d33a9ad9588a), [c63656d](https://github.com/oshaltaev-1995/scale-model-collection/commit/c63656ded6b39ccb4c6120d809aca7bb996af66e), [9e9da8e](https://github.com/oshaltaev-1995/scale-model-collection/commit/9e9da8e085cd73d3fcca01d64459e95e4ab98170). Cross-cutting review; no additional hours. Review date/completion: not verified. **Time pending.**

## Contemporaneous reports

These four reports describe implemented candidates and technical/browser checks; they explicitly leave separate Owner/external acceptance pending. A report or CI PASS does not prove Mila’s dated review completion.

- [2026-11-15-MILA-UX-VISUAL-REPAIR.md](https://github.com/oshaltaev-1995/scale-model-collection/blob/774a5452cc09d2a3b69161aec2494c080d256a3e/docs/renovation-2026/reports/2026-11-15-MILA-UX-VISUAL-REPAIR.md)
- [2026-11-16-MILA-UX-PASS1.md](https://github.com/oshaltaev-1995/scale-model-collection/blob/774a5452cc09d2a3b69161aec2494c080d256a3e/docs/renovation-2026/reports/2026-11-16-MILA-UX-PASS1.md)
- [2026-11-17-RKN-OPEN-SIGNUP-PASS1.md](https://github.com/oshaltaev-1995/scale-model-collection/blob/774a5452cc09d2a3b69161aec2494c080d256a3e/docs/renovation-2026/reports/2026-11-17-RKN-OPEN-SIGNUP-PASS1.md)
- [2026-11-17-RKN-PASS1_1-PUBLIC-SHOWCASE.md](https://github.com/oshaltaev-1995/scale-model-collection/blob/774a5452cc09d2a3b69161aec2494c080d256a3e/docs/renovation-2026/reports/2026-11-17-RKN-PASS1_1-PUBLIC-SHOWCASE.md)

## Separate Owner estimates for 1–3 November

The Owner explicitly supplies **3h + 2h + 4h = 9h** for initial review, collaboration discussion and project planning. Final Clockify readback confirms exactly those three daily entries for Mila on 1–3 November, totalling 32,400 seconds; they were entered on 26 November through her Timesheet session. They belong to [retrospective issue #21](https://github.com/oshaltaev-1995/scale-model-collection/issues/21), not to each implementation/review row above. See [the time map](GITHUB-CLOCKIFY-MAP.md) for the exact entry IDs. Each description records the Owner estimate and explains that Clockify’s clock values are system defaults, not observed work times. All other November review duration stays **Time pending** unless an existing real log is matched.

## Evidence and remaining facts

The local audit is `/Users/olegshaltaev/Code/scale-model-collection/artifacts/renovation-2026/MILA-COLLABORATION-20261126/history-audit/`. It contains `history-audit-v1.json`, `contribution-registry-v1.json`, actual HTML/SCSS patches, source report snapshots and `audit-validation-v1.json`. It records only current retrospective documentation; it is not a fictional historical conversation.

Exact original server-branch creation, separate Mila review dates/outcomes, further real time logs, original PR associations and an authoritative course project plan remain unverified. GitLab/report/demo compliance must be checked against the actual assignment. The current administrative setup is recorded as Oleg-authorized work on 26 November, not previous coding by Mila.
