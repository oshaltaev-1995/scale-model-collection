# OMA VERSTAS Renovation 2026

**Programme status:** R1A and R1B work-branch packages complete; programme remains `PARTIAL`.

This directory is the additive control plane for the 2026 renovation programme. It records what
was observed in the repository, the supplied owner evidence, the decisions that must be made, and
the gates for each implementation package. It does not supersede the repository's authoritative
domain and security documents by itself.

## Current position

- Working repository: `oshaltaev-1995/scale-model-collection`.
- R0 package commit: `b2a152d57c55a2ee0af258193c7f6f762b748a28`.
- R1A package commit: `685582b7e990b99c372544a2880cc940e3d1014b`.
- Recorded production release and locally inspected matching application tree:
  `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; the current production SHA was not
  verified by R1B.
- Migration head: `20261023_0061` (single head).
- R1A publication-consent correction: work-branch package `PASS`; not merged or deployed.
- R1B Guest Catalogue continuity: work-branch package `PASS`; not merged or deployed.
- No later package is authorized or active. R1C remains queued behind a separate product and
  source-of-truth decision.

## Documents

- [Roadmap](ROADMAP.md) — package order, scope, gates, and dependencies.
- [Baseline](BASELINE.md) — repository, production, data, feature, and test observations.
- [Decisions](DECISIONS.md) — brief-recorded directions, conflicts, and ADR candidates.
- [Backlog](BACKLOG.md) — normalized audit and owner-observed issue register.
- [Status](STATUS.md) — current programme state and next approval gate.
- [Source index](SOURCE_INDEX.md) — authority order and supplied evidence provenance.
- [R0 package](packages/R0-discovery.md) — discovery method and acceptance result.
- [R0 run report](reports/2026-10-26-R0-discovery.md) — reproducible execution record.
- [R1A package](packages/R1A-publication-consent.md) — publication-consent correction contract.
- [R1A run report](reports/2026-10-26-R1A-publication-consent.md) — isolated verification record.
- [R1B package](packages/R1B-guest-catalogue.md) — Guest Catalogue continuity contract.
- [R1B run report](reports/2026-10-27-R1B-guest-catalogue.md) — API/browser verification record.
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
