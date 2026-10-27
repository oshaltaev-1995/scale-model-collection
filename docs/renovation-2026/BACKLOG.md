# Normalized Renovation Backlog

**Cut-off:** 2026-10-27.

This is the stable issue registry for Audit 1–9 and owner observations. `AUD9-013` is intentionally
unused because no source issue was found. Status is one of `OPEN`, `REOPENED`, `PARTIAL`, `CLOSED`,
`NOT_TESTED`, or `DEFERRED`. Confidence describes the evidence separately from status.

“Brief-recorded” means the supplied roadmap describes a prior owner decision; it is not new R0
authorization to implement. Every later package still requires explicit approval.

## Active safety and reliability issues

| ID | Source / severity | Confidence / status | Expected → actual | Evidence | Owner decision | Package / tests / deployment |
|---|---|---|---|---|---|---|
| AUD1-001 | Audit 1 + R0 runtime/code + R1B isolated API/browser; P1 | fix-verified in R1B candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; production `NOT_TESTED` | Guest Catalogue list/detail remains public → R1B prevents the anonymous page from calling participant-only Exchange offers, shows a localized sign-in invitation when enabled, and preserves protected 401/session expiry for authenticated shells. | Real isolated public detail 200 + protected offers 401 + zero guest-page offer requests; RU/EN hard-load/refresh/list-detail-back/manufacturer/series; 320/390 px; full frontend/backend/browser gates. | PRD-03 directly approved for R1B on 2026-10-27; Exchange access remains participant-only. | R1B complete candidate; no auth-policy expansion, schema/data migration, merge, or deployment. Retain regression in release gates. |
| AUD4-001 | Audit 4 + R0 static review; P1 privacy | fix-verified in isolated R1A candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; current production exposure `NOT_TESTED` | Direct and correlated publication-consent checks must suppress every profile whose latest grant is absent, revoked, stale, or missing any populated optional field → R1A aligned the predicates and hardened adjacent projections. No direct `location`-value leak or real-user incident was established. | Central required/optional parity matrix; exact-empty/whitespace regression; isolated two-account Follow and Notification suppression/restoration; affected consumer modules; full backend gate. | Preserve the fail-closed contract; production rollout remains a separate release decision. | R1A complete candidate; no schema/data migration or deployment; retain these regressions in later release gates. |
| AUD9-002 | Deep UX continuation + R1C isolated API/browser; P1 role/product policy | fix-verified in R1C candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; production `NOT TESTED` | Owner-admin-only Catalogue writes → R1C denies ordinary/reviewer contribution writes and positive canonical/publication mutations server-side, removes user proposal entry points, and preserves bounded Reviewer work plus history. | ADR-R1-001; direct Guest/Ordinary/Reviewer/Owner API matrix; historical rows; RU/EN responsive browser and frontend checks. | PRD-01 directly approved for R1C on 2026-10-27; Reviewer is non-publishing and Owner controls canonical/final publication decisions. | R1C complete candidate; no schema/data migration, image processing, merge, or deployment. Retain role matrix in later gates. |
| OWNER-SOC-001 | Social QA addendum/archive + R1D real API/browser; P2 | fix-verified in R1D candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; production `NOT TESTED` | Notification opens the exact Community discussion → R1D preserves `#discussion`, sequences read state with one navigation, retries async anchors, and keeps unavailable targets neutral. | Pre-fix real two-account read/unread `%23` path + 422; fixed read/unread/direct/refresh/same-URL/RU/EN and privacy/deletion browser/API matrix. | Reliability fix directly authorized for R1D on 2026-10-27; no Community visibility change. | R1D complete candidate; no backend projection/policy, schema/data, merge, or deployment. Retain the real regression in later gates. |

## Historical audit crosswalk

