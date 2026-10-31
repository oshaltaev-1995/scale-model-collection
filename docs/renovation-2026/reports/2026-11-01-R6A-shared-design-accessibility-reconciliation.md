# R6A Shared Design & Accessibility Reconciliation — run report

**Run date:** 2026-10-31–2026-11-01 (Europe/Helsinki)

**Verdict:** local `PASS` for the authorized discovery/current-state visual audit/design-contract
package; independent R6A acceptance pending

**Branch/base:** `codex/renovation-r6a` from accepted
`36bbf17834489b68d2270ee81c961235d5fb6ade`

**Audited application SHA:** `36bbf17834489b68d2270ee81c961235d5fb6ade`

**Schema:** no migration or model change; isolated PostgreSQL sole/current Alembic head
`20261031_0071`, drift check clean

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R6A inventories the current product, reconciles the active design sources and converts open visual
and accessibility evidence into an enforceable contract and four bounded implementation slices.
It changes documentation only.

Deliverables:

- [R6 design/accessibility contract](../design/R6-shared-design-accessibility-contract.md);
- [R6A package](../packages/R6A-shared-design-accessibility-reconciliation.md);
- updated [Status](../STATUS.md), [Roadmap](../ROADMAP.md), [Backlog](../BACKLOG.md) and
  [Decisions](../DECISIONS.md);
- authority note in [Collector Cabinet visual system](../../COLLECTOR_CABINET_VISUAL_SYSTEM.md).

No frontend/backend application, SCSS, template, translation, test, dependency, infrastructure,
schema or migration file changed.

## Accepted entry state

Independent review accepts R5E and cumulative functional R5 at the exact starting SHA. It verified
the remote/final lineage, evidence ZIP and manifest, raw logs and all four original captures, but
did not independently rerun the full stack. R6A therefore inherits, rather than reclaims:

- Saved red `2 failed / 16 passed`;
- focused Angular `83/83`, Saved `18/18`, full Angular `751/751`;
- affected backend `50/50`;
- R5E browser `4/4`, strengthened R5D carry-over browser `4/4`;
- RU/EN `3774/3774`, optimized web/native builds;
- sole/current `20261031_0071`, no drift.

Historical R5 `NEEDS FIX` reports remain unchanged.

## Current design authority

The current authority is the combination of product/security/domain contracts, Owner-approved
PRD-18, the OMA VERSTAS theme/identity and the new R6 contract. The useful Collector Cabinet
principles remain — museum warmth, archival precision, restrained accents, media first — but its
old product name, route list, branding and fixed compositions are historical.

No new Owner decision is required for R6B. PRD-09–12/14 plus PRD-18 already authorize the product
direction once an implementation package is separately approved.

## Source and runtime findings

### Strengths

- 32/32 requested screens rendered with the requested locale/theme.
- No current capture had document-level horizontal overflow, a broken image or navigation error.
- Public, collector and admin surfaces share a recognizable OMA VERSTAS palette and wordmark.
- Media was not theme-inverted; Catalogue/private-source and required-credit presentation stayed
  truthful.
- Photo-first item presentation, progressive specialist disclosure and neutral unavailable states
  survived integration.

### Material gaps

1. **Contrast:** Axe reports one serious current failure on dark physical Item **Edit**
   (`button.primary`), reproducing the inherited `R2-UI-002` concern.
2. **Target size:** 30/32 screens contain at least one measured target below 44 px; the raw sample
   contains 482 such occurrences, 121 below 24 px. Inline links are not automatically defects;
   standalone touch/icon controls require R6 triage.
3. **Semantics:** Item renders an `h1` followed by Share-link `h3` before its `h2` sections.
4. **Proportions:** Saved no-image cards reserve an oversized blank panel. Community/Followers and
   media audit/History/workspace states are vertically expensive at 320/390.
5. **Desktop use:** Analytics remains left-biased/stacked at 1440, and its collapsed-panel gap risk
   is still open.
6. **Shell drift:** public/workspace/local footer and legal/product-link rules differ; Apps remains
   native-first. Support styling references undefined `--ov-rust-300/400/500` variables.
7. **Maintenance:** two token vocabularies, route fallbacks, 166 literal color-function locations,
   128 page TS/HTML/SCSS files and about 375.7 kB component SCSS require bounded consolidation.
8. **Specialist density:** the guided Owner path is good, but media History/Attention and admin
   labels/statuses/filters still surface too much at once.
9. **Content:** public-profile `overflow-wrap:anywhere` can split a human name; broad RU plural and
   populated notification typography matrices remain unproved.

No functional blocker was established. Expected unauthenticated `/auth/me` 401 probes and an
absent Quick Publish intent 404 did not break the settled pages. Request aborts recorded after
settled capture came from page close/focus-order traversal and are not claimed as successful
business requests.

