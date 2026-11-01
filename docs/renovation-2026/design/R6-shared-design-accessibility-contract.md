# R6 Shared Design & Accessibility Contract

**Date:** 2026-11-01 (Europe/Helsinki; runtime capture began 2026-10-31)

**Status:** current source-backed contract; R6A–R6D independently accepted; R6E.1 independent
`NEEDS FIX`; R6E.2 Messages application correction `PASS` / package `PARTIAL`; R6E.3 local `PASS`
and cumulative R6 independent acceptance pending

**Current tested application checkpoint:**
`38f0cf375333045a8d97cb54d44546ca22a42671`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## 1. Authority and boundary

This document is the current design and accessibility authority for the R6 programme. It reconciles
the accepted R1–R5 interaction contracts with the actual Angular source and the isolated appearance
of the accepted checkpoint. It does not replace domain, privacy, publication, lifecycle, return-
context or async-fencing contracts.

Authority order for R6 presentation work is:

1. current product, security and domain contracts;
2. Owner-approved PRD-18 **Simple Surface, Powerful Core** and the recorded PRD directions;
3. this source-backed R6 contract;
4. current OMA VERSTAS theme and visual-system documents where they do not conflict;
5. historical screenshots and older Collector Cabinet instructions as evidence, not current truth.

The useful Collector Cabinet principles remain authoritative: **museum warmth, archival precision,
media first, restrained accents and operational clarity**. Its old product name, old route lists,
old brand wording and pixel-specific compositions are historical. The product identity is OMA
VERSTAS. Later privacy and interaction contracts always win.

R6A changed no application, style, template, translation, test, dependency, schema, migration or
runtime setting. R6B–R6D are independently accepted. Independent review marked R6E.1 `NEEDS FIX`.
R6E.2 corrected the inherited Messages short-height defect and passed the application boundary,
but the evidence package remained `PARTIAL`. R6E.3 changes no application source and closes the
authority, ledger and repeated-focus evidence boundary. None of these packages authorizes R7, R8
or production work.

## 2. Evidence labels

Findings use these labels:

- **runtime-confirmed** — visible or measured in the 32-screen isolated current-checkpoint audit;
- **source-confirmed** — current source establishes the condition, even if the bounded screenshot
  set did not exercise every state;
- **inherited-open** — earlier evidence remains relevant but the exact state was not reproduced;
- **not tested** — physical device, unavailable browser or production behavior was not exercised.

The current audit is not an accessibility certification. Axe, source inspection, keyboard-order
sampling and geometry measurements support the manual review; none replaces assistive-technology
or physical-device acceptance.

## 3. Current product surface inventory

Shell names used below:

- **Public** — public wordmark/header, desktop links or mobile drawer, language/theme utilities and
  public footer.
- **Workspace** — authenticated desktop sidebar or compact mobile header/drawer plus account and
  capability-aware navigation.
- **Local** — on-device/native-adaptive shell, separate from server-account collections.
- **Auth** — public shell framing an authentication/recovery form.

`States` means the existing visible state families that R6 must preserve and present consistently;
it is not permission to add domain states.

