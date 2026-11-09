# R8B3 route and action matrix

Frozen application: `081f41ea33e1694366652384b61279c0e219fff6`.

The source router contains **51 explicit records**, including the empty redirect, plus **one
wildcard**: denominator **52**. Status counts below are mutually exclusive: **30 verified in
R8B3**, **22 inherited from independently accepted evidence on the same frozen RC1**, **0 FAIL**,
**0 NOT TESTED**, **0 not applicable**. An inherited row can also have supplemental R8B3 negative
or responsive evidence without moving into the R8B3 count unless its normal role/action was
executed here.

Evidence abbreviations:

- `R8B3-route`: `results/route-action-matrix.json`, final log `111`;
- `R8B3-cross`: `results/cross-browser-accessibility.json`, final log `107`;
- `R8B11`: independently accepted R8B1.1 report and ZIP, collector/local/Portable journeys;
- `R8B21`: independently accepted R8B2.1 report, claim matrix and ZIP;
- `R8B2`: retained R8B2 real browser results used by the accepted R8B2.1 correction.

## Router denominator

|   # | Route                                     | Role / entry             | Meaningful action and observed result                                                            | Evidence                                 | Status        |
| --: | ----------------------------------------- | ------------------------ | ------------------------------------------------------------------------------------------------ | ---------------------------------------- | ------------- |
|   1 | `''`                                      | Guest, localized root    | Redirected to `/en/login`.                                                                       | R8B3-route                               | VERIFIED R8B3 |
|   2 | `login`                                   | Guest                    | Malformed email kept Sign in disabled; no request.                                               | R8B3-route, screenshot `01`              | VERIFIED R8B3 |
|   3 | `register`                                | Guest                    | Malformed email was rejected by the visible form.                                                | R8B3-route                               | VERIFIED R8B3 |
|   4 | `verify-email`                            | Guest, missing token     | Truthful bounded token state rendered.                                                           | R8B3-route                               | VERIFIED R8B3 |
|   5 | `forgot-password`                         | Guest                    | Neutral reset request completed with announced status.                                           | R8B3-route                               | VERIFIED R8B3 |
|   6 | `reset-password`                          | Guest, missing token     | Truthful bounded token state rendered.                                                           | R8B3-route                               | VERIFIED R8B3 |
|   7 | `terms`                                   | Guest                    | Terms and footer legal navigation were readable.                                                 | R8B3-route                               | VERIFIED R8B3 |
|   8 | `privacy-policy`                          | Guest                    | Policy rendered in EN and RU/Dark/mobile.                                                        | R8B3-route, screenshot `02`              | VERIFIED R8B3 |
|   9 | `community-guidelines`                    | Guest                    | Community rules and legal footer rendered.                                                       | R8B3-route                               | VERIFIED R8B3 |
|  10 | `contacts`                                | Guest                    | Contact/privacy-request method rendered.                                                         | R8B3-route                               | VERIFIED R8B3 |
|  11 | `support-project`                         | Guest                    | Support meaning, privacy and external-bank boundary rendered; actual zoom tested separately.     | R8B3-route/cross/zoom                    | VERIFIED R8B3 |
|  12 | `apps`                                    | Guest                    | Open Web version reached normal sign-in; browser Back restored Apps.                             | R8B3-route                               | VERIFIED R8B3 |
|  13 | `account`                                 | Participant              | Log-out-all dialog opened by keyboard, Escape closed it and restored focus.                      | R8B3-route/cross                         | VERIFIED R8B3 |
|  14 | `profile`                                 | Participant              | Collector-search section link opened; Back restored Profile.                                     | R8B3-route                               | VERIFIED R8B3 |
|  15 | `privacy`                                 | Participant              | Manage Collections opened; Back restored Privacy & sharing.                                      | R8B3-route                               | VERIFIED R8B3 |
|  16 | `community`                               | Eligible participant     | Feed tabs, loaded-page navigation and return/focus.                                              | R8B2 real journey, accepted by R8B21     | INHERITED     |
|  17 | `community/posts/:postId`                 | Eligible participant     | Other-account comment → notification → exact `#discussion` target and return.                    | R8B2/R5E real journey, accepted by R8B21 | INHERITED     |
|  18 | `feed`                                    | Participant              | Legacy Feed compatibility remained reachable and bounded.                                        | R8B2                                     | INHERITED     |
|  19 | `following`                               | Participant              | Following list and profile navigation.                                                           | R8B2 social journey                      | INHERITED     |
|  20 | `followers`                               | Participant              | Private incoming Followers, removal and block effects.                                           | R8B2/R5D.1 evidence                      | INHERITED     |
|  21 | `collectors`                              | Opted-in participant     | Search/result/profile return context.                                                            | R8B2/R5C.2 evidence                      | INHERITED     |
|  22 | `saved`                                   | Participant              | All four filters, target return, exact removal and neutral Post with Community OFF.              | R8B21 exact Saved checks                 | INHERITED     |
|  23 | `messages`                                | Participant              | Compose/existing-conversation distinction and source return.                                     | R8B2/R5E evidence                        | INHERITED     |
|  24 | `messages/:conversationId`                | Conversation participant | Existing dialog continued without creating an empty conversation.                                | R8B2/R5D.1/R5E evidence                  | INHERITED     |
|  25 | `notifications/preferences`               | Participant              | One switch changed and was restored with announced success.                                      | R8B3-route                               | VERIFIED R8B3 |
|  26 | `notifications`                           | Participant              | Settings link and Back restored Notifications.                                                   | R8B3-route, screenshot `04`              | VERIFIED R8B3 |
|  27 | `moderation`                              | Owner/moderator          | Community and direct-message queues switched without mutation.                                   | R8B3-route                               | VERIFIED R8B3 |
|  28 | `admin`                                   | Owner                    | Exact synthetic account search returned the intended participant.                                | R8B3-route, screenshot `06`              | VERIFIED R8B3 |
|  29 | `s/:token`                                | Guest                    | Valid independent share/revoke inherited; invalid token showed neutral unavailable state here.   | R8B21 publicity + R8B3 boundary          | INHERITED     |
|  30 | `u/:handle/collections/:collectionSlug`   | Guest                    | Current public Collection inherited; missing slug remained non-disclosing here.                  | R8B21 publicity + R8B3 boundary          | INHERITED     |
|  31 | `u/:handle/items/:publicItemId`           | Guest                    | Current public item inherited; missing UUID remained non-disclosing here.                        | R8B21 publicity + R8B3 boundary          | INHERITED     |
|  32 | `u/:handle`                               | Guest                    | Current public profile inherited; missing handle remained non-disclosing here.                   | R8B21 publicity + R8B3 boundary          | INHERITED     |
|  33 | `home`                                    | Participant              | Home rendered in the authenticated shell.                                                        | R8B3-route                               | VERIFIED R8B3 |
|  34 | `getting-started`                         | Participant              | Continue moved focus to the new heading.                                                         | R8B3-route                               | VERIFIED R8B3 |
|  35 | `collections/local`                       | Local collector          | Reload/offline data, photos and Portable round-trip.                                             | R8B11 story F                            | INHERITED     |
|  36 | `collections`                             | Participant              | Search/filter/page/scroll/focus and item return context.                                         | R8B11 stories A–D                        | INHERITED     |
|  37 | `wishlist`                                | Participant              | Wishlist remained distinct from Saved through add/remove.                                        | R8B21 exact check                        | INHERITED     |
|  38 | `transfers`                               | Participant              | Export/import and download/upload behavior, including Portable bytes.                            | R8B11 stories F/G                        | INHERITED     |
|  39 | `analytics`                               | Participant              | All/one/selected report scope and URL/Back restoration.                                          | R8B11 inherited R3F.1 journey            | INHERITED     |
|  40 | `catalogue`                               | Guest/participant        | Public list/detail navigation and Wishlist separation.                                           | R8B21                                    | INHERITED     |
|  41 | `catalogue/items/:catalogueItemId`        | Guest                    | Valid published item inherited; missing and malformed values were bounded here.                  | R8B21 + R8B3 boundaries                  | INHERITED     |
|  42 | `catalogue/manufacturers/:manufacturerId` | Guest                    | Exact Series link opened and Back restored maker context in three engines.                       | R8B3-route/cross                         | VERIFIED R8B3 |
|  43 | `catalogue/series/:seriesId`              | Guest                    | Exact Series rendered; Back/Forward preserved identity.                                          | R8B3-route/cross, screenshot `03`        | VERIFIED R8B3 |
|  44 | `catalogue/manage/items/:catalogueItemId` | Owner/Reviewer           | Exact Owner item rendered; inherited Quick/history actions remain exact.                         | R8B3-route + R8B21                       | VERIFIED R8B3 |
|  45 | `catalogue/manage`                        | Owner                    | Item/batch workspace and explicit independent results.                                           | R8B21 batch/Quick evidence               | INHERITED     |
|  46 | `catalogue/logos`                         | Owner                    | File selection exposed rights form and fully reachable final CTA at 390 px; Reviewer redirected. | R8B3-route, screenshots `07`, `07b`      | VERIFIED R8B3 |
|  47 | `catalogue/contributions`                 | Owner                    | Optional help opened by click; Owner-workspace link remained available.                          | R8B3-route                               | VERIFIED R8B3 |
|  48 | `catalogue/media`                         | Owner                    | Local candidate file selected; final upload action remained visible; no submit.                  | R8B3-route, screenshot `08`              | VERIFIED R8B3 |
|  49 | `catalogue/media-review`                  | Reviewer                 | Read-only view exposed no Owner mutation controls; exact Owner audit is inherited.               | R8B3-route + R8B21 Media Audit           | VERIFIED R8B3 |
|  50 | `catalogue/duplicates`                    | Owner                    | Discovery executed; explicit second ID opened comparison; no merge.                              | R8B3-route, screenshot `09`              | VERIFIED R8B3 |
|  51 | `items/:itemId`                           | Participant              | Valid item/photo/edit/return inherited; missing and malformed IDs showed bounded errors here.    | R8B11 + R8B3 boundaries                  | INHERITED     |
|  52 | `**`                                      | Guest                    | Unknown route rendered the explicit not-found page.                                              | R8B3-route                               | VERIFIED R8B3 |

