# Renovation Roadmap R0–R8

**Status:** additive programme roadmap, established by R0 on 2026-10-26.

The roadmap is ordered by risk and dependency. It is not a promise that every listed behaviour is
already approved. The decision register and the repository's authoritative documents govern any
conflict.

**Current position (2026-11-09):** cumulative R8 Phase A/R8A.2, R8B1.1 and R8B2.1 materials are
independently accepted on unchanged frozen RC1 `081f41e...`; historical R8B2 `NEEDS FIX` and R8B3
independent `PARTIAL` remain recorded. R8B3.1 supplies the targeted interface delta; R8B4 corrects
its final denominators to 28/4/20 routes and 11/1/6 action families. A systematic same-RC1 recheck
did not reproduce the historical low Guest contrast and retains RC1 without CSS changes. R8B4
proves the isolated 0071→0077 and 0076→0077 restore paths and most local gates, but technical
acceptance remains `PARTIAL` because the project backend and standard Playwright gates are not
green and a production backend dependency CVE needs a new candidate/retest. Physical
iPhone/Android/native runtime, VoiceOver, registry/immutable-image scanning and production remain
separate; every merge, release and deployment gate is unauthorized.

## Programme packages and recurring acceptance

| Package                                | Objective                                                                                                                                                                                                   | Entry gate                                                                                                                                                                   | Exit evidence                                                                                                                                                                                                        |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R0 — Discovery                         | Reconcile code, contracts, migrations, owner evidence, and audit history.                                                                                                                                   | Clean canonical repository and supplied evidence available.                                                                                                                  | Baseline, normalized backlog, decisions, source index, and run report.                                                                                                                                               |
| R1 — Safety and public entry           | Restore continuous guest Catalogue access; settle contribution/reviewer rights; correct and independently verify publication-consent predicates/revocation; close essential navigation/session safety gaps. | R0 accepted; R1 slices explicitly approved.                                                                                                                                  | Focused API/UI/browser tests, two-account privacy evidence where applicable, no private projection regressions.                                                                                                      |
| R2 — Catalogue administration          | Consolidate owner Catalogue authoring, review, duplicate, media, and publication work without weakening role enforcement.                                                                                   | Catalogue role contract approved.                                                                                                                                            | Owner/reviewer authorization matrix, audit-history preservation, responsive workflow evidence.                                                                                                                       |
| R3 — Personal collection workspace     | Make the physical item workspace coherent; implement private-photo priority/fallback; add a truthful Collection Navigator and owned multi-collection scope without exposing private media or finances.      | ADR-R2-002 display contract; R3 discovery/API/UX audit; item, ownership and financial privacy unchanged.                                                                     | Owner-item/photo regressions, bounded navigation/scope/API tests, currency-safe analytics and web/native responsive evidence.                                                                                        |
| R4 — Lifecycle and removal             | Unify disposition, archive, restore, and recoverable mistaken-entry removal.                                                                                                                                | Mistaken-entry ADR approved.                                                                                                                                                 | State-transition tests, 30-day recovery evidence, import/export and history invariants.                                                                                                                              |
| R5 — Discovery, connections, and Saved | Add opt-in collector discovery, subscriptions/followers presentation, DM initiation policy, social simplification, and an aggregated Saved experience.                                                      | R5A and cumulative R5B/R5C/R5D accepted; ADR-R5-001/R5-002 accepted; R5E and cumulative functional R5 accepted at `36bbf178...`.                                             | Multi-account privacy matrix, block/opt-out coverage, data-preserving aggregate Saved UI and bounded social return/focus.                                                                                            |
| R6 — Shared design and accessibility   | Reconcile navigation, theme glyphs, footer, responsive layouts, analytics presentation, localization, and accessibility.                                                                                    | R1–R5 stable; cumulative R6 independently accepted at documentation SHA `64e208ac...`, unchanged application `38f0cf3...`.                                                   | RU/EN responsive matrix, keyboard/focus/ARIA checks, Chromium/Firefox/WebKit visual evidence; actual zoom, physical device/AT stay R8.                                                                               |
| R7 — Controlled media recovery         | Implement mandatory bounded provider-neutral candidate preparation/QA/recommendation integration in the same manual CatalogueMedia workflow; explicit Owner publication remains mandatory.                  | Owner includes R7 in the next accumulated release; R7A contract accepted before implementation; R2 review tooling, narrow authority, rights/provenance, dry-run and cleanup. | Versioned state/provenance, candidate registration, recommendation/Owner separation, bounded worker/handoff, rollback/cleanup, controlled non-production pilot.                                                      |
| R8 — Independent release acceptance    | First trace every Renovation requirement to the exact candidate, then run whole-product end-to-end/UX/UI acceptance for an explicitly authorized release/public-launch candidate.                           | RC1 is frozen at `081f41e...`; R8A independent review required the bounded R8A.1 registry/matrix correction. Phase B and every production gate remain separate.              | Phase A: independently accepted reconciled obligation/authority/projection matrices and Phase B handoff. Phase B: candidate-scoped gates, backup/rollback proof, environment-authorized smoke and residual register. |

## R1 decomposition

R1 should be delivered as independently reviewable slices rather than one broad change:

