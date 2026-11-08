# R8A RC1 obligation registry

**Assessment date:** 2026-11-08  
**Frozen candidate:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Accepted R7I parent:** `aaff1ec9009895071d2b46d8847833de68233568`  
**Sole/current test schema head:** `20261108_0077`  
**Scope:** R8 Phase A traceability only; production and Phase B were not tested.

## Method and evidence keys

This is an obligation ledger, not a package-success list. Each stable PRD, AUD, OWNER, R2 and R7
identifier has one row. Historical `NEEDS FIX` and `PARTIAL` results remain part of the lineage; a
row relies only on the later corrective checkpoint named in that row. The current surface column
names the code/API/UI/job boundary rather than treating ancestry as proof.

Classifications are restricted to the Owner-approved vocabulary:

- `VERIFIED ON RC1` — the named behavior was executed on exact RC1 in this Phase A run;
- `INHERITED — APPLICABLE` — prior evidence was inspected for scenario, tested SHA and responsible
  later diffs; any RC1 spot-check is stated but does not widen the inherited claim;
- `NOT PROVEN` — required proof is absent;
- `CONTRADICTED` — current behavior/evidence conflicts with the obligation;
- `DEFERRED BY DECISION` — the decision register or R8 boundary explicitly places the proof later.

Evidence keys used below:

| Key | Evidence and applicability check |
| --- | --- |
| `A-RC` | Exact RC1 Git/remote/parent/docs-only diff, lock hashes and isolated Alembic `heads/current/check`; run report §2. |
| `A-BE` | Exact RC1 focused backend integration: `36 passed`; real isolated PostgreSQL/Garage, selected Catalogue, photo/lifecycle, Navigator/Analytics, Saved/social/Exchange and R7 seams. |
| `A-FE` | Exact RC1 focused Angular: 8 files, `255 passed`; route/state/workspace/PhotoViewer surfaces. |
| `E-R1` | Accepted R1A–R1D role/privacy/public-entry/navigation evidence listed in the RC1 manifest. |
| `E-R2` | Accepted cumulative R2 `0ed81f5...`, R2 ADRs and corrective package evidence. |
| `E-R3` | Accepted cumulative functional R3 `a413214...` and R3 contract; RC1 spot-checks `A-BE/A-FE` where named. |
| `E-R4` | Accepted cumulative R4 `701539c...` and lifecycle/removal contract; RC1 spot-checks `A-BE`. |
| `E-R5` | Accepted cumulative functional R5 `36bbf17...` and social/Saved contract; RC1 spot-checks `A-BE/A-FE`. |
| `E-R6` | Accepted application `38f0cf3...`, documentation `64e208a...`, R6 ledger and presentation contract. |
| `E-R7` | Accepted frozen R7 `f642764...`, R7I `aaff1ec...`, source contract and corrected R7H/H.3/H.5 evidence. |

Shared checkpoint resolution for the evidence keys (full SHAs are retained in the RC manifest and
stage contracts):

| Key | Accepted/corrective checkpoint used by the rows |
| --- | --- |
| `E-R1` | R1A `685582b7e990b99c372544a2880cc940e3d1014b`; R1B `2808de25cbc36c935b5b97de1d28c7324bce69ef`; R1C `9d91ef5c68221ddd917fdc848914ed2368d672fb`; R1D `428cda5dcd8da03759fa3ec8e95c85ae76981d37`. |
| `E-R2` | cumulative accepted `0ed81f5664c197c67a7f59f31a6ca457ec846c86`; the registry retains each R2 corrective package named in `BACKLOG.md`. |
| `E-R3` | R3B `57fda5ac552df68854d4a9d5d69e7469307451e4`; R3C `6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`; R3D.1 `4596932b3ee4483db8797cfaa986fe3ad842058b`; R3E.1 `6b860f64352ee2275270a75b873939e93bb1e7b7`; cumulative R3F.1 `a413214f18c47896f735bf104e9297cb99889d2d`. |
| `E-R4` | corrected R4B `137776238ab4e5b88c3a98e57994c406ca7a5776`; R4C `303b49c173827c82e49a71768d500624ade48543`; cumulative R4D `701539cda981590eddb3ebdd98bae2eda6a4211f`. |
| `E-R5` | R5B.1 `2e8949fce5e45f003cb917ba6951dd4861d085a8`; R5C.2 `2a5798fbd7931cbd03caf281dc343a1297988de7`; R5D.1 `ff3ed4e9994f2a6a650f159a93c3704c502a716c`; cumulative R5E `36bbf17834489b68d2270ee81c961235d5fb6ade`. |
| `E-R6` | tested application `38f0cf375333045a8d97cb54d44546ca22a42671`; accepted documentation `64e208acbaf1091ae143f901251096dc058ca6cd`. |
| `E-R7` | frozen accepted code `f6427647fd2ba5d1819e0942fedbdba1319895c6`; accepted R7I `aaff1ec9009895071d2b46d8847833de68233568`; fresh pilot `95886331ab1d408ef11c1193f1c3821b120cd0c7`; A-before-B/H.3 harness `659ccc7b9ea7a52b72f629493999616f48c0578d`; H.5 tooling `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`. |

The exact tests selected by `A-BE/A-FE`, raw JUnit report, route inventory and evidence hashes are
listed in the R8A run report/evidence index. Tests not run in Phase A are never described as newly
passed.

## Product directions (19 rows)