| ID | Source / severity | Confidence / status | Expected → actual | Evidence | Owner decision | Package / tests / deployment |
|---|---|---|---|---|---|---|
| AUD1-002 | Audit 1 closure; P2 | fix-verified; `CLOSED` | Closed Alpha registration is explained → corrected at the recorded checkpoint. | Audit 1–7 closure matrix. | Preserve. | Regression in R8; release history `63784d1`; not repeated in R0. |
| AUD1-003 | Audit 1 closure; P2 | fix-verified; `CLOSED` | Public mobile navigation works → corrected at the recorded checkpoint. | Audit 1–7 closure matrix. | Preserve. | Responsive regression in R6/R8; release history `63784d1`; not repeated in R0. |
| AUD3-001 | Audit 3 closure; P2 | fix-verified; `CLOSED` | Light-theme wordmark has sufficient contrast → corrected at the recorded checkpoint. | Audit 3 report and closure matrix. | Preserve. | Theme regression in R6/R8; release history `63784d1`; not repeated in R0. |
| AUD3-002 | Audit 3 + post-release Audit 8; P2 | RC closed, later native/local failure; `PARTIAL` | Shared item photo viewer works across supported builds → later web/server viewer passed, but post-release native/local acceptance remained unclosed. | Audit 3 closure, Audit 8 and deep continuation. | Preserve web fix; do not claim native closure. | R3/R8 web/local/native/physical-device matrix; no R0 deploy. |
| AUD4-002 | Audit 4 closure; P2 | fix-verified; `CLOSED` | Existing DM is resolved/presented correctly → closed in the RC. | Closure matrix and existing-pair route. | Preserve. | R5/R8 two-account regression; release history `63784d1`; not repeated in R0. |
| AUD5-001 | Audit 5 closure; P3 | fix-verified; `CLOSED` | Native RU/EN switching preserves selected local collection → localized native build/checkpoint passed. | Audit 5 report and closure matrix. | Preserve. | Native regression in R8; not repeated in R0. |
| AUD7-001 | Audit 7 + later Audit 8/continuation; P2 | RC closed, later evidence; `PARTIAL` | Analytics cards/grid use available width → later audit still found the wide panel occupying only the left part. | Closure matrix, Audit 8 and continuation. | Preserve prior fix; continue layout correction. | R6/R8 wide-layout regression; no deployment yet. |
| AUD7-002 | Audit 7 closure; P2 | fix-verified; `CLOSED` | Advanced filters have accessible names → corrected and verified. | Audit 7 report and closure matrix. | Preserve. | R6 accessibility regression; not repeated in R0. |
| AUD7-003 | Audit 7 closure; P3 | fix-verified; `CLOSED` | Empty local selector/onboarding is meaningful → corrected and verified. | Audit 7 report and closure matrix. | Preserve. | R6/R8 native regression; not repeated in R0. |
| AUD8-001 | Audit 8/continuation; P2 | later fix-verified; `CLOSED` | Lower Analytics rows remain visible → correction recorded as verified. | Audit 8 reports and continuation. | Preserve. | R6/R8 visual regression; not repeated in R0. |

## Open Audit 9 register

