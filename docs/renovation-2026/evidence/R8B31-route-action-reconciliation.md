# R8B3.1 route and action reconciliation

Frozen application: `081f41ea33e1694366652384b61279c0e219fff6`.

This ledger corrects the evidentiary level of the historical R8B3 matrix without rewriting its
report or ZIP. `ACTION` means that a runner performed a user action and asserted its observable
result. `OPENED` means that the page identity and settled presentation were asserted, but no
business result is claimed for that row. `INHERITED` names an independently accepted same-RC1
scenario. An inherited row can have a new boundary check without converting that boundary into a
full positive journey.

Primary files:

- historical R8B3 ZIP `results/route-action-matrix.json` and runner
  `R8B3-route-action-matrix.mjs`;
- R8B3.1 `results/interface-delta.json`, `results/settled-captures.json` and
  `results/cross-browser-action.json`;
- independently accepted R8B1.1 and R8B2.1 reports/archives for rows marked `INHERITED`.

## 52 router rows

|   # | Route                                     | Level     | Exact scenario/assertion                                                                                                                           |
| --: | ----------------------------------------- | --------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
|   1 | `''`                                      | ACTION    | R8B3 `root redirect reaches localized login`.                                                                                                      |
|   2 | `login`                                   | ACTION    | R8B3 malformed email left Sign in disabled and invalid before any request.                                                                         |
|   3 | `register`                                | ACTION    | R8B3 malformed email left Register disabled and invalid before any request.                                                                        |
|   4 | `verify-email`                            | ACTION    | R8B3.1 no-token URL: token remained blank and primary action disabled.                                                                             |
|   5 | `forgot-password`                         | ACTION    | R8B3 submitted a synthetic `.invalid` email and awaited the neutral status.                                                                        |
|   6 | `reset-password`                          | ACTION    | R8B3.1 no-token URL: token remained blank and primary action disabled.                                                                             |
|   7 | `terms`                                   | ACTION    | R8B3.1 clicked the visible Privacy link and asserted `/privacy-policy` plus its heading.                                                           |
|   8 | `privacy-policy`                          | OPENED    | R8B3 asserted EN and RU/Dark/mobile headings; R8B3.1 also loaded it in desktop Safari.                                                             |
|   9 | `community-guidelines`                    | OPENED    | R8B3 asserted heading and no horizontal overflow.                                                                                                  |
|  10 | `contacts`                                | ACTION    | R8B3.1 asserted usable `mailto:` links for support and configured privacy contact.                                                                 |
|  11 | `support-project`                         | ACTION    | R8B3 opened the page; R8B3 actual browser zoom asserted 100/200/400% reflow on this exact surface.                                                 |
|  12 | `apps`                                    | ACTION    | R8B3 clicked Open web version, asserted Login, then Back restored Apps.                                                                            |
|  13 | `account`                                 | ACTION    | R8B3/R8B3.1 real keyboard opened the logout-all dialog, Escape closed it, focus returned, and Tab proceeded.                                       |
|  14 | `profile`                                 | ACTION    | R8B3 clicked Open collector search, then Back and settled Profile again.                                                                           |
|  15 | `privacy`                                 | ACTION    | R8B3 clicked Manage Collections, then Back and settled Privacy again.                                                                              |
|  16 | `community`                               | INHERITED | Accepted R8B2/R8B2.1 feed-tab, navigation and return/focus journey.                                                                                |
|  17 | `community/posts/:postId`                 | ACTION    | R8B3.1 A created post, B created exact comment, notification opened exact `#discussion`; IDs are in `interface-delta.json`.                        |
|  18 | `feed`                                    | ACTION    | R8B3.1 opened Home through visible mobile navigation, clicked Home's visible View all link and asserted settled `/feed`.                           |
|  19 | `following`                               | INHERITED | Accepted R8B2 social journey.                                                                                                                      |
|  20 | `followers`                               | INHERITED | Accepted R8B2/R5D.1 incoming Followers/removal/block journey.                                                                                      |
|  21 | `collectors`                              | INHERITED | Accepted R8B2/R5C.2 search/result/profile-return journey.                                                                                          |
|  22 | `saved`                                   | INHERITED | Accepted R8B2.1 four filters, target return, removal and Community-OFF neutral Post checks.                                                        |
|  23 | `messages`                                | INHERITED | Accepted R8B2/R5E compose/existing-conversation/source-return journey.                                                                             |
|  24 | `messages/:conversationId`                | INHERITED | Accepted R8B2/R5D.1/R5E existing-dialog journey.                                                                                                   |
|  25 | `notifications/preferences`               | ACTION    | R8B3 toggled one preference, awaited visible saved status and restored the original value.                                                         |
|  26 | `notifications`                           | ACTION    | R8B3.1 loaded exact notification, asserted post link/comment IDs, opened it and Back restored Notifications.                                       |
|  27 | `moderation`                              | OPENED    | R8B3 asserted the screen; it invoked two target tabs, but the JSON did not independently assert queue payload identity. No stronger claim is made. |
|  28 | `admin`                                   | ACTION    | R8B3.1 exact search settled to one matching account; capture `05` has no loading state.                                                            |
|  29 | `s/:token`                                | INHERITED | Accepted R8B2.1 valid share/revoke; R8B3 adds invalid-token neutral boundary only.                                                                 |
|  30 | `u/:handle/collections/:collectionSlug`   | INHERITED | Accepted R8B2.1 current public Collection; R8B3 adds missing-slug boundary only.                                                                   |
|  31 | `u/:handle/items/:publicItemId`           | INHERITED | Accepted R8B2.1 current public item; R8B3 adds missing-item boundary only.                                                                         |
|  32 | `u/:handle`                               | INHERITED | Accepted R8B2.1 public profile; R8B3 adds missing-handle boundary only.                                                                            |
|  33 | `home`                                    | ACTION    | R8B3.1 reached Home through Menu via real Tab/Enter, then used its visible Community navigation.                                                   |
|  34 | `getting-started`                         | ACTION    | R8B3 pressed Continue and asserted focus moved to the new H1.                                                                                      |
|  35 | `collections/local`                       | INHERITED | Accepted R8B1.1 reload/offline/photos/Portable story F.                                                                                            |
|  36 | `collections`                             | INHERITED | Accepted R8B1.1 stories A–D search/filter/page/scroll/focus/item return.                                                                           |
|  37 | `wishlist`                                | INHERITED | Accepted R8B2.1 add/remove and Saved separation.                                                                                                   |
|  38 | `transfers`                               | INHERITED | Accepted R8B1.1 Portable export/import with bytes/order/primary.                                                                                   |
|  39 | `analytics`                               | INHERITED | Accepted same-RC1 R3F.1/R8B1.1 All/one/selected and URL/Back restoration.                                                                          |
|  40 | `catalogue`                               | INHERITED | Accepted R8B2.1 public list/detail and Wishlist separation.                                                                                        |
|  41 | `catalogue/items/:catalogueItemId`        | INHERITED | Accepted valid publication projection; R8B3 adds missing/malformed boundaries only.                                                                |
|  42 | `catalogue/manufacturers/:manufacturerId` | ACTION    | R8B3 clicked the exact Series link and asserted its URL.                                                                                           |
|  43 | `catalogue/series/:seriesId`              | ACTION    | R8B3 Back/Forward settled the exact Series identity; three engines repeated the public subset.                                                     |
|  44 | `catalogue/manage/items/:catalogueItemId` | OPENED    | R8B3.1 asserted a fully loaded exact workspace with menu closed; Quick/history mutations remain inherited from R8B2.1.                             |
|  45 | `catalogue/manage`                        | INHERITED | Accepted R8B2.1 item/batch/independent-results workflow.                                                                                           |
|  46 | `catalogue/logos`                         | ACTION    | R8B3 selected synthetic bytes, asserted the rights form/final CTA and Reviewer redirect. No submit.                                                |
|  47 | `catalogue/contributions`                 | ACTION    | R8B3 clicked accessible help and asserted non-empty popover.                                                                                       |
|  48 | `catalogue/media`                         | ACTION    | R8B3 selected synthetic bytes and asserted final upload control. No submit.                                                                        |
|  49 | `catalogue/media-review`                  | ACTION    | R8B3.1 Reviewer loaded exact candidate and human facts, then asserted zero Owner mutation controls.                                                |
|  50 | `catalogue/duplicates`                    | ACTION    | R8B3 ran discovery, entered exact second ID and asserted comparison heading. No merge.                                                             |
|  51 | `items/:itemId`                           | INHERITED | Accepted R8B1.1 valid detail/photo/edit/return; R8B3 adds missing/malformed boundaries only.                                                       |
|  52 | `**`                                      | ACTION    | R8B3 asserted explicit not-found heading and no overflow.                                                                                          |