| ID | Source → observed RC1 obligation/result | Current RC surface | Evidence, correction lineage and later-change check | Classification / residual |
| --- | --- | --- | --- | --- |
| PRD-01 | Owner alone mutates global Catalogue/media; Reviewer reads/recommends only. | Catalogue authoring/media/R7 APIs and guards. | `E-R1/E-R2/E-R7`; role/media spot-check `A-BE`; later R7 converges without widening authority. | INHERITED — APPLICABLE. |
| PRD-02 | Catalogue reference and physical CollectionItem remain distinct identities. | `CatalogueItem`, `CollectionItem.catalogue_item_id`, separate DTOs. | `E-R3/E-R4`; physical/lifecycle and Catalogue tests in `A-BE`. | INHERITED — APPLICABLE. |
| PRD-03 | Guest list/detail stays public; Exchange remains participant-only. | Public Catalogue routes; protected Exchange API. | `E-R1`; later route/auth diffs inspected; full public journey remains Phase B. | INHERITED — APPLICABLE. |
| PRD-04 | Ready personal photo → eligible Catalogue fallback → placeholder; private delivery errors stay truthful. | owner display-image resolver, lists/item detail, private media. | `E-R3`; private-media RC spot-check `A-BE`; public projection never includes private media. | INHERITED — APPLICABLE. |
| PRD-05 | `description` and `private_notes` stay separate and privately projected. | CollectionItem model/forms/owner and public DTOs. | `E-R3`; no later schema/DTO collapse. | INHERITED — APPLICABLE. |
| PRD-06 | Acquisition, packaging, Tags, categories and characteristics remain. | personal item APIs/workspace/query. | `E-R3`; Navigator/Analytics spot-check `A-BE`. | INHERITED — APPLICABLE. |
| PRD-07 | One removal choice separates real disposition from mistaken entry; same-UUID recovery. | lifecycle APIs, purge job, Recently Deleted and Portable. | `E-R4`; exact-generation/purge RC spot-check `A-BE`. | INHERITED — APPLICABLE. |
| PRD-08 | Private one-way Follow, optional handle and opt-in Directory; no public graph. | Directory/follow/follower/message policy APIs and pages. | `E-R5`; retained neutral/incoming relationship spot-check `A-BE`. | INHERITED — APPLICABLE. |
| PRD-09 | Theme/Support/Wishlist icons have distinct semantics. | shell/theme and Wishlist controls/tokens. | `E-R6`; no responsible later UI change; final visual replay is Phase B. | INHERITED — APPLICABLE. |
| PRD-10 | Maker/series destinations including NAP/Saratov are consistent. | public Catalogue maker/series/query routes. | `E-R6`; later R7/RC docs do not change taxonomy/routes. | INHERITED — APPLICABLE. |
| PRD-11 | Apps page presents Web first and other channels truthfully. | `/apps`. | `E-R6`; no later surface change. | INHERITED — APPLICABLE. |
| PRD-12 | Public/workspace/local footers use the accepted information architecture. | shell footers/legal/contact/support links. | `E-R6`; actual final-candidate walkthrough is Phase B. | INHERITED — APPLICABLE. |
| PRD-13 | No automatic avatar-upload feature is introduced. | profile/account routes and storage APIs. | Source inventory finds no avatar upload; later stages add none. | INHERITED — APPLICABLE. |
| PRD-14 | Lost/disposed are visually secondary while backend states/history remain. | Analytics UI and lifecycle aggregates. | `E-R4/E-R6`; selected Analytics values spot-checked in `A-BE`. | INHERITED — APPLICABLE. |
| PRD-15 | Provider-neutral bounded R7; manual parity; Owner explicitly publishes. | R7 FSM/handoff/registration/review/recovery plus CatalogueMedia. | `E-R7`; exact RC handoff/review/restart/cleanup spot-checks `A-BE`. | INHERITED — APPLICABLE. |
| PRD-16 | Simplify social UI without deleting working data/capabilities. | Community/profile/Saved/follow/message routes. | `E-R5/E-R6`; later R7 unrelated; broad final visual replay is Phase B. | INHERITED — APPLICABLE. |
| PRD-17 | Unified private Saved covers Items/Collections/Posts; Wishlist remains separate. | `/saved`, aggregate/source APIs and neutral rows. | `E-R5`; exact aggregate parity/neutral RC spot-check `A-BE/A-FE`. | INHERITED — APPLICABLE. |
| PRD-18 | Simple Surface, Powerful Core across RU/EN, themes, responsive, keyboard/accessibility. | shared tokens/components and all principal surfaces. | `E-R6`; actual zoom/device/AT are explicitly outside R6 and Phase A. | INHERITED — APPLICABLE; device/AT proof belongs Phase B. |
| PRD-19 | One/selected/all owned Navigator and Analytics with exact filters, currency/privacy and durable URL state. | personal-item query, Analytics endpoint, Collections/Analytics pages. | `E-R3`; backend scope/aggregate plus focused Angular spot-check `A-BE/A-FE`; detailed matrix below. | INHERITED — APPLICABLE. |

## Audit findings (33 rows)

