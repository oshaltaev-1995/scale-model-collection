# R6D — Catalogue Administration & Social Presentation run report

**Run date:** 2026-11-01 (Europe/Helsinki)

**Result:** local `PASS`; independent acceptance pending

**Branch:** `codex/renovation-r6d`

**Accepted base:** `253ec4fc2e742b8968edeb98d1690109b5e08730`

**Tested application:** `93c5ad77e28d30f746d7428adea7bed440906306`

**Application commits:**

- `a970cd8fd384d802a4f55a01da7663366e8461fc` — Catalogue admin and social presentation;
- `93c5ad77e28d30f746d7428adea7bed440906306` — visual-review contrast and media fallback fixes.

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Outcome

The existing social and Catalogue-administration routes now use one restrained OMA VERSTAS
hierarchy without changing accepted product policy. Current/published media has a calm, redundant
success treatment; mobile Attention/History and audit filters put the current task first;
technical evidence stays available under disclosure; Owner actions and Reviewer read-only
inspection remain distinct.

Social surfaces use natural human-name wrapping, compact Following/Followers rows, a content-first
Community composer, compact Saved no-image rows, actor-first Notifications and tested EN/RU count
forms. Messages, Discussion, Logos, Duplicates and public Collection/Item context were verified in
their populated or bounded states and did not require policy or persistence changes.

Real-browser review found two additional bounded defects and the tested application includes both
corrections: the Owner Admin eyebrow now uses the accessible semantic accent, and failed item-
workspace public/candidate images fall back to readable placeholders. No broken-image icon or
false image-verification state remains in the accepted synthetic capture.

## Finding → correction → regression map

| Finding         | Correction                                                                                                  | Direct evidence                                                    | Disposition                                                                         |
| --------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| `R2-UI-001`     | shared text + check + calm current surface for exact current/published media                                | focused media tests; screenshots 14/19; Light/Dark contrast set    | `CLOSED` locally                                                                    |
| `R2-UI-003`     | narrow task-first audit/workspace hierarchy, compact filters/cards, evidence disclosure                     | screenshots 13/15/16/17/19 at 768/390; no overflow                 | `CLOSED` locally for R6D admin inventory; complete cross-browser/reflow remains R6E |
| `AUD9-011`      | natural word-boundary display-name wrapping; emergency wrapping only on identifiers                         | long EN/RU names in screenshots 01–04/10 and component regressions | `CLOSED` locally                                                                    |
| `AUD9-019`      | IDs/fingerprints stay out of the ordinary task headline and remain in technical disclosures                 | workspace/media History/Admin DOM and screenshots 12–20            | `CLOSED` locally for current R6D inventory                                          |
| `AUD9-020`      | retain independent relationship/processing/selection/suitability/publication wording                        | media tests plus Images/Attention/History captures                 | `CLOSED` locally for current R6D inventory                                          |
| `AUD9-021`      | predictable status/label/value/filter geometry across current admin surfaces                                | screenshots 12–20, Owner/Reviewer roles                            | `CLOSED` locally for current R6D inventory                                          |
| `OWNER-SOC-003` | compact text-first Saved rows and calmer social framing                                                     | screenshots 05–10; Saved/Community regressions                     | `CLOSED` locally                                                                    |
| `OWNER-SOC-004` | wrapped compact action groups while preserving distinct Follow/Remove/Message/Post actions                  | screenshots 02–06/09 and keyboard assertions                       | `CLOSED` locally for presentation                                                   |
| `OWNER-UX-022`  | localized count helpers for affected follower/profile/item/collection/saved/post/comment/result/image nouns | matrix `0/1/2/5/11/21/22/25`; RU/EN parity                         | `CLOSED` for affected R6D counter inventory                                         |
| `OWNER-UX-023`  | localized actor-first Notification sentence, quieter redundant unread marker                                | screenshot 10, populated/read/unavailable unit and browser states  | `CLOSED` locally                                                                    |

`OWNER-UX-020` stays `PARTIAL`: R6D reduces specialist framing and preserves progressive
disclosure, but independent long workflows remain intentionally separate and final screen-reader/
200% reflow belongs to R6E. `AUD9-015`, physical Safari/iPhone, native-device and full browser
matrix are not closed by Chromium evidence.

## Executed evidence

### Frontend behavior and builds

