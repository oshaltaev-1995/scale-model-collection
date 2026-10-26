# Renovation Programme Status

**As of:** 2026-10-26

**Programme:** `PARTIAL`

**Current package:** R0 discovery — complete

**Implementation:** not started

## R0 outcome

R0 reconciled the canonical repository, migration chain, authoritative contracts, four supplied
evidence archives, historical audit reports, selected focused tests, and bounded read-only
production observations. It created a privacy-safe control plane without changing application code,
schema, data, feature flags, infrastructure, or production configuration.

The programme verdict remains `PARTIAL` because current defects, independent privacy acceptance,
and product-contract decisions remain open. This is not a release-readiness verdict.

## Confirmed facts requiring action

1. Guest Catalogue detail currently redirects to login even though its public API detail succeeds.
   The auth-only Exchange offers request and session-expiry/public-route interaction is the
   evidence-backed cause chain.
2. Ordinary-user Catalogue contribution/correction writes conflict with the owner-admin-only
   direction recorded in the supplied brief.
3. Brief-recorded mistaken-entry deletion conflicts with the current authoritative
   terminal-state/archive-first invariant.
4. Publication-consent handling has released fixes, but the correlated predicate omits the direct
   helper's optional-`location` requirement and can keep an otherwise suppressed profile eligible
   in identity/content projections. Direct location-value leakage and current production exposure
   are not proven; the static fail-closed contract gap is P1.
5. Community notification deep links have owner evidence and a strong fragment/read-path
   hypothesis, but no verified root cause yet.
6. Unified Saved is a pending aggregate-UX proposal over existing saves, not a data-recovery task
   and not a Wishlist merge.

## Proposed first implementation package

### R1A — Publication-consent fail-closed correction

**Scope:** urgently close the statically verified `AUD4-001` predicate gap without redesigning
profiles or broadening public data.

Expected implementation shape:

- make the correlated consent predicate enforce the same optional-`location` requirement as the
  direct fail-closed helper;
- centralize/contract-test predicate parity so a future optional field cannot diverge silently;
- prove that a profile with non-empty location but consent only for handle/display name is
  unavailable/excluded from every correlated identity/content projection;
- cover every current predicate consumer: follow, feed/activity, Community interests/posts,
  comments, mentions, Saved, notifications, DM, public Exchange, ShareLinks, and exchange offers;
- add isolated two-account grant, revoke, block, hidden-profile, and stale-consent negative cases;
- preserve valid consented projections and avoid schema/data mutation;
- produce privacy-safe test evidence; do not query or mutate real production accounts.

**Explicitly out of scope:** Guest Catalogue (`AUD1-001`, now R1B), contribution roles, social
redesign, Saved aggregation, schema/data migration, production deploy, and unrelated UI polish.

**Acceptance:** owner approves the package; central and representative endpoint tests pass; all
non-consented optional fields fail closed across every predicate call site; grant/revoke behavior is
accepted with two isolated QA accounts; no unrelated public profile behavior broadens.

## Owner decisions requested before later packages

- Decide whether to approve R1C under brief-recorded PRD-01; choose reviewer rights (review-only, or
  reviewer authoring plus review), then approve the source-of-truth amendment and transition.
- Choose the mistaken-entry model in ADR-R4-001.
- Approve or reject PRD-17 aggregation and specify all-sort, pagination, unavailable states,
  removal, refresh, and navigation; Wishlist remains separate.
- Define opt-in discoverability and incoming-message policy for ADR-R5-001.

R1A itself does not depend on those four product decisions; it needs approval to begin. Deferring
it behind non-security work requires explicit owner risk acceptance. Guest Catalogue continuity is
the next proposed slice, R1B, after the privacy gate.