| ID | Source / severity | Confidence / status | Expected → actual | Evidence | Owner decision | Package / tests / deployment |
|---|---|---|---|---|---|---|
| AUD9-001 | Deep UX audit + R1D real browser; P2 | fix-verified in R1D candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; production `NOT TESTED` | SPA navigation and browser history restore appropriate scroll → R1D sends new paths to top, restores Back/Forward, retries fragments, and preserves query-only position. | Unit edge matrix plus real distinct-route/Back/Forward/query and direct/refresh/async/same-URL fragment checks. | Bounded application-level strategy directly authorized for R1D on 2026-10-27. | R1D complete candidate; native hash logic/build covered, real Tauri remains for a later native gate; no deployment. |
| AUD9-003 | Catalogue admin review; P2 | owner/audit observed; `OPEN` | Required manufacturer and disabled Save are explained → requirement marker/reason is missing. | Catalogue admin report/screenshots. | Brief records admin simplification. | R2; form validation + responsive UI tests; no deployment yet. |
| AUD9-004 | Catalogue admin review; P2 | owner/audit observed; `OPEN` | Catalogue creation includes a clear image step → creation has none. | Catalogue admin report/screenshots. | Brief records admin/media workflow. | R2; owner ACL/media draft tests; no deployment yet. |
| AUD9-005 | Catalogue admin continuation; P2 | later partial evidence; `PARTIAL` | Review decisions are efficient and persist → per-record actions exist, but leaving the grid remains; batch/inline efficiency and actual save were not accepted. | Admin review + continuation reports. | Brief records the admin workspace direction. | R2; persisted decision, batch, history and responsive tests; no deployment yet. |
| AUD9-006 | Catalogue admin review; P3 | audit observed; `OPEN` | Manufacturer/series form has the right context title → it says “New Catalogue entry.” | Catalogue admin report/screenshots. | Brief records admin clarity. | R2; copy/i18n test; no deployment yet. |
| AUD9-007 | Catalogue admin review; P2 | audit observed; `OPEN` | Canonical-name immutability is explained before commitment → explanation appears only after creation. | Catalogue admin report/screenshots. | Preserve canonical identity. | R2; creation/help/history tests; no deployment yet. |
| AUD9-008 | Catalogue admin review; P3 | audit observed; `OPEN` | “New entry” reveals and focuses the form → tapping changes state but leaves the form below the fold without scroll/focus. | Catalogue admin report/screenshots. | Brief records responsive admin. | R2/R6; 320/390 px activation/focus/scroll tests; no deployment yet. |
| AUD9-009 | Catalogue admin review; P3 | audit observed; `OPEN` | All admin tabs and continuation are discoverable at 320 px → the third tab is partly hidden and horizontal continuation lacks a clear affordance. | Catalogue admin report/screenshots. | Brief records responsive admin. | R2/R6; 320 px tabs/touch/keyboard tests; no deployment yet. |
| AUD9-010 | Deep UX audit; P2 | audit observed; `OPEN` | Pressing Edit reveals the form immediately → the form can begin below the viewport. | Deep UX report/screenshots. | Brief records the R3 target. | R3/R6; edit-entry focus/scroll tests; no deployment yet. |
| AUD9-011 | Role UX review; P3 | audit observed; `OPEN` | Profile names wrap at natural boundaries → a name breaks mid-word at 320 px. | Role UX report/screenshots. | Brief records social simplification. | R5/R6; long-content responsive/a11y tests; no deployment yet. |
| AUD9-012 | Role UX review; P3 | audit observed; `OPEN` | Exchange action is discoverable in its intended workflow → expected action was absent. | Role UX report/screenshots. | Exact Exchange UX still to scope. | R4/R5; role/state action matrix; no deployment yet. |
| AUD9-014 | Deep UX audit; P3 | visual observation; `OPEN` | Prototype caption/CTA do not overlap → overlap observed. | Deep UX screenshot. | Brief records the PRD-04 distinction. | R3/R6; image-state/viewport visual tests; no deployment yet. |
| AUD9-015 | Deep UX audit; P2 accessibility | audit observed; `OPEN` | Closing Safari photo viewer returns focus correctly → return is unreliable. | Deep UX report/screenshots. | Accessibility required. | R3/R6; Safari keyboard/focus test; no deployment yet. |
| AUD9-016 | Deep UX audit; P4 suggestion | aesthetic suggestion; `DEFERRED` | Optional blue progress polish → current treatment is functional but visually unrefined. | Deep UX report. | No priority decision. | R6 candidate; visual acceptance only; no deployment planned. |
| AUD9-017 | Deep UX audit + R1D real browser/API; P2 safety | fix-verified in R1D candidate; `CLOSED` at repository/package level; `NOT DEPLOYED`; production `NOT TESTED` | Logout-all asks for confirmation → R1D adds an accessible explicit dialog, non-mutating cancel/Escape, duplicate guard, and visible failure state around unchanged backend semantics. | Focus/keyboard/error units; real RU/EN mobile/light/dark dialog, one confirm POST, and second-session `401`. | Confirmation directly authorized for R1D on 2026-10-27. | R1D complete candidate; current-session logout and backend security semantics unchanged; no deployment. |
| AUD9-018 | Deep UX audit; P3 | audit observed; `OPEN` | Contact label/email layout is stable → presentation can appear stuck/malformed. | Deep UX screenshot. | No detailed design yet. | R6; RU/EN responsive visual tests; no deployment yet. |
| AUD9-019 | Catalogue admin review; P3 | audit observed; `OPEN` | User-facing admin UI minimizes raw technical IDs/SHA → technical values are too prominent. | Admin report/screenshots. | Preserve audit data, simplify presentation. | R2/R6; owner workflow + details disclosure tests; no deployment yet. |
| AUD9-020 | Catalogue admin review; P3 | audit observed; `OPEN` | Placeholder status is truthful → status wording can mislead. | Admin report/screenshots. | Current media contract stays fail-closed. | R2/R6; state/copy tests; no deployment yet. |
| AUD9-021 | Catalogue admin review; P3 | audit observed; `OPEN` | Labels and values have consistent spacing → inconsistent spacing observed. | Admin report/screenshots. | Brief records design-system consistency. | R2/R6; responsive visual tests; no deployment yet. |
| AUD9-022 | Deep UX audit; P3 | audit observed; `OPEN` | Analytics reflows when a panel collapses → large empty area remains. | Deep UX screenshot. | Brief records PRD-14. | R6; collapsed-state viewport tests; no deployment yet. |