1. **R1A — Publication-consent fail-closed correction.** Treat `AUD4-001` as the first security
   gate: reconcile the correlated predicate's missing optional-`location` requirement, add a central
   predicate contract test, and use isolated two-account cases across every current call site —
   direct profile, follow, feed/activity, Community interests/posts/comments/mentions/Saved,
   notifications, messaging, public Exchange, ShareLinks, and exchange-offer projections.
2. **R1B — Guest Catalogue continuity.** Prevent anonymous Catalogue detail from being invalidated
   by an authenticated Exchange request; cover protected offers and list → detail → back/refresh in
   RU and EN without weakening unrelated session expiry.
3. **R1C — Owner-Admin-Only Catalogue Governance.** Owner-approved PRD-01 and ADR-R1-001 reserve
   canonical and publication mutations for Owner Admin, retain bounded non-publishing reviewer
   work, close ordinary/reviewer contribution writes server-side, preserve all historical records,
   and remove misleading user entry points.
4. **R1D — Essential navigation/session safety.** Address logout-all confirmation, scroll
   restoration, and the Community-notification deep-link defect with focused regressions. The
   completed package preserves exact discussion fragments, sequences read state with navigation,
   adds deliberate accessible logout-all confirmation, and coordinates route/history/query/anchor
   scrolling without weakening session or Community privacy policy.

R1A, R1B, R1C, R1D, R2A, R2B.1, R2B.2A, R2B.2B, R2B.2B Polish, R2B.2C, R2B.2C UX Polish,
R2C.1, R2C.2, R2D.1 and R2D.2A–D.3 are complete work-branch packages with `PASS` verdicts; none is
merged or deployed. Subsequent independent review accepted D.3 and closed the planned R2 functional
scope at cumulative repository HEAD `0ed81f5664c197c67a7f59f31a6ca457ec846c86`.
ADR-R2-002 replaces mandatory complete-cohort publication with an independent item checkpoint while
retaining ADR-R2-001's layered fail-closed basis, and R2B.2B exposes it through the real guided
one-item workflow. Polish makes that workflow candidate-first and mobile-task-first without changing
the boundary; R2B.2C adds the exact durable one-action alternative, and its UX Polish presents it as
a compact image editor with explicit rights choices and contextual help. R2C.1 adds the server-paged
visual media queue and exact read-only batch preview. R2C.2 adds the bounded Owner-only durable
command and honest independent results without mass approval/selection/suitability. Combined R2B.2
R2C and the bounded R2D.1 merge-safety slice are `PASS` on their work branches. R2D.2A restores the
real optimized build gate, adds real browser merge acceptance and records bounded contracts for
R2D.2B/C/D. Every future implementation slice requires separate authorization; no package begins
automatically.

## R2 decomposition

R2 is split around the existing independent editorial, media, suitability, selection and
Owner-publication axes:

1. **R2A — Catalogue Administration Workspace Foundation.** Map the actual lifecycle, establish
   role-correct navigation over the existing Records, Images, Review queue, Duplicates and Logos
   routes, and correct required-state/editor discoverability/narrow-tab defects without changing
   APIs, roles or publication semantics. The work-branch package is complete with `PASS`; evidence
   is recorded by its run report, and the immutable pushed SHA is recorded by Git closeout.
2. **R2B.1 — Media publication contract and safety.** Accepted Option A, made explicit selection
   authoritative while preserving legacy fallback, aligned cohort membership, required the
   Owner-reviewed readiness fingerprint, made snapshot creation transactional, and hardened bounded
   public validation. Complete with `PASS` on the work branch.
3. **R2B.2A — Independent item publication foundation.** ADR-R2-002 and implementation add an
   append-only per-item checkpoint, exact item concurrency, historical cohort compatibility, safe
   replacement staging and Owner-only global-media writes. Complete with `PASS` at repository level
   on implementation commit `d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`.
4. **R2B.2B — Manual Owner workflow.** One exact-item workspace now creates/resumes a draft,
   uploads or reuses a manual candidate, exposes one state-driven action across technical review,
   selection and suitability, publishes the record and exact item checkpoint, verifies the public
   DTO/derivative, and stages safe replacement. Complete with `PASS` on implementation commit
   `1a188dff775335574adea54834740a1e38a71640` after real isolated Owner/Reviewer E2E.
5. **R2B.2B Polish — Candidate-first visual hierarchy.** The real candidate/current action now
   precedes empty or diagnostic UI, mobile states are disclosed, completed/read-only states are
   calm, candidate navigation persists, and image enlargement is accessible. Complete with `PASS`
   on implementation commit `8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`; no backend contract
   changed.
6. **R2B.2C — Owner Quick Publish orchestration.** Implemented bounded realization of
   [ADR-R2-003](adr/ADR-R2-003-owner-quick-publish.md): one durable Owner authorization for a
   personally checked manual image, followed by fingerprint-bound server orchestration of the same
   independently audited steps and real public verification. Keep **Save as candidate**, Reviewer
   read-only, safe replacement and no factory/batch scope. Complete with repository/package `PASS`
   on backend/frontend implementation commits `a83e21f68e224bcf3671c383a98f6f41d78ae4c8`
   and `958ae32b28de0ca4b847aa1105eb9de21c2c33ad`; production `NOT TESTED`.