| Class | Surface and current route(s)                                                                   | Shell; task; actions                                                       | States and shared pieces                                                              | Current risk / disposition                                                                                                            |
| ----- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| A     | First impression `/`                                                                           | Public redirect to Login; orient and enter                                 | Redirect, session initialization                                                      | No separate landing exists. Catalogue, Apps, Login and Support sufficiently explain the product; do not invent About. R6B regression. |
| B     | Login `/login`                                                                                 | Auth; sign in; Register/Forgot/Guidelines                                  | idle, validation, unavailable session, submitting, error                              | Coherent current identity. Keep form first on narrow screens. R6B.                                                                    |
| B     | Registration `/register`                                                                       | Auth; create account; legal links                                          | invitation copy, required acknowledgements, validation/error/success                  | Long RU and legal controls need narrow target/focus review. R6B.                                                                      |
| B     | Verify `/verify-email`                                                                         | Auth; verify or resend                                                     | token, pending, success, expired/error                                                | R6B shared auth/status treatment; R8 functional regression.                                                                           |
| B     | Forgot/reset `/forgot-password`, `/reset-password`                                             | Auth; request/reset credential                                             | validation, submitted, expired/invalid, error                                         | R6B shared auth/status treatment; no auth policy change.                                                                              |
| I     | Terms `/terms`; Privacy Policy `/privacy-policy`; Community Guidelines `/community-guidelines` | Public; read governing document                                            | loading/unavailable document                                                          | Current routes are sufficient. R6B footer/typography; R8 link regression.                                                             |
| I     | Contacts `/contacts`                                                                           | Public; privacy/support request guidance                                   | channels available/unavailable                                                        | Historical label/email defect not reproduced with unavailable-channel fixture. R6B targeted RU/EN state; `AUD9-018`.                  |
| I     | Support `/support-project`                                                                     | Public; understand voluntary support                                       | explanatory/illustrated state                                                         | Strong identity, but Support-heart color uses drifted tokens. R6B; PRD-09.                                                            |
| I     | Apps `/apps`                                                                                   | Public; choose web/native entry                                            | platform cards, unavailable/release-preparation                                       | Current order is macOS/iPhone before web: PRD-11 remains open. R6B.                                                                   |
| C     | Home `/home`                                                                                   | Workspace/adaptive; resume collection; Quick Add/add wanted                | populated, first-use/empty, delivery error                                            | Dense desktop action/list grid and many small targets. R6C.                                                                           |
| C     | Onboarding `/getting-started`                                                                  | Workspace; understand collection/Catalogue/privacy                         | progress, complete, error                                                             | Existing first-run route is adequate; R6C consistency, R8 behavior.                                                                   |
| C     | Collections `/collections`                                                                     | Workspace; navigate one/selected/all owned collections                     | loading, invalid scope, empty/no results, delivery error, photo/fallback/unavailable  | Preserve R3 Navigator URL and race contracts. R6C hierarchy/filters only.                                                             |
| C     | Physical item `/items/:itemId`                                                                 | Workspace; inspect/edit one owned object; photo action, Edit, lifecycle    | private photo, Catalogue fallback, placeholder, delivery error, dirty/save/delete     | Runtime serious dark-theme Edit contrast and `h1`→`h3` skip. R6C; R6E verification.                                                   |
| C     | Wishlist `/wishlist`                                                                           | Workspace; manage acquisition intent                                       | active/fulfilled/dismissed, empty, error                                              | Preserve separate intent. Selected heart semantics PRD-09; R6C.                                                                       |
| C     | Analytics `/analytics`                                                                         | Workspace; inspect one/selected/all owned scope                            | populated/empty, invalid scope, delivery error, collapsed panels                      | Wide under-use and collapsed empty area remain; lost/disposed need de-emphasis. R6C; `AUD7-001`, `AUD9-022`, PRD-14.                  |
| C     | Transfers `/transfers`                                                                         | Workspace; import/export/restore                                           | validation, processing, success/error/cancel                                          | Long mobile forms and disabled-action legibility. Preserve R3/R4 Portable semantics. R6C.                                             |
| C     | Account `/account`                                                                             | Workspace; manage account/defaults/theme entry                             | loaded, validation, save/error                                                        | Appearance contrast needs token verification; shell footer differs. R6B/C.                                                            |
| C     | Public identity settings `/profile`                                                            | Workspace; edit optional public profile                                    | no profile, draft, active/inactive, validation/error                                  | Preserve R1 consent and R5 search policy. R6C form hierarchy.                                                                         |
| C     | Privacy & sharing `/privacy`                                                                   | Workspace; understand/revoke public access                                 | no profile, active grants, warning/revoke/error                                       | Long narrow copy is honest but tall. Preserve fail-closed semantics. R6C.                                                             |
| D     | Local collection `/collections/local`                                                          | Local; manage on-device collections/photos/backups                         | first-use, populated, offline, restore/error                                          | Web capture covers local shell only; no native-device claim. R6B shell and R6C surface consistency; device R8.                        |
| E     | Public profile `/u/:handle`                                                                    | Public/Workspace depending session; inspect collector; Follow/Message/Post | available, unavailable/private, long identity, blocked/action denied                  | Current `overflow-wrap:anywhere` can split natural names. R6D; `AUD9-011`.                                                            |
| E     | Public collection `/u/:handle/collections/:collectionSlug`                                     | Public; browse currently authorized collection                             | loading, empty, unavailable, image unavailable                                        | Preserve consent/lifecycle projection and return context. R6D visual; R8 privacy regression.                                          |
| E     | Public physical item `/u/:handle/items/:publicItemId`                                          | Public; inspect authorized physical item/contact action                    | photo/fallback, unavailable, proposal states                                          | Keep personal media boundary and exact Exchange action. R6D; R8 policy.                                                               |
| E     | Share link `/s/:token`                                                                         | Public; open exact shared resource                                         | valid, expired/revoked/unavailable                                                    | R6B status treatment; R8 token/privacy regression.                                                                                    |
| E     | Collector directory `/collectors`                                                              | Workspace; find opted-in profile                                           | search, no results, error, opt-out                                                    | Current 768 state is readable; preserve default-OFF R5 policy. R6D.                                                                   |
| E     | Following `/following`; Followers `/followers`                                                 | Workspace; inspect/remove private relationships                            | populated, neutral unavailable, empty, error/pagination                               | Mobile cards/actions remain tall; RU plural matrix incomplete. R6D; `OWNER-SOC-003/004`, `OWNER-UX-022`.                              |
| E     | Legacy Feed `/feed`                                                                            | Workspace; read legacy publication feed                                    | loading/empty/unavailable/error                                                       | Preserve store/route; do not merge with Community by appearance. R6D regression.                                                      |
| E     | Community `/community`                                                                         | Workspace; publish/browse posts                                            | compose disabled/enabled, feed empty/error/pagination                                 | Mobile compose precedes content with a tall nested card. R6D; `OWNER-SOC-003/004`.                                                    |
| E     | Discussion `/community/posts/:postId`                                                          | Public-capability route; read/respond                                      | available, deleted/moderated/unavailable, comment validation                          | Preserve exact anchors and R5 return context. R6D presentation; R8 policy.                                                            |
| E     | Saved `/saved`                                                                                 | Workspace; return to saved items/collections/posts                         | mixed, neutral unavailable, no-image, empty/error, cursor                             | Runtime-confirmed oversized no-image panels. R6D; `OWNER-SOC-003`.                                                                    |
| E     | Messages `/messages`, `/messages/:conversationId`                                              | Workspace; open/send allowed conversation                                  | no conversation, thread, sending/error/blocked                                        | Empty mobile frame is calm; detailed conversation density still needs matrix. R6D.                                                    |
| E     | Notifications `/notifications`; preferences `/notifications/preferences`                       | Workspace; read/mark/configure                                             | empty, unread/read, unavailable target, error                                         | Empty state is clear; actor/text and RU plural combinations remain unproved. R6D; `OWNER-UX-023`.                                     |
| F     | Catalogue `/catalogue`                                                                         | Public; search/filter published models                                     | populated, no results, loading/error                                                  | Public browse is coherent. Small filter/link targets and PRD-10 destinations need R6C/D regression.                                   |
| F     | Catalogue detail `/catalogue/items/:catalogueItemId`                                           | Public; inspect model, Wishlist/sign-in, maker/series                      | published media/no media, Exchange invitation, error                                  | Guest continuity remains R1B. Validate Wishlist heart and prototype caption/CTA state. R6C; PRD-09, `AUD9-014`.                       |
| F     | Maker `/catalogue/manufacturers/:manufacturerId`; series `/catalogue/series/:seriesId`         | Public; browse exact destination                                           | populated/empty/not found                                                             | NAP/Saratov route semantics remain only partial evidence. R6C; PRD-10.                                                                |
| G     | Catalogue records `/catalogue/manage`                                                          | Workspace Owner; create/search/edit records                                | list/no results, create, validation/error                                             | Desktop uses width but form/list geometry is dense. R6D; `AUD9-019/021`.                                                              |
| G     | Item workspace `/catalogue/manage/items/:catalogueItemId` including `new`                      | Workspace Owner/Reviewer read; author/review/publish one item              | draft/published/tombstone, candidate/no candidate, Quick Publish, stale/error/history | Guided path is strong; mobile title/action/status remains tall and technical disclosures remain. R6D; `AUD9-019/020/021`.             |
| G     | Media audit `/catalogue/media-review`                                                          | Workspace Owner/Reviewer; Images/Attention/History/readiness               | loading/empty/no image/error, filters, history                                        | Functional and bounded but mobile controls/statuses are dense; calm published distinction is weak. R6D; `R2-UI-001/003`.              |
| G     | Logos `/catalogue/logos`                                                                       | Workspace Owner; manage exact logo                                         | active/no-logo, processing/recovery/error                                             | Bounded empty-state fix retained; overall proportions remain R6D.                                                                     |
| G     | Duplicates `/catalogue/duplicates`                                                             | Workspace Owner/Reviewer; compare/merge                                    | loading/no candidates/stale/conflict/result                                           | Specialist density is intentional, raw evidence still belongs under disclosure. R6D.                                                  |
| G     | Legacy contributions `/catalogue/contributions`                                                | Workspace authenticated; inspect retained history                          | historical/empty/error, no ordinary write                                             | Preserve R1C governance/history; R6D labels only.                                                                                     |
| G     | Legacy media `/catalogue/media`                                                                | Workspace Owner; existing media operations                                 | loading/processing/error/history                                                      | Do not create competing workflow. R6D source/route reconciliation.                                                                    |
| H     | Owner administration `/admin`                                                                  | Workspace Owner; account/capability management                             | search, result, confirmation/error                                                    | Desktop table/form density is appropriate but target/label geometry needs shared language. R6D.                                       |
| H     | Moderation `/moderation`                                                                       | Workspace capability-gated; inspect/act on reports                         | queue/empty/error/confirmation                                                        | Preserve capability and audit semantics. R6D; R8 role regression.                                                                     |
| I     | Not found `**`                                                                                 | Public/adaptive; recover from unknown route                                | 404 with safe destination                                                             | Current 320 state is compact and clear. R6B regression only.                                                                          |

