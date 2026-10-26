# OMA VERSTAS Renovation 2026

**Programme status:** R0 discovery complete; implementation has not started.

This directory is the additive control plane for the 2026 renovation programme. It records what
was observed in the repository, the supplied owner evidence, the decisions that must be made, and
the gates for each implementation package. It does not supersede the repository's authoritative
domain and security documents by itself.

## Current position

- Working repository: `oshaltaev-1995/scale-model-collection`.
- Starting repository/docs HEAD: `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1`.
- Recorded production release and locally inspected matching application tree:
  `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`.
- Migration head: `20261023_0061` (single head).
- Active package: R0 is complete with a `PARTIAL` programme verdict; no R1 code is included.
- Proposed next package: R1A, publication-consent fail-closed correction.

## Documents

- [Roadmap](ROADMAP.md) — package order, scope, gates, and dependencies.
- [Baseline](BASELINE.md) — repository, production, data, feature, and test observations.
- [Decisions](DECISIONS.md) — brief-recorded directions, conflicts, and ADR candidates.
- [Backlog](BACKLOG.md) — normalized audit and owner-observed issue register.
- [Status](STATUS.md) — current programme state and next approval gate.
- [Source index](SOURCE_INDEX.md) — authority order and supplied evidence provenance.
- [R0 package](packages/R0-discovery.md) — discovery method and acceptance result.
- [R0 run report](reports/2026-10-26-R0-discovery.md) — reproducible execution record.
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