7. **R2B.2C UX Polish — Human-Friendly Quick Publish.** Explicit non-default image/source choices,
   conditional rights fields, accessible contextual help, compact legal confirmation and one
   truthful upload/processing/result surface. Complete with repository/package `PASS` on
   `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`; no backend or publication contract changed.
8. **R2C.1 — Catalogue Media Review Queue & Batch Preview.** Implemented server-paged visual queue,
   state/source/search filters, durable URL context, bounded set-wise readiness and exact read-only
   preview for up to 20 independently evaluated items. Complete with repository/package `PASS` on
   implementation commit `3fa485dfcd62fc06c7b53057a124ddc2faaa2c0a`; no batch mutation or
   migration was added.
9. **R2C.2 — Selective batch publication.** Implemented
   [ADR-R2-004](adr/ADR-R2-004-durable-selective-batch-publication.md): one Owner command stores an
   ordered set of up to 20 exact item fingerprints, executes each item independently through the
   existing locks/checkpoint, survives browser/worker interruption and returns honest
   `success/skipped/stale/blocked/failed` results. It does not mass-approve, select, create
   suitability, publish drafts or run the factory. Complete with repository/package `PASS` on
   backend commit `da443c2` and frontend commit `435329d`; production `NOT TESTED`.
10. **R2D.1 — Duplicate Merge Safety & Owner-Friendly Review.** Accepted
    [ADR-R2-005](adr/ADR-R2-005-duplicate-merge-publication-safety.md), expanded the exact preview
    fingerprint across selection/suitability/item/cohort publication/Quick/batch state, blocks
    active workflows, closes the merge-versus-batch admission race and exposes readable
    Reviewer-preview/Owner-execute comparison. Original-UUID media decision/publication history is
    retained and duplicate publication never transfers. Complete with repository/package `PASS`
    on safety commit `ae4b0b4` and Owner/Reviewer UI commit `b9e5bcf`; no migration or production
    change.
11. **R2D.2A — Catalogue Administration Contracts & Release Build Hygiene.** Reproduced and removed
    the production CSS-budget blocker without changing budgets, added a real synthetic browser merge
    with stale/role/database assertions, and completed discovery contracts for the existing logo
    lifecycle, a bounded read-only item timeline and an Owner-wide media audit. Complete with
    repository/package `PASS` on build commit `529c11c` and merge acceptance commit `2569998`; no
    schema, role, public DTO or production change.
12. **R2D.2B — Logos Administration UX & Reliability.** Implemented a bounded human target picker
    across the three existing target kinds, current/replacement/history presentation, conditional
    rights evidence, exact durable activate/disable commands, authoritative status, safe cutover and
    operation-scoped reconciliation. Complete with repository/package `PASS`; additive migration
    `20261028_0065`, backend commit `6195f9c`, complete implementation/test source `47d1c3f`, preserved
    public DTO semantics and Owner-only governance; production is `NOT TESTED`.
13. **R2D.2C — Catalogue Provenance & Activity Timeline.** Implemented bounded protected read-only
    projection over authoritative canonical/source/media/selection/decision/publication/Quick/batch/
    merge records. C.1 preserves event identity/previews through real merges and route-driven
    navigation; C.2 closes create-route reuse and visibly qualifies legacy row-only review evidence.
    Complete through repository/package `PASS`; sole head `20261029_0066`; production `NOT TESTED`.
14. **R2D.2D — Owner-wide Catalogue Media Audit.** Implemented Images, Needs attention and History
    in the existing media-review workspace with protected server filters/keyset pagination and
    constant-query enrichment while preserving R2C Models/batch work. Independent review required
    R2D.2D.1: exact publication/suitability/filter parity, unique cohort member History identities,
    truthful attention, reactive compatible URL state, explicit bounded return navigation and a
    compact responsive audit surface. D.2 closed Unicode fingerprint/path, effective publication
    precedence and filter-context defects. D.3 now matches source-specific parent eligibility,
    escapes DEL in the established Python-compatible serializer, completes the 28-member/140-event
    History traversal and strengthens actual request/Router/keyboard acceptance without changing
    the frontend application. The later independent review accepted D.3 and the planned R2
    functional scope at cumulative HEAD `0ed81f5...`; sole head remains `20261029_0067`, while
    production remains `NOT TESTED` and `NOT DEPLOYED`.

The [R2 blueprint](design/R2-catalogue-workspace-blueprint.md) contains the screen, API, state,
role, provenance and replacement maps. R2A does not authorize any later slice.

## R3 decomposition direction

R3A completed the source/API/UX audit required by Owner-approved PRD-04 and PRD-19. R3B then
implemented and verified the first separately authorized slice at repository/package level. The
[R3 Personal Collection Contracts](design/R3-personal-collection-contracts.md) distinguish existing,
implemented, missing and proposed behavior and retain the remaining separate authorization gates:

