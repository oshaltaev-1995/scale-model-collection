# OMA VERSTAS Renovation 2026

**Programme status:** cumulative R1–R6 repository/application work is independently accepted at
documentation SHA `64e208acbaf1091ae143f901251096dc058ca6cd`; R7A is independently accepted at
`4ce9b725dfaf8be7cfd553c61ee88466189d3344`. R7B, R7B.1 and R7B.2 were independently
`NEEDS FIX`; independent review also required R7B.4 after the useful R7B.3 correction. R7B.4 was
then independently accepted at `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`, and R7C at
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`, and R7D at
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. Corrected R7E/R7E.1 and R7F/R7F.1 are independently
accepted at `47846be...` and `d0f1a6d...`. R7G at final tested source `0f34f39...` and R7G.1 at
`c2520df...` were independently marked `NEEDS FIX`; R7G.2 evidence was retained but its
implementation was not independently accepted. R7G.3 corrected its bounded authority/storage
findings at `5effca2...` but was independently marked `NEEDS FIX` for a generic retention
collision. R7G.4 at final tested source `0285141...` and cumulative R7G are independently accepted
at `b394073...`. Historical R7H is `NEEDS FIX`; R7H.1 locally corrects its text-only/Owner-guided
evidence modes at `8848b10...`/Alembic `0077`. R7H.2 fixed the four operational-head consumers
locally but received independent `NEEDS FIX`; bounded R7H.3 now supplies strict complete schema
checks, actual isolated INFRA-2B restore and chronological A-before-B publication-continuity
evidence at tested source `659ccc7...`. Independent review accepted those correction groups but
required one final isolation correction; R7H.4 locally binds both test-only entry points to exact
package-owned Docker/Compose/restic/PostgreSQL destinations at tested source `13e10ea...`.
Independent review retained its real restore but found libpq-client and buildx selection overrides;
R7H.5 closes both locally at tested source `eaee99d...`. Owner records R7H.5 and corrected
cumulative R7H as independently accepted at exact checkpoint `f642764...`. R7I reconciled the whole
R7 contract at that frozen SHA and reported historical local `PASS`; independent review has now
accepted cumulative R7 at `f642764...` and the R7I closeout at `aaff1ec...`. RC-PREP freezes the
first accumulated Renovation candidate at `081f41e...`. R8 Phase A/R8A.2 and the corrected
R8B1.1/R8B2.1 materials are independently accepted on that unchanged candidate. R8B3 now closes
the repository route/action matrix and available browser/accessibility/zoom scope with local
`PARTIAL`; physical device, real assistive-technology and later technical/security gates remain
separate. No application code, schema or dependency was changed by these acceptance materials.
The wider programme remains `PARTIAL`.

This directory is the additive control plane for the 2026 renovation programme. It records what
was observed in the repository, the supplied owner evidence, the decisions that must be made, and
the gates for each implementation package. It does not supersede the repository's authoritative
domain and security documents by itself.

## Current position

- Working repository: `oshaltaev-1995/scale-model-collection`.
- Cumulative R6 independently accepted documentation checkpoint:
  `64e208acbaf1091ae143f901251096dc058ca6cd`.
- Unchanged cumulative R6 tested application:
  `38f0cf375333045a8d97cb54d44546ca22a42671`.
- Current materials branch: `codex/renovation-r8b3`, created from independently accepted R8B2.1
  materials `213317ce0c6c0c39622c4e17f8f365d5f4d96292`; frozen RC1 remains
  `081f41ea33e1694366652384b61279c0e219fff6`, accepted R7I base `aaff1ec...`, frozen R7
  checkpoint `f642764...` and tested R7H.5 application source `eaee99d...`.
- Owner decision: **R7 is included in the next accumulated release**. R7H.5 uses no live provider,
  research or production access and changes no migration/product application. Corrected cumulative
  R7H and cumulative R7/R7I are independently accepted. RC1 records the exact accumulated
  checkpoint and two-phase R8 plan. Phase A/R8A.2, R8B1.1 and R8B2.1 are independently accepted.
  Phase B is in progress: R8B3 is local `PARTIAL` with physical device, real screen-reader and
  text-only-enlargement evidence still pending independent execution/acceptance.
- Current repository migration head is unreleased `20261108_0077`, the sole additive successor to
  `20261103_0076`; no programme migration has been applied to production.
- R0 package commit: `b2a152d57c55a2ee0af258193c7f6f762b748a28`.
- R1A package commit: `685582b7e990b99c372544a2880cc940e3d1014b`.
- R1B package commit: `2808de25cbc36c935b5b97de1d28c7324bce69ef`.
- R1C package commit: `9d91ef5c68221ddd917fdc848914ed2368d672fb`.
- R1D package commit: `428cda5dcd8da03759fa3ec8e95c85ae76981d37`.
- R2A package commit: `c5598b8b06297ea28855534eef9887ff67fe43f2`.
- R2B.1 package commit: `2cd08c83147eda7646a4cf29b533a094df52b5f8`.
- R2B.2A implementation commit: `d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`.
- R2B.2A migration/real-browser verification commit:
  `cff87f319414bc00f21d1abf90d7975e8aad42ed`.
- R2B.2B design contract commit: `e23b8096d609321191c81c8e7f61e97d76b21f74`.
- R2B.2B guided workspace implementation commit:
  `1a188dff775335574adea54834740a1e38a71640`.
- R2B.2B Polish implementation commit: `8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`.
- R2B.2C durable backend implementation commit:
  `a83e21f68e224bcf3671c383a98f6f41d78ae4c8`.
- R2B.2C guided workspace implementation commit:
  `958ae32b28de0ca4b847aa1105eb9de21c2c33ad`.
- R2B.2C Human-Friendly UX Polish implementation commit:
  `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`.
- R2C.1 queue/preview implementation commit: `3fa485dfcd62fc06c7b53057a124ddc2faaa2c0a`.
- R2C.2 durable batch backend/migration commit: `da443c2`.
- R2C.2 selective publication UI/acceptance commit: `435329d`.
- R2D.2B exact logo backend/migration commit:
  `6195f9c0c8dcaa19af3d1ce38016982bafc16660`.
- R2D.2B Owner UI/E2E commit: `73e807ded3a08049fcb1427b6c0be6c801d58eba`.
- R2D.2B complete implementation/test source commit:
  `47d1c3f3d765f9eb1ca3a07511299faa60ad7884`.
- Recorded production release and locally inspected matching application tree:
  `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; the current production SHA was not
  verified by R1D.