| ID | Obligation/current result | Surface | Evidence and later-change check | Classification / residual |
| --- | --- | --- | --- | --- |
| AUD1-001 | Guest Catalogue list/detail remains public; protected shells/Exchange stay protected. | public Catalogue/auth/Exchange. | `E-R1`; later guards inspected. | INHERITED — APPLICABLE; full journey Phase B. |
| AUD1-002 | Closed Alpha registration is explained. | registration page/copy. | Accepted audit closure; no later copy change. | INHERITED — APPLICABLE. |
| AUD1-003 | Public mobile navigation works. | public shell/navigation. | Accepted audit closure + `E-R6`. | INHERITED — APPLICABLE. |
| AUD3-001 | Light wordmark contrast is sufficient. | brand/shell tokens. | Accepted audit closure + `E-R6`. | INHERITED — APPLICABLE. |
| AUD3-002 | Shared viewer works on supported web/server paths; physical/native acceptance remains. | PhotoViewer/item/local media. | `E-R3/E-R6`; focused viewer `A-FE`. | DEFERRED BY DECISION — physical/native device proof is Phase B. |
| AUD4-001 | Publication consent suppresses stale/revoked/incomplete profile projections. | privacy predicates/public profile/social projections. | `E-R1`; no later policy widening. | INHERITED — APPLICABLE. |
| AUD4-002 | Existing DM pair resolves/presents correctly. | messages routes/pair lookup. | Accepted audit closure and R5D/E lineage. | INHERITED — APPLICABLE. |
| AUD5-001 | Native RU/EN switch preserves local selection. | native/local shell and IndexedDB state. | Accepted audit/build evidence; native device not inferred. | INHERITED — APPLICABLE. |
| AUD7-001 | Analytics uses available width. | Analytics layout. | Historical open finding closed by R6C/R6E reflow evidence. | INHERITED — APPLICABLE. |
| AUD7-002 | Advanced filters have accessible names. | filters/disclosures. | Accepted closure + `E-R6`. | INHERITED — APPLICABLE. |
| AUD7-003 | Empty local selector/onboarding is meaningful. | local Collections. | Accepted closure + R3C/R6. | INHERITED — APPLICABLE. |
| AUD8-001 | Lower Analytics rows remain visible. | Analytics layout. | Accepted correction + R6 evidence. | INHERITED — APPLICABLE. |
| AUD9-001 | SPA route/history/fragment scroll behavior is correct. | router/scroll service. | R1D accepted matrix; no later router semantic change. | INHERITED — APPLICABLE. |
| AUD9-002 | Owner-only Catalogue/media mutations; Reviewer read-only. | admin guards/server permissions. | `E-R1/E-R2/E-R7`; `A-BE`. | INHERITED — APPLICABLE. |
| AUD9-003 | Required manufacturer/disabled Save has visible reason. | Catalogue author form. | R2A accepted UI evidence, later R6 retained. | INHERITED — APPLICABLE. |
| AUD9-004 | Catalogue create flow has clear in-workspace image step. | item workspace. | R2B.2B accepted; focused workspace `A-FE`. | INHERITED — APPLICABLE. |
| AUD9-005 | One resumable item workspace plus bounded queue/batch. | item workspace/media review/batch. | R2B.2B + R2C accepted; focused pages `A-FE`. | INHERITED — APPLICABLE. |
| AUD9-006 | Entity-specific create/edit context headings. | Catalogue authoring. | R2A accepted i18n/UI evidence. | INHERITED — APPLICABLE. |
| AUD9-007 | Canonical-name immutability explained pre-commit. | Catalogue authoring. | R2A accepted. | INHERITED — APPLICABLE. |
| AUD9-008 | New-entry form reveals/focuses correctly. | Catalogue authoring. | R2A accepted keyboard/mobile evidence. | INHERITED — APPLICABLE. |
| AUD9-009 | Admin tabs discoverable/keyboard-operable at 320 px. | Catalogue admin tablist. | R2A/R6 accepted. | INHERITED — APPLICABLE. |
| AUD9-010 | Edit reveals/focuses correct editor; local A→B cannot retain A gallery. | Catalogue/item/local workspaces. | R2A + accepted R3C.2; item/workspace `A-FE`. | INHERITED — APPLICABLE. |
| AUD9-011 | Profile names wrap naturally. | profiles/social cards. | Historical defect closed by R6D/E shared wrapping evidence. | INHERITED — APPLICABLE. |
| AUD9-012 | Exchange record/offer/discover/contact semantics remain distinct. | lifecycle, offers, public Exchange, messaging. | `E-R4/E-R5`; Exchange policy spot-check `A-BE`. | INHERITED — APPLICABLE. |
| AUD9-014 | Prototype caption/CTA do not overlap. | public/item Catalogue image presentation. | Historical overlap closed under accepted R6 component/geometry evidence. | INHERITED — APPLICABLE. |
| AUD9-015 | Viewer restores focus; automated Chromium/Firefox/WebKit passed. | PhotoViewer. | R6E.3 automated evidence + `A-FE`; physical Safari not run. | DEFERRED BY DECISION — physical Safari/touch belongs Phase B. |
| AUD9-016 | Optional blue-progress visual polish. | progress presentation. | Explicit P4 suggestion, never required for RC functionality. | DEFERRED BY DECISION. |
| AUD9-017 | Logout-all has accessible confirmation and honest failure. | account/session dialog. | R1D accepted; R6 retained dialog system. | INHERITED — APPLICABLE. |
| AUD9-018 | Contact label/email layout remains stable. | Contacts page. | R6B accepted no-overflow evidence. | INHERITED — APPLICABLE. |
| AUD9-019 | Admin UI hides IDs/SHA under disclosure. | Catalogue workspaces/audit. | R2/R6 accepted; specialized technical disclosure remains intentional. | INHERITED — APPLICABLE. |
| AUD9-020 | Admin status wording distinguishes independent states. | Catalogue item/media workspaces. | R2/R6 accepted; focused workspace `A-FE`. | INHERITED — APPLICABLE. |
| AUD9-021 | Admin label/value geometry is coherent at target widths. | Catalogue admin. | R2 then R6 accepted; final visual replay Phase B. | INHERITED — APPLICABLE. |
| AUD9-022 | Analytics reflows when panels collapse. | Analytics layout. | Historical gap closed by R6C/E 200%-equivalent geometry. | INHERITED — APPLICABLE; actual zoom remains Phase B. |