1. **R3B — Owner personal-image resolver and Collection-card vertical slice (`PASS`, cumulative
   independent acceptance at `57fda5ac...`).** One set-wise
   owner-private resolver for ready personal primary/ordered photo → eligible published Catalogue
   photograph/prototype illustration → placeholder. Use it on server list/card/detail with explicit
   source/delivery state, no copied bytes, public-personal-media expansion or N+1 SQL. Tested code:
   `470ae2073eaf1dbf325c537bafaeff69197023b9`; R3B.2 bounded recovery/upload tested code
   `68723561ca602e8200be023a09e74dbf7314e979`; R3B.3 Home occurrence-isolation tested code
   `2a29b22949a45b6704579e7239e193b6c81f45d6`; cumulative accepted HEAD
   `57fda5ac552df68854d4a9d5d69e7469307451e4`; production `NOT TESTED`.
2. **R3C — Physical-item and photo workspace continuity (cumulative independent `PASS` at
   `6dfd3a2...`).** Route-driven identity and exact async fencing preserve the selected physical
   item; section-specific dirty baselines, focused Stay/Leave, bounded Collection return context
   and coherent server/local primary/order/delete behavior are implemented. Existing Portable ZIP
   v1.3 restores primary/order; no server schema or IndexedDB version changed. Tested application
   `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`; production `NOT TESTED`. Broad visual-system polish
   remains R6.
3. **R3D — Single-scope Collection Navigator (cumulative R3D/R3D.1 independent `PASS` at
   `4596932b...`; original R3D `NEEDS FIX` retained historically).** The
   existing one-Collection page/API now retain prior filters/natural sorts and add exact/date/
   seller/price/presence semantics, canonical Apply/Clear/Refresh/Back/Forward/item-return URL state,
   and optional private personal issue parity. Tested application: `f5d63bd...`; sole head
   `20261030_0068`; production `NOT TESTED`. R3D.1 corrects target-Collection/category replay,
   canonical/legacy precedence, compatible absence, closed-filter price recovery and expanded
   filter geometry, and closes the requested Portable/performance evidence gaps without a schema
   or scope expansion. Tested correction: `82ec792...`; harness: `14cf89a...`.
4. **R3E — Selected-owned Collection browsing (cumulative R3E/R3E.1 independent `PASS` at
   `6b860f6...`; original R3E `NEEDS FIX` retained historically).**
   The existing workspace and combined private endpoint now support one, selected several or all
   owned server Collections with `50` unique / `100` raw ID bounds, all-or-nothing ownership,
   Collection-labelled rows, exact local categories, stable SQL paging, canonical URL/return state,
   explicit mutation target and page-bounded image resolution. Backend `c565940...`; tested
   application/harness `cca2370...`; sole head unchanged `20261030_0068`; production `NOT TESTED`.
5. **R3F/R3F.1 — Selected-owned Collection Analytics (original R3F local `PASS` and independent
   `NEEDS FIX` retained historically; corrected R3F/R3F.1 independently accepted with cumulative
   functional R3 at `a413214f...`).** The existing aggregate endpoint supports
   an explicit owned subset while preserving lifecycle/valuation rules, currency groups and
   Collection-local category identity. R3F.1 keeps chooser scope and report settings drafts
   independent, preserves exact confirmed membership when choice metadata is unavailable and
   guards incomplete label lookup without changing aggregate SQL or schema. Tested application:
   `f0f7670...`; harness: `e4c658b...`; production `NOT TESTED`.

R3D newly approves and implements R3A's optional private personal `issue_number` proposal and the
label/semantics **Acquisition price** for every recorded acquisition type with an explicit currency
for range/sort. These decisions are approved from R3D rather than retroactively. The implementation
creates no second Collection system, synchronization service, FX policy or public financial/
personal-media projection. Broad presentation/accessibility polish remains R6; native-device,
release-candidate and production acceptance remain separate.

## R4 discovery and current closeout

R4A is an independently accepted documentation/source-discovery `PASS` at `6e37cc7...`. It confirms
that disposition/correction, terminal archive, 30-day Recently Deleted, restore and exact-generation
purge already existed. At that checkpoint, the unresolved conflict was specifically a still-owned
curated or duplicate item added by mistake: the then-current rules required a fabricated
disposition and archive.

[ADR-R4-001](adr/ADR-R4-001-recoverable-mistaken-entry-removal.md) Option A is approved. R4B and
its R4B.1–R4B.3 corrections implement exact deletion generations, owned/unarchived mistaken-entry
recovery, unchanged terminal archive-first deletion, a guided RU/EN Remove flow and atomic fresh
Portable deletion generations. The corrected cumulative slice is independently accepted at
`137776238ab4e5b88c3a98e57994c406ca7a5776`.

R4C reconciles that evidence without runtime changes and is independently accepted at
`303b49c173827c82e49a71768d500624ade48543`. Because the original private `AUD9-012` screenshot,
route, actor and state remain unavailable, R4D defines a bounded current acceptance contract rather
than claiming historical reproduction. It corrects one real projection mismatch for an
authenticated sender without an active current-consent public profile and locally verifies the
current direct PublicItem/Profile/Catalogue proposal path, exact contextual send, cancellation and
Guest/self/no-profile/blocked/stale boundaries. Independent repository/source review accepts R4D
and cumulative functional R4 at `701539cda981590eddb3ebdd98bae2eda6a4211f`; the reviewer did not
rerun the stack or inspect its raw evidence ZIP/original screenshots, so supplied runtime and visual
evidence retains that attribution.

