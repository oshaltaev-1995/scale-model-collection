# Renovation Programme Status

**As of:** 2026-10-28

**Programme:** `PARTIAL`

**Current package:** R2B.2C Human-Friendly UX Polish — `PASS`; stop boundary active

**Implementation:** cumulative R1A + R1B + R1C + R1D + R2A + R2B.1 + R2B.2A + R2B.2B, its
visual polish, R2B.2C and bounded R2B.2C UX Polish on
`codex/renovation-r2b2c-ux-polish`; exact polish base
`4ffa2a8170e3c109895278dcebc3658fd0fa7183`, implementation commit
`c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`; documentation closeout is recorded by final Git
handoff; not merged or deployed

**Next package:** none authorized; R2C remains a separate future approval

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

## R2A outcome

R2A mapped the current Catalogue administration lifecycle and implemented the authorized workspace
foundation without changing the backend domain:

- the record, media, suitability, selection and cohort-publication axes are documented separately;
- the public image predicate is recorded exactly, including why `suitable` alone is insufficient;
- the existing Records, Images, Review queue, Duplicates and Logos routes now form a role-correct
  Owner/Reviewer navigation without a second admin application;
- required Name/manufacturer state, Save-disabled reasons, entity-specific headings and canonical-
  name guidance are visible in EN/RU before save;
- New and existing-record selection focus/reveal the editor, mobile can return to records, and the
  semantic tabs remain discoverable and keyboard-operable without 320 px page overflow;
- draft creation remains separate from publish, optimistic locking is retained, failed edits are
  preserved, and stale-record recovery no longer treats every domain 409 as a version conflict;
- existing R1C guards/roles, Catalogue UUIDs, data, media, provenance, history and public behavior
  are unchanged.

The package gate passed 89 files / 485 frontend unit tests, lint, 2,876/2,876 i18n parity, RU/EN
builds, the 5/5 deterministic R2A Playwright matrix with eight inspected before/after pairs,
17/17 focused route-backed browser regressions, 3/3 R1B browser/API checks against an actual
isolated backend, and 90/90 direct isolated backend role/security/lifecycle regressions. Four
real-fixture browser cases remained explicitly environment-gated; representative backend and full
frontend regressions passed. Independent review found no blocker, and all isolated stacks and the
detached baseline worktree were removed.

**Package gate:** `PASS` at repository/package level. Production remains `NOT TESTED`; the package
was not merged, released or deployed.

## R2B.1 outcome

The Owner accepted ADR-R2-001 Option A and R2B.1 hardened the media-publication boundary:

- `approved` is now consistently documented as technical approval, not public publication;
- explicit active selection is authoritative while legacy `is_primary` fallback/history remains;
- series and presentation-group membership now reject invalid parents and non-public/merged members;
  manufacturer remains the accepted whole-manufacturer scope;
- publish requires the exact Owner-reviewed readiness fingerprint and locks/rechecks scope and
  member items before an all-or-nothing snapshot;
- stale state returns `409` without revoking the previous publication or appending partial rows;
- public reads revalidate current scope membership, exact selection/decision/checksum, canonical
  approval and derivative without recomputing the whole cohort;
- management distinguishes `active`, `update_required`, `revoked`, and `unpublished`;
- unchanged old members remain visible after cohort growth, while new, changed and removed members
  fail closed;
- duplicate-merge behavior remains unchanged, with the accepted conservative contract deferred to
  R2D.

**Package gate:** `PASS` at repository/package level after focused backend integration/security/
concurrency tests, the complete Catalogue-media integration module, focused Angular contract tests,
static checks and representative R1A/R1B/R1C/R2A regressions. No schema/data migration, production
access, release gate or deployment occurred.

## R2B.2A outcome

The Revised Owner Contract accepted ADR-R2-002 and R2B.2A implemented the bounded publication and
role foundation:

- a new append-only per-item event records an exact Owner publish or reasoned revoke without
  rewriting historical cohort snapshots;
- one ready item can publish independently using a request token that binds current technical
  readiness and the latest item event;
- concurrent selection/publication and post-revocation replay serialize or return stale `409`
  without a partial event; unchanged repeat publication is idempotent;
- the latest item event has priority, while items without one retain valid historical cohort
  compatibility;
