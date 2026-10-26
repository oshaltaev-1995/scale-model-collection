# Renovation Programme Status

**As of:** 2026-10-26

**Programme:** `PARTIAL`

**Current package:** R1A — complete; acceptance gate `PASS`

**Implementation:** R1A candidate complete on `codex/renovation-r1a`; not merged or deployed

**Next proposed package:** R1B — not approved and not started

## R0 foundation

R0 reconciled the canonical repository, migration chain, authoritative contracts, four supplied
evidence archives, historical audit reports, selected focused tests, and bounded read-only
production observations. It created the privacy-safe control plane used by R1A without changing
application code, schema, data, feature flags, infrastructure, or production configuration.

## R1A outcome

R1A corrected the repository-level publication-consent divergence recorded as `AUD4-001`:

- the direct and correlated helpers now derive required fields from the same legal constants and
  require consent for every populated optional field, including `location`;
- exact-empty and whitespace scalar semantics agree, and optional-field mapping drift fails closed;
- Follow and legacy/Community Notification tests prove two-account suppression, durable-row
  preservation, and restoration after a current re-grant;
- the all-consumer audit added consent gates to legacy Notification actor/owner projection,
  Community linked-object projection, discussion-report eligibility, and owner Exchange state;
- static review found no remaining public/cross-account identity projection that bypasses the
  corrected contract, while private export, moderation/evidence, cleanup, DM history, erased-author
  tombstones, and bearer ShareLinks retain their separate scoped semantics.

Synthetic isolated tests established a repository-level eligibility defect. They did not establish
direct leakage of the `location` value, current production exposure, or a real-user incident. R1A
did not inspect real accounts or production data and did not perform a schema/data migration,
merge, release, or deployment.

**Package gate:** `PASS` after the full isolated backend, Alembic, security-hygiene, and
documentation checks. `AUD4-001` is closed at repository/package level; production rollout remains
a separate release decision.

## Confirmed facts still requiring action

1. Guest Catalogue detail currently redirects to login even though its public API detail succeeds.
   The auth-only Exchange offers request and session-expiry/public-route interaction is the
   evidence-backed cause chain.
2. Ordinary-user Catalogue contribution/correction writes conflict with the owner-admin-only
   direction recorded in the supplied brief.
3. Brief-recorded mistaken-entry deletion conflicts with the current authoritative
   terminal-state/archive-first invariant.
4. Community notification deep links have owner evidence and a strong fragment/read-path
   hypothesis, but no verified root cause yet.
5. Unified Saved is a pending aggregate-UX proposal over existing saves, not a data-recovery task
   and not a Wishlist merge.

## Owner-approved future principle

PRD-18, “OMA VERSTAS — Simple Surface, Powerful Core,” now guides R2–R6: keep primary screens
simple and progressively reveal complexity without deleting capabilities, data, audit history, or
specialist workflows. The owner-nominated site is a high-level clarity/compactness cue only; no
design, branding, or components were copied. PRD-18 authorized no UI work in R1A.

## Owner decisions requested before later packages

- Decide whether to approve R1C under brief-recorded PRD-01; choose reviewer rights (review-only, or
  reviewer authoring plus review), then approve the source-of-truth amendment and transition.
- Choose the mistaken-entry model in ADR-R4-001.
- Approve or reject PRD-17 aggregation and specify all-sort, pagination, unavailable states,
  removal, refresh, and navigation; Wishlist remains separate.
- Define opt-in discoverability and incoming-message policy for ADR-R5-001.

## Next gate

R1B Guest Catalogue continuity is the recommended next slice only after fresh owner authorization.
R1A did not start R1B, redesign work, or deployment.
