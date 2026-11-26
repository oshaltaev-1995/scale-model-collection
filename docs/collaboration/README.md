# OMA VERSTAS collaboration

Recorded on **26 November 2026**. This is the shared working agreement and setup record for the next UX/UI stage. It preserves the November production release and the existing Angular application.

- [Mila’s local setup and daily workflow](MILA-LOCAL-SETUP.md)
- [November contribution registry and attribution](NOVEMBER-2026-RETROSPECTIVE.md)
- [GitHub issues ↔ Clockify tasks and time records](GITHUB-CLOCKIFY-MAP.md)

## Responsibilities

| Mila                                                                              | Oleg                                                      |
| --------------------------------------------------------------------------------- | --------------------------------------------------------- |
| UX/UI research and review; sitemap and user flows                                 | Product approval and integration                          |
| Style guide, reusable UI components, Figma layouts and clickable prototype        | TypeScript and Angular application logic; API integration |
| Semantic HTML and CSS/SCSS; responsive, keyboard, accessibility and visual review | Backend, database, catalogue datasets and image factory   |
| Documentation of her own work, Figma/file/PR links and actual time records        | Infrastructure, CI, releases and deployment               |

Mila works in external Angular HTML/SCSS templates and agreed shared style tokens. TypeScript logic and inline-template components held in `.ts` files require Oleg’s integration. A static layout/prototype must not duplicate the application’s business logic or introduce a different frontend technology.

## The approved next-stage scope

The catalogue is the main entry point. Guest and signed-in states share one visual system and navigation. The proposed layout removes the left dashboard menu. Wishlist and My collection remain different features with a common component system.

The eight primary pages are **Home, Catalogue, Manufacturer, Series, Model details, Wishlist, My collection, and Account/settings**. Include sign-in, registration, password recovery, email confirmation, sign-in-required, filter/sort, add/remove feedback, necessary confirmation, empty, loading, error and no-results states. Existing legal/contact and system pages follow the common shell. A short project introduction and support belong on Home; no separate About page is added automatically.

The header’s wishlist/collection navigation icons and a model card’s add actions are different controls. A guest’s save action opens sign-in/registration and preserves the original model and intended action. Oleg implements the associated routing/authentication logic after the flow is approved.

Analytics, community and messenger reviews are documented as work on the November prototype. They are outside this next design scope. No production feature is removed by this organizational pass.

## Small issues, branches and PRs

1. Start with [#1 — Define the sitemap and guest/member flows](https://github.com/oshaltaev-1995/scale-model-collection/issues/1), the Ready task.
2. Agree the expected result and acceptance criteria in the issue. Use desktop/mobile and the relevant states; link dependencies.
3. Open the dedicated Mila clone, check its identity/login, and create one thematic issue branch from the agreed current baseline. Keep the historical UX/UI branch unchanged.
4. Make real changes, link the issue in the commit/PR, attach Figma or file links and concise evidence. Oleg reviews and integrates.
5. Record actual work in the existing Clockify UX/UI project with the issue number/URL. Planned estimates are separate from worked time. Keep unknown retrospective duration as **Time pending**.

GitHub issues and work descriptions are in English. `mila-1995` is the design/HTML-SCSS assignee. Oleg’s account created the organizational issues; this does not impersonate Mila’s historical messages or authorship.

## Phases and status

- [Design Foundation](https://github.com/oshaltaev-1995/scale-model-collection/milestone/1): issues #1–2.
- [Figma Design](https://github.com/oshaltaev-1995/scale-model-collection/milestone/2): #3–8.
- [HTML/CSS & Validation](https://github.com/oshaltaev-1995/scale-model-collection/milestone/3): #9–13.

The milestones have no invented due dates. The [OMA VERSTAS — UX/UI & Frontend board](https://github.com/users/oshaltaev-1995/projects/1) is linked to this repository and verified with **Backlog → Ready → In Progress → In Review → Done**. Final readback is **Backlog: 12 (#2–13), Ready: 1 (#1), In Progress: 0, In Review: 8 (#14–21), Done: 0**. All 21 issues remain open. Oleg has Admin and Mila has Write project access; the board was successfully opened in Mila’s existing Safari session. Auto-add is limited to open issues in this repository assigned to `mila-1995`. A board status does not establish a historical review date or completed acceptance.

## Timeline and evidence boundaries

The Owner supplies this project chronology: August — concept, requirements and technology selection; September — catalogue research/datasets; October — backend, image factory and technical UI prototype; November — prototype review, sitemap, style guide and Figma work; December — layouts, integration, validation and the next redesigned-interface release/study outcome. This is **Owner-provided chronology**, not independently dated evidence of Mila’s activity. Her time tracking starts on 1 November 2026. The November production release is not renamed as a December release.

The inspected Git commits substantiate implementation; the current Owner statement substantiates Mila’s retrospective UX/UI and HTML/SCSS contribution. Git author/committer, implementation date, review date, issue creation and time-entry creation remain separate facts. Shared history is preserved.

An authoritative course assignment/project plan was not found in the bounded repository/project-plan search. Requirements for GitLab, reports and demonstration are **not verified**. GitHub is not assumed to replace another course-mandated system.

## Setup status at this record

The dedicated clone, verified local author identity and isolated Mila terminal authentication are configured. Mila’s authenticated CLI account is `mila-1995` with repository Write access; the readback and no-change dry-run push passed. Oleg’s default CLI account and existing configurations remain unchanged. Clockify’s eight existing task IDs were retained and renamed to English; six missing directions were added and assigned to Mila. Final November readback confirms exactly three Mila entries for 1–3 November: **3h + 2h + 4h = 9h** (32,400 seconds), with the required Owner-estimate note and issue #21 link. They were entered on 26 November through Mila’s Timesheet session. Other retrospective review durations remain Time pending; no future work time was added. Clockify’s generated clock values are explicitly labelled as system defaults, not observed work times. See the map for entry IDs. All available setup/service gates are verified. Separate historical review dates/outcomes and the course assignment requirements remain explicitly unverified. No application change, full CI or deployment is included in this pass.