Visible offline/update/session banners live in the shell rather than separate routes. R6B owns their
shared geometry and announcements; R8 owns service-worker/network recovery behavior. Permission
denial is mainly guard redirect or an in-surface unavailable state, not a dedicated route. R6 must
not invent a generic access-denied screen unless a concrete journey demonstrates a need.

## 4. Current visual system

### 4.1 What is already coherent

- OMA VERSTAS wordmark, warm ivory/graphite/forest/rust palette and restrained illustration style
  make public, collector and administrative screens recognizably one product.
- Light and Dark use semantic surface/text/accent tokens. The 32-screen runtime sample applied the
  requested theme correctly; media was never inverted or recolored.
- Public pages use editorial display typography selectively; dense controls and metadata generally
  use the operational sans stack.
- Shared focus rules, skip link, public/mobile drawers and semantic status copy already exist.
- Photo-first physical-item hierarchy and the quiet Catalogue-source/explicit-credit exception
  remain intact.
- Specialist workspaces retain advanced evidence and audit history without placing it all on the
  ordinary collector surface.

### 4.2 R6A checkpoint drift and later disposition

The numbered observations below describe the audited R6A checkpoint. R6B–R6D dispositions are
authoritative in section 5 and the package reports; retaining this baseline explains why each
bounded correction exists without misrepresenting it as still open.

The source contains two overlapping token vocabularies (`--smc-*` semantic aliases and `--ov-*`
design primitives), route-local fallbacks and 166 literal color-function locations in current
route/global SCSS. Literal values are not automatically defects, but they make cross-theme intent
hard to audit. At the R6A checkpoint three shell references — `--ov-rust-300`, `--ov-rust-400` and
`--ov-rust-500` — had no declaration. R6B removes those references and defines one semantic
Support accent family; broader token-vocabulary consolidation remains incremental R6 work.

There are 128 page TS/HTML/SCSS files and about 375.7 kB of component SCSS. Collections
(33.6 kB), Item (28.4 kB), Transfers (15.8 kB), the shared shell (15.1 kB), Local Collections
(14.6 kB), the design system (12.4 kB) and Analytics (11.8 kB) are the largest style owners. R6
must consolidate roles incrementally; moving styles into a global file merely to evade budgets is
not acceptable.

Current divergence clusters:

1. **Contrast and action state.** Axe reproduces one serious current failure: dark-theme physical
   Item **Edit** (`button.primary`). Some muted labels and enabled secondary controls also resemble
   disabled content.
2. **Target size.** The heuristic found at least one sub-44 px target on 30/32 screens (482 target
   occurrences; 121 under 24 px). Inline links and deliberately compact desktop controls need
   case-by-case triage, but icon buttons, checkboxes and primary touch actions must not rely on that
   exception.