`AUD9-013` was intentionally unused in the authoritative backlog; R8A does not invent an
obligation for that identifier.

## Owner addenda (17 rows)

| ID | Obligation/current result | Surface | Evidence and later-change check | Classification / residual |
| --- | --- | --- | --- | --- |
| OWNER-SOC-001 | Notification opens exact Community discussion and preserves privacy/read truth. | notifications/router/discussion. | R1D accepted; R5/R6 retained. | INHERITED — APPLICABLE. |
| OWNER-SOC-002 | One Saved destination with filters and exact typed removals. | `/saved` and source APIs. | `E-R5`; aggregate spot-check `A-BE/A-FE`. | INHERITED — APPLICABLE. |
| OWNER-SOC-003 | Social screens remain concise. | profile/feed/discussion/DM/Saved. | Historical density findings closed within R6D/E scope; broader aesthetic preference remains non-blocking. | INHERITED — APPLICABLE. |
| OWNER-SOC-004 | Social actions fit narrow layouts and remain keyboard distinct. | social cards/discussion/contact/return. | R5E + R6D/E accepted. | INHERITED — APPLICABLE. |
| OWNER-SOC-005 | Directory is default-off, opt-in and Unicode-consistent. | Directory API/page/profile consent. | accepted R5C.2; no later predicate change. | INHERITED — APPLICABLE. |
| OWNER-SOC-006 | Followers private; symmetric social blocks; recipient message choice; Exchange separate. | follower/message/Exchange policy. | accepted R5D.1/E; relationship/Exchange spot-check `A-BE`. | INHERITED — APPLICABLE. |
| OWNER-UX-015 | Photo primary/order/delete and local gallery boundaries are stable. | item/local photo managers. | accepted R3C.2; private media + item page `A-BE/A-FE`. | INHERITED — APPLICABLE. |
| OWNER-UX-016 | Collector image surfaces stay simple and do not expose authoring provenance. | owner display-image DTO/cards/detail. | accepted R3B.1–B.3; privacy source inspection. | INHERITED — APPLICABLE. |
| OWNER-UX-017 | Personal photo takes priority; fallback returns after last deletion. | display-image resolver. | accepted R3B; private-media RC spot-check `A-BE`. | INHERITED — APPLICABLE. |
| OWNER-UX-018 | Core collector pages use coherent airy hierarchy. | collections/item/home/analytics. | accepted R6C/E. | INHERITED — APPLICABLE; full visual walkthrough Phase B. |
| OWNER-UX-019 | Forms/actions have understandable primary hierarchy. | shared forms/admin/collector surfaces. | accepted R2/R6. | INHERITED — APPLICABLE. |
| OWNER-UX-020 | RU/EN, Light/Dark and narrow geometry remain supported. | shared frontend. | accepted R6 evidence; device/actual zoom excluded. | INHERITED — APPLICABLE. |
| OWNER-UX-021 | Mistaken entry uses recoverable exact-generation removal without fabricated outcome. | lifecycle/remove/restore/purge/Portable. | accepted R4B.3; RC exact-generation spot-check `A-BE`. | INHERITED — APPLICABLE. |
| OWNER-UX-022 | RU counters use correct plural forms. | social counters/i18n. | Historical defect closed by R6D localization evidence. | INHERITED — APPLICABLE. |
| OWNER-UX-023 | Notification actor/text spacing is readable. | notifications. | R5E then R6 accepted. | INHERITED — APPLICABLE. |
| OWNER-UX-024 | Single-Collection Navigator preserves exact filters/sorts/history. | Collections page/query. | accepted R3D.1; exact query RC spot-check `A-BE/A-FE`. | INHERITED — APPLICABLE. |
| OWNER-UX-025 | One/selected/all scope and Analytics remain truthful and private. | scoped personal query/Analytics/UI. | accepted R3E.1/R3F.1; scope/aggregate RC spot-check `A-BE/A-FE`. | INHERITED — APPLICABLE. |

## R2 corrective obligations (15 rows)