- First behavior baseline: `12 failed / 59 passed` across five targeted files. A later expanded
  focused run exposed three more presentation expectations (`3 failed / 61 passed`) before the
  final corrections. These are retained as red evidence, not described as application regressions
  outside the package.
- Final focused: `143/143` across eight affected specs.
- Final full Angular: `778/778`, `102/102` files.
- Angular lint: pass.
- RU/EN parity: `3783/3783`.
- Changed-file formatting: pass for the scoped formatted set. Prettier still reports the two
  large templates already unformatted at the accepted base; both retain bounded diffs rather than
  a multi-thousand-line mechanical rewrite.
- Optimized localized web/native: pass at `692.57 kB` raw / `162.02 kB` estimated transfer. The
  accepted R6C baseline was `692.38/162.02 kB`, so the exact initial delta is `+0.19/+0.00 kB`.
- Existing warnings remain, including the unchanged 4/8 kB component budgets. Item workspace and
  Media Review remain exactly `8.00 kB`; Logos is `7.98 kB`.

### Backend and schema

Backend application source did not change. Ten bounded existing PostgreSQL contracts passed:
Catalogue Owner/Reviewer/Moderator role separation, exact media audit/public projection,
Followers privacy/removal, Directory block suppression, ordinary recipient-directed messaging,
exact Exchange context, Unified Saved neutrality, Notification recipient/read isolation and two
Community audience/block/erased-author cases.

Tests ran against the separate `smc_r6d_regression_test` database. Sole/current Alembic is
`20261031_0071`; `alembic check` reports no operations. Ruff/mypy are inherited from accepted R6C
because neither Python application nor fixture source changed.

### Real isolated browser and accessibility

The optimized localized Angular application used real isolated PostgreSQL, Garage, FastAPI and
worker services plus exact synthetic R2D2D/R3B/R5B/R5C/R5D/R5E fixtures.

- `53` browser assertions;
- `20` settled original screenshots;
- `16` Axe representative scans with zero violations;
- `18` incomplete rule occurrences / `306` indeterminate nodes (`290` composited/gradient contrast,
  `15` prohibited-ARIA and `1` table-header association);
- `8` explicit primary/status contrast state sets;
- EN/RU, Light/Dark and 1440/768/390/320 CSS px;
- no document-level horizontal overflow in captured states;
- no surviving broken `<img>` in captured states;
- Owner mutation and Reviewer read-only presentation both exercised;
- keyboard activation/focus assertions included.

The deliberately unavailable media fixture produces expected protected-media `404` requests, but
the final DOM and screenshot show a truthful placeholder and readable event/workspace content.
This is an exercised unavailable state, not a hidden failure.

Chromium is the only runtime browser. Firefox/WebKit were unavailable and were not installed only
to enlarge the evidence set. Axe cannot prove screen-reader behavior, full reflow, physical device
behavior or every composited/gradient contrast state. Every original and the eight changed
primary/current contrast sets were manually inspected; the remaining `306` indeterminate nodes are
retained explicitly for the broader R6E assistive/manual matrix rather than being called a pass.

## Cleanup and evidence

Exact cleanup passed in reverse dependency order:

- R5E: `26` exact targeted posts removed; journey posts/saves and storage residuals zero;
- R5D: `6` targeted users and all conversations/follows/Catalogue fixture rows removed;
- R5C: `19` targeted users and all profiles/Collections removed;
- R5B: `2` targeted users and all Items/Posts/saves removed;
- R3B: `6/6` exact storage object keys deleted and private media rows absent;
- R2D2D: exact rows and objects removed;
- separate regression database dropped;
- `oma-r6d` containers, test volumes and network removed;
- ports `18100`, `13900`, `11025`, `18025`, `55432`, `14300` verified absent.

Evidence directory:
`artifacts/renovation-2026/R6D-20261101-01/`

Archive:
`artifacts/renovation-2026/R6D-20261101-01.zip`

Archive SHA-256 is recorded outside the archive in
`artifacts/renovation-2026/R6D-20261101-01.zip.sha256` to avoid a circular payload hash.

## Stop boundary

R6D is a local implementation `PASS`, not independent acceptance and not a release candidate.
R6E, R7 and R8 were not started. There was no PR, merge, production access, migration, deployment
or real Catalogue/social mutation. Production remains unchanged and `NOT TESTED`.
