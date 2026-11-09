# R8B4.1 standard E2E failure reconciliation

Frozen baseline: `081f41ea33e1694366652384b61279c0e219fff6`.

The R8B4 standard run collected 247 tests: 134 passed, 52 failed and 61 were guarded
real-stack opt-in scenarios. The numbered rows below preserve the original failure order. A shared
correction is referenced where several failures had the same demonstrated cause; no assertion was
removed, disabled or converted into a skip.

## Shared corrections

| Key | Established cause                                                                                                                                 | Correction and retained user-result assertion                                                                                                                                                                                                        |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A   | Historical item mocks used the pre-R6 item DTO/layout and exact URLs without the accepted `returnContext` query.                                  | Extended the shared item fixture with the current display projection; navigation checks now compare exact path/item identity plus the permitted query context. Edit, unlink, suggestion, Tags, upload/viewer and lifecycle outcomes remain asserted. |
| B   | Catalogue administration tests targeted superseded headings, direct tabs and old candidate/logo controls.                                         | Drove the current media-review, exact workspace, candidate selection and logo disclosure controls. Role and read-only assertions remain.                                                                                                             |
| C   | Collection/local tests treated the current accessible scope chooser and filter inputs as the removed native `<select>`.                           | Use the visible chooser/Apply flow and exact control IDs; still assert applied collection/scope, request parameters, natural order, Tags and item counts.                                                                                            |
| D   | Community and messaging tests assumed an always-expanded composer or omitted the current message-eligibility request.                             | Open the current composer explicitly and supply the current eligibility projection. Publish, detail, privacy failure, message/report/block and moderation results remain asserted.                                                                   |
| E   | Current canonical navigation adds scope, return and first-success context; older tests required the former exact URL or stale mock auth behavior. | Assert the destination path, exact item ID and required state while allowing only the accepted context parameters. Live RC2 checks separately prove Quick Add retry and session-expiry behavior.                                                     |
| F   | Unified Saved and Notifications tests used pre-R5B source-list actions and superseded notification wording.                                       | Assert the aggregate Saved card/remove contract, neutral unavailable row and current localized notification content.                                                                                                                                 |
| G   | Axe sampled route/theme transitions, and the Home empty-state CTA also had a real Dark contrast defect.                                           | Wait for finite animations before Axe. The Home CTA now uses existing semantic primary tokens; live settled contrast changed from 1.8365:1 to 4.8528:1 and serious/critical Axe findings fell to zero.                                               |
| H   | Theme tests queried the removed/renamed Appearance control.                                                                                       | Use the current accessible Theme control while retaining persistence, system-following, locale and responsive assertions.                                                                                                                            |
| I   | Two pre-existing mocks depended on ambient Closed Alpha configuration because their authenticated user DTO omitted participant/role fields.       | Make ordinary/admin and messaging personas explicit Closed Alpha participants with exact false/true role flags. The guarded redirect and RU inbox tests no longer depend on the external backend configuration.                                      |

## Original 52 failures