- a different replacement candidate can be staged while the still-valid old checkpoint remains
  public; changed facts, suitability, rights/review, checksum or derivatives for the published
  candidate fail closed;
- manual upload/processing/approval/selection/suitability/publication works in isolated integration
  without factory state;
- every global-media mutation is now Owner-only; Reviewer retains read-only queue, evidence,
  history and readiness access, and historical Reviewer decisions remain unchanged;
- public projection preserves the established bounded query budget and private DTO omissions.

**Package gate:** `PASS` at repository/package level after 48 media/migration integration tests, a
representative public query-budget test, 62 neighbouring regressions, Ruff/mypy, 17 focused Angular
tests, lint, 2,882/2,882 i18n parity, localized builds, and 3/3 focused role/responsive/accessibility
visual cases plus 1/1 real isolated Reviewer login/API/browser case. The visual cases use controlled
API fixtures; the separate real case verifies EN/RU page access and server-side write denial.
The complete migration/deploy-safety matrix passed 71/71 after all repository head contracts moved
to sole head `0062`. Production migration/data/runtime remain `NOT TESTED`.

At the R2B.2A stop boundary, combined R2B.2 was `PARTIAL`: the compact R2B.2B
create/upload/replace/review/publish interface and real browser/API acceptance were not yet
implemented. R2B.2B closes that gap below; R2C batch results, R3 personal-photo fallback, R7 factory
integration and R2D merge work remain documented but not started.

## R2B.2B outcome

R2B.2B completes the manual Owner surface over the R2B.2A boundary:

- one exact-item workspace creates or resumes a model without repeated search or cross-route
  upload/review/publication navigation;
- manual upload uses the existing object-storage/finalize/worker path with visible rights and
  asynchronous processing state and no factory dependency;
- technical approval, explicit selection, suitability, record publication and exact item
  publication remain separate Owner actions with one state-derived next step;
- a stale publication refreshes state and never silently retries with a new token;
- public success requires both the public Catalogue DTO and a loaded eligible derivative;
- existing candidates resume without re-upload, and staged replacement preserves the current
  eligible public image until the new append-only checkpoint cuts over;
- Reviewer sees the same evidence read-only while direct approval/publication writes return `403`;
- a real isolated Owner/Reviewer browser run passed against PostgreSQL, Garage, the worker and real
  APIs, including independent publication with an unready sibling and zero factory requests;
- RU/EN, Light/Dark, 1440/768/390/320 px, keyboard/focus, no-overflow and axe serious/critical gates
  passed with privacy-safe SHA-256 evidence.

**Package gate:** `PASS` at repository/package level after 2/2 real E2E scenarios, the complete
500-test frontend suite, 10 focused media integration tests, 9 representative R1A–R2B.2A backend
regressions, Ruff/mypy, 3,006/3,006 i18n parity, localized builds and sole Alembic head `0062`.
No schema migration was added. Production remains `NOT TESTED`; the package was not merged,
released or deployed.

Combined R2B.2 is now `PASS` on the work branch. R2C batch/queue, R2D merge integration, R3
personal-photo fallback and R7 factory integration remain separately scoped and were not started.

## R2B.2B Polish outcome

The bounded visual polish closes the independent audit findings without changing the R2B.2
security/publication boundary:

- a real candidate replaces the empty public placeholder when no public image exists;
- public and prepared replacement images remain visibly distinct when both exist;
- mobile presents the current task/result and image before collapsed technical state and fact
  editing, while desktop retains its compact horizontal summary;
- published state is calm and complete with exactly one optional replacement action;
- Reviewer receives one neutral read-only explanation and no mutation controls;
- the candidate strip has a labelled count, explicit navigation, persisted choice and accessible
  image enlargement;
- no-candidate, upload, processing, review, approved, replacement and published copy is truthful in
  RU/EN;
- the prior large Russian XLIFF diff was semantically audited and the new locale changes were kept
  minimal.

**Package gate:** `PASS` after 19 focused workspace/viewer tests, the complete 507-test frontend
suite, format/lint, 3,025/3,025 i18n parity, localized build, 3/3 real isolated browser/API cases,
axe/focus/overflow checks and original-resolution visual inspection across RU/EN, Light/Dark and
1440/768/390/320. Production remains `NOT TESTED`; no backend, migration, role, public DTO, real
media, merge, release or deployment changed.