Immediate local deletion is the approved R4B distinction; recoverable local deletion and real
cross-account/multi-item transfer remain separate decisions. Production is unchanged and
`NOT TESTED`.

## R5 discovery and bounded implementation sequence

R5A is a documentation/source-discovery package. It confirms that optional public profiles,
outgoing Following, legacy Feed, Community posts/discussion, direct and contextual Exchange
messages, blocks/reports/notifications and both private save stores already exist. It does not
describe all social behavior as missing merely because collector search and aggregation are absent.

The bounded gaps recorded by R5A were:

- no default-OFF collector directory/search preference or route;
- no incoming follower presentation/count policy;
- no recipient preference for new ordinary conversations;
- base Follow/legacy Feed and Community/messaging use inconsistent block integration;
- `/saved` covers public Collections/physical Items while Community Posts remain in a separate
  private Saved section;
- functional navigation density needs R5 consolidation while broad typography/spacing remains R6.

[ADR-R5-001](adr/ADR-R5-001-discovery-followers-incoming-messages.md) now accepts authenticated
default-OFF discovery, private incoming follower presentation with no public graph/count, symmetric
block suppression and a conservative ordinary-message initiation preference while preserving live
Exchange offers as separate exact invitations.

[ADR-R5-002](adr/ADR-R5-002-unified-saved.md) preserves the already Owner-approved one Saved
destination. It defines the accepted typed SQL aggregate over existing `SavedPublicContent` and `SavedPost`,
original IDs/timestamps, deterministic keyset pagination, neutral removable unavailable rows and
source-specific unsave without Wishlist or Catalogue bookmarks.

R5A was independently accepted at `4f208dc74426c769655c593aca6e00a5507b40ac` as documentation
and source discovery only. R5B then accepted the exact ADR-R5-002 neutral-retention/OFF-management
boundary and implemented the first slice locally at tested application/browser harness
`35eed81a077790e89a37fe9430fe845353814fae`:

- one owner-private SQL aggregate and exact typed removal over the two existing stores;
- one `/saved` destination with All/Items/Collections/Posts, URL/cursor/return continuity and
  detail-free neutral rows;
- one compact Community link instead of the redundant full Saved-post list;
- no save migration, Catalogue bookmark, Wishlist merge or schema/index change.

Independent review retained the R5B architecture but marked its implementation `NEEDS FIX` for
four bounded state/navigation/concurrency findings. R5B.1 corrects those findings locally at
frontend application `1bcae640a22e19b4a433b78525c57559d24e3bdc`, browser/evidence harness
`e388fe29c438d312161b5b4ad8f468390c9e19e5` and tested backend source
`a053a76834b0f38ca3494c3d69289e8af08f236e`; cumulative R5B/R5B.1 was independently accepted at
`2e8949fce5e45f003cb917ba6951dd4861d085a8`. The dependency sequence and current disposition are:

1. **R5C — Opt-in collector directory.** Cumulative R5C/R5C.1/R5C.2 independently accepted at
   `2a5798fbd7931cbd03caf281dc343a1297988de7`; the original implementation was
   `3b8ebe7c62d58eb71a52021c8cd3950127066abb`: explicit default-OFF discovery and bounded
   authenticated handle/display-name search; no avatar/recommendation/public graph.
2. **R5D — Followers and incoming-message policy.** Corrected cumulative R5D/R5D.1 is independently
   accepted at `ff3ed4e9994f2a6a650f159a93c3704c502a716c`: private incoming relationship
   presentation and exact removal, coherent symmetric block effectiveness, owner-only
   new-conversation preference, and exact ordinary-versus-Exchange initiation.
3. **R5E — Social journey consolidation.** Local `PASS` at tested frontend application
   `54863d799ebe6836637ae4485dd5001161ffca36` and final browser/evidence harness
   `5a2f1bb1682942cd891f57ea0259d74b61045c8f`; independently accepted with cumulative functional R5
   at `36bbf17834489b68d2270ee81c961235d5fb6ade`. It provides bounded functional
   navigation/return/focus while global visual polish remains R6.

R5E authorizes none of the later packages. The full source/capability/interaction map is in
[R5 Social, Discovery & Unified Saved Contracts](design/R5-social-discovery-saved-contracts.md).

## R6 design reconciliation and bounded implementation sequence

R6A audits the accepted integrated checkpoint without changing application source. Its local
`PASS` establishes the current route/surface inventory, visual-system authority, open issue matrix
and acceptance boundaries in
[R6 Shared Design & Accessibility Contract](design/R6-shared-design-accessibility-contract.md).
Independent review accepts R6A at `ed88158de27e2652cbe79e950b55670205dd9964` and R6B at
`9da45167d026e9a1900563f650178a4855521ef5`. R6C is independently accepted at
`253ec4fc2e742b8968edeb98d1690109b5e08730`. R6D is independently accepted at the R6E base
`cc9422be4c3cbcd35aa51125113dc1bd959653b7`. R6E.1 was independently marked `NEEDS FIX`; independent
review accepted the R6E.2 Messages application correction as `PASS` and marked the package
`PARTIAL`. R6E.3 closes the authority/ledger/focus-evidence boundary at the unchanged tested
application `38f0cf375333045a8d97cb54d44546ca22a42671`. Subsequent independent review accepted
cumulative R6 at documentation SHA `64e208acbaf1091ae143f901251096dc058ca6cd`. R7A starts from
that exact checkpoint; historical R6E.3 wording remains valid at its own package boundary.

