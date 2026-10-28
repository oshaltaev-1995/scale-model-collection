# R2B.2C UX Polish — Human-Friendly Quick Publish

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** R2B.2C `4ffa2a8170e3c109895278dcebc3658fd0fa7183`

**Implementation commit:** `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`

**Branch:** `codex/renovation-r2b2c-ux-polish`

## Objective and boundary

Present the completed ADR-R2-003 workflow as one calm image-editing task: choose an image, provide
the relevant source/rights facts, explicitly confirm the required permissions and either **Save and
publish** or **Save as candidate**. The attached Owner concept was used as a hierarchy and
spaciousness reference only; its checked demonstration box and explanatory footer were not copied.

This package changes Angular presentation, state-derived copy, localization and regression evidence
only. It does not change the durable intent, worker, BackgroundJob, role matrix, fingerprints,
idempotency, file processing, safe replacement, migration `20261028_0063`, public DTOs or
publication guarantees.

## Implemented human surface

- Image type and acquisition/rights basis begin unselected. No filename or file format infers
  photograph, own work or AI use.
- A photograph offers own photograph, licence, permission or public-domain choices. An illustration
  uses the existing `generated` backend basis, labelled **Generated or digitally prepared
  illustration**, with an explicit note that the choice does not claim AI use.
- Only fields needed by the selected basis remain on the primary surface. Optional caption and
  attribution live in a disclosure; required source, licence, permission, public-domain and
  illustration evidence remain visible when applicable.
- The preview and compact fields form one editor. **Save and publish** is the primary full-width
  action; **Save as candidate** is the adjacent secondary path and retains deferred semantics.
- Rights confirmation and, for a draft, model-card publication confirmation are separate compact
  legal rows. Neither is selected by default; candidate save does not depend on draft-publication
  permission.

## Contextual information contract

Optional explanations for image type, match scope, source basis, source evidence, rights and draft
publication are exposed through the existing `InfoDisclosure` component. Each `(i)` is a real
button with an accessible name, `aria-expanded`/`aria-controls`, click/touch and keyboard support,
outside-click dismissal, Escape dismissal and focus restoration. Popovers are viewport-clamped at
320/390 px and use existing Light/Dark tokens.

Legal confirmations, validation errors, active blockers and the consequence that **Save and
publish** makes the image public remain directly visible. A field label stays understandable
without opening help.

## Truthful lifecycle and completion

- Active transfer says **Uploading file**; only an abandoned `awaiting_upload` intent says **File
  transfer incomplete**.
- Normal durable execution says **Preparing image** or **Publishing image**, uses a compact spinner
  and has no primary manual-refresh button. After the polling limit, **Check status** is secondary.
- The large engineering placeholder and bytes/derivative/DTO/checkpoint vocabulary are absent from
  the main surface.
- Completion is one result: **Image published** / **It is already visible in the Catalogue**, with
  **View in Catalogue** and optional **Replace image**. Reload restores the backend result without a
  second success notice.
- During replacement, A stays visible while B transfers/processes and B cuts over only after the
  unchanged ADR-R2-003 path verifies publication.
- Stale, blocked, failed, verification-failed and interrupted-upload states keep their specific
  human reason and safe next action visible.

## Before/after acceptance

| Audit defect                  | Before                                                  | Polish result                                                  |
| ----------------------------- | ------------------------------------------------------- | -------------------------------------------------------------- |
| Implicit legal classification | Photograph + own work selected initially                | Type and basis both require explicit choice                    |
| Confirmation density          | Two large warning cards plus long technical explanation | Two compact legal rows plus contextual `(i)` help              |
| Editor hierarchy              | Administrative terminology and many fields at once      | Preview, relevant fields, one primary and one secondary action |
| Processing                    | Large under-review placeholder and primary refresh      | Compact durable status; no manual action during normal polling |
| Completion                    | Badge, banner, result and verification repeated         | One completed result and optional replacement                  |
| Dark 768                      | Available secondary controls looked disabled            | Direct dark semantic tokens plus computed-style regression     |
| Narrow help                   | Long text permanently occupies the form                 | Click/touch/keyboard disclosure, Escape and focus restoration  |

The legal predicates and domain operations are unchanged; only their presentation is reduced.

## Verification

- focused workspace/help suite: `PASS` — 26 tests;
- complete Angular suite: `PASS` — 90 files / 518 tests;
- Prettier and Angular lint: `PASS`;
- i18n parity: `PASS` — 3,091 EN / 3,091 RU;
- localized production build: `PASS` with pre-existing warning budgets only;
- real isolated PostgreSQL/Garage/worker/FastAPI/Angular/Playwright gate: `PASS` — 4/4;
- Axe serious/critical, keyboard/Escape/focus, computed Dark contrast and 320/390 overflow checks:
  `PASS`;
- original-resolution visual inspection across EN/RU, Light/Dark and 1440/768/390/320: `PASS`.

The fourth browser case is explicitly presentation-only for five terminal/recovery DTO states. It
intercepts the protected read response after loading the real isolated item and is stored under
`browser/simulated`; it is not claimed as worker/domain end-to-end evidence. Candidate deferral,
durable Quick Publish, public DTO/derivative, A→B replacement and role denial remain real-stack
cases.

## Evidence and stop boundary

The ignored evidence set and manifest live at
`artifacts/renovation-2026/R2B2C-UX-POLISH-20261028-01/`. It contains 17 real-stack captures and
five clearly separated simulated presentation captures, all synthetic and SHA-256 indexed.

OPS-01 remains active. No production access, deployment, merge to main, real-media mutation,
production migration, factory work, R2C, R2D, R3 or R7 occurred. The package stops here.
