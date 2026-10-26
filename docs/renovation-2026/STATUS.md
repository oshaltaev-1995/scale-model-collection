# Renovation Programme Status

**As of:** 2026-10-27

**Programme:** `PARTIAL`

**Current package:** R1B — complete; acceptance gate `PASS`

**Implementation:** cumulative R1A + R1B candidate complete on `codex/renovation-r1b`; not merged
or deployed

**Next package:** none authorized; R1C was not started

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

## R1B outcome

R1B closed the repository-level Guest Catalogue continuity defect `AUD1-001` without changing the
Exchange authorization policy:

- the Catalogue detail page no longer calls the participant-only Exchange-offers endpoint while
  the shell is anonymous;
- with Exchange enabled, a guest sees a localized sign-in invitation; with Exchange disabled, the
  section remains hidden;
- authenticated and expired-session requests still use the unchanged protected endpoint and the
  unchanged global session-expiry behavior;
- public Catalogue list/detail/provenance remain accessible with an invalid session cookie and the
  detail DTO exposes neutral Wishlist state without the tested private fields;
- RU/EN hard-load, refresh, list → detail → back, manufacturer/series links, 320/390 px layouts,
  protected 401 behavior, and R1A regressions passed in isolated API and browser gates.

**Package gate:** `PASS` after full frontend (455 tests), backend (1741 passed), Playwright
(179 passed, 1 explicitly conditional skip), i18n, Alembic, dependency, secret-hygiene, and
documentation checks. `AUD1-001` is closed at repository/package level only. Production remains
`NOT TESTED`; the package was not merged, released, or deployed.

## Confirmed facts still requiring action

1. Ordinary-user Catalogue contribution/correction writes conflict with the owner-admin-only
   direction recorded in the supplied brief.
2. Brief-recorded mistaken-entry deletion conflicts with the current authoritative
   terminal-state/archive-first invariant.
3. Community notification deep links have owner evidence and a strong fragment/read-path
   hypothesis, but no verified root cause yet.
4. Unified Saved is a pending aggregate-UX proposal over existing saves, not a data-recovery task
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

Stop after R1B. No R1C, R2, redesign, merge, release, or deployment is authorized.

The cumulative R1A + R1B branch is ready to **enter** a protected release gate, not ready to deploy:
the gate still needs an exact immutable candidate, current production SHA verification,
backup/rollback readiness, deployment authorization, and post-deploy production smoke. If R1B
release preparation delays the P1 privacy correction, R1A is the smaller and safer independent
privacy-hotfix candidate; it still requires its own protected release gate and explicit deployment
authorization.