3. **Heading semantics.** Physical Item jumps from `h1` to the collapsed Share-link `h3` before an
   `h2`. Visual hierarchy and DOM hierarchy are out of sync.
4. **Density.** Social compose/cards, Followers, media audit filters/history and Owner workspaces
   are particularly tall at 320/390. Specialist density is legitimate, but repeated headings,
   nested bordered surfaces and status matrices obscure the current action.
5. **Empty media.** Saved no-image cards reserve a large image-like panel even when the useful
   information is text. Empty space increases scrolling without improving recognition.
6. **Wide layouts.** Analytics and some management screens occupy only a left-biased portion of
   the usable desktop workspace while still stacking panels vertically.
7. **Typography and wrapping.** Display faces appear on some operational/social titles while other
   peers use sans. `overflow-wrap:anywhere` on public-profile identity prevents overflow but can
   split a human name mid-word.
8. **Shell information architecture.** Public, workspace and local footers expose different subsets
   of Apps, Terms, Privacy, Guidelines, Contacts and Support. Some difference is intentional, but
   the R6A rule was undocumented and Apps was native-first despite PRD-11. R6B resolves this cluster
   under the Owner-approved exact footer/navigation contract and Web-first order.
9. **Icon semantics.** Several navigation glyphs are CSS text symbols. Meaning cannot depend on
   shape alone; active state and accessible names must remain explicit.

## 5. Backlog reconciliation

No item below is closed merely because the page rendered. `Current state` is the evidence at the
audited checkpoint.

| ID              | Current state                                                                                                                                       | Disposition                                                                |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `R2-UI-001`     | R6D adds a restrained text + check + semantic current treatment to exact current/published media in both themes.                                    | `CLOSED` locally; R6D independent acceptance pending.                      |
| `R2-UI-002`     | R6C applies the shared primary-action role to Item and directly measures Light/Dark normal, hover, focus and disabled states above `4.5:1`.         | `CLOSED` locally for the Item/shared-primary boundary.                     |
| `R2-UI-003`     | R6D puts current task/result before compact filters and defers secondary evidence on sampled 320/390 admin states.                                  | `CLOSED` locally for R6D inventory; final R6E reflow remains.              |
| `AUD7-001`      | R6C gives Analytics the wide workspace and a balanced responsive panel grid at 1440.                                                                | `CLOSED` locally; cross-browser closeout remains R6E.                      |
| `AUD9-011`      | R6D uses natural human-name wrapping and separately preserves emergency handle/identifier wrapping.                                                 | `CLOSED` locally with EN/RU long-name captures.                            |
| `AUD9-014`      | R6C tests photograph/prototype, required/no credit, processing fallback and 320/390 source-credit-action flow; inspected originals do not overlap.  | `CLOSED` locally.                                                          |
| `AUD9-015`      | Chromium focus path sampled; WebKit unavailable and physical Safari/iOS not tested.                                                                 | `OPEN`; R6E automation where available, physical device in R8.             |
| `AUD9-018`      | R6B verifies configured and unavailable Contacts in EN/RU, including mailto semantics and long-value wrapping.                                      | `CLOSED`; R6B independently accepted.                                      |
| `AUD9-019`      | R6D keeps IDs/fingerprints out of ordinary task headlines while retaining protected technical disclosures/history.                                  | `CLOSED` locally for current R6D admin inventory.                          |
| `AUD9-020`      | R6D keeps processing, relationship, selection, suitability and publication states separately and truthfully labelled.                               | `CLOSED` locally for current R6D admin inventory.                          |
| `AUD9-021`      | R6D aligns status, label/value and filter geometry across the sampled Catalogue administration surfaces.                                            | `CLOSED` locally for current R6D admin inventory.                          |
| `AUD9-022`      | R6C reflows the remaining Analytics panel after collapse and verifies the 768 state.                                                                | `CLOSED` locally.                                                          |
| `OWNER-SOC-003` | R6D makes Community content-first and Saved no-image/Followers rows compact while preserving all R5 contracts.                                      | `CLOSED` locally; R6D independent acceptance pending.                      |
| `OWNER-SOC-004` | R6D wraps compact action groups and preserves distinct Follow/Remove/Message/Post actions and R5E return semantics.                                 | `CLOSED` locally for presentation.                                         |
| `OWNER-UX-018`  | R6C orders Item media/name/facts/context/actions before specialist material and uses the standard task lane.                                        | `CLOSED` locally for the authorized Item hierarchy.                        |
| `OWNER-UX-019`  | R6C gives description/private notes a calmer labelled disclosure while preserving distinct fields and save semantics.                               | `CLOSED` locally for presentation; no schema merge.                        |
| `OWNER-UX-020`  | R6C reduces repeated visual weight and aligns specialist disclosures, but deliberately retains long independent workflows.                          | `PARTIAL`; no false Save-all; final assistive/reflow review R6E.           |
| `OWNER-UX-022`  | R6D tests `0/1/2/5/11/21/22/25` for affected follower/profile/item/collection/saved-entry nouns; pre-existing record/variant forms remain separate. | `CLOSED` for that exact R6D inventory; no post/comment/result/image claim. |
| `OWNER-UX-023`  | R6D renders populated Notifications actor-first with localized spacing, quiet redundant unread state and exact links.                               | `CLOSED` locally.                                                          |
| `PRD-09`        | R6C verifies neutral outline versus filled terracotta Wishlist states with changing text and `aria-pressed`.                                        | `CLOSED` locally; Wishlist remains separate from Saved.                    |
| `PRD-10`        | R6C verifies canonical maker/series navigation plus NAP/Saratov query-backed groups, legacy mapping and exact registry contract.                    | `CLOSED` locally; no new taxonomy or alias model.                          |
| `PRD-11`        | R6B presents Web first while retaining truthful native preparation states.                                                                          | `CLOSED`; R6B independently accepted.                                      |
| `PRD-12`        | The R6B authorization approves and implements exact public/workspace/local information architecture.                                                | `CLOSED`; R6B independently accepted.                                      |
| `PRD-14`        | R6C retains lost/disposed values and history while applying explicit secondary visual weight.                                                       | `CLOSED` locally; backend/history unchanged.                               |