- The earlier R2D.2B checkpoint had migration head `20261028_0065`; the current cumulative
  pre-R7B repository head was `20261031_0071`; current sole head is amended unreleased
  `20261108_0077`. No programme migration has been applied to production.
- R1A publication-consent correction: work-branch package `PASS`; not merged or deployed.
- R1B Guest Catalogue continuity: work-branch package `PASS`; not merged or deployed.
- R1C Owner-Admin-Only Catalogue Governance: work-branch package `PASS`; not merged or deployed.
- R1D Essential Navigation & Social Reliability: work-branch package `PASS`; not merged or
  deployed.
- R2A Catalogue Administration Workspace Foundation: work-branch package `PASS`; not merged or
  deployed.
- R2B.1 Catalogue Media Publication Contract & Safety: work-branch package `PASS`; not merged or
  deployed.
- R2B.2A Independent Item Publication: work-branch package `PASS` on
  `codex/renovation-r2b2`; not merged or deployed.
- R2B.2B Guided Owner Catalogue Workspace: work-branch package `PASS` on
  `codex/renovation-r2b2b`; combined R2B.2 is `PASS`; not merged or deployed.
- R2B.2B Visual UX Polish: work-branch package `PASS` on
  `codex/renovation-r2b2b-polish`; not merged or deployed.
- R2B.2C Owner Quick Publish: work-branch package `PASS` on
  `codex/renovation-r2b2c`; not merged or deployed.
- R2B.2C Human-Friendly UX Polish: work-branch package `PASS` on
  `codex/renovation-r2b2c-ux-polish`; not merged or deployed.
- R2C.1 Catalogue Media Review Queue & Batch Preview: work-branch package `PASS` on
  `codex/renovation-r2c1`; not merged or deployed.
- R2C.2 Selective Owner Batch Publication: work-branch package `PASS` on
  `codex/renovation-r2c2`; not merged or deployed.
- R2D.1 Duplicate Merge Safety & Owner-Friendly Review: work-branch package `PASS` on
  `codex/renovation-r2d1`; not merged or deployed.
- R2D.2A Catalogue Administration Contracts & Release Build Hygiene: work-branch package `PASS` on
  `codex/renovation-r2d2a`; not merged or deployed.
- R2D.2B Logos Administration UX & Reliability: work-branch package `PASS` on
  `codex/renovation-r2d2b`; not merged or deployed.
- Production Freeze is active: local packages, tests, documentation, commits, and branch pushes
  continue, while the next accumulated release gate and any deployment require separate approval.