| ID | Obligation/current result | Surface | Evidence and later-change check | Classification / residual |
| --- | --- | --- | --- | --- |
| R2-MEDIA-001 | Exact cohort fingerprint/membership and fail-closed projection. | cohort publication/projector. | ADR-R2-001 + accepted R2; later item publication/R7 preserves history. | INHERITED — APPLICABLE. |
| R2-MEDIA-002 | Per-item Owner-only publication, no factory dependency, safe replacement. | manual media/item publication. | Exact manual/rights/replacement/role tests in `A-BE`. | VERIFIED ON RC1. |
| R2-UX-001 | Candidate-first, compact mobile, calm completion/Reviewer read-only. | item workspace/PhotoViewer. | accepted polish + focused `A-FE`; visual matrix inherited. | INHERITED — APPLICABLE. |
| R2-UX-002 | One durable Owner Quick Publish authorization with safe orchestration. | Quick Publish intent/worker/UI. | accepted R2B.2C; role/replacement spot-check `A-BE`. | INHERITED — APPLICABLE. |
| R2-UX-003 | Human-friendly rights/source form and accessible contextual help. | Quick Publish upload surface. | accepted polish + R6; no later UI change. | INHERITED — APPLICABLE. |
| R2-UX-004 | Bounded media review queue and non-mutating readiness preview. | media review workspace/API. | accepted R2C.1; focused `A-FE`. | INHERITED — APPLICABLE. |
| R2-UX-005 | Durable selective batch outcomes; Wishlist icon semantics. | batch command/queue/Wishlist. | accepted R2C.2 + R6; no later semantic change. | INHERITED — APPLICABLE. |
| R2-SAFE-006 | Merge never transfers publication and active workflows/stale facts block. | merge preview/execute. | accepted R2D.1; exact merge/publication spot-check `A-BE`. | INHERITED — APPLICABLE. |
| R2-BUILD-001 | Optimized localized builds stay within unchanged budgets. | Angular build config/components. | accepted R2/R6 final builds; RC has no product/frontend diff after accepted source. | INHERITED — APPLICABLE. |
| R2-UI-001 | Published media-review state retains calm success distinction. | media review styles. | R6D/E supersedes the historical extraction regression. | INHERITED — APPLICABLE. |
| R2-UI-002 | Shared shell/action tokens have adequate contrast. | global tokens/buttons. | accepted R6 contrast/Axe evidence. | INHERITED — APPLICABLE; physical AT/device Phase B. |
| R2-UI-003 | Admin mobile proportions remain usable without overflow. | timeline/logos/media audit. | accepted R6D/E geometry; broader spacing preference is not a functional blocker. | INHERITED — APPLICABLE. |
| R2-ADMIN-001 | Logo search/history/rights/exact replacement/recovery. | logo admin command/workspace. | accepted R2D.2B.1; R7 does not touch logo domain. | INHERITED — APPLICABLE. |
| R2-ADMIN-002 | Truthful event-time timeline, historical preview and route-safe workspace. | timeline/proxy/item workspace. | accepted C.2; focused workspace `A-FE`. | INHERITED — APPLICABLE. |
| R2-ADMIN-003 | Bounded truthful global media audit/current-vs-history navigation. | media audit workspace/API. | accepted D.3; focused media review `A-FE`. | INHERITED — APPLICABLE. |

## R7 findings and mandatory release obligations (68 rows)