### R6D implementation overlay

At application `93c5ad77e28d30f746d7428adea7bed440906306`, the shared contract is concretely
applied to the current Catalogue-administration and social inventories:

- `ui-status-current` is the shared calm current/published role: text and check remain visible,
  color is redundant, and the role is not used for an action or Reviewer permission signal;
- human display names wrap at normal word boundaries; handles, URLs and technical identifiers are
  the only fields allowed emergency breaks;
- text-first Saved, Followers and history rows use natural height; media space is reserved only
  where it materially helps recognition;
- mobile administration presents current task/result, essential action/filter controls, then
  secondary evidence; independent domain states are never collapsed into a synthetic progress
  state;
- technical IDs, checksums, fingerprints, provenance and raw history remain in authorized
  disclosures rather than being deleted or copied to ordinary/public DTOs;
- affected EN/RU counters use centralized noun-form helpers with a recorded Russian
  `0/1/2/5/11/21/22/25` matrix;
- unavailable image delivery preserves text and an explicit placeholder; it is never treated as
  evidence that a candidate or publication does not exist.

The bounded Chromium matrix contains 20 inspected originals and 16 Axe scans, but it is not final
cross-browser, screen-reader, 200% reflow, physical-device or production acceptance. Those claims
remain explicitly outside R6D.

## 6. Accessibility findings

Current strengths:

- a source-level skip link and `main` landmark exist;
- sampled pages had one main landmark, meaningful `h1` text and no document-level horizontal
  overflow;
- the public/workspace mobile drawers implement Escape, focus containment and restoration in
  source;
- state labels accompany color; image alternatives/fallback copy kept cards readable;
- shared `:focus-visible` styling exists, and sample keyboard order reached named controls;
- reduced-motion rules are present for shared motion.

Current findings and limits:

- Axe ran on 16 representative states and found one serious current color-contrast violation
  (dark Item Edit). It also returned 28 incomplete/manual-review results across color contrast and
  ARIA value rules; those are not passes or failures until inspected in the implementation slice.
- Target-size measurements require broad triage. Standalone icon controls measured 28–32 px in
  several surfaces; compact tabs/chips commonly measured 38–40 px high.
- The Item heading skip is current and affects outline navigation even though the visual grouping
  appears understandable.
- Desktop skip-link order was observed. The bounded audit did not prove every mobile starting-focus
  case after drawer interaction.
- Chromium rendered the representative item with no overflow or broken media. Firefox and WebKit
  executables were not installed, so they are explicitly `NOT TESTED`; no browser download was
  added for a documentation package.
- WebKit automation, when available, is not physical Safari/iPhone evidence. Native devices,
  screen readers, text zoom/reflow and production PWA behavior remain R8/device acceptance needs.

## 7. Enforceable R6 target contract

### 7.1 Layout and width

- Use one narrow reading lane for legal/help/auth prose, one standard task lane for forms and
  ordinary detail, and one wide workspace lane for tables, analytics and administration.
- At desktop widths, wide workspaces must use the available content area deliberately: balanced
  columns, full-width data regions or an intentional readable lane. Do not leave a half-empty
  workspace by accident.
- At 320/390, the primary task, current blocker or current result appears before secondary
  diagnostics. No route may require document-level horizontal scrolling.
- Responsive change is structural, not only smaller font: columns stack, dense filters disclose,
  and secondary actions wrap beneath the primary action.

### 7.2 Typography and hierarchy

- Operational navigation, forms, tables, filters, item identities, analytics and admin workspaces
  use the sans stack.
- Display typography is reserved for authentication/public editorial hero titles and a small set
  of high-level collection/community headings. It must not signal an action, status or technical
  value.
- Every page has one meaningful `h1`; sections descend without skipped levels. Visual size may
  differ from semantic level through shared classes.
- Human names wrap at spaces/hyphens. Emergency `anywhere` wrapping is limited to genuinely
  unbreakable identifiers, URLs or email addresses.
- Metadata is quieter than content but still meets contrast; enabled controls never use disabled
  text styling.

### 7.3 Surfaces, cards and status

- Use the canvas, primary surface, raised surface, private surface and semantic status roles; do
  not create route-local near-duplicates without a documented role.
- One card frames one conceptual object or task. Avoid bordered card-within-card structures unless
  the inner region is independently actionable or has a distinct state.
- A no-image placeholder reserves the same bounded media ratio only when visual position helps
  scanning. Text-first Saved/history/status rows use a compact natural-height fallback instead of
  a large empty image field.
- Empty, error and success states use natural height. They contain a short title, one useful line
  and at most one primary recovery action; they do not fill a viewport merely to look balanced.
- Success is calm but visible through text plus a semantic surface/border/icon. Warning/error is
  reserved for action-requiring conditions, not read-only roles or ordinary absence.
- Media remains in its original colors in every theme. Catalogue/private source truth and explicit
  required credit remain unchanged.

### 7.4 Controls and forms

- A local task has one visually dominant primary action. Secondary, tertiary and destructive
  actions have predictable shared roles; destructive styling is never used for neutral navigation.
- Standalone touch controls target approximately 44×44 CSS px. WCAG exceptions for inline links or
  sufficiently spaced compact targets must be deliberate, not accidental.