The dependency order is:

1. **R6B — Global Shell, Navigation & Product Information.** Public/auth/workspace/local shells,
   footer/legal/support, Apps web-first, theme/Support/Wishlist shell semantics and shared shell
   contrast. Independently accepted at `9da45167d026e9a1900563f650178a4855521ef5`, tested application
   `9689b6f36de731b05b4070825418660344d3f640`; preserve guards, legal meaning, PWA behavior and
   local/server boundaries. PRD-12's detailed public/workspace/local footer split is approved from
   this package onward.
2. **R6C — Collector Core & Analytics.** Home, Collections, physical Item/editor, Wishlist,
   public Catalogue, Analytics, Transfers, Account/Profile/Privacy, forms/placeholders and wide
   layout. Local `PASS` at tested application
   `0bb4dc37d4865770168a0721f9e68a72d2ef0587`; preserve R1 privacy and R3/R4
   domain/state/return contracts. Independently accepted at `253ec4fc...`.
3. **R6D — Catalogue Administration & Social Presentation.** Local `PASS` at application
   `93c5ad77...`: Catalogue management/media/History/Logos/Duplicates/Admin plus Collectors/Profile/
   Following/Followers/Community/Saved/Messages/Notifications, including affected RU plural forms
   and dense mobile action groups. Every role, publication/history and R5 policy boundary remains
   unchanged; independently accepted at `cc9422b...`.
4. **R6E — Accessibility & Responsive Visual Closeout.** Cross-surface keyboard/focus/semantics,
   contrast, target size, reflow, localization and representative Chromium/Firefox/WebKit evidence
   pass locally at `66f8e00...`. Automated WebKit/Chromium PhotoViewer, 200% equivalent reflow,
   ARIA/table/contrast disposition and exact cleanup are recorded. Physical Safari/iPhone,
   screen-reader and native-device evidence remains separately attributed to R8.
5. **R6E.1 — Accessibility Evidence & Mobile Shell Closeout.** Corrects the Menu cascade and R6E
   evidence at `0b4d2ed...`: engine-specific Menu assertions, atomic PhotoViewer/Community runs,
   complete Axe incomplete mapping, 625-target classification and strengthened 14-route equivalent
   geometry. Independent review later found the bounded R6E.2 findings below.
6. **R6E.2 — Messages Reflow, Target Geometry & Evidence Repair.** Corrects inherited short-height
   Messages overlap at `38f0cf3...`, replaces centre-only spacing with circle-versus-effective-
   rectangle geometry, binds 14 routes to named content/actions, corrects Menu/Axe/Community/R6D
   evidence and repeats atomic privacy journeys. Actual browser/text zoom, physical device and
   assistive-technology acceptance remain deferred to R8.
7. **R6E.3 — R6 Authority, Evidence Ledger & Focus Reliability Closeout.** Keeps application
   `38f0cf3...` unchanged, reconciles current authority with R6E.1 `NEEDS FIX` and R6E.2 application
   `PASS` / package `PARTIAL`, records every retained command attempt, reruns three consecutive
   fresh-media PhotoViewer journeys, and corrects Menu normal-state/Axe glyph/target-inventory
   evidence. Local `PASS` made the package a candidate for renewed cumulative independent R6
   acceptance; that later acceptance is recorded above and does not rewrite the historical report.

Each package requires separate authorization and must retain current 4/8 kB component budgets and
optimized builds. R6B–R6E.3 change no backend/schema contract and retain the sole Alembic head
`20261031_0071`. Cumulative R6 is independently accepted at the checkpoint above. Any later
route/domain defect must be scoped separately rather than hidden as visual work.

## R7 decomposition