## Screenshot inventory

Evidence root:

`artifacts/renovation-2026/R6A-20261031-01/browser/current/`

| File                                 | Surface/state                           | Locale/theme/viewport |
| ------------------------------------ | --------------------------------------- | --------------------- |
| `01-login-en-light-1440.png`         | Login/current public first impression   | EN/Light/1440         |
| `02-register-ru-dark-390.png`        | Register with invitation/legal controls | RU/Dark/390           |
| `03-catalogue-en-light-1440.png`     | Public Catalogue/filter surface         | EN/Light/1440         |
| `04-catalogue-item-ru-dark-390.png`  | Public Catalogue detail                 | RU/Dark/390           |
| `05-apps-en-light-768.png`           | Apps native-first ordering              | EN/Light/768          |
| `06-support-ru-dark-320.png`         | Support illustrated hero                | RU/Dark/320           |
| `07-contacts-en-dark-390.png`        | Contacts/privacy, channels unavailable  | EN/Dark/390           |
| `08-not-found-ru-light-320.png`      | 404 recovery                            | RU/Light/320          |
| `09-home-en-light-1440.png`          | Populated Home                          | EN/Light/1440         |
| `10-collections-en-light-1440.png`   | Populated collection gallery            | EN/Light/1440         |
| `11-collections-ru-dark-390.png`     | Collection Navigator/actions            | RU/Dark/390           |
| `12-item-en-dark-768.png`            | Catalogue-fallback physical Item        | EN/Dark/768           |
| `13-item-credit-ru-light-320.png`    | Explicit required-credit Item exception | RU/Light/320          |
| `14-wishlist-en-light-390.png`       | Empty active Wishlist                   | EN/Light/390          |
| `15-analytics-en-light-1440.png`     | Populated Analytics/wide layout         | EN/Light/1440         |
| `16-transfers-ru-dark-390.png`       | Import/export form                      | RU/Dark/390           |
| `17-account-en-dark-768.png`         | Account/Appearance/cards                | EN/Dark/768           |
| `18-privacy-ru-light-320.png`        | Privacy/sharing/no-profile state        | RU/Light/320          |
| `19-community-en-light-1440.png`     | Community compose/feed                  | EN/Light/1440         |
| `20-community-ru-dark-390.png`       | Community mobile compose                | RU/Dark/390           |
| `21-profile-en-light-768.png`        | Public profile/posts/actions            | EN/Light/768          |
| `22-followers-ru-dark-320.png`       | Private Followers card/action           | RU/Dark/320           |
| `23-saved-en-light-768.png`          | Saved Posts/no public image             | EN/Light/768          |
| `24-messages-ru-dark-390.png`        | Empty Messages                          | RU/Dark/390           |
| `25-notifications-en-light-320.png`  | Empty Notifications                     | EN/Light/320          |
| `26-collectors-ru-dark-768.png`      | Collector directory/no results          | RU/Dark/768           |
| `27-manage-en-light-1440.png`        | Catalogue records/create form           | EN/Light/1440         |
| `28-media-attention-ru-dark-768.png` | Media attention card/filters            | RU/Dark/768           |
| `29-media-history-en-light-390.png`  | Media History mobile filters/event      | EN/Light/390          |
| `30-workspace-ru-dark-320.png`       | Owner item workspace/no image           | RU/Dark/320           |
| `31-admin-en-light-1440.png`         | Owner administration                    | EN/Light/1440         |
| `32-local-ru-dark-390.png`           | On-device collection first-use/storage  | RU/Dark/390           |

Distribution: EN `17`, RU `15`; Light `17`, Dark `15`; 1440 `8`, 768 `7`, 390 `10`, 320 `7`.
Original dimensions and SHA-256 values are in `metadata/screenshot-dimensions.txt` and
`metadata/screenshot-sha256.txt`. Four contact sheets were used only to scan composition; every
original was then inspected at source resolution.

The bounded set uses representative states rather than a decorative Cartesian matrix. Recovery/
verification, onboarding, discussion, logos, duplicates and moderation are source-inventoried and
covered by accepted prior evidence or assigned targeted R6 slice checks; they are not falsely
claimed as fresh R6A screenshots.

## Accessibility and browser evidence

| Check                                    | Result                                                                                        |
| ---------------------------------------- | --------------------------------------------------------------------------------------------- |
| landmark/heading/geometry sample         | 32 states; no document-level horizontal overflow                                              |
| broken media/navigation errors           | `0/32` and `0/32`                                                                             |
| requested theme/locale                   | `32/32` matched                                                                               |
| Axe representative sample                | 16 states; 1 serious contrast violation; 28 incomplete/manual-review results                  |
| heading outline                          | 2 Item captures show the same `h1`→`h3` skip                                                  |
| focus-order sample                       | named links/forms/buttons captured; desktop skip link reached; not a full keyboard acceptance |
| Chromium                                 | available; representative item no overflow/broken media                                       |
| Firefox                                  | `NOT TESTED`; Playwright executable absent                                                    |
| WebKit                                   | `NOT TESTED`; Playwright executable absent                                                    |
| physical Safari/iOS/native/screen reader | `NOT TESTED`; assigned to R8/device acceptance                                                |