Reconciled denominator: **28 ACTION**, **4 OPENED**, **20 INHERITED**, total **52**. `OPENED` is
not a failed route; it is a deliberately narrower evidence claim.

## 18 action families

| Action family                         | Level     | Exact scenario/assertion                                                                                             |
| ------------------------------------- | --------- | -------------------------------------------------------------------------------------------------------------------- |
| Browser Back/Forward                  | ACTION    | R8B3 Apps and maker/Series; R8B3.1 exact notification Back.                                                          |
| Contextual return to results          | INHERITED | R8B1.1 stories A/C.                                                                                                  |
| Plain section link                    | INHERITED | R8B1.1 explicit Collection destination versus return context.                                                        |
| Mobile drawer                         | ACTION    | R8B3.1 Tab/Shift+Tab, Enter, Escape, detached drawer, focus return and next Tab.                                     |
| Invalid form                          | ACTION    | R8B3 Login/Register; R8B3.1 Firefox invalid-credential error and reachable primary action.                           |
| Dialog                                | ACTION    | R8B3.1 real keyboard open/Escape/focus return/next Tab.                                                              |
| Theme/System/reduced motion           | ACTION    | R8B3 computed theme transitions and media preference.                                                                |
| Language switch                       | ACTION    | R8B3 cross-browser runner preserved Support route EN→RU→EN.                                                          |
| Filters/reset/sort/pagination         | INHERITED | R8B1.1/R8B2.1 collector, Saved, Analytics and Catalogue scenarios.                                                   |
| File chooser / last CTA               | ACTION    | R8B3 Logo and legacy media synthetic selection; no submission.                                                       |
| Download/export                       | INHERITED | R8B1.1 Portable story F.                                                                                             |
| Photo viewer/management               | INHERITED | R8B1.1 stories B–D.                                                                                                  |
| Tabs                                  | OPENED    | R8B3 invoked Moderation tabs, but its result JSON lacks a queue-identity assertion; not promoted to result-verified. |
| Announced toggle result               | ACTION    | R8B3 preference status plus restored value.                                                                          |
| Owner compare without mutation        | ACTION    | R8B3 exact duplicate comparison heading; no merge.                                                                   |
| Keyboard focus                        | ACTION    | R8B3.1 natural drawer/dialog sequences and explicit next-Tab behavior.                                               |
| Two-account post/comment/notification | ACTION    | R8B3.1 exact post/comment/notification/link IDs and Back restoration.                                                |
| PWA/local reload/offline              | INHERITED | Same-RC1 accepted R8B1.1 story F.                                                                                    |

The old `11 verified / 7 inherited` count mixed performed clicks and asserted outcomes. The
reconciled levels are **11 ACTION**, **1 OPENED** and **6 INHERITED**, total **18**. This correction
does not change the product or invalidate the historical R8B3 ZIP.