Owner decision requires R7 in the next accumulated release. R7A reconciliation/contract is
independently accepted at `4ce9b725dfaf8be7cfd553c61ee88466189d3344`. Independent review marked
R7B, R7B.1 and R7B.2 `NEEDS FIX`. Independent review retained R7B.3's useful corrections and
required R7B.4; corrected R7B–R7B.4 was then independently accepted at
`c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`. R7C is independently accepted at
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`. R7D is independently accepted at
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. R7E implemented deterministic sanitized export
eligibility through `r7-rights-policy-v1`, immutable source/rights corrections, legal-review
blockers and exact technical/factual QA, but independent review marked it `NEEDS FIX`. R7E.1 closed
the required-credit registration boundary, complete factual rubric, exact attempt/result lineage
and source-checksum scope; corrected R7E + R7E.1 are independently accepted at `47846be...`.
R7F implemented the protected advisory Reviewer/explicit Owner boundary at `2619c10...`, but
independent review marked it `NEEDS FIX`. Corrected R7F/R7F.1 are independently accepted at
`d0f1a6d...`. R7G at final tested source `0f34f39...` was independently marked `NEEDS FIX` for
Owner consent, subject-scoped resume, effect linearization, retry ceiling, direct-SQL parity,
snapshot and downgrade overclaims. R7G.1 at final tested source `c2520df...` was independently
marked `NEEDS FIX` for stale current facts, grant/session consumption, application-clock,
grant-reissuance, Garage post-copy deletion, terminal cancellation, resume-manifest and evidence
gaps. R7G.2 corrects those bounded findings at final tested source `dec5f84...`; independent
review retained its evidence but did not accept commit-time authority, original-manifest,
deferred-result/background and null-version storage boundaries. R7G.3 corrected those bounded
findings at final tested source `5effca2...`, but independent review found that generic
background-job retention collided with its durable R7 authority rows. R7G.4 at final tested source
`0285141...` excludes those rows from generic pruning without weakening their trigger/FK and is
independently accepted with cumulative R7G at `b394073...`. The operator-assisted
`interactive_file_v1`/local-stub boundary still makes no provider call, adds no credentials and
creates no product/publication effect. The authoritative contract is
[R7 Controlled Media Recovery](design/R7-controlled-media-recovery-contract.md).

The bounded sequence is:

1. **R7A — Reconciliation, contract and mandatory-integration plan.** Independently accepted;
   inventory and provider/authority/rights/retry/cleanup/release contracts are fixed.
2. **R7B–R7B.4 — Contract/schema/authority implementation and corrective closeout.** R7B, R7B.1
   and R7B.2 were independently `NEEDS FIX`; R7B.3 was locally useful but required R7B.4. The
   corrected cumulative foundation is independently accepted at `c62feb8...`.
3. **R7C — Provider-neutral candidate registration/state machine.** Independently accepted at
   `3249728...`. It binds one exact eligible result and complete current provenance to normal
   CatalogueMedia quarantine/processing without approval/publication effects. Additive head
   `20261102_0073`.
4. **R7D — Bounded worker and external/interactive handoff.** Independently accepted at
   `1bd739a...`. It exports sanitized packets, accepts exact decoded results, handles
   timeout/cancellation/replay and uses the shared fenced worker without backend provider coupling.
   Exact tested application is `fe22f28...`.
5. **R7E / R7E.1 — Rights/provenance validation and corrective closeout.** R7E local `PASS` at
   `967f80e...` was independently marked `NEEDS FIX`. R7E.1 at `ccfd22a...` adds exact public-credit
   projection/registration evidence, complete QA rubric, result lineage and checksum v2; corrected
   R7E + R7E.1 are independently accepted at `47846be...`.
6. **R7F / R7F.1 — Reviewer/Owner workflow and corrective closeout.** R7F at `b5e2cff...` was
   independently marked `NEEDS FIX`. R7F.1 at tested application `90e1f98...` refreshes locked
   authority before lookup, verifies exact actual original/derivative bytes, retains rejected R7
   objects pending durable cleanup, exposes terminal immutable history without actionability and
   keeps zero selection/suitability/publication effects. Corrected R7F/R7F.1 are independently
   accepted at `d0f1a6d...`.
7. **R7G / R7G.1 / R7G.2 / R7G.3 / R7G.4 — Dry-run, retry, idempotency, cleanup and corrective closeout.**
   R7G and R7G.1 were independently `NEEDS FIX`; R7G.2 evidence was authentic but its
   implementation remained unaccepted. R7G.3 at `5effca2...` retains strict no-write planning,
   exact targets, authenticated Owner grants, per-subject lineage and the `3 + 1` ceiling while
   commit-linearizing session/Owner authority, validating the full original manifest, proving the
   exact deferred result/background set and restricting deletion to a proven immutable version
   with an exact-key absence postcondition. Garage and unversioned/suspended S3 fail closed with a
   visible residual. R7G.4 retains both ordinary retention and durable R7 evidence by excluding
   non-null authority payloads from generic pruning; direct deletion remains blocked. Sole/current
   head remains unchanged `20261103_0076`; R7G.4/cumulative R7G are independently accepted at
   `b394073...`.
8. **R7H / R7H.1 / R7H.2 / R7H.3 / R7H.4 / R7H.5 — Controlled non-production pilot and bounded corrections.** Historical R7H
   remains `NEEDS FIX`: mandatory P2 stopped before handoff because the accepted text-only contract
   permits no generation-input references while the old seal required at least one. R7H.1 Phase A
   is locally implemented at tested source `8848b10...` with additive head `20261108_0077`:
   licensed visual, Owner-guided reconstruction and text-only are explicit immutable modes, and the
   visual fingerprint/rights path is unchanged. The conditional fresh P1–P8 rerun passed `8/8`
   pilot cases and its focused R7 gates, but the shared full backend suite found that three
   restore/deploy smoke scripts plus deploy-safety still target `0076` instead of additive head
   `0077` (`4 failed, 2323 passed, 2 skipped`). The frozen-source rule stopped that rerun before UI
   acceptance. R7H.2 at implementation `3104e947...` and browser harness `ca19d1f...` now aligns one
   explicit operational `0077` contract, passes real P7.6/P7.13 restore drills, final backend
   `2330/2` and the deferred three-engine Owner/Reviewer journey `7/7`, while retaining the old
   publication. Independent review retained that local evidence but required strict complete
   schema checks, an actually executed isolated INFRA-2B restore and chronological proof that A
   was public before B existed. R7H.3 implements those bounded corrections at tested source
   `659ccc7...`, with unchanged migration/product application and no cloud/provider call.
   Independent review accepted R7H.3's correction groups but found that the new local adapter and
   direct fixture did not independently constrain effective destinations. R7H.4 at tested source
   `13e10ea...` rejects remote/ambiguous Docker and arbitrary DSNs before side effects, validates
   the rendered package Compose contract and repeats one real isolated drill. Independent review
   retained R7H.4's local `PASS` and real restore but found remaining libpq
   client and buildx-selection overrides. R7H.5 at tested source `eaee99d...` rejects both before
   foreign effects and repeats the complete local drill. Owner records R7H.5/cumulative R7H as
   independently accepted at exact checkpoint `f642764...`; historical dispositions remain
   unchanged.
9. **R7I — Cumulative R7 acceptance.** From frozen `f642764...`, the documentation-only package
   reconciles all eleven section 12 requirements and section 14 criteria, verifies evidence/source
   applicability and prepares the section 15 R8 handoff. Its historical local result is `PASS`;
   independent review subsequently accepted cumulative R7 at frozen code `f642764...` and the R7I
   closeout at documentation SHA `aaff1ec...`.
10. **RC-PREP — first accumulated Renovation candidate.** `codex/renovation-rc1` is created directly
    from accepted R7I without merge/rebase/cherry-pick. RC1 adds documentation only, freezes the
    R0–R7/UX lineage, schema/lockfiles/run mode and two-phase R8 plan, and is ready only for a
    separately authorized R8. No release artifact, merge, tag, migration or deployment is created.

Each implementation stage starts only from an exact independently accepted predecessor SHA and a
separate authorization. R7G.4 and cumulative R7G are accepted; the historical R7H P2 mismatch was
corrected at the R7H.1 focused boundary, R7H.2 closed the first operational mismatch locally, and
R7H.3 supplies the strict restore/publication-continuity evidence required by independent review,
R7H.4 supplies the local destination isolation, and R7H.5 closes the remaining libpq/buildx
overrides. Corrected cumulative R7H is accepted at `f642764...`; cumulative R7 and the R7I closeout
are independently accepted at `f642764...` / `aaff1ec...`. RC1 is documentation-frozen for a
separately authorized R8. Future SHAs are recorded by those packages rather than invented in R7A. A
provider/legal/technical blocker blocks the affected operation or stage and is reported explicitly;
it does not silently change the inclusion decision.

## Cross-package invariants

- A `CatalogueItem` is reference data; a `CollectionItem` is a user's physical object.
- Personal item media stays private unless a separate, explicit public-media contract is approved.
- `description` and `private_notes` remain distinct.
- Historical records, moderation decisions, rights/provenance, and lifecycle events are preserved.
- Money keeps amount and currency semantics; imports/exports and portable restore remain intact.
- Privacy is opt-in and fail-closed; block and revocation must apply to every projection.
- Manual Catalogue upload never depends on a factory; both sources converge in one protected media
  and publication history.
- R7 never means unbounded generation, broad service accounts or automatic publication.
- Personal owner views resolve a ready private photo before eligible Catalogue fallback and
  placeholder; this never copies bytes or exposes private media.
- No package deploys itself. Production change needs an explicitly authorized accumulated release
  candidate, release gate, and deployment.

## Production Freeze

OPS-01, owner-approved on 2026-10-27, changes the release cadence for Renovation without weakening
any technical release control:

- R1–R7 and the subsequent agreed UX polish proceed predominantly as local work-branch packages;
- isolated package tests, documentation, small commits, and branch pushes continue;
- a package `PASS` does not automatically start R8 or authorize production access, a merge, a
  migration, or deployment;
- the next accumulated release candidate and full R8 gate will be scoped and authorized
  separately before any production change;
- a confirmed critical security incident may be proposed as a separate hotfix, but its gate and
  deployment still require explicit owner approval;
- registration remains invitation-only and broad public launch remains deferred pending the
  required RKN procedure.

## R8 two-stage acceptance

R8 is not one undifferentiated test run and does not redesign R6:

1. **Renovation requirements traceability** maps every approved requirement, correction and open
   residual to the exact candidate source, tests and evidence.
2. **Whole-product end-to-end/UX/UI acceptance** exercises the authorized immutable candidate,
   roles/accounts, migration/backup/rollback, browser/device matrix, accessibility, external
   storage/email/worker behavior and production smoke under the separately approved release plan.

R6 visual evidence becomes one input to R8. It cannot establish the final candidate SHA,
production state, migration/deployment safety or physical-device behavior in advance.

## Dependency outline

```text
R0 ── R1 safety/contracts
       ├─ R2 Catalogue administration ── R7 mandatory bounded media integration
       ├─ R3 item/media fallback ──────── R4 lifecycle/removal
       └─ R5 discovery/connections/Saved
             └─ R6 shared design/accessibility

Explicitly authorized accumulated candidate ── R8 independent acceptance
Final public-launch candidate ──────────────── R8 full launch gate
```

R8 runs only for a separately authorized release candidate during the Production Freeze; it does
not run automatically after each local package. R7 depends primarily on safe R2 review tooling,
narrow service authorization and explicit Owner publication, not on completion of every R6 item.