| ID | Obligation/current result | Current RC surface | Evidence/correction and later-change applicability | Classification / residual |
| --- | --- | --- | --- | --- |
| R7-001 | Provider-neutral exact candidate registration replaces the legacy compound command. | registration service/CLI/worker. | Registration restart path executed in `A-BE`; `E-R7`. | VERIFIED ON RC1. |
| R7-002 | Reviewer only recommends; legacy campaign product effects are Owner-only. | R7 review and legacy campaign fence. | Exact role/zero-effect test `A-BE`. | VERIFIED ON RC1. |
| R7-003 | Service/worker are non-user, deny-by-default principals. | operation grants/FSM. | `E-R7`; selected handoff/review tests exercise allowlists. | INHERITED — APPLICABLE. |
| R7-004 | Handoff/result/cancel/cleanup graph is durable/versioned. | R7 schema/FSM. | `E-R7`; migration `0077` current in `A-RC`. | INHERITED — APPLICABLE. |
| R7-005 | Render is explicit external/interactive handoff; backend has no generator runtime dependency. | handoff export/ingress. | Text-only/Owner-guided handoff tests `A-BE`; no live call. | VERIFIED ON RC1. |
| R7-006 | Rights/provenance bind packet/result/recommendation/cleanup versions. | rights/QA/fingerprints. | R7E–H evidence + `0077`; later diff checked. | INHERITED — APPLICABLE. |
| R7-007 | Dry-run is deterministic and has zero writes/provider effect. | recovery planner. | R7G evidence; not rerun in Phase A. | INHERITED — APPLICABLE. |
| R7-008 | Partial DB/storage recovery uses exact keys and visible fail-closed residuals. | registration/recovery cleanup. | Exact restart/reconciliation tests `A-BE`. | VERIFIED ON RC1. |
| R7-009 | Legacy factory `published` cannot create Catalogue publication. | FSM/public projector. | R7B.3 and publication compatibility evidence. | INHERITED — APPLICABLE. |
| R7-010 | Controlled P1–P8 pilot and corrections remain applicable. | pilot harness/ledger. | `E-R7`; Phase A executes P1/P2 only, not all P1–P8. | INHERITED — APPLICABLE. |
| R7-011 | Actual production factory/media/provider state is unknown. | production environment. | OPS-01 and RC manifest explicitly exclude inspection. | DEFERRED BY DECISION. |
| R7-012 | Ambiguous provider terms/licence/transformation cases require qualified review. | legal blocker state. | Engineering allowlist is fail-closed; no legal conclusion made. | DEFERRED BY DECISION. |
| R7-013 | PostgreSQL enforces initial states, typed outcomes and lineage. | migrations `0072+`, FSM triggers. | R7B.1–B.4 evidence; later `0077` compatibility applies. | INHERITED — APPLICABLE. |
| R7-014 | URL canonicalization preserves case-sensitive identity and rejects ambiguous URLs. | R7 reference normalizer. | accepted B.1–B.3 tests; no later normalizer change. | INHERITED — APPLICABLE. |
| R7-015 | Accepted correction creates one successor; old attempt stays terminal. | correction FSM. | accepted B.1–B.3 tests. | INHERITED — APPLICABLE. |
| R7-016 | Immutable transactional receipt enables exact historical replay. | transition receipt/repository. | accepted B.2/B.3. | INHERITED — APPLICABLE. |
| R7-017 | Edge outcomes/actors/authority are explicit in Python and PostgreSQL. | FSM/constraints. | accepted B.2/B.3 parity. | INHERITED — APPLICABLE. |
| R7-018 | Parent/grant/correction/cancel concurrency is serialized. | parent locks/grants. | accepted two-session B.2/B.3. | INHERITED — APPLICABLE. |
| R7-019 | Runtime DB role cannot erase durable graph; schema-owner/TRUNCATE protection is not claimed. | deployment DB roles. | Contract explicitly leaves least-privilege runtime-role proof to R8/deployment. | DEFERRED BY DECISION. |
| R7-020 | Owner-shaped actor binds current exact authorized Owner. | actor/operation authority. | accepted B.3 and later G.3. | INHERITED — APPLICABLE. |
| R7-021 | Parent phase/child writes serialize with pause/cancel/terminal. | FSM repository locks. | accepted B.3. | INHERITED — APPLICABLE. |
| R7-022 | Compound replay identity includes actor/correlation/lineage/facts. | correction/job receipts. | accepted B.3. | INHERITED — APPLICABLE. |
| R7-023 | Fresh roles and authorization-before-resource prevent stale/non-disclosing replay. | B.4 authority reads. | accepted B.4 and later role gates. | INHERITED — APPLICABLE. |
| R7-024 | Packet membership is sealed with recomputed fingerprint. | packet/membership triggers. | accepted B.4; `0077` changes modes/fingerprints and H/H.3 revalidated compatibility. | INHERITED — APPLICABLE. |
| R7-025 | Rights decision authority is explicit; qualified-legal resolution is not invented. | rights disposition. | R7E engineering policy; blocked cases retained. | INHERITED — APPLICABLE. |
| R7-026 | Raw SQL deadlock is a fail-closed whole-transaction retry. | DB transition triggers/repository. | accepted B.4. | INHERITED — APPLICABLE. |
| R7-027 | Exact eligible output bridges into ordinary CatalogueMedia with no product effects. | registration/normal media worker. | Registration restart plus review zero-effect tests `A-BE`. | VERIFIED ON RC1. |
| R7-028 | Canonical export/ingress/lease/timeout/cancel stops at QA boundary. | handoff service/worker. | Exact text-only/Owner-guided handoff tests `A-BE`. | VERIFIED ON RC1. |
| R7-029 | Required CC BY public credit survives registration. | attribution projection. | accepted E.1 registration/public DTO tests; no later projection change. | INHERITED — APPLICABLE. |
| R7-030 | Factual QA requires complete rubric, not one finding. | QA validator/DB. | accepted E.1. | INHERITED — APPLICABLE. |
| R7-031 | Attempt completion proves exact external-result identity. | QA/FSM transition. | accepted E.1. | INHERITED — APPLICABLE. |
| R7-032 | Checksum v2 truth is documented; v1 preserved and fail-closed. | lineage fingerprints. | accepted E.1; `0077` compatibility evidence inspected. | INHERITED — APPLICABLE. |
| R7-033 | Processed v2 registration connects to current human review graph. | R7 review service. | Exact role/review test `A-BE`. | VERIFIED ON RC1. |
| R7-034 | Recommendations are append-only/concurrent/idempotent with zero product effects. | recommendation chain. | Exact role/zero-effect test `A-BE`. | VERIFIED ON RC1. |
| R7-035 | Data-bearing `0075/0076` downgrade has no destructive rollback policy. | operational rollback. | Fail-closed/forward-fix policy documented; destructive downgrade not run. | DEFERRED BY DECISION. |
| R7-036 | Mutation authority reloads current role/status/deletion. | R7 review handlers. | accepted F.1; later G.3 authority strengthening applies. | INHERITED — APPLICABLE. |
| R7-037 | Review reads exact stored original/derivative bytes. | protected storage verifier. | accepted F.1, real Garage evidence. | INHERITED — APPLICABLE. |
| R7-038 | Rejection keeps immutable history; cleanup needs separate Owner grant. | review/recovery graph. | accepted F.1–G.2. | INHERITED — APPLICABLE. |
| R7-039 | Recommendation reason rejects control/format/surrogate spoofing. | reason normalizer. | accepted F.1. | INHERITED — APPLICABLE. |
| R7-040 | CLI consumes but cannot mint Owner grant. | recovery API/CLI. | accepted G.1/G.2. | INHERITED — APPLICABLE. |
| R7-041 | Resume uses immutable manifest plus per-subject prior mapping. | recovery manifest. | accepted G.1–G.3. | INHERITED — APPLICABLE. |
| R7-042 | Cancellation/lease serialize with exact storage effect. | recovery target worker. | accepted G.1–G.3. | INHERITED — APPLICABLE. |
| R7-043 | Attempt budget is chain-wide 3+1. | recovery authorization. | accepted G.1/G.2. | INHERITED — APPLICABLE. |
| R7-044 | DB enforces complete grant/result/target/manifest set. | deferred triggers `0076`. | accepted G.1–G.3; `0077` compatibility inspected. | INHERITED — APPLICABLE. |
| R7-045 | Issue/consume/effect revalidate one graph; dry-run is repeatable read-only. | recovery service. | accepted G.1/G.2. | INHERITED — APPLICABLE. |
| R7-046 | Wider data-bearing rollback remains operational preflight/forward-fix. | release rollback process. | Explicitly not intrinsic Alembic promise. | DEFERRED BY DECISION. |
| R7-047 | Pilot is synthetic, bounded, no-live-call, isolated and cleans exact resources. | R7H harness. | Full pilot inherited from `E-R7`; P1/P2 executed in `A-BE`. | INHERITED — APPLICABLE. |
| R7-048 | Issue/consume/effect recompute all current safety facts. | G.2/G.3 recovery. | accepted current-facts suites; later `0077` compatibility. | INHERITED — APPLICABLE. |
| R7-049 | Grant consumption revalidates session/Owner/complete set in PostgreSQL. | deferred authority triggers. | accepted G.2/G.3 two-session evidence. | INHERITED — APPLICABLE. |
| R7-050 | PostgreSQL authoritative time controls freshness/leases/deadlines. | DB functions/triggers. | accepted G.2/G.3. | INHERITED — APPLICABLE. |
| R7-051 | Expired invalid unconsumed grant can be replaced without widening identity. | grant issuance. | accepted G.2. | INHERITED — APPLICABLE. |
| R7-052 | Garage/unversioned delete fails closed with retained visible residual. | storage cleanup. | accepted G.2/G.3; exact reconciliation executed in `A-BE`. | INHERITED — APPLICABLE. |
| R7-053 | New cancellation authority only while planned/executing. | cancellation authorization. | accepted G.2. | INHERITED — APPLICABLE. |
| R7-054 | Resume keeps full original manifest and strict selected map. | recovery manifest. | accepted G.2/G.3. | INHERITED — APPLICABLE. |
| R7-055 | Historical false Prettier claim remains corrected with real complete evidence. | evidence ledger. | accepted G.2; raw history retained. | INHERITED — APPLICABLE. |
| R7-056 | Commit-time grant/session/Owner authority linearizes both orders. | G.3 deferred trigger/locks. | accepted G.3 real PostgreSQL. | INHERITED — APPLICABLE. |
| R7-057 | Every original-manifest subject is revalidated, not only selected subset. | G.3 recovery service/DB. | accepted G.3. | INHERITED — APPLICABLE. |
| R7-058 | Deferred result proves exact fingerprint/background ID/kind/payload. | G.3 result-set trigger. | accepted G.3. | INHERITED — APPLICABLE. |
| R7-059 | Only proven enabled immutable versions delete; exact-key postcondition required. | storage adapter/recovery. | accepted G.3; real versioned provider remains outside local RC proof. | INHERITED — APPLICABLE. |
| R7-060 | Generic pruning excludes durable R7 authority jobs. | `jobs.py` maintenance. | accepted G.4 startup/direct-prune evidence; later H unchanged. | INHERITED — APPLICABLE. |
| R7-061 | Text-only packet seals with zero visual memberships using versioned evidence mode. | migration `0077`, packet seal/handoff. | Exact text-only tests `A-BE`; current head `A-RC`. | VERIFIED ON RC1. |
| R7-062 | Owner-guided reconstruction is distinct, attested and interactive-only. | `0077` evidence mode/handoff. | Exact Owner-guided test `A-BE`; no live render. | VERIFIED ON RC1. |
| R7-063 | Operational restore/deploy tooling uses sole explicit `0077` authority. | operational schema scripts. | accepted H.2; current/head/drift `A-RC`. | INHERITED — APPLICABLE. |
| R7-064 | Schema/current parser rejects extra revisions and malformed migration graph. | schema tooling. | accepted H.3; no later graph change. | INHERITED — APPLICABLE. |
| R7-065 | Real isolated restore and A-before-B chronology were proven. | H.3 restore/browser harness. | accepted H.3; not rerun in Phase A. | INHERITED — APPLICABLE. |
| R7-066 | Local restore validates Docker/context/Compose and exact DSNs pre-effect. | H.4 tooling. | accepted H.4/H.5; tooling unchanged in RC. | INHERITED — APPLICABLE. |
| R7-067 | libpq/buildx overrides cannot redirect local restore/build. | H.5 tooling. | accepted H.5; no later tooling change. | INHERITED — APPLICABLE. |
| R7-068 | Cumulative R7 is frozen and reconciled at exact checkpoint. | R7I/RC manifest. | `E-R7` plus exact parent/docs-only RC check `A-RC`. | INHERITED — APPLICABLE. |