- Icon-only controls have an accessible name, visible focus and a familiar symbol; ambiguous
  glyphs also have adjacent text or a click/touch/keyboard explanation.
- Theme control names the current choice semantically. Support uses the terracotta heart role.
  Wishlist uses neutral outline when absent and filled terracotta only when saved.
- Labels remain visible without opening help. Required/optional state, field error and materially
  different publication/privacy consequences remain on the main surface.
- Disabled controls retain legible labels and an adjacent reason where the reason is not obvious.
- Draft/save boundaries from R3/R5 remain separate; visual consolidation must not invent one
  transaction or one Save-all action.

### 7.5 Filters, chips and dense workspaces

- Search, applied scope and sort are the first-line controls. Advanced filters live under an
  accessible disclosure; applied conditions remain visible and clearable.
- Chips wrap without becoming an unbounded header. At narrow widths, labels may stack above values
  while the main Apply/clear actions remain immediately discoverable.
- Specialist/admin screens may be denser than collector browsing, but use the same heading,
  control, status and focus roles. UUIDs, checksums and evidence remain available under disclosure,
  not in ordinary task copy.
- Dense tables must have headers and a card/list alternative or deliberate horizontal region at
  narrow widths; the whole document may not become horizontally dependent.

### 7.6 Color, theme and focus

- Route styles consume semantic roles. `--ov-*` primitives may define the system; components
  consume `--smc-*`/documented component roles. Undefined variables are defects.
- Normal text meets WCAG AA 4.5:1, large text 3:1, and meaningful control boundaries/focus/state
  indicators 3:1 against adjacent colors. Automated calculation supports, but does not replace,
  state-by-state review.
- Focus remains clearly visible in Light and Dark without relying on color alone. Dialogs, drawers
  and viewers trap/restore focus and close on Escape unless doing so would discard work without the
  established confirmation.
- System/Light/Dark continue to use the existing local preference contract. Theme never changes
  domain data or media bytes.

### 7.7 Shells and information architecture

- All shells use the same OMA VERSTAS identity, semantic theme/language controls and focus rules.
- Public footer: Apps, Terms, Privacy, Community Guidelines, Contacts/privacy requests and Support.
- Authenticated workspace may keep a compact footer, but Account or another predictable navigation
  location must expose legal/privacy/contact destinations without duplicating the entire public
  footer in every sidebar.
- Local/native shell clearly states that data is on this device and exposes Apps, legal/privacy,
  Contacts and backup/restore without implying a server account.
- Current-page indication is text/`aria-current` plus visual marker. Capability-gated links appear
  only when authorized; visual work does not broaden access.
- Apps presents the web application first, then native/on-device options and their actual status.
- No About page is required: Catalogue, Apps, authentication, Support and legal/contact pages
  already cover the current user needs.

### 7.8 Localization and content

- RU and EN labels are natural, concise and equal in meaning. Russian counters use ICU/plural
  rules, not concatenated suffixes.
- Ordinary users never see UUID/checkpoint/fingerprint/storage terminology. Admin evidence may use
  technical identifiers in a disclosure.
- Privacy, unavailable/error and required-credit copy stays truthful. Internal illustration
  generation/research provenance remains administrative.
- Long user content must not collide with actions; test realistic long RU/EN names, titles,
  descriptions and missing values.

## 8. Bounded implementation sequence

### R6B — Global Shell, Navigation & Product Information

**Dependency:** independent acceptance of R6A.

**Surfaces:** public/auth/workspace/local shells; mobile drawers; Login/Register/recovery; Apps,
Support, Contacts, legal pages, 404 and shared offline/update/session banners.

**Change:** reconcile shell/footer IA, put web first on Apps, define semantic theme/Support roles,
remove undefined shell tokens, align navigation/target/focus/contrast and standard status geometry.

**Must not change:** auth/session/capability guards, legal text meaning, local/server storage
boundaries, PWA behavior or account policy.

**Tests/evidence:** shell component and Router tests; drawer Escape/trap/return; current-page and
capability matrix; RU/EN, Light/Dark at 1440/768/390/320; Login/Register/recovery/Apps/Support/
Contacts/legal/short+long footer; Axe plus manual contrast/target checks. Backend expected unchanged.

**CSS risk:** high shared blast radius in `app-shell.global.scss`, `design-system.global.scss` and
`app.scss`; keep existing component and bundle budgets, change tokens before route overrides.

**Implementation status (2026-11-01):** local `PASS` at tested application
`9689b6f36de731b05b4070825418660344d3f640`; independent acceptance pending. The approved six-link
public/workspace and four-link local footer contracts, work-only authenticated navigation,
Web-first Apps, semantic Support role, three-state ThemeSelector, Contacts boundary and changed
shell accessibility checks are implemented. Backend/schema/PWA/auth policy remain unchanged;
sole/current Alembic is `20261031_0071`. R6C–R6E boundaries remain active.

### R6C — Collector Core & Analytics

**Dependency:** R6B shared roles stable.

**Surfaces:** Home, onboarding, Collections, physical Item/editor/photo viewer, Wishlist,
Catalogue public browse/detail/maker/series, Analytics, Transfers, Account, Profile, Privacy and
shared collector placeholders/forms.

**Change:** repair Item contrast/heading outline; reconcile photo/source/CTA states; reduce nested
sections; compact no-image/status treatment; use wide Analytics space and collapsed layout; de-
emphasize lost/disposed; verify Wishlist hearts and maker/series destinations.

**Must not change:** R1 privacy/guest rules; R3 scope, dirty-draft, photo priority, finances and
return contexts; R4 lifecycle/Portable semantics; domain fields or backend aggregation.