The 28 Axe incomplete entries are 12 color-contrast, 9 `aria-valid-attr-value` and 7
`aria-prohibited-attr` manual/instrumentation-review results. They are neither reported as passes
nor automatically treated as product failures.

## Executed commands and results

| Area                        | Result                                                                                       |
| --------------------------- | -------------------------------------------------------------------------------------------- |
| Git preflight               | exact base, ancestry, upstream/remote equality and clean worktree verified before branch     |
| route/source map            | `52/52` declared route paths represented in the current surface inventory                    |
| isolated runtime            | PostgreSQL, Garage, FastAPI, worker, Mailpit and accepted optimized localized Angular output |
| audit harness               | exit `0`; 32 current viewport captures and JSON evidence                                     |
| R2D.2D fixture verify       | exit `0`                                                                                     |
| R3B fixture verify          | exit `0`; 2 Catalogue publications, no private media fixture rows                            |
| Alembic heads/current/check | all exit `0`; sole/current `20261031_0071`; no new operations                                |
| R5E cleanup                 | exit `0`; posts `0`, saved posts `0`, 26 targets                                             |
| R5D cleanup                 | exit `0`; users/follows/conversations/Catalogue items all `0`, 6 target users                |
| R2D.2D cleanup              | exit `0`; exact rows/objects removed                                                         |
| R3B cleanup                 | exit `0`; private media rows `0`, 6/6 object deletes complete                                |
| stack removal               | exit `0`; no `oma-r6a` containers, volumes, network or frontend listener remain              |

One non-gate R5D journey-specific `verify` was invoked and returned its expected precondition
mismatch: the static R6A audit did not perform R5D's restrictive-policy mutation journey. It was
not used as R6A acceptance evidence; its exact fixture cleanup subsequently passed. This does not
contradict the inherited accepted R5D/R5E journey evidence.

## Evidence layout

`artifacts/renovation-2026/R6A-20261031-01/` contains:

- `browser/current/` — 32 originals;
- `accessibility/axe-current.json` and `cross-browser-current.json`;
- `metadata/current-runtime-audit.json`, `runtime-summary.json`, dimensions and screenshot hashes;
- `source-audit/` — route declarations, page/shell inventory, literal-color locations and tracked
  diff boundary;
- `harness/r6a-current-audit.mjs` — exact local audit harness;
- `logs/` — local audit run logs.

This ignored evidence is bounded to current-checkpoint inspection. No large historical evidence ZIP
was copied or repackaged.

## Recommended next package

After independent R6A acceptance and separate authorization, start **R6B — Global Shell,
Navigation & Product Information**. It owns shell/footer IA, Apps web-first, semantic theme and
Support controls, shared shell contrast and public/auth/product-info status geometry. It must not
change authentication, capabilities, legal meaning, PWA behavior or local/server storage
boundaries.

R6C then addresses collector core/Analytics, R6D admin/social presentation and R6E cross-surface
accessibility/responsive closeout. The exact surfaces, preservation boundaries, tests, screenshots,
CSS-budget risks and expected backend boundary are in the design contract.

## Validation still to complete after documentation settles

- Markdown formatting and local-link validation;
- exact docs-only diff and migration/dependency/application-source identity;
- documentation commit and normal push;
- local/upstream/remote equality, divergence `0/0` and clean worktree.

The final documentation SHA is reported in the handoff because a commit cannot contain its own
hash.

## Limitations and stop

- Runtime screenshots are isolated synthetic current-checkpoint evidence, not production evidence.
- The audit set is representative, not every route × state × locale × theme × viewport.
- Automated target and Axe results require human/state-specific interpretation.
- Firefox/WebKit and physical-device evidence are absent.
- No separate final R8 acceptance-plan file existed at the audited checkpoint; R6A records the
  required two-stage traceability then whole-product E2E/UX/UI approach in the design contract and
  Roadmap without pretending to be the future candidate-specific plan.
- No backend/Angular full suite or optimized build was rerun because application source did not
  change; accepted R5E evidence is inherited explicitly.
- R6A implements no correction and independently accepts no later slice.

Production remains unchanged, `NOT TESTED` and `NOT DEPLOYED`. No PR, merge, deployment,
R6B/R6C/R6D/R6E, R7 or R8 action occurred. Stop after the documentation-only push.