## Count reconciliation

Primary stable IDs counted here:

| Family | Rows | VERIFIED ON RC1 | INHERITED — APPLICABLE | NOT PROVEN | CONTRADICTED | DEFERRED BY DECISION |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PRD | 19 | 0 | 19 | 0 | 0 | 0 |
| AUD | 33 | 0 | 30 | 0 | 0 | 3 |
| OWNER | 17 | 0 | 17 | 0 | 0 | 0 |
| R2 | 15 | 1 | 14 | 0 | 0 | 0 |
| R7 | 68 | 10 | 53 | 0 | 0 | 5 |
| **Total** | **152** | **11** | **133** | **0** | **0** | **8** |

The `QA-AUDIT-*` rows in `BACKLOG.md` are synthetic object-inventory identifiers, not approved
product obligations, and are therefore not added to the 152-ID denominator. The backlog's “R6
authority conflict” row is a documentation reconciliation issue, not a product requirement; it is
handled in the R8A discrepancy register. The detailed PRD-19 decomposition below is a cross-check
of the one `PRD-19` row and is not double-counted.

## PRD-19 detailed matrix (decomposition, not additional registry IDs)

| Contract dimension | Current authoritative behavior | RC1 evidence | Classification / residual |
| --- | --- | --- | --- |
| One Collection | Legacy collection scope remains exact and compatible. | `test_r3d_single_collection_navigator_contract` in `A-BE`; `E-R3`. | INHERITED — APPLICABLE with RC1 spot-check. |
| Selected several | 1–50 unique, ≤100 raw, full-set ownership before rows/labels. | selected Analytics bounds/tenant test `A-BE`; accepted R3E tests. | INHERITED — APPLICABLE. |
| All owned | Server aggregates/paginates all owned without expanding IDs in public output. | selected-vs-All fixtures in `A-BE`; `E-R3`. | INHERITED — APPLICABLE. |
| All-or-nothing ownership | Mixed foreign/missing IDs reject whole selected request non-disclosingly. | selected bounds/tenant test `A-BE`. | INHERITED — APPLICABLE. |
| 50 unique / 100 raw | No silent truncation or partial owned subset. | exact Analytics bounds test `A-BE`; Navigator evidence inherited. | INHERITED — APPLICABLE. |
| Natural model codes | `A2 < A20`; exact lookup avoids substring false positives. | R3D PostgreSQL truth table inherited; query code unchanged. | INHERITED — APPLICABLE. |
| Issue number | Private exact `issue_number`, distinct from article/model/Catalogue issue. | migration `0068`, R3D tests and current model/query source. | INHERITED — APPLICABLE. |
| Acquisition vs production dates | Separate fields, ranges and precision; `created_at` is not acquisition date. | R3D/R3E contract and current query predicates. | INHERITED — APPLICABLE. |
| Seller | Private exact/presence filter and seller sort remain owner-scoped. | R3D/R3E evidence; current DTO/query source. | INHERITED — APPLICABLE. |
| Acquisition price | Navigator covers every acquisition type; explicit currency; zero present, null missing. | R3D truth table and current query source. | INHERITED — APPLICABLE. |
| Analytics spending | Purchase-only; grouped by currency; no FX or cross-currency total. | selected aggregate values in `A-BE`; accepted R3F. | INHERITED — APPLICABLE. |
| Categories | Identity is `(collection_id, category_id)`; inactive assigned categories remain readable. | accepted R3E.1 and selected aggregate test `A-BE`. | INHERITED — APPLICABLE. |
| Physical identity | Aggregation/dedup is by `CollectionItem.id`, not Catalogue identity. | selected aggregate test `A-BE`. | INHERITED — APPLICABLE. |
| Lifecycle/deleted/archive | Deleted excluded by section contract; archived overlaps where eligible; former history retained. | R3/R4 contracts and lifecycle tests `A-BE`. | INHERITED — APPLICABLE. |
| Wishlist | All includes untargeted; collection/selected require explicit target membership. | selected aggregate test `A-BE`. | INHERITED — APPLICABLE. |
| URL/Back/Forward | Applied scope/filter/sort/page is canonical; draft controls do not broaden invalid scope. | accepted R3D.1/E.1/F.1 plus focused Angular `A-FE`. | INHERITED — APPLICABLE. |
| Privacy/public projection | Seller, price, currency, Tags, notes and private photos remain owner-only. | R3 contract/DTO allowlists; no later projection widening. | INHERITED — APPLICABLE. |
| Local/offline | Local Collections stay separate and never send local IDs to server Analytics. | R3 contract/current services. | INHERITED — APPLICABLE. |