**Tests/evidence:** affected Angular/Router/component tests plus inherited functional regressions;
targeted item image/source/PhotoViewer focus; Analytics wide/collapsed/empty; filters/forms/errors;
RU/EN Light/Dark 1440/768/390/320 with photo/no-photo/long/missing data. Backend is expected
unchanged unless PRD-10 discovery proves a genuine route-contract defect, which must be separately
bounded rather than hidden in CSS.

**CSS risk:** highest page-style budget risk in Collections, Item, Transfers and Analytics. Extract
only genuinely shared primitives; do not move route bulk to global CSS.

**Implementation status (2026-11-01):** local `PASS` at tested frontend application
`0bb4dc37d4865770168a0721f9e68a72d2ef0587`; independent acceptance pending. Item contrast and
heading order, collector hierarchy, Catalogue source/credit/action flow, Wishlist paired states,
canonical maker/series and NAP/Saratov destinations, Analytics width/reflow/lifecycle emphasis,
Transfers and settings presentation are implemented. R3/R4 behavior, R6B shell/IA, backend/schema
and sole/current Alembic `20261031_0071` are unchanged. `OWNER-UX-020` remains partial only for the
deliberately long specialist workflows and final R6E assistive/reflow closeout.

### R6D — Catalogue Administration & Social Presentation

**Dependency:** R6B roles; R6C placeholder/form/filter primitives where shared.

**Surfaces:** Catalogue Manage/item workspace/media audit/History/Attention/Logos/Duplicates/
legacy Contributions/Media; Owner Admin/Moderation; Collectors/Profile/Following/Followers/Feed/
Community/Discussion/Saved/Messages/Notifications.

**Change:** calm success distinction; compact mobile headers/filter/chips/statuses; consistent
label/value geometry; progressive technical disclosure; compact Saved no-image rows; social action
hierarchy; natural name wrapping; RU plurals and notification typography.

**Must not change:** Owner/Reviewer role matrix, publication/merge/history/audit semantics,
Community/Saved/Follow/message/block policies, neutral unavailable rows, exact return contexts or
any backend authority.

**Tests/evidence:** focused admin/social components and current Router/return regressions;
Owner/Reviewer/read-only/capability visual states; long RU/EN names/counters/notifications; media
success/failure/no-image/history; social populated/empty/unavailable; 1440/768/390/320 Light/Dark;
Axe, focus and target checks. Backend expected unchanged.

**CSS risk:** medium-to-high across many near-budget admin components. Prefer small shared status,
filter and media-fallback primitives; preserve 4/8 kB component budgets.

### R6E — Accessibility & Responsive Visual Closeout

**Dependency:** R6B–R6D complete and independently accepted or explicitly accumulated for review.

**Surfaces:** representative cross-product matrix, not another redesign.

**Change:** only defects discovered by cross-surface acceptance: keyboard/focus/semantics,
contrast, target size, reflow/overflow, reduced motion, long localization and visual-regression
stability. Freeze the implemented R6 contract for R7/R8.

**Must not change:** product/domain policy or introduce broad new layout concepts.

**Tests/evidence:** Chromium/Firefox/WebKit where installed; representative screen-reader checks;
keyboard-only drawers/dialogs/viewers/forms; 200% text zoom/reflow; RU/EN, Light/Dark,
1440/768/390/320; settled originals and comparison baselines. Physical Safari/iOS/native devices
remain separately attributed R8 evidence. Backend expected unchanged.

**CSS risk:** cross-surface regression rather than size growth; no budget relaxation.

### R6 final closeout result (2026-11-01)

R6E is local `PASS` at tested frontend application
`66f8e0062c3d0b3426a389f8ddd9ffa41ea10a6b`. Playwright 1.62.1 exercised Chromium
151.0.7922.34, Firefox 153.0 and WebKit 26.5 against an isolated optimized stack. The final
representative run records `77/77` broad assertions plus `13/13` physical-Item PhotoViewer
assertions, `23` ARIA snapshots, `23` target samples and `29` inspected originals. A personal photo
was uploaded through the real `/items/:id` UI, Garage and worker; Chromium/WebKit focus-in, Escape
and visible-Close restoration then passed against that private derivative. This closes `AUD9-015`
only for automation, not physical Safari/iPhone.

The closeout corrected four bounded semantic patterns: Community post action grouping, Catalogue
candidate grouping, Collections view grouping and the Admin invitations empty table. Final sampled
Axe has zero violations and no unresolved invalid ARIA/table pattern. Its `575` Chromium contrast
incomplete nodes remain raw tool output, grouped into gradient, decorative glyph, obscured and
background-image causes; six text roles measured at both gradient endpoints pass at a minimum
`4.59:1`, and zero material text/control contrast pattern remains unresolved.

The documented 200% equivalent reflow matrix passes `14/14` routes; keyboard, Light/Dark/System,
reduced-motion, long RU/EN and capability presentation remain coherent. `OWNER-UX-020` is therefore
recorded as **presentation/accessibility slice CLOSED; independent transactional sections
intentionally preserved.** The final application keeps the accepted `692.57 kB` raw initial bundle
(`162.00 kB` estimated transfer), unchanged 4/8 kB budgets and sole/current Alembic head
`20261031_0071`.

Actual VoiceOver/NVDA interaction, physical Safari/iPhone, native-device runtime and production/
release acceptance remain explicitly outside R6E and belong to R8. R6 is a candidate for cumulative
independent acceptance, not independently accepted by this local report.

### R6E.1 corrective overlay (2026-11-01)

R6E.1 recorded local `PASS` at tested frontend application
`0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`; later independent review marked the package
`NEEDS FIX`. It corrected the shell Menu cascade without `!important`, added a 24 px minimum to
Collection-title targets and used the themed success token for the Firefox dark Owner Admin state.
Those successful application results remain historical evidence, but they do not establish the
current acceptance state. There was no backend, schema, role, privacy or product-state change.