|   # | Original scenario (abbreviated)     | Cause / correction | Final assertion                                                |
| --: | ----------------------------------- | ------------------ | -------------------------------------------------------------- |
|   1 | Auth Quick Add switches sections    | A, C               | current Collection/Duplicates UI and modal state               |
|   2 | RU disposition/history labels       | A                  | current item actions and RU lifecycle/history text             |
|   3 | locale switch keeps deep link/draft | A, E               | exact item path/query and entered draft                        |
|   4 | phone history/lifecycle             | A                  | current actions and explicit lifecycle/history                 |
|   5 | private photo upload/gallery        | A                  | upload processing, current photo action and gallery            |
|   6 | Owner 24-release media review       | B                  | current queue/workspace and exact release                      |
|   7 | Reviewer media read-only            | B                  | current workspace and no Owner mutations                       |
|   8 | duplicate merge                     | B                  | current deterministic search/compare and Owner-only merge      |
|   9 | Owner Catalogue tools/Wishlist      | B                  | current Logos/Owner navigation plus responsive empty Wishlist  |
|  10 | RU logo form                        | B                  | current Logos form/disclosures at intermediate width           |
|  11 | Collection management lifecycle     | C                  | current chooser and create/edit/default/archive/restore/delete |
|  12 | Community publish/detail            | D                  | expanded composer, created post and canonical detail           |
|  13 | Community RU/OFF                    | D                  | current composer and fail-closed disabled state                |
|  14 | Exchange publish/withdraw           | A, E               | exact item route and visibility transition                     |
|  15 | Exchange RU surfaces                | A                  | current item action and localized public/owner state           |
|  16 | first-run empty collector Axe       | G                  | settled Axe, onboarding skip/reopen                            |
|  17 | first-run working starts            | E                  | current canonical destination and intended action              |
|  18 | local collection EN                 | C                  | current Theme/scope controls and IndexedDB persistence         |
|  19 | local collection RU                 | C                  | same as #18 in RU                                              |
|  20 | messaging end-to-end mock           | D                  | eligibility plus compose/reply/report/block/moderate           |
|  21 | item Axe                            | A, G               | current item heading and settled Axe                           |
|  22 | Analytics Axe                       | E, G               | canonical Analytics URL and settled Axe                        |
|  23 | 320 px private surfaces             | A                  | current item route and no horizontal overflow                  |
|  24 | session expiry from item read       | E                  | live API 401, login route, private shell/content absent        |
|  25 | 200% reflow                         | A                  | current item content and bounded enlarged layout               |
|  26 | Quick Add failure/retry             | E                  | live 503→201, draft retained, one exact item, valid session    |
|  27 | optional visual shade               | A                  | current Edit path and persisted/reset shade                    |
|  28 | Catalogue unlink                    | A                  | current Catalogue section and unchanged physical item          |
|  29 | suggestion confirmation             | A                  | current suggestion presentation and explicit unlink            |
|  30 | RU Catalogue reference              | A                  | localized current reference and immutable Catalogue data       |
|  31 | item Tags                           | A                  | current Tags disclosure, create and exact assignment           |
|  32 | composed Collection filters         | C                  | exact filter IDs/requests, sort direction and zero recovery    |
|  33 | stale Collection response fence     | C                  | current chooser; old response cannot replace new scope         |
|  34 | natural model-number sort           | C                  | exact sort control and natural order                           |
|  35 | Collection/Home AND Tags            | C                  | current controls and repeated Tag request parameters           |
|  36 | Saved item remove                   | F                  | aggregate Saved remove and source parity                       |
|  37 | Saved unavailable/reavailable       | F                  | neutral unavailable row then restored current projection       |
|  38 | RU Saved responsive/Axe             | F                  | current RU aggregate action and bounded layout                 |
|  39 | notification inbox                  | F                  | current localized event content and navigation                 |
|  40 | RU notification wording             | F                  | current neutral RU event wording                               |
|  41 | mention notification                | F                  | current mention event content and preference                   |
|  42 | Collection gallery/settings         | C                  | current chooser and progressive settings disclosure            |
|  43 | Pixel 7 collector flow              | C                  | current chooser and compact flow                               |
|  44 | Phase 2 Home/Collections Axe        | G                  | settled Axe and semantic Home CTA tokens                       |
|  45 | Phase 2 mobile overflow             | G                  | settled state and no page overflow                             |
|  46 | Phase 3 media-source states         | A, G               | current item route and three source states                     |
|  47 | Phase 3 mobile reading order        | A, G               | current item route/order and no overflow                       |
|  48 | theme bootstrap persistence         | H                  | current Theme control and stored preference                    |
|  49 | System theme behavior               | H                  | live OS change and explicit preference stability               |
|  50 | EN public Dark widths               | H                  | current Theme control and required widths                      |
|  51 | RU public Dark widths               | H                  | same as #50 in RU                                              |
|  52 | protected photo viewer              | A                  | current gallery control, protected derivative and Escape close |

Two additional mock-fixture gaps surfaced only after the first reconciliation run: the admin
ordinary persona and RU messaging persona omitted explicit Closed Alpha eligibility. Correction I
made their intended authenticated state independent of ambient server configuration. These were
not product defects and are retained as focused plus full-suite regressions.