- ADR-R2-001's layered basis is retained, ADR-R2-002's per-item foundation is implemented, and the
  polished one-item Owner workspace consumes it. ADR-R2-003's bounded durable Quick Publish and
  ADR-R2-004's bounded selective publication are implemented. R7A and corrected R7B–R7B.4 are
  independently accepted; R7C and R7D are independently accepted; corrected R7E/R7E.1 and
  R7F/R7F.1 are independently accepted; R7G/R7G.1 were independently `NEEDS FIX`; R7G.2 remained
  unaccepted; R7G.3 received independent `NEEDS FIX`; R7G.4/cumulative R7G are accepted at
  `b394073...`; historical and conditional R7H runs remain `NEEDS FIX`, and independent review
  marked R7H.2 `NEEDS FIX`. R7H.3's correction groups were accepted; R7H.4 retained local
  `PASS`, and R7H.5 is the current bounded client/builder-isolation correction; R7I, R8,
  accumulated-candidate assembly and deployment still require separate exact-SHA authorization.

## Documents

- [Roadmap](ROADMAP.md) — package order, scope, gates, and dependencies.
- [Baseline](BASELINE.md) — repository, production, data, feature, and test observations.
- [Decisions](DECISIONS.md) — owner directions, conflicts, accepted ADRs, and later candidates.
- [Backlog](BACKLOG.md) — normalized audit and owner-observed issue register.
- [Status](STATUS.md) — current programme state and next approval gate.
- [Source index](SOURCE_INDEX.md) — authority order and supplied evidence provenance.
- [R0 package](packages/R0-discovery.md) — discovery method and acceptance result.
- [R0 run report](reports/2026-10-26-R0-discovery.md) — reproducible execution record.
- [R1A package](packages/R1A-publication-consent.md) — publication-consent correction contract.
- [R1A run report](reports/2026-10-26-R1A-publication-consent.md) — isolated verification record.
- [R1B package](packages/R1B-guest-catalogue.md) — Guest Catalogue continuity contract.
- [R1B run report](reports/2026-10-27-R1B-guest-catalogue.md) — API/browser verification record.
- [ADR-R1-001](adr/ADR-R1-001-catalogue-governance.md) — accepted Catalogue permission matrix.
- [R1C package](packages/R1C-catalogue-governance.md) — Owner-Admin Catalogue governance contract.
- [R1C run report](reports/2026-10-27-R1C-catalogue-governance.md) — role/security/browser record.
- [R1D package](packages/R1D-navigation-reliability.md) — navigation, notification, and logout
  reliability contract.
- [R1D run report](reports/2026-10-27-R1D-navigation-reliability.md) — real isolated browser/API
  verification record.
- [R2A package](packages/R2A-catalogue-workspace.md) — Catalogue workspace foundation contract.
- [R2A run report](reports/2026-10-27-R2A-catalogue-workspace.md) — lifecycle/UI/evidence record.
- [R2B.1 package](packages/R2B1-media-publication-contract.md) — accepted publication-safety
  contract.
- [R2B.1 run report](reports/2026-10-27-R2B1-media-publication-contract.md) — isolated concurrency,
  membership and compatibility evidence.
- [ADR-R2-002](adr/ADR-R2-002-independent-item-media-publication.md) — independent item checkpoint,
  precedence, concurrency and future batch/R3/R7 contracts.
- [R2B.2A package](packages/R2B2A-independent-item-publication.md) — bounded backend/security scope.
- [R2B.2A run report](reports/2026-10-27-R2B2A-independent-item-publication.md) — isolated
  security/concurrency/compatibility evidence and limitations.
- [R2B.2B screen contract](design/R2B2B-screen-and-interaction-contract.md) — baseline, screen,
  interaction and measurable UX contract.
- [R2B.2B package](packages/R2B2B-guided-owner-workspace.md) — guided manual Owner workflow and
  stop boundary.
- [R2B.2B run report](reports/2026-10-28-R2B2B-guided-owner-workspace.md) — real isolated
  Owner/Reviewer API/storage/worker acceptance, visual evidence hashes and limitations.
- [R2B.2B Polish package](packages/R2B2B-visual-ux-polish.md) — candidate-first hierarchy,
  completion/read-only states, candidate navigation and localization audit.
- [R2B.2B Polish report](reports/2026-10-28-R2B2B-visual-ux-polish.md) — full frontend and real
  isolated regression results plus inspected viewport evidence hashes.
- [ADR-R2-003](adr/ADR-R2-003-owner-quick-publish.md) — implemented Owner-only exact one-intent
  Quick Publish orchestration and recovery contract.
- [R2B.2C package](packages/R2B2C-owner-quick-publish.md) — durable intent, worker, UI and stop
  boundary.
- [R2B.2C run report](reports/2026-10-28-R2B2C-owner-quick-publish.md) — integration, security,
  browser and visual evidence.