## Independent action denominator

Denominator **18 action families**: **11 verified in R8B3**, **7 inherited**, **0 FAIL**, **0 NOT
TESTED**. Physical device and real assistive-technology sessions are tracked separately in the
browser/device matrix rather than hidden in this denominator.

| Action family                         | Result                                                                                                                 | Evidence                            | Status        |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------- | ------------- |
| Browser Back/Forward                  | Apps and maker/Series identity restored; three engines repeated the public subset.                                     | R8B3-route/cross                    | VERIFIED R8B3 |
| Contextual return to results          | Search/filter/page/scroll/focus restored.                                                                              | R8B11 stories A/C                   | INHERITED     |
| Plain section link                    | Explicit Collection destination stayed distinct from return-to-origin.                                                 | R8B11 story C                       | INHERITED     |
| Mobile drawer                         | Enter opened, first link focused, Escape closed, opener regained focus, closed links held no focus.                    | R8B3-route                          | VERIFIED R8B3 |
| Invalid form                          | Login/Register blocked malformed email before request.                                                                 | R8B3-route                          | VERIFIED R8B3 |
| Dialog                                | Account dialog keyboard open/Escape/focus return passed in Chromium, Firefox and WebKit.                               | R8B3-route/cross                    | VERIFIED R8B3 |
| Theme/System/reduced motion           | Light/Dark plus System reaction and `prefers-reduced-motion` observed.                                                 | R8B3-route                          | VERIFIED R8B3 |
| Language switch                       | EN→RU→EN kept `/support-project`.                                                                                      | R8B3-cross                          | VERIFIED R8B3 |
| Filters/reset/sort/pagination         | Collector, Saved, Analytics and Catalogue paging remained canonical.                                                   | R8B11/R8B21                         | INHERITED     |
| File chooser / last CTA               | Logo and legacy media selected local synthetic bytes without submit; Logo final action was fully in view after scroll. | R8B3-route                          | VERIFIED R8B3 |
| Download/export                       | Portable export/import retained original bytes/order/primary.                                                          | R8B11 story F                       | INHERITED     |
| Photo viewer/management               | Personal photo priority, viewer, delete/recovery and privacy passed.                                                   | R8B11 stories B–D                   | INHERITED     |
| Tabs                                  | Moderation Community/direct-message tabs changed the applied view.                                                     | R8B3-route                          | VERIFIED R8B3 |
| Announced toggle result               | Notification preference changed/restored with visible status.                                                          | R8B3-route                          | VERIFIED R8B3 |
| Owner compare without mutation        | Duplicate discovery and comparison rendered without merge.                                                             | R8B3-route                          | VERIFIED R8B3 |
| Keyboard focus                        | Drawer, dialog and onboarding heading focus contracts passed.                                                          | R8B3-route/cross                    | VERIFIED R8B3 |
| Two-account post/comment/notification | Comment by the other participant produced the exact notification/discussion destination and return.                    | R8B2 real journey accepted by R8B21 | INHERITED     |
| PWA/local reload/offline              | Nested reload, actual offline reload and IndexedDB/Portable continuity passed on this RC1.                             | R8B11 story F                       | INHERITED     |