Polish recorded ADR-R2-003 for the then-separate R2B.2C authorization and did not itself implement
Quick Publish. The R2B.2C result below now closes that bounded implementation; R2C was not started.

## R2B.2C outcome

The bounded package implements ADR-R2-003 for one manually uploaded, personally checked image:

- **Save as candidate** retains the deferred workflow and creates no automatic suitability or
  publication;
- **Save and publish** creates one Owner-only durable intent before upload and records exact
  item/media/rights/upload/selection/publication authorization fingerprints;
- ordinary validation and derivative processing remain mandatory; a narrow worker then resumes
  independently evidenced technical approval, exact selection, Owner suitability, optional
  explicitly authorized draft-record publication, per-item checkpoint and public verification;
- browser close/reload does not drive or stop execution, and the editor restores sanitized durable
  states from upload through verified completion;
- stable intent/job/step keys and stored domain IDs make double submit, worker restart and
  partial-step recovery idempotent;
- changed item facts, selection, publication, rights/review fingerprint or bytes stop fail-closed;
  a stale intent is never rebound to new state;
- during replacement the prior valid image remains public until the new exact checkpoint succeeds;
- Guest, Ordinary User and Reviewer cannot create/read/retry an intent, and public DTOs expose none
  of its evidence, storage keys or actor/job data.

Migration `20261028_0063` is additive and was exercised only in the isolated automation database.
The real acceptance used PostgreSQL, Garage, FastAPI, the actual worker and localized Angular: 3/3
Playwright cases passed for ordinary candidate, Quick Publish with reload and real public
DTO/derivative, draft publication, replacement cutover and direct role denials across RU/EN,
Light/Dark and 1440/768/390/320. Focused backend/media passed 54/54, migration chains 20/20,
Angular passed 511/511, and i18n parity is 3,050/3,050.

**Package gate:** `PASS` at repository/package level. Production/runtime migration remain
`NOT TESTED`; no real media/data, factory, batch queue, Reviewer policy, merge, release or deployment
changed. R2C was not started.

## R2B.2C UX Polish outcome

The bounded frontend/i18n package closes the independent human-interface audit without changing
ADR-R2-003 semantics:

- image type and source basis start unselected, preventing an accidental photograph, own-work or
  AI claim;
- only basis-relevant rights/provenance fields appear, while legal confirmation and blocking
  errors remain visible;
- optional explanations use accessible click/touch/keyboard `(i)` disclosures with Escape and
  focus restoration at 320/390 px;
- the image editor presents preview, compact fields, one primary **Save and publish** action and
  the secondary **Save as candidate** path;
- active upload, durable preparation/publication, interrupted transfer and terminal recovery
  states are distinct and human-readable;
- processing no longer resembles manual review, and completed publication appears once with a
  public link and optional replacement;
- the old public image remains visible during replacement transfer; settled Dark controls no
  longer look disabled.

**Package gate:** `PASS` after 26 focused tests, the complete 518-test Angular suite, format/lint,
3,091/3,091 i18n parity, localized build, 4/4 isolated real-stack/visual-presentation browser cases,
Axe/focus/overflow/computed-theme checks and original-resolution inspection of 22 SHA-256-indexed
captures. Five error-state captures are explicitly classified as simulated presentation evidence;
the successful candidate/Quick Publish/replacement/role paths use the real isolated stack.
Production remains `NOT TESTED`; no backend, migration, role, worker, public DTO, real media,
factory, R2C, merge, release or deployment changed.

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
4. R2C must add the scalable server-paged aggregate queue and independently revalidated per-item
   batch results without weakening the completed one-item workflow.
5. R3 must complete private-photo priority → eligible Catalogue fallback → placeholder across
   lists/detail/web/native without N+1 queries or private-media disclosure.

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

Stop after R2B.2C ordinary commits and normal branch push. R2C, R2D, R3, R7,
merge, release and deployment are not authorized automatically.

Under the Production Freeze, the cumulative work branch is a local package candidate, not a release
candidate and not ready to deploy. A later accumulated gate must bind an exact immutable candidate,
verify current production SHA, confirm backup/rollback readiness, receive explicit gate/deployment
authorization, and include post-deploy production smoke. A confirmed critical security incident
may be proposed separately as a hotfix but cannot bypass those explicit approvals.