## Owner request and Social QA register

| ID | Source / severity | Confidence / status | Expected → actual | Evidence | Owner decision | Package / tests / deployment |
|---|---|---|---|---|---|---|
| OWNER-SOC-002 | Social QA + code; P2 | code-verified split; data loss not indicated and current data `NOT_TESTED`; `PARTIAL` | One understandable saved-content destination → saved public collection/items and Community posts use separate APIs; Wishlist is a separate concept. | Social QA archive; saved APIs/services. | PRD-17 aggregation details/sign-off pending. | R5/ADR-R5-002; aggregate/sort/pagination/consent/unavailable/removal tests after decision; no deployment yet. |
| OWNER-SOC-003 | Social QA; P2 owner UX | owner-observed; `OPEN` | Social screens are concise → profiles/feed/discussions/DM are visually dense and tall. | Social QA screenshots/PDFs. | Brief records PRD-16. | R5/R6; task-flow and viewport acceptance; no deployment yet. |
| OWNER-SOC-004 | Social QA; P2/P3 owner UX | owner-observed; `OPEN` | Social actions fit narrow layouts → actions crowd at small widths. | Social QA screenshots/PDFs. | Brief records responsive simplification. | R5/R6; 320/390 px touch/keyboard tests; no deployment yet. |
| OWNER-UX-015 | Renovation roadmap; owner request | brief-recorded direction; `OPEN` | Photo manager uses a stable 1/2/10-photo grid, visible primary state, shared actions, and a sensible modal width → current target is incomplete. | Roadmap v1.1 + general screenshots. | Brief-recorded; package approval pending. | R3; photo-count/action/responsive matrix; no deployment yet. |
| OWNER-UX-016 | Renovation roadmap; owner request | brief-recorded direction; `OPEN` | Add/manage photo CTA is available in view and edit modes via touch/keyboard → availability is inconsistent. | Roadmap v1.1 + item screenshots. | Brief-recorded; package approval pending. | R3; view/edit/native/a11y tests; no deployment yet. |
| OWNER-UX-017 | Renovation roadmap; owner request | code-verified partial; `PARTIAL` | Collection grid uses approved Catalogue illustration when personal primary photo is absent, visibly labelled as a prototype → detail has fallback, grid/cards do not consistently. | Roadmap v1.1; item/card code and screenshots. | Brief records PRD-04. | R3; privacy/fallback/thumbnail tests; no deployment yet. |
| OWNER-UX-018 | Renovation roadmap; owner request | brief-recorded direction; `OPEN` | Editor grid, article, and colour swatch are compact and comprehensible → current editor remains database-like. | Roadmap v1.1 + item screenshots. | Brief-recorded; package approval pending. | R3; RU/EN responsive form tests; no deployment yet. |
| OWNER-UX-019 | Renovation roadmap; owner request | brief-recorded direction; `OPEN` | Historical date and public/private notes are clear and separate → current UX needs reorganization without merging fields. | Roadmap v1.1 + item screenshots. | Brief records PRD-05. | R3; persistence/privacy/date tests; no deployment yet. |
| OWNER-UX-020 | Renovation roadmap; owner request | brief-recorded direction; `OPEN` | Acquisition, packaging, tags/category, and extra parameters use progressive disclosure → current presentation is too dense. | Roadmap v1.1 + item screenshots. | Brief records PRD-06. | R3; domain persistence and progressive-disclosure tests; no deployment yet. |
| OWNER-UX-021 | Renovation roadmap; owner request | brief-recorded direction with contract conflict; `OPEN` | Mistaken item enters recoverable Recently Deleted without invented disposition → owned item cannot currently be soft-deleted before terminal disposition/archive. | Roadmap v1.1; lifecycle API/docs/code. | Brief records PRD-07; ADR-R4-001/package approval pending. | R4; transition/history/restore/import-export tests; no deployment yet. |
| OWNER-UX-022 | Social QA screenshots; owner observation | visually observed; `OPEN` | RU counters use correct singular/plural → incorrect forms appear for one item/profile/collection. | Social QA screenshots. | Owner observation; priority not separately confirmed. | R6; ICU/plural RU unit+visual tests; no deployment yet. |
| OWNER-UX-023 | Social QA screenshots; owner observation | visually observed; `OPEN` | Notification actor/text spacing is readable → missing spacing was observed. | Social QA screenshots. | No separate product decision required. | R6; RU/EN rendering test; no deployment yet. |