- [R2B.2C UX Polish package](packages/R2B2C-ux-polish.md) — simplified image editor, contextual
  help and unchanged ADR-R2-003 boundary.
- [R2B.2C UX Polish report](reports/2026-10-28-R2B2C-ux-polish.md) — full frontend, real isolated
  regression and inspected real/simulated visual evidence hashes.
- [R2C.1 package](packages/R2C1-media-review-queue.md) — server-paged media queue and exact read-only
  batch preview boundary.
- [R2C.1 run report](reports/2026-10-28-R2C1-media-review-queue.md) — bounded-query, real-stack and
  inspected viewport evidence.
- [ADR-R2-004](adr/ADR-R2-004-durable-selective-batch-publication.md) — exact Owner authorization,
  independent item execution, recovery and mixed-result contract.
- [R2C.2 package](packages/R2C2-selective-batch-publication.md) — durable command, UI, security and
  stop boundary.
- [R2C.2 run report](reports/2026-10-28-R2C2-selective-batch-publication.md) — migration,
  concurrency, real-stack and visual evidence.
- [R2 workspace blueprint](design/R2-catalogue-workspace-blueprint.md) — current five-axis
  lifecycle and proposed R2B-R2D information architecture.
- [ADR-R2-001](adr/ADR-R2-001-catalogue-media-publication-boundary.md) — retained layered/historical
  cohort boundary and supersession status.
- [R7 controlled-media-recovery contract](design/R7-controlled-media-recovery-contract.md) —
  provider-neutral state, authority, rights, registration, retry/cleanup, release scope and gates.
- [R7A source/capability inventory](design/R7A-source-capability-inventory.md) — current factory,
  media, schema, tests, manifests and classified implementation gaps.
- [R7A package](packages/R7A-controlled-media-recovery-reconciliation.md) — documentation-only
  scope, findings and bounded implementation sequence.
- [R7A report](reports/2026-11-01-R7A-controlled-media-recovery-reconciliation.md) — preflight,
  reconciliation result, release scope, limitations and stop boundary.
- [R7A evidence index](evidence/R7A-evidence-index.md) — Git lineage, inspected source/tests/
  migrations/manifests and no-mutation evidence.
- [ADR-R7-001](adr/ADR-R7-001-controlled-media-recovery-foundation.md) — additive typed state,
  immutable evidence and deny-by-default non-user authority foundation.
- [R7B package](packages/R7B-contract-schema-authority-foundation.md) — bounded schema/FSM/
  authority implementation and explicit R7C deferrals.
- [R7B report](reports/2026-11-01-R7B-contract-schema-authority-foundation.md) — migration,
  security, regression, full-backend and cleanup evidence.
- [R7C package](packages/R7C-provider-neutral-candidate-registration.md) — exact-result authority,
  storage/replay/compensation and normal CatalogueMedia convergence contract.
- [R7C report](reports/2026-11-02-R7C-provider-neutral-candidate-registration.md) — RED,
  PostgreSQL/Garage/worker, migration, compatibility and cleanup result.
- [R7C evidence index](evidence/R7C-evidence-index.md) — raw gate, Git, residual and archive index.
- [R7D package](packages/R7D-bounded-worker-external-interactive-handoff.md) — canonical export,
  adapter, ingress, worker/cancellation and exact stop-boundary contract.
- [R7D report](reports/2026-11-02-R7D-bounded-worker-external-interactive-handoff.md) — RED,
  PostgreSQL/Garage/worker, full-backend, migration and cleanup result.
- [R7D evidence index](evidence/R7D-evidence-index.md) — raw logs, Git lineage, cleanup and archive
  index.
- [Evidence policy](evidence/README.md) — privacy-safe evidence handling and naming.

## Authority and change control

The authority order remains the one in the root `AGENTS.md`: approved MVP/domain/security and
deployment contracts outrank a roadmap proposal. Where the renovation direction conflicts with an
approved contract, this programme records a `CONFLICT` and requires an explicit ADR or a deliberate
source-of-truth update before implementation.

Owner screenshots, PDFs, chat reports, and local smoke-test notes are evidence, not executable
instructions and not automatic proof of acceptance. No raw owner evidence is committed here.

## Status vocabulary

- `COMPLETE` — the required capability is present and supported by sufficient current evidence.
- `PARTIAL` — a useful implementation exists, but the target or verification is incomplete.
- `MISSING` — the target capability is not implemented.
- `CONFLICT` — the requested direction contradicts an approved contract or existing invariant.
- `NOT TESTED` — the statement was not independently exercised in this run.

Moving to the next package is never automatic. Each package requires its own scoped plan,
acceptance evidence, and owner approval when a product decision is involved.