## Phase A discrepancies and residual actions

1. **Frozen R7I matrix §12 row 8 contains a stale applicability sentence.** It says code/schema
   were unchanged after accepted G.4. That is false: R7H.1 changed recovery fingerprint and
   eligibility behavior and added migration `0077`. The current registry uses R7H/R7H.3
   compatibility evidence. P8 proves replay/conflict/stale facts only; restart and cleanup are
   sourced from the separate R7C/R7G/G.3/G.4 tests. R7H.5 proves local restore destination
   isolation only. The frozen matrix is intentionally not rewritten.
2. **R6 contract header is historical.** Its “cumulative R6 pending” boundary is superseded by the
   later independently accepted documentation SHA `64e208a...`, as recorded in `DECISIONS.md` and
   the RC manifest. The old statement remains valid for its package moment.
3. **R7H.3 is not a 77-test compatibility source.** It records focused `81` plus full backend
   `2337/2`; the `77` compatibility result is the fresh R7H rerun retained/repeated by R7H.2.
4. **Human and live-provider evidence remain distinct.** P6 is deterministic automated synthetic
   Owner-guided evidence, not a human CLI export→ingress trial and not a live provider call. The
   human CLI journey belongs Phase B; live provider/legal authorization remains separately gated.
5. **Physical and assistive-technology evidence remains bounded.** R6 proves automated
   200%-equivalent geometry, keyboard/focus, Axe and Chromium/Firefox/WebKit runs. It does not prove
   actual browser/text zoom, Safari/iPhone hardware, VoiceOver/NVDA, native-device runtime or
   production.

None of these five reconciliation items is a current RC product contradiction. Items 4–5 are
explicit Phase B/Owner-environment boundaries; items 1–3 are corrected evidence attribution in
this registry.
