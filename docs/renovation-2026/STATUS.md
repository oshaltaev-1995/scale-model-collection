# Renovation Programme Status

**As of:** 2026-10-27

**Programme:** `PARTIAL`

**Current package:** R1D — complete; acceptance gate `PASS`

**Implementation:** cumulative R1A + R1B + R1C + R1D candidate complete on
`codex/renovation-r1d`; not merged or deployed

**Next package:** none authorized; R2 is the recommended next bounded package

**Production:** frozen by owner decision OPS-01; no automatic release gate or deployment after a
package `PASS`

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

## R1C outcome

R1C closed repository-level governance conflict `AUD9-002` under owner-approved PRD-01 and
ADR-R1-001:

- the global Catalogue is now documented and enforced as an Owner-Admin-governed reference base;
- Guest and Ordinary User access remains read-only, while personal Collection/Wishlist operations
  keep their existing private scopes;
- Ordinary Users and Catalogue Reviewers receive server-side denial for new contribution/correction
  writes; misleading forms, navigation, detail, and physical-item entry points are removed;
- Catalogue Reviewers retain delegated queue/evidence inspection, rejection, duplicate preview,
  and non-publishing illustration suitability, but cannot approve canonical changes, execute a
  merge, or change Catalogue-media publication state;
- Owner Admin retains canonical authoring/edit/publish, historical contribution approval, merge
  execution, media/source/provenance administration, and final publication;
- existing UUIDs, data, images, rights, provenance, audit/social events, contribution rows, and
  pending/terminal histories are preserved without migration or automatic state changes;
- authoritative product/domain/architecture/security/roadmap documents now agree with the accepted
  matrix, while historical package records carry explicit supersession notices.

**Package gate:** `PASS` after isolated direct-API role/security tests, full frontend unit/lint/i18n
and localized builds, focused browser role/responsive/accessibility checks, focused R1A/R1B
regressions, documentation/link/hygiene checks, and no schema change. Production remains
`NOT TESTED`; the package was not merged, released, or deployed.

## R1D outcome

R1D closed three repository-level navigation/session reliability defects:

- real isolated two-account reproduction proved `OWNER-SOC-001` was caused by the frontend
  encoding `#discussion` into the Community post path, while the backend notification projection
  was correct;
- notification links now preserve locale and fragment, read/unread navigation is sequenced behind
  mark-read (including an already-pending request), and stale Community loads cannot overwrite the
  active route;
- the existing logout-all operation now requires an accessible RU/EN confirmation, preserves
  Cancel/Escape as non-mutating, prevents duplicate requests, keeps focus trapped while pending,
  and surfaces API failure;
- a unified application scroll coordinator sends distinct routes to the top, restores Back/Forward
  positions, retries asynchronous/initial/same-URL fragments, preserves query-only position, and
  classifies native hash-location URLs without an unconditional `window.scrollTo`;
- a real serial browser gate passed two-account notification/privacy, direct/refresh/same-URL
  fragments, two-session logout-all, mobile/light/dark, and distinct/Back/Forward/query scroll;
- the guarded synthetic fixture and its isolated stacks/volumes were removed with zero remaining
  fixture rows.

**Package gate:** `PASS` after 15 targeted backend security tests, the full 477-test frontend suite,
lint/i18n/localized build, a 3/3 real Playwright gate, privacy-safe evidence, and independent final
review. `OWNER-SOC-001`, `AUD9-001`, and `AUD9-017` are closed at repository/package level only.
Production remains `NOT TESTED`; the package was not merged, released, or deployed.

## Production Freeze

OPS-01 is active from 2026-10-27. Renovation R1–R7 and agreed UX polish proceed predominantly as
local work-branch packages. Isolated tests, documentation, small commits, and branch pushes
continue. A package does not automatically start a production gate or deployment. The next
accumulated candidate, full release gate, and deployment each require separate owner approval.
A confirmed critical security incident may justify a separately approved hotfix; the exception is
never automatic.

## Confirmed facts still requiring action

1. Brief-recorded mistaken-entry deletion conflicts with the current authoritative
   terminal-state/archive-first invariant.
2. Unified Saved is a pending aggregate-UX proposal over existing saves, not a data-recovery task
   and not a Wishlist merge.
3. The owner-only Privacy overview reporting drift remains outside R1D and requires a separately
   scoped correction.

## Owner-approved future principle

PRD-18, “OMA VERSTAS — Simple Surface, Powerful Core,” now guides R2–R6: keep primary screens
simple and progressively reveal complexity without deleting capabilities, data, audit history, or
specialist workflows. The owner-nominated site is a high-level clarity/compactness cue only; no
design, branding, or components were copied. PRD-18 authorized no UI work in R1A.

## Owner decisions requested before later packages

- Choose the mistaken-entry model in ADR-R4-001.
- Approve or reject PRD-17 aggregation and specify all-sort, pagination, unavailable states,
  removal, refresh, and navigation; Wishlist remains separate.
- Define opt-in discoverability and incoming-message policy for ADR-R5-001.

## Next gate

Stop after R1D. R2, redesign, merge, release, and deployment are not authorized.

Under the Production Freeze, the cumulative R1A + R1B + R1C + R1D branch is a locally verified
candidate, not a release candidate and not ready to deploy. A later accumulated gate must bind an
exact immutable candidate, verify current production SHA, confirm backup/rollback readiness,
receive explicit gate/deployment authorization, and include post-deploy production smoke. A
confirmed critical security incident may be proposed separately as a hotfix but cannot bypass
those explicit approvals.