## Redacted QA-object inventory

This is a historical, read-only inventory from the supplied reports. Current existence/counts are
`NOT_TESTED`; labels are shortened and identifiers, emails, handles, message text, and filenames
containing private content are omitted. R0 authorizes no cleanup.

| Ref | Reported snapshot | Classification / uncertainty | Owner decision / next safe action |
|---|---|---|---|
| QA-AUDIT2 | Test collection used for Audit 2; exact private identifiers redacted. | QA-labelled; current state `NOT_TESTED`. | Preserve; re-identify read-only before any cleanup proposal. |
| QA-AUDIT3 | Original collection reported with 7 items/4 photos; imported pre-deletion backup snapshot with 8 items/4 photos. | QA import/export evidence; the historical count difference is explained by snapshot timing, while current state is `NOT_TESTED`. | Preserve both until bounded import reconciliation and owner sign-off. |
| QA-AUDIT4 | Exchange-test collection/item set. | QA-labelled; current state and linked social records `NOT_TESTED`. | Preserve for R5/R8 regression unless owner explicitly retires it. |
| QA-AUDIT5 | Native/local collection reported with 5 items/2 photos plus an imported copy. | QA portability evidence; current state `NOT_TESTED`. | Preserve for native/import regression; no automatic merge. |
| QA-AUD9-CATALOGUE | Unpublished Catalogue photo-flow draft. | QA-labelled global draft; publication state historically unpublished. | Preserve history; re-identify with owner before any archive action. |
| QA-AUDIT-PRIVATE-PHOTO-A | Earlier private test item with 1 photo. | Contains private media; current state `NOT_TESTED`. | Keep fail-closed; never copy raw evidence into Git. |
| QA-AUDIT-PRIVATE-PHOTO-B | Later private test item (model label redacted) with 2 photos. | Contains private media; current state `NOT_TESTED`. | Keep fail-closed; never copy raw evidence into Git. |
| QA-NATIVE-IMPORT | Pre-existing “Native acceptance” imported collection reported with 30 models. | Predates Audit 5 and was explicitly left unchanged; current state `NOT_TESTED`. | Preserve as a non-cleanup target unless owner separately classifies it. |
| QA-UX-DELETE | Disposable deletion-UX item reported still active. | Explicit QA intent, but deletion was not authorized in R0. | Use only in an approved R4 recovery test, then follow supported cleanup with mutation log. |
| QA social records | Two-account follows, DM, Community posts/comments/reactions/saves/notifications. | Mixed linked QA data; exact counts/content intentionally omitted. | Preserve for R1A/R1D/R5 tests; clean only as one dependency-aware package. |
| Export/ZIP snapshots | Portable/import/export snapshots plus a historically started export job for a real owner collection; no archive was downloaded or transferred. | Mixed QA and real-owner workflow; current job/link/file existence is `NOT_TESTED`. | Do not delete; owner classifies and confirms retention first. |

Any later cleanup must capture a fresh read-only inventory, exact redacted target manifest,
dependency impact, export/backup where needed, supported archive/recovery path, owner approval, and a
before/after mutation log.

## Preserved behaviours

- `CatalogueItem` and physical `CollectionItem` remain distinct.
- Lifecycle, disposition, archive, restore, 30-day purge, provenance, rights, and moderation history
  remain preserved.
- Personal item media remains private under the current contract.
- Saved records in both stores remain preserved; Wishlist intent stays separate under PRD-17.
- Owner-observed working profiles, follows, feed, reactions, comments, DMs, and Community saves are
  regression inputs, not blanket `PASS` claims.