The final Menu evidence is engine-specific: Chromium `44/44`, Firefox `22/22`, WebKit `22/22`,
with 32 Light/Dark normal/hover/focus/open captures and minimum contrast `9.6002:1`. The 14-scan Axe
matrix has zero violations; all `240/240` incomplete nodes are deterministically mapped with zero
unresolved. The target classifier retains all 625 raw targets and distinguishes standalone anchors,
inline text links, checkbox/label and spacing exceptions.

The historical 625-target inventory and `171/171` reflow result were later superseded as current
evidence by the corrected R6E.2/R6E.3 methodology below. They remain historical records, not the
current target/reflow authority. All equivalent-geometry evidence is strictly at 720×450 CSS and
DPR 2; it is not actual browser or text zoom. Actual zoom, VoiceOver/NVDA, physical Safari/iPhone,
physical touch and native-device acceptance remain open/deferred. R7A remains unauthorized.

### R6E.2 application correction and package disposition (2026-11-01)

R6E.2 corrected the inherited 720×450 Messages defect at frontend application
`38f0cf375333045a8d97cb54d44546ca22a42671`. Independent review accepted that bounded application
correction as `PASS` and marked the evidence package `PARTIAL`. Red Report geometry was
42.28×19.34 px with its centre intercepted by the textarea; green geometry is 47.06×24 px with
182 px usable history, no composer overlap, and successful pointer/Enter activation.

The corrected circle-versus-effective-rectangle target algorithm passes `9/9`; the named 14-route
reflow matrix passes `194/194`. The retained R6E.2 Menu result remains `136/136`, Axe remains 14
zero-violation scans, and the successful Angular/privacy/i18n/schema conclusions remain unchanged.
The R6E.2 package did not establish a complete chronological command ledger or resolve the retained
PhotoViewer focus uncertainty to the independent-review standard, so cumulative R6 acceptance was
not granted.

### R6E.3 authority, ledger and focus closeout (2026-11-01)

R6E.3 keeps the tested application unchanged at
`38f0cf375333045a8d97cb54d44546ca22a42671` and changes only documentation plus ignored evidence/
harness material. Its command ledger imports all four retained R6E.2 PhotoViewer executions from
the original Codex command records—including the first focus timeout and intervening login `401`—
and records every retained R6E.3 setup, failure, rerun, gate and cleanup with exact checkout,
environment, isolated resource identities, timestamps, exit codes, logs and artifacts.

Three consecutive fresh-media PhotoViewer journeys each pass `45/45`: real UI upload intent,
Garage bytes, finalize, worker/derivative, Chromium/WebKit Escape and visible-Close exact-opener
focus restoration, guest `401`, other-user `404`, and exact graph/object cleanup. Five focus traces
per run retain opener identity/connection, pre-open and post-close active elements, bounded polling,
dialog-detach and restoration timestamps. The original R6E.2 timeout remains a retained,
non-reproduced observation; no application root cause was established and it is not relabelled as a
product correction.

The corrected Menu harness measures genuinely distinct non-current normal, pointer-hover and
focus-visible states. Its added state-validity assertions produce R6E.3 totals of Chromium `80/80`,
Firefox `40/40`, WebKit `40/40` (`160/160`) while preserving the historical R6E.2 `136/136`
conclusion. WebKit programmatic focus remains explicitly separate from real sequential Tab reach.

Axe again records 14 scans and zero violations. All `240/240` incomplete nodes are evidence-backed:
175 pass, 65 not applicable, zero unresolved, with `171/171` owning controls named. No generic
`aria-hidden`/no-owner escape remains; the history-preview diamonds have an explicit source/rendered
decorative-redundant disposition. The corrected target inventory contains 895 records: 559 eligible
for target-size evaluation, 336 excluded, 91 current-viewport centre hits, 468 eligible but
offscreen/not centre-hit, 452 direct-size, 105 spacing and 2 inline decisions, with zero failures.
Eligibility is not claimed as current pointer actionability.

The named 14-route run remains `194/194` and strictly **200%-equivalent geometry**. Actual browser/
text zoom, VoiceOver/NVDA, physical Safari/iPhone/touch, native-device runtime, production,
deployment and release-candidate acceptance remain `NOT TESTED`. Cumulative R6 independent
acceptance remains pending. R7A, R7B and R8 remain unauthorized.

## 9. R7 and R8 boundary

R6 does not implement, run or authorize the R7 factory. It leaves Catalogue review surfaces able
to present future candidates/recommendations inside the existing Owner-authorized media system.

R8 is independent accumulated-candidate acceptance in two explicit stages:

1. **Renovation requirements traceability** — every approved requirement/backlog disposition is
   mapped to exact source, tests, evidence and residual risk.
2. **Whole-product end-to-end/UX/UI acceptance** — exact candidate digests, roles/accounts,
   migrations, backup/rollback, browsers/devices, storage/email/worker, accessibility and
   production-deployment gates are exercised under separate authorization.

R6 screenshots do not prove full functionality, migration/deployment safety, production state,
physical devices, mail/storage/worker behavior, backup/rollback or the final release SHA.

## 10. Owner decisions

The R6B authorization subsequently accepted the detailed PRD-12 information architecture: six
product-information destinations in public/workspace footers, four in local/native, and legal
information outside authenticated work navigation. That decision applies from R6B onward and is
not retroactive evidence that the exact layout was approved before R6B. Exact spacing, tokens,
component extraction and responsive engineering remain implementation decisions.

Any proposal for a new About/Help route, changed privacy/publication behavior, merged domain state,
new social policy or backend route semantics would be outside this contract and require separate
justification. R6A recommends none of them.
