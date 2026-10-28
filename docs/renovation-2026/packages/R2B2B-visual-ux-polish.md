# R2B.2B Polish — Guided Owner Workspace Visual UX

**Status:** `PASS` at repository/package level

**Authorized:** 2026-10-28

**Exact base:** R2B.2B `780bdf445f2990aa958abbecc2b86a4a29d27faf`

**Implementation commit:** `8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`

**Branch:** `codex/renovation-r2b2b-polish`

## Objective and boundary

Correct the visual-audit defects in the already functional R2B.2B exact-item workspace without
changing ADR-R1-001, ADR-R2-001, ADR-R2-002, migration `20261027_0062`, backend authorization,
public DTOs or publication semantics.

This package changes presentation, state-derived copy, candidate navigation and focused UI/E2E
coverage only. It does not implement Quick Publish, R2C, a factory operation or any automatic
mutation. The separately approved future Quick Publish contract is recorded in
[ADR-R2-003](../adr/ADR-R2-003-owner-quick-publish.md) for a proposed R2B.2C package.

## Implemented polish

### Candidate-first visual hierarchy

- When no public image exists and a candidate does, the candidate is the primary image; the empty
  public placeholder no longer consumes the first screen.
- When a public image and staged replacement both exist, they appear together as **Currently
  public** and **Prepared replacement**.
- Approval, selection and suitability actions remain adjacent to an inspectable candidate.
- The existing accessible `PhotoViewer` enlarges public/candidate images and preserves Escape,
  keyboard navigation and focus restoration.

### Mobile hierarchy and completion

- Existing-item mobile order is title/readiness → current action/result → image → candidates →
  technical detail → collapsed fact editor. New-item creation keeps the open editor first.
- Five independent technical states live in a disclosure on 320/390 px and remain a compact
  horizontal summary on desktop. Active blockers and legal confirmations stay visible.
- Completed state says **Image published**, makes **Add replacement** secondary and presents that
  path once. It no longer labels a completed result as a required “next step”.
- Reviewer receives one neutral read-only explanation and no Owner mutation controls.

### Candidates and truthful state

- The count reads **Images: N**; explicit previous/next controls and scroll snapping make later
  candidates discoverable on narrow screens.
- Explicit candidate choice is stored in `?candidate=` and survives refresh/direct navigation.
- Existing canonical media with factory lineage resumes from its real selected media instead of
  requiring another manual upload. Raw factory attempts remain disabled history and no factory job
  is started.
- Empty, uploading, processing, pending review, approved, staged replacement and published states
  have distinct copy. The canonical-name note has deliberate label/body spacing.
- Primary labels are shortened to **Model editor**, **Model images**, **Visible in Catalogue** and
  **Image options** in EN/RU.

## Before/after acceptance

| Audit defect                   | Before                                                            | Polish result                                                                           |
| ------------------------------ | ----------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| Candidate without public image | Large empty public placeholder precedes real candidate            | Candidate is the main image; test asserts no public stage and a visible candidate stage |
| Mobile action discovery        | Five-state diagnostics and fact editor precede the task           | Current CTA/result is first after header/notice; technical summary is collapsed         |
| Published CTA                  | “Next step” framing and two equivalent replacement actions        | Calm completed result and exactly one secondary **Add replacement**                     |
| Reviewer                       | Repeated warnings and incomplete-task tone                        | One neutral read-only card; zero Owner-only mutation controls                           |
| Candidate list                 | Bare count, weak second-item affordance                           | **Images: N**, arrows, snap/keyboard strip and persisted explicit choice                |
| Empty/copy state               | “Under review” could appear without a candidate; technical labels | Truthful lifecycle copy and short task-oriented labels                                  |

Fresh 320/390 viewport captures show creation, upload, pending review, selection, suitability,
publication and staged replacement. In the 320 px selection capture the CTA begins in the first
viewport immediately after the task explanation; no diagnostic or fact-editor block separates it
from the header. No tested viewport has horizontal overflow.

## Security and publication preservation

No backend, route guard, endpoint, schema, public DTO or role code changed. The real acceptance
continues to prove:

- Owner-only approval, selection, suitability and per-item publication;
- Reviewer direct approval/publication requests return `403`;
- stale readiness returns conflict and is never silently retried;
- the old public image remains during replacement staging;
- success requires the real public item DTO and loaded derivative;
- no factory request is made and synthetic fixture data is cleaned.

Guest, Ordinary User and personal `CollectionItem` privacy boundaries are unchanged.

## Localization audit

The prior R2B.2B `messages.ru.xlf` change from design commit `e23b8096` to implementation commit
`1a188dff` was audited semantically, not by line count alone:

- line diff: `+28,505 / -2,892`;
- translation units: `2,882 → 3,006` (`149` added, `25` removed);
- only eight common RU targets changed, all intentional media-form labels:
  `catalogueMediaSourceUrl`, `catalogueMediaEvidenceNote`, `catalogueMediaCaption`,
  `catalogueMediaAttributionRequired`, `catalogueMediaPublicAttribution`,
  `catalogueMediaRightsConfirmation`, `catalogueMediaContentKind` and
  `catalogueMediaGranularity`.

The unusually large previous diff was primarily extraction/location/source synchronization and XML
format expansion, not a mass rewrite of existing Russian translations. Polish adds only its new or
changed units and preserves IDs. Current parity is 3,025 EN / 3,025 RU.

## Verification

- focused workspace + `PhotoViewer`: `PASS` — 2 files / 19 tests;
- full Angular suite: `PASS` — 90 files / 507 tests;
- Prettier and Angular lint: `PASS`;
- i18n parity: `PASS` — 3,025 / 3,025;
- localized development build: `PASS`;
- real isolated PostgreSQL/Garage/worker/API/browser gate: `PASS` — 3/3 in 24.2 s;
- Axe serious/critical, focus/Escape/keyboard and 320/390 overflow assertions: `PASS`;
- original-resolution visual inspection of EN/RU, Light/Dark, desktop/tablet/390/320 captures:
  `PASS`.

The factory-lineage case is deliberately scoped: it projects an `attempt_id` into the protected
illustration response for the real isolated published item to exercise the UI continuation
contract. It starts no factory job and does not claim end-to-end factory execution.

## Evidence and stop boundary

Privacy-safe synthetic evidence is ignored by Git under
`artifacts/renovation-2026/R2B2B-POLISH-20261028-01/browser/real/`. The run report records the
reviewed captures and SHA-256 hashes.

OPS-01 remains active. No production access, merge to main, deployment, production migration,
real-media mutation, factory execution, R2C, R2D, R3 or R7 occurred. R2B.2B Polish stops here.
