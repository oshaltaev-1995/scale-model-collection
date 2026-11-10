# Renovation Programme Status

**As of:** 2026-11-11

**Programme:** `PARTIAL`

**Current package:** `PROD-UAT-CLOSEOUT-20261110`. Release
`4b6cf318d088e3774e1f50ddd16c90629c51763a` is deployed; smoke and observation passed, and the
protected record is `committed`. See the [closeout report](reports/2026-11-11-PROD-UAT-CLOSEOUT.md).

**Historical RC-PREP checkpoint:** `codex/renovation-rc1` prepared and froze RC1 for separately
authorized R8. Independent review accepted
cumulative R7 at frozen code `f6427647fd2ba5d1819e0942fedbdba1319895c6` and accepted the R7I
closeout at documentation SHA `aaff1ec9009895071d2b46d8847833de68233568`; historical local and
`NEEDS FIX` records remain unchanged. RC1 is branched directly from accepted R7I and changes only
documentation: the accumulated manifest, R7 evidence-attribution corrections and current status.
Application-tested R7H.5 was `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`, with sole Alembic head
`20261108_0077`. This was the checkpoint before separately authorized R8 and release work.

**Implementation:** cumulative R1A + R1B + R1C + R1D + R2A + R2B.1 + R2B.2A + R2B.2B, its
visual polish, R2B.2C, bounded R2B.2C UX Polish, R2C.1, R2C.2, R2D.1, R2D.2A, the R2D.2B
implementation base, corrective R2D.2B.1, R2D.2C/C.1/C.2, R2D.2D and corrective
R2D.2D.1/D.2/D.3 on `codex/renovation-r2d2d3`; exact D.3 base
`9d4dcc75763be2ba957f998514fff4369cdf2bb6`, backend correction
`c8db2f291e8347e4f4fb535ec51acf7a3c4781bc`, navigation acceptance
`eaede0aa2956c87c366df6463e502dd30482c536`, final tested code
`e8cd4ba441ec1d8ca18421fe5e89a6fcbfe33bd9` and inherited frontend application
`53fc20001e8d7b1420c7066d48b53656b0987c0d`; independently accepted cumulative R2 HEAD
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`; R3A added contracts/documentation, R3B added the
bounded owner-image implementation, R3B.1 corrected its continuity/recovery/presentation, R3B.2
closed bounded retry/upload/fixture findings, and R3B.3 isolates Home occurrence failures on
`codex/renovation-r3b3`, with tested application code
`2a29b22949a45b6704579e7239e193b6c81f45d6`; cumulative R3B independently accepted at
`57fda5ac552df68854d4a9d5d69e7469307451e4`; R3C adds route/edit/list-return/server-photo/local-photo
continuity on `codex/renovation-r3c`, with tested application code
`cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`; independent review required the bounded R3C.1
correction on `codex/renovation-r3c1`, with tested application code
`04241a42b848666d4e789d584639d5f7e8edc7fd`. Independent review accepted those four correction
groups but required the bounded R3C.2 gallery-boundary/explicit-navigation correction on
`codex/renovation-r3c2`, with tested application code
`41da37393245fd4a0e1b630b33fd64f98771243c`; cumulative R3C independently accepted at
`6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`; R3D implements the bounded one-Collection Navigator on
`codex/renovation-r3d`, with tested application code
`f5d63bdc99725e711e430ccd2e3f21a08c8c8b92`; independent review retained its results but marked it
`NEEDS FIX`; R3D.1 closes the bounded findings on `codex/renovation-r3d1`, with tested application
`82ec792dcb6c2683f8122a902ec5e2a888e52318` and browser/evidence harness
`14cf89a9ae70a628d017d6cabf6652d0b7f14c6f`; cumulative R3D/R3D.1 independently accepted at
`4596932b3ee4483db8797cfaa986fe3ad842058b`; R3E implements selected-owned browsing on
`codex/renovation-r3e`, backend `c565940913a68eed9805b633746cfb09b7e8575c`, tested application
and harness `cca2370083dddf2a6c0286bf8a1c3bd2c80b5019`; independent review retained its local results but
required the bounded R3E.1 correction on `codex/renovation-r3e1`, with tested application
`e7a424b2ec07923b85252b058aee6e5291e80f90` and browser/evidence harness
`68508db9fb6d98aded586ae007e09fc91b20a9e6`; cumulative R3E/R3E.1 independently accepted at
`6b860f64352ee2275270a75b873939e93bb1e7b7`; R3F extends the existing Analytics report on
`codex/renovation-r3f`, backend `13c9e97`, tested application/browser harness `822cb31`; R3F.1
corrects independent draft/metadata findings on `codex/renovation-r3f1`, backend `7077553`, tested
application `f0f7670`, browser/evidence harness `e4c658b`; independently accepted with cumulative R3
at `a413214f18c47896f735bf104e9297cb99889d2d`; R4A adds documentation-only lifecycle/removal
discovery, R4B implements the approved exact-generation mistaken-entry/Portable recovery slice,
R4B.1 closes independent Portable overlap/list-continuity/generation-reuse findings at tested
application/browser harness `28f01906769a52f584df429f52300e00bc7c16cd`, R4B.2 closes the
continuing-S3-write boundary with tested backend application `e5180da` and browser/evidence harness
`452ba17`, and R4B.3 closes the remaining adoption transaction-exit race with tested backend
application `7471f434d361ec2d6f9a47d41c27e481a84f9f59`; independent review accepted the corrected
cumulative R4B slice at `137776238ab4e5b88c3a98e57994c406ca7a5776`; R4C reconciles the
current capability/evidence matrix without runtime changes and is independently accepted at
`303b49c173827c82e49a71768d500624ade48543`; R4D corrects the public Exchange proposal projection
at tested application/harness `c71a37f2176db2819eb21fc4da7d4195eef82ba7` and is independently
accepted with cumulative R4 at `701539cda981590eddb3ebdd98bae2eda6a4211f`; R5A adds only the
Social/Discovery/Unified Saved source map, proposed ADRs and package sequence; R5B implements the
bounded Unified Saved aggregate/UI at `35eed81a077790e89a37fe9430fe845353814fae`; independent
review found four bounded defects, and R5B.1 corrects list-state ownership, Saved predecessor
navigation, removal reconciliation and Post mutation lock order; cumulative R5B independently
accepted at `2e8949fce5e45f003cb917ba6951dd4861d085a8`; R5C adds the default-OFF authenticated Collector
Directory at tested application/browser harness `3b8ebe7c62d58eb71a52021c8cd3950127066abb`; independent
review required R5C.1, which corrects exact direct-history focus/scroll at tested
application/browser harness `74f5a2f9ec627883684b9869870eedee7069996d`; R5C.2 closes the
remaining Unicode provider mismatch at tested backend `979e07628fc130e2b69f789963c5544d6e97934d`,
with cumulative R5C independently accepted at `2a5798fbd7931cbd03caf281dc343a1297988de7`;
R5D implements private incoming Followers, symmetric block-aware Follow effects and
recipient-directed ordinary-message initiation at tested application/browser harness
`85095873f947ce5891250c6510025c32f70f16d7`; independent review required R5D.1, which refreshes the
authoritative final policy read and corrects Followers/profile state continuity at tested
application/browser harness `f6651ceace4361cffcfee3b30388a22024e9f0eb`; corrected cumulative R5D
is independently accepted at `ff3ed4e9994f2a6a650f159a93c3704c502a716c`; R5E consolidates bounded
Community/Profile/Notifications/Saved/Messages return and focus at tested frontend application
`54863d799ebe6836637ae4485dd5001161ffca36` and final browser/evidence harness
`5a2f1bb1682942cd891f57ea0259d74b61045c8f`; R6A is independently accepted at `ed88158...`, R6B
at `9da4516...`, and R6C implements the bounded collector-core/Analytics slice at tested frontend
application `0bb4dc3...`; R6D implements the bounded Catalogue-admin/social presentation at tested
frontend application `93c5ad7...` and is independently accepted at `cc9422b...`; R6E recorded a
local closeout at `66f8e00...`; R6E.1 corrects its mobile Menu/evidence boundary at tested frontend
application `0b4d2ed...` but was independently marked `NEEDS FIX`; R6E.2 corrects inherited
Messages reflow at tested frontend application `38f0cf3...` and received application `PASS` /
package `PARTIAL`; R6E.3 retains that exact application and closes authority/ledger/focus evidence;
cumulative R6 is independently accepted at documentation SHA `64e208ac...`; R7A is independently
accepted at `4ce9b72...`; original R7B at tested application/test SHA `ac7b32a...` was independently
marked `NEEDS FIX`; R7B.1 at tested application/tests SHA `82d4629...` was also independently
marked `NEEDS FIX`; R7B.2 at tested application/tests SHA `55946db...` was independently marked
`NEEDS FIX`; R7B.3 preserved their useful corrections but independent review required R7B.4;
R7B.4 closes fresh-role/replay-disclosure/packet-seal/rights/UUID gaps at implementation
`261368b...` and final formatted/tested application `d54454d...`; corrected cumulative R7B–R7B.4
is independently accepted at `c62feb8...`; R7C exact-result registration is independently accepted
at `3249728...`; R7D bounded handoff is independently accepted at `1bd739a...`; R7E local `PASS`
at `967f80e...` was independently marked `NEEDS FIX`; corrected R7E + R7E.1 are independently
accepted at documentation SHA `47846be...`; R7F at `b5e2cff...` was independently marked
`NEEDS FIX`; corrected R7F/R7F.1 are independently accepted at `d0f1a6d...`; R7G at final tested
source `0f34f39...` was independently marked `NEEDS FIX`; R7G.1 at final tested source
`c2520df...` was also independently marked `NEEDS FIX`; R7G.2 at `dec5f84...` retained authentic
evidence but was not independently accepted because commit-time authority, full-original-manifest,
exact-result/background and null-version storage gaps remained. R7G.3 corrected those bounded
findings at final tested source `5effca2...`, but independent review then found the generic
retention collision. R7G.4 corrects only that delayed worker-maintenance boundary at final tested
source `0285141...`; R7G.4/cumulative R7G are independently accepted at `b394073...`; not merged
or deployed

**Closeout gate:** protected deployment is complete. Independent review remains pending; later
design and release work require separate authorization.

**Production:** closed release `4b6cf318d088e3774e1f50ddd16c90629c51763a` at `20261108_0077`.
OPS-01 governs authorization for each release and deployment.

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

## R2C.1 outcome

R2C.1 closes the bounded aggregate review-queue slice without implementing batch publication:

- the media review list now searches, filters, counts, orders and paginates in PostgreSQL instead
  of loading every matching Catalogue item before slicing;
- bounded set-wise projection exposes a candidate-first card, human state, public availability,
  Owner action, candidate source/count and exact item-publication blockers;
- search, scopes, state/source filters, page, focused item and up to 20 selected models persist in
  the URL across reload and browser navigation;
- the protected read-only batch preview returns exact fingerprints and `new`, `replacement`,
  `unchanged` or `withheld` effects without approving, selecting, deciding suitability or
  publishing;
- Owner and Reviewer can inspect; Reviewer has no mutation controls, Ordinary receives `403` and
  Guest `401` for direct protected calls;
- independent item publication, historical cohort compatibility, Quick Publish and safe staged
  replacement remain unchanged;
- the accepted R2B.2C tails now have an action-sized public link, local-preview-first composition
  and distinct stale/blocked/failed/verification-failed copy.

**Package gate:** `PASS` after 31 Catalogue-media integration tests, 29 adjacent Quick Publish/
review regressions, Ruff/mypy, the complete 520-test Angular suite, lint/format, 3,167/3,167 EN/RU
catalogue parity, localized builds, a 251-item bounded-query regression and 3/3 real isolated
PostgreSQL/Garage/worker/FastAPI/Angular/Playwright cases. Six SHA-256-indexed viewport captures
were inspected across EN/RU, Light/Dark and 1440/768/390/320. Alembic remains at
`20261028_0063`; no schema or public DTO change occurred. Production remains `NOT TESTED`; no real
media/data, factory, batch mutation, R2D, R3, R7, merge, release or deployment occurred.

## R2C.2 outcome

R2C.2 completes the approved bounded selective-publication slice:

- one Owner confirmation stores a durable ordered command for 1–20 exact preview fingerprints;
- a narrow BackgroundJob receives only the batch UUID and runs each model in independent short
  transactions through the existing ADR-R2-002 locks and publication operation;
- same-key/same-payload replay is idempotent; changed payload conflicts; stale facts never rebind
  themselves to a newer fingerprint;
- per-item `success`, `skipped`, `stale`, `blocked` and `failed` remain visible instead of being
  collapsed into a false aggregate success;
- public success requires the real projected media/derivative and storage object; a committed
  checkpoint resumes verification without another publication;
- one storage interruption does not stop later members, and safe replacement preserves the valid
  old image for stale/blocked/failed attempts;
- Reviewer sees protected history/results read-only while Ordinary/Guest remain denied and only
  Owner can authorize execution;
- Angular sends one command, persists the batch UUID in route state and restores durable results
  after reload without a browser-side item loop;
- the accepted R2C.1 mobile/disclosure/contrast copy polish and the public Catalogue Wishlist
  icon/text CSS-gap micro-fix are included without changing behavior.

**Package gate:** `PASS` after Ruff/mypy, 4 focused backend integration/migration tests, 33 focused
Angular tests, lint, 3,210/3,210 EN/RU parity, localized builds and 2/2 real isolated PostgreSQL/
Garage/FastAPI/worker/Angular/Playwright cases. Eleven SHA-256 captures were inspected across
Owner/Reviewer, preview/confirmation/result, EN/RU, Light/Dark, 1440/768/390/320 and Wishlist
neutral/active states. Alembic sole head is `20261028_0064`. Production remains `NOT TESTED`; no
real media/data, factory, R2D, R3, merge, release or deployment occurred.

PRD-19 still records future R3 Personal Collection Navigation and Multiple Collection Scope;
recording it did not start R3 or alter the global Catalogue batch boundary.

## R2D.1 outcome

R2D.1 closes the publication-safety gap in the historical duplicate-merge workflow and makes its
review surface understandable without requiring UUID/SHA inspection:

- ADR-R2-005 now binds the exact merge preview to media/derivatives, explicit selections,
  suitability, per-item publish/revoke events, cohort memberships, Quick Publish intents and
  selective batch state as well as the existing canonical graph;
- Owner-only execute locks both CatalogueItems in deterministic UUID order, rebuilds the plan and
  returns `409` for a changed preview or active conflict without partial rewiring;
- active Quick Publish and unfinished queued/running batch membership block merge; batch command
  creation now locks requested items in the same order and rejects tombstones;
- moved media retains original target, rights and provenance while selection, decision,
  publication/revocation, cohort, Quick and batch history remains on original UUIDs;
- duplicate publication never authorizes survivor media; moved candidates require new selection,
  suitability and publication, while an unchanged valid survivor checkpoint remains eligible;
- CollectionItem links and Wishlist history are transactionally preserved without private-data
  projection, and public Catalogue DTOs remain unchanged;
- `/catalogue/duplicates` now provides readable search, explicit Keep/Merge selection, protected
  image comparison, real calculated consequences, technical disclosure and accessible Owner
  confirmation; Reviewer has the same evidence read-only and no execute control;
- the first commit also closes accepted R2C.2 count grammar, desktop filter geometry and the real
  10-selected/8-ready/2-blocked preview coverage without changing batch semantics.

**Package gate:** `PASS` after 18 isolated PostgreSQL merge/media/batch integration tests, focused
Ruff/mypy, 6 duplicate-review and 21 R2C.2 Angular tests, lint, 3,263/3,263 EN/RU parity, localized
development builds and an inspected 20-capture Owner/Reviewer EN/RU Light/Dark 1440/768/390/320
visual/accessibility matrix. Browser visuals use controlled API fixtures; runtime integrity is
proved separately against PostgreSQL. Alembic remains at sole head `20261028_0064`; no migration,
production/real-data merge, media mutation, release or deployment occurred.

## R2D.2A outcome

R2D.2A closes the known optimized Angular production-build blocker, independently exercises merge
through a real browser stack, and defines the remaining Catalogue-administration packages without
starting them:

- exact R2D.1 reproduction measured compiled styles at 8.19 kB for the item workspace and 16.18 kB
  for media review, both above the unchanged 8 kB component error budget;
- a bounded duplicate-style cleanup plus cohesive media-review child components reduce them to
  8.00 kB and 7.68 kB; `npm run build` and `npm run build:native` now both produce optimized EN/RU
  output with code `0` while the 4/8 kB budgets remain unchanged;
- merge consequences now describe the computed visible-image result; UUID/fingerprint/checkpoint,
  Quick and batch history stays under technical disclosure;
- a guarded real PostgreSQL/Garage/worker/FastAPI/Angular/Playwright flow uploads and publishes two
  synthetic images, executes one Owner merge, verifies the public survivor derivative, tombstone,
  original-UUID media history and private CollectionItem/Wishlist rewiring, then removes the fixture;
- an independent edit invalidates the reviewed plan with `409` and no partial merge; Reviewer is
  UI/API read-only, while Ordinary and Guest are denied;
- the R2D.2 design contract records the existing logo lifecycle and bounded proposals for R2D.2B
  logo reliability/UX, R2D.2C read-only item history, and R2D.2D extension of the existing media
  workspace. No runtime, schema, role, public DTO or authoritative ADR changes implement them.

**Package gate:** `PASS` after the two real optimized builds, focused Angular/Ruff/lint/i18n checks,
20/20 targeted PostgreSQL merge/media/batch regressions, 3/3 real merge browser scenarios, direct
fixture verification/cleanup and original-resolution inspection of ten SHA-256-indexed responsive
captures. Initial bundle size is 667.85 kB and retains its existing warning; no budget was raised.
Alembic remains at sole head `20261028_0064`. Production, real data/storage, deployment and `main`
remain untouched.

## R2D.2B outcome

R2D.2B completes the bounded Owner logo workflow and its recovery boundary without treating logos
as vehicle media:

- Owner searches a server-paged human target across exactly `manufacturer`, `series`, and the
  existing `PUBLIC_MANUFACTURER_GROUPS` keys, sees the current public logo separately from a
  proposed replacement, supplies only rights-relevant evidence, and performs one **Save and
  activate** action;
- protected target/detail/history/status/evidence reads and all mutations are Owner-only;
  Reviewer and Ordinary receive `403`, Guest receives `401`, while the existing narrow public logo
  projection and text fallback remain public;
- additive migration `20261028_0065` records exact activate/disable operations, owner-scoped
  idempotency, an explicit expected active logo (including meaningful `null`), bounded result and
  failure states, retry/reconciliation metadata, and operation-owned object keys;
- target-level PostgreSQL advisory serialization covers first activation, replacement, and disable;
  the existing partial unique index remains a second invariant. Stale commands cannot replace or
  disable a logo the Owner did not review;
- the previous active logo survives validation, processing, storage, or pre-commit failure. A
  committed activation has authoritative status independent of preview-grant availability, and
  scoped reconciliation never scans or broadly deletes the bucket;
- target search defaults to 20 and caps at 50; per-target history defaults to 10 and caps at 25,
  with opaque filter-bound cursors and page-before-enrichment behavior.

**Historical package-local gate:** originally reported `PASS` after focused Ruff/mypy, PostgreSQL migration/API/security/concurrency/
storage regressions, Angular unit/lint/i18n checks, exact optimized web/native builds, and a real
isolated PostgreSQL/Garage/FastAPI/Angular/Playwright Owner flow covering first activation,
replacement, authoritative reload, exact disable, public bytes/fallback and denied non-Owner
access. Seven original-resolution responsive captures were inspected and SHA-256 indexed. The
existing initial-bundle warning and logo component warning remain visible without weakening the
unchanged budgets. Alembic has one head, `20261028_0065`; no production migration, real logo/data
mutation, release, deployment, `main` merge or PR occurred.

Independent review later classified R2D.2B `NEEDS FIX`: the original matrix did not prove
fresh-request rollback recovery, consistent missing-translation pagination, exact interrupted upload
retransmission or frontend race safety. R2D.2B is retained as the implementation base rather than
described as independently accepted.

## R2D.2B.1 outcome

R2D.2B.1 closes the independent findings without a new schema or logo system:

- fresh persisted state and immutable scalar IDs make activated/preview-unavailable recovery safe
  across rollback/commit without duplicate activation, active row or audit;
- one SQL label/order/cursor definition prevents repeated/missing manufacturer and series results;
- ranked SQL enrichment returns only the latest operation per paged logo, and fresh locked lease
  state fences a paused superseded attempt;
- the new protected resume grant retransmits only the checksum-matched bytes of the same persisted
  intent; it cannot widen target, file, rights or active-version authorization;
- Angular freezes the reviewed command, fences obsolete responses, invalidates changed
  confirmations and separates exact retry from an explicitly authorized post-stale new attempt;
- the compact Owner page exposes current logo/action first, bounded comparison and conditional
  rights while editing, calm success, state-specific recovery and collapsed history/diagnostics.

**Package gate:** `PASS` after 11/11 Catalogue-logo integration tests, 540/540 Angular tests, Ruff,
mypy, lint, 3,364/3,364 i18n, exact optimized web/native builds, and 3/3 real isolated scenarios
covering two-Owner stale conflict, same-file new attempt, server-success/lost-response reload,
non-Owner denial, public derivative/privacy, exact disable and fixture cleanup. Eight original
1440/768/390/320 RU/EN Light/Dark captures were manually inspected. Initial bundle 668.20 kB and
component CSS 7.62 kB retain existing warnings/budgets. Alembic remains sole/current
`20261028_0065`; production and real data remain untouched and `NOT TESTED`.

## R2D.2C, R2D.2C.1 and R2D.2C.2 outcome

R2D.2C introduced the protected per-item traceability projection and bounded Logos carry-over.
Independent acceptance did not accept C as complete: real merge rewiring could relabel or hide
earlier events, mutable review state could replace approval history, advertised historical preview
URLs could return `404`, and same-route Angular navigation could retain the old workspace. C.1
corrects those findings while preserving the intended protected projection:

- Owner/Reviewer receive a read-only six-family Timeline projection over existing authoring,
  provenance, media, publication, orchestration and merge sources; Ordinary receives `403` and
  Guest `401`;
- event-specific original IDs, first-seen source evidence and immutable rows preserve truthful
  attribution through real `D -> S -> T` merges; approval/rejection/hide/unhide/withdraw use
  recorded audits rather than mutable current review state;
- one SQL/cursor tuple, strict type/rank/context validation, page-before-enrichment, duplicate
  suppression and tombstone-aware identity keep reads bounded without another event store/backfill;
- explicit DTO allowlists and an exact ReviewerAuth thumbnail proxy exclude raw payloads, private
  originals/object keys, signed grants, legal evidence, worker data and private collection media;
  projection and proxy now share one bounded historical item/media relationship;
- route-driven item identity resets item-specific state and fences late reads/errors/finalizers/
  polls; real reciprocal links plus Back/Forward assert both URL and displayed identity;
- Quick/batch child rows truthfully say `Authorized by`, ordinary outcomes are localized, storage
  load failure has a local fallback, and the Logos no-logo explanation uses a natural-height layout.

**Corrective package gate:** `PASS` after Ruff/mypy, 50/50 affected PostgreSQL
timeline/merge/publication/media tests, 50/50 focused and 555/555 complete Angular tests, lint,
3,454/3,454 i18n, exact optimized web/native builds, 2/2 real isolated merge/timeline/navigation
scenarios, visual inspection of ten original responsive captures, and exact fixture/object cleanup.
Alembic remains sole/current `20261029_0066` with no drift. Existing 668.20 kB initial, 7.98 kB
Logos and 8.00 kB workspace warnings/budgets remain visible and unchanged. Production and real data
remain untouched and `NOT TESTED`.

R2D.2C.2 closes the bounded follow-up findings without widening the Timeline or workspace:

- reused existing/tombstone → `new` navigation always clears item-specific state, while a real
  successful `new` → saved-ID transition preserves the newly created draft and continuation;
- Save on `new` is proven to POST a distinct B and never PATCH retained A state, including a real
  A → list → new → history back/forward acceptance path;
- the protected DTO now carries an allowlisted legacy review evidence basis; row-only current state
  receives an explicit RU/EN qualification while genuine audits remain normal;
- legacy audit identity without item metadata is usable only before a move, and unresolved
  first-seen source links are omitted generally rather than guessed.

**C.2 corrective gate:** `PASS` after 50/50 affected PostgreSQL tests, 40/40 focused and 559/559
complete Angular tests, Ruff/mypy/lint/i18n/Prettier, exact optimized web/native builds, 3/3 real
browser scenarios plus 1/1 corrected evidence recapture, manual inspection of four originals and
exact synthetic cleanup. Alembic remains sole/current `20261029_0066`; no migration. Production
and real data remain untouched and `NOT TESTED`.

## R2D.2D outcome

R2D.2D extends the existing `/catalogue/media-review` route rather than creating another admin
system. The established R2C **Models** readiness/no-image/selective-batch flow remains intact beside
three new protected read views:

- **Images** shows every real current/historical `CatalogueMedia` candidate with exact candidate
  state, rights completeness, lineage, selection, suitability, publication and protected preview;
- **Needs attention** derives eleven explicit candidate-scoped reason codes in PostgreSQL, keeping
  pending work distinct from failed work and avoiding item-wide warnings on every alternative;
- **History** globally pages the accepted immutable moderation, selection, suitability,
  item/cohort publication, Quick Publish and batch sources without per-item Timeline calls.

Owner and Reviewer can read; Reviewer has no mutation controls, Ordinary receives `403` and Guest
`401`. Strict DTO allowlists exclude private personal media, originals, storage keys, rights
evidence, raw payloads, tokens and collector data. Exact event-time/original identity remains
distinct from current attachment through merge history. Listing creates no grants or storage calls;
visible thumbnails use the existing protected exact item/media proxy and a local unavailable-image
fallback.

**Package gate:** `PASS` after Ruff/mypy; 71/71 affected PostgreSQL tests; 93 Angular files / 564
tests; lint; 3,578/3,578 i18n; exact optimized web/native builds; 3/3 real isolated
PostgreSQL/Garage/worker/API/browser scenarios; manual review of nine responsive originals; and
exact fixture/object cleanup. The 10,000-row run measured fixed 12-query Images, 13-query Attention
and 4-query History pages with 25-row responses of 22–30 kB. Plans justified additive index
`(catalogue_item_id, created_at, id)`; local downgrade/upgrade and drift checks leave sole Alembic
head `20261029_0067`. The inherited 668.20 kB initial warning remains; audit CSS is 5.97 kB and the
parent workspace 7.98 kB under the unchanged 8 kB error limit. Production and real data remain
untouched and `NOT TESTED`.

Independent review did not accept D as complete and authorized R2D.2D.1. The corrective package:

- aligns SQL publication/currentness filters with exact item/media/checksum/fingerprint,
  derivative and parent-scope evidence used by the fail-closed public projection;
- removes post-`LIMIT` row dropping and makes current/historical/revoked/stale/never agree across
  filters, DTOs and attention;
- prevents approved/rejected alternatives and sibling/old batch attempts from creating false
  item-wide reasons;
- gives every cohort publication/revocation member a unique stable event ID and restores exact
  event focus;
- makes applied filters reactive, view query state compatible and Previous cursor-driven, with an
  unlimited forward path plus a bounded 12-cursor return window and truthful First-page fallback;
- handles UTC normalization overflow with bounded `422` and compacts the audit layout, including
  non-overlapping RU actions at 320 px.

**D.1 corrective gate:** `PASS` locally after 13/13 focused and 96/96 affected PostgreSQL tests,
Ruff/mypy, 34/34 focused and 572/572 complete Angular tests, lint, 3,579/3,579 i18n, exact optimized
web/native builds, 3/3 clean real-stack E2E, final 10,000-row measurements and manual inspection of
eight RU/EN Light/Dark responsive originals. Alembic remains sole/current `20261029_0067`; no new
migration. Production and real data remain untouched and `NOT TESTED`. Independent acceptance is
pending.

Independent review accepted those D.1 corrections but found six remaining defects and authorized
R2D.2D.2. The second corrective package:

- preserves the established Unicode byte contracts by matching Python's ASCII-escaped item and
  derivative JSON in PostgreSQL while keeping media-review JSON intentionally raw Unicode;
- makes a Cyrillic publication agree across the public projector, `current`/`stale` filters, DTO
  and `stale_publication` attention before and after a supported facts edit;
- recognizes valid cohort and independent item fallbacks before raising `rejected_replacement`;
- applies effective item-over-cohort precedence so an old cohort revocation cannot overlap a later
  current item publication, while immutable History remains complete;
- makes the bounded cursor return path UTF-8 safe without dropping Unicode search or weakening its
  rolling 12-cursor/context validation;
- preserves compatible filters and manufacturer scope across real Models/Images/Needs
  attention/History route transitions, normalizing prefixed/bare UUID representations and clearing
  unsupported group scope truthfully.

**D.2 corrective gate:** `PASS` locally. Exact-baseline regressions first reproduced 4/4 backend
and 3/3 frontend failures; the same cases pass 4/4 and 3/3 after correction. Final gates include
24/24 focused and 101/101 affected PostgreSQL tests, Ruff/mypy, 576/576 complete Angular tests,
lint/Prettier, 3,579/3,579 i18n, optimized web/native builds, 3/3 real-stack E2E, a 10,000-row
non-empty Unicode/current/stale/revoked performance run and manual inspection of six RU/EN
Light/Dark originals. Alembic remains sole/current `20261029_0067`, with no drift and no D.2
migration. Production and real data remain untouched and `NOT TESTED`; independent acceptance is
pending.

Independent review accepted the six D.2 corrections but found the final source-specific parent
eligibility mismatch, DEL serialization edge and incomplete long-History acceptance evidence.
R2D.2D.3:

- matches the authoritative public projector's distinct parent rules for independent item,
  manufacturer, series and presentation-group publication sources;
- proves through the real Owner authoring path that manufacturer cohort A remains public/current
  after a later draft-Series reparent, suppresses false replacement attention and becomes revoked
  only after a real cohort withdrawal;
- makes the Python-compatible SQL renderer escape DEL (`U+007F`) in both its walker and fast path,
  while preserving all established fingerprint contracts and stored checkpoints;
- expands History to 28 members / 140 mixed events with tied timestamps and complete deterministic
  traversal at limits 1, 2 and 25;
- strengthens actual Router/API/keyboard acceptance without changing frontend application code;
- reruns the exact non-empty current/stale/revoked 10,000-row plans with `jit=off` and records the
  slower revoked predicate honestly.

**D.3 corrective gate:** `PASS` locally after `103/103` affected PostgreSQL tests, Ruff/mypy,
`39/39` focused Angular tests, lint/Prettier, `3,579/3,579` i18n, `3/3` real-stack E2E, exact fixture
cleanup and stopped automation stack. Full Angular `576/576` and optimized web/native builds are
inherited from unchanged application SHA `53fc200...`, not rerun. Sole/current Alembic head remains
`20261029_0067` with no drift or D.3 migration. No new screenshot was generated because the visible
application is unchanged. Production and real data remain untouched and `NOT TESTED`.

The subsequent independent review accepted R2D.2D.3 and closed the planned R2 functional scope at
repository/package level at cumulative HEAD
`0ed81f5664c197c67a7f59f31a6ca457ec846c86`. This acceptance follows, and does not rewrite, the
historical D.3 local report. The programme remains `PARTIAL`; production remains `NOT TESTED` and
`NOT DEPLOYED`. Open R2 visual obligations `R2-UI-001/002/003`, live-cursor limitations, inherited
bundle/CSS warnings and the local `1731.848 ms` revoked-filter observation remain later R6/R8 gate
inputs, not production SLA claims.

## R3A outcome

R3A completed the required source/API/UX discovery without runtime changes:

- the existing CollectionItem, private-media, Navigator, Analytics, public/share and local/native
  capabilities are classified as implemented, partial or missing with source and existing-test
  references;
- the owner display contract is ready private primary/ordered photo → eligible published Catalogue
  photograph/prototype illustration → placeholder, with delivery failures kept distinct from
  absence and no public-personal-media expansion;
- the recommended R3B foundation is a set-wise owner-private display resolver shared by list/card/
  detail, reusing authoritative Catalogue publication predicates without copied bytes or N+1 SQL;
- the physical-item UX map preserves all specialist facts while specifying edit/error focus, dirty
  navigation, route-driven identity and durable list return context;
- PRD-19 now has exact date/precision/model/issue/seller/price/currency semantics and a bounded,
  ownership-checked one/several/all Collection browse/Analytics contract;
- the proposed implementation sequence is R3B image resolution, R3C item/photo continuity, R3D
  single-scope Navigator, R3E selected-owned browsing and R3F selected-owned Analytics, each behind
  separate authorization.

At R3A, two product choices remained proposals: optional personal `issue_number` and
**Acquisition price** across recorded acquisition types. R3A authorized neither. R3D subsequently
approved and implemented both without rewriting the historical R3A finding.

## R3B outcome

R3B implemented the Owner-approved PRD-04 display priority on the existing authenticated personal
surfaces without changing public media policy:

- Collection list, personal search and physical-item detail now consume one server-owned,
  owner-authorized source contract: ready private primary/ordered photo → eligible current
  Catalogue photograph/prototype illustration → placeholder;
- source identity, delivery availability and private processing counts are independent, so a known
  source that cannot be delivered remains unavailable rather than becoming false absence;
- Catalogue fallback is labelled, is never copied into the CollectionItem, and never becomes a
  private-gallery member or mutation target; legacy primary fields remain private-primary-only;
- upload completion, primary/order/delete and Catalogue link changes refresh the exact projection;
  one bounded delivery recovery is fenced against stale item/image responses;
- public Catalogue, public-profile and bearer-share DTOs remain unchanged, while Guest receives
  `401` and a foreign owner receives the existing neutral `404`;
- PostgreSQL measurement remained `8` SELECTs for both 1 and 50 physical Items, with derivative
  grants deduplicated by exact source.

**Package gate:** `PASS` after focused and affected backend tests (`43 passed`, `5` conditional S3
skips), full Angular (`584` tests), Ruff/mypy/lint/i18n, optimized localized web/native builds and a
real isolated PostgreSQL + Garage + worker + API + browser path. The real flow proved Catalogue
fallback, ready private replacement, delete-last restoration, failed processing, publication
revocation and cross-owner denial. Sole Alembic head remains `20261029_0067`; no migration or drift.
Production and real user data remain `NOT TESTED`.

## R3B.1 corrective outcome

Independent review of R3B found four existing frontend continuity/feedback defects plus an overly
technical source presentation. R3B.1 now has a local repository/package `PASS`, pending independent
acceptance:

- create/link/overview/holding-role/archive/unarchive/delete/restore mutation responses resolve the
  authoritative owner image projection instead of serializing an uncomputed null;
- confirmed deletion or a link/source change invalidates the old source immediately; refresh
  failure shows a truthful bounded Retry and cannot revive deleted media;
- Collection/Home delivery recovery is fenced by request and exact source revision; duplicate Home
  occurrences share one in-flight result and late failures cannot hide a newer URL;
- upload feedback is tied to the current attempt's exact media IDs, so retained historical failure
  remains visible without falsely failing a new ready upload;
- ordinary cards no longer repeat process-oriented source captions. Detail quietly says
  **From Catalogue / Из каталога** with an accessible optional explanation. Internal generation,
  rights and research provenance remains administrative; only an explicit required public credit
  is rendered.

The focused baseline reproduced `4 failed / 96 passed`. Final evidence includes `5` focused and
`32` affected PostgreSQL tests, `594` Angular tests, optimized web/native builds and a real isolated
PostgreSQL + Garage + worker + API + browser path. Sole Alembic head remains `20261029_0067`; no
migration or drift. Production and real user/Catalogue data remain `NOT TESTED`.

## R3B.2 corrective outcome

Independent review accepted R3B.1's backend projection, presentation and successful real-stack
path, then reproduced three frontend edge cases plus the assigned fixture-cleanup gap. R3B.2 closes
those findings locally:

- one automatic recovery is bound to logical item/link/source/media identity; renewed URL/expiry
  remains an exact stale-callback fence but cannot create another automatic allowance;
- a required replacement survives overlapping media polling, so the latest applicable failure ends
  pending and exposes a working Retry without reviving deleted media;
- current upload accounting includes the failing file even when validation, upload intent or direct
  storage failure leaves no retained media ID, as well as later skipped files;
- isolated fixture cleanup attempts every exact key, reports precise retry targets, exits nonzero on
  incomplete storage cleanup and prevents seed from continuing.

The baseline records `6 failed / 106 passed` Angular and `1 failed / 1 passed` cleanup tests. Final
evidence includes `112` focused and `600` full Angular tests, `3` cleanup tests, optimized web/native
builds and a real isolated path proving two derivative failures stop after one automatic metadata
refresh and recover only after explicit Retry. Exact cleanup completed `17/17`; sole Alembic head
remains `20261029_0067` with no drift. Application backend checks are inherited from R3B.1 because
no application-backend file changed. Production and real user/Catalogue data remain `NOT TESTED`.

## R3B.3 corrective outcome

Independent review accepted all four R3B.2 corrections and then reproduced one remaining Home-only
race: a late shared recovery error could hide a newer unaffected occurrence of the same item in
Search or Recent. R3B.3 closes that finding locally:

- the one automatic refresh allowance remains shared by logical item/link/source/media identity;
- visible failure is scoped to the exact Recent/Search occurrence and URL/expiry transport;
- generation and transport fences decide which occurrence a late success, failure or clearing may
  affect;
- Search and dashboard refresh clear only their own occurrence failures;
- shared success and unavailability remain shared when both original occurrences are still current.

The expected red Home baseline was `3 failed / 13 passed`. Final evidence includes `16` Home,
`116` affected image-component and `604` full Angular tests, lint, formatting, RU/EN parity and
both optimized localized builds. No backend, schema, fixture, style or visible presentation changed;
accepted R3B.2 real-stack/cleanup evidence is inherited. Sole Alembic head remains
`20261029_0067`. Production and real user/Catalogue data remain `NOT TESTED`.

Independent acceptance subsequently closed cumulative R3B at exact HEAD
`57fda5ac552df68854d4a9d5d69e7469307451e4`. The intermediate R3B.1–R3B.3 reports remain
historical records of their local findings and gates.

## R3C outcome

At its local handoff R3C was repository/package `PASS` pending independent acceptance. Cumulative
R3C was subsequently independently accepted at `6dfd3a2...`:

- physical-item identity follows route/query changes in a reused component, with exact load
  episodes fencing stale reads, polls, errors, finalizers and write feedback;
- overview, acquisition, packaging, Tags and characteristics keep independent persisted-field
  baselines; edit/error focus, Cancel, exact section feedback, dirty-only `beforeunload` and an
  accessible Stay/Leave guard preserve drafts without pretending that one save committed all data;
- a validated account-scoped 24-hour session key restores existing Collection, section, applied
  search/filters/Tags, sort, page `24`, view, scroll and physical-item focus. It stores no DTO,
  image URL, credential, private draft or arbitrary return URL;
- server photo primary/order/delete remain distinct keyboard actions on the existing private
  upload/worker pipeline. Deleting primary promotes the authoritative remainder and deleting last
  returns to an eligible Catalogue fallback or truthful placeholder;
- device-local photo primary/order/delete are item-scoped and atomic, legacy metadata normalizes
  deterministically, stale IndexedDB/object-URL results are fenced, and existing Portable ZIP v1.3
  restores `sort_order`/`is_primary` without a new store version or format.

Final evidence includes `138` focused and `621` full Angular tests, lint/formatting, `3,609` EN and
`3,609` RU i18n units, optimized localized web/native builds, `3/3` affected backend integration
tests, one real Ordinary-owner PostgreSQL/Garage/worker/API/browser path and one real IndexedDB RU
offline path. Eight originals were inspected at 1440/768/390/320 in RU/EN Light/Dark. Exact
fixture cleanup completed `16/16` targeted object delete calls and removed two synthetic
private-media rows; the automation stack was stopped. Sole/current Alembic head remains
`20261029_0067` with no drift or R3C migration.

Tested application code is `cfb7ae77b9ddb085cadf8b7a90b12cd809b58dee`; final browser harness
is `b3f52b011f31bb56f5c471afdce700077698d709`. Production and real user/Catalogue/media data remain
unchanged and `NOT TESTED`.

## R3C.1 corrective outcome

Independent review preserved R3C's successful original evidence but found draft, asynchronous
state, return-history and delete-refresh defects. R3C.1 is local repository/package `PASS`, pending
independent acceptance:

- unrelated item mutations and older save responses no longer replace newer unsaved overview
  fields; each section baseline is advanced only for the captured draft version;
- local item/Collection reads and photo operations are identity/generation fenced before state,
  object-URL, feedback, loading or finalizer effects, while completed writes retain their original
  target;
- saved return state beats a stale originating `section` query, and every restored list visit gets
  an immediately usable fresh immutable key. Retention remains account-scoped, 24-hour and bounded
  to 32 contexts;
- confirmed media deletion immediately removes the exact card, selection, viewer/grant and action
  state. A failed subsequent list read shows error/Retry but cannot resurrect the deleted row;
- Portable ZIP v1.3 now has explicit regression proof that order `[A, B, C]` and primary `C` survive
  independently with original bytes.

The required-candidate baseline recorded `7 failed / 117 passed`; final evidence records `136/136`
focused and `632/632` full Angular tests, lint/format, optimized localized web/native builds, one
real isolated server path and one real IndexedDB/offline path. The single new 320 px recovery
capture was inspected; R3C's other eight originals are inherited because layout/copy did not
change. Exact cleanup removed two synthetic private-media rows, completed `16/16` object deletions
and stopped the temporary stack. Sole/current Alembic head remains `20261029_0067` with no drift.

Tested application code is `04241a42b848666d4e789d584639d5f7e8edc7fd`; final browser harness is
`cd9b15bdde4df024b915534c02137a116bb6eace`. Production and real
user/Catalogue/media data remain unchanged and `NOT TESTED`.

## R3C.2 corrective outcome

Independent review accepted R3C.1's original four finding groups and Portable v1.3 proof but marked
cumulative R3C.1 `NEEDS FIX` for two remaining cases. R3C.2 was local repository/package `PASS`
and cumulative R3C was subsequently independently accepted at `6dfd3a2...`:

- switching local editor A → B now removes A's gallery/selection/viewer before B is actionable,
  releases only abandoned URLs and exposes honest current-item loading/error/Retry; obsolete
  failures are ignored and same-item refresh remains separate;
- the Collection-name link now opens the item's current Collection/current authoritative section
  without an unrelated origin snapshot, while the ordinary top return action still restores the
  captured source search, section, view, page, scroll and focus;
- accepted R3C.1 draft, deletion, late-operation, Collection-read, immutable-history and Portable
  v1.3 behavior remains unchanged.

The exact required-base baseline recorded `3 failed / 96 passed`; final evidence records `139/139`
focused and `635/635` full Angular tests, lint/format, optimized localized web/native builds, one
real isolated server path and one real two-item IndexedDB/offline path. The single new 320 px
boundary capture was inspected. Exact cleanup removed two synthetic private-media rows, completed
`16/16` object deletions and stopped the temporary stack. Sole/current Alembic head remains
`20261029_0067` with no drift.

Tested application code is `41da37393245fd4a0e1b630b33fd64f98771243c`; final browser harness is
`c701064dfbb136074e61ccdc0675830879a5784d`. Production and real user/Catalogue/media data remain
unchanged and `NOT TESTED`.

## R3D outcome

Cumulative R3C is independently accepted at the required R3D base
`6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`. R3D completed locally, but independent review marked
it `NEEDS FIX` for canonical Collection/category replay, legacy-link precedence, compatible
absence filtering, closed-filter recovery, expanded-panel geometry and bounded evidence gaps:

- the existing owner-private one-Collection list now supports inclusive acquisition/production
  interval overlap, known/unknown/missing dates, exact model/personal issue/seller, acquisition/
  seller/price presence and currency-qualified price ranges;
- acquisition-date, Acquisition-price and seller sorts are null-last with stable physical-item-ID
  ties; existing natural model-number ordering and prior dimensions remain;
- URL parameters are the applied state before the first request; advanced drafts wait for Apply,
  while chips, Clear, Refresh, reload, Back/Forward, item return and legacy return-context
  compatibility preserve one coherent query and fence late responses;
- Owner-approved optional private `CollectionItem.issue_number` has server/editor/local/import/
  readable-export/Portable v1.3 parity without Catalogue inference, uniqueness, backfill or public
  DTO expansion;
- Owner-approved **Acquisition price / Цена приобретения** covers recorded price for every
  acquisition type, requires explicit currency for range/sort, treats zero as present and leaves
  Analytics purchase-only with no FX.

Sole head `20261030_0068` adds only nullable `VARCHAR(64)` and passed local downgrade/old-row
preservation/upgrade/drift checks. Relevant backend gates report `79/79`; focused Angular
`159/159`; full Angular `639/639`; RU/EN `3,658 / 3,658`; real isolated browser `1/1`; optimized
localized web/native builds pass. The initial bundle is `680.55 kB`, `+2.27 kB` from the accepted
R3C.2 baseline; inherited warnings remain and no hard budget changed or failed.

A guarded 10,000-item dataset kept every measured 24-row page at five SQL statements and measured
large-page latency at `13.707–16.906 ms`; representative plans completed in `2.937–3.653 ms` and did
not justify another index. Seven settled originals across RU/EN, Light/Dark and 1440/768/390/320
were inspected. Exact fixture cleanup left no targeted accounts/items/acquisitions, completed
`6/6` known object deletes and stopped the temporary stack.

Tested application code is `f5d63bdc99725e711e430ccd2e3f21a08c8c8b92`. Production and real user,
Catalogue, Collection and media data remained unchanged and `NOT TESTED`. At that R3D report
checkpoint, R3E/R3F had not started.

## R3D.1 corrective outcome

At its local closeout, R3D.1 was repository/package `PASS`, pending independent acceptance:

- canonical replay signs and requests the route's target Collection; real A → B → Back A →
  Forward B retains each Collection-local category without an intermediate unfiltered request;
- canonical `collection` state wins over a compatibility key, while valid legacy
  `collectionId + returnContext` links still restore their bounded snapshot;
- `acquisition_state=missing` permits compatible missing date/seller/price facets and
  seller/acquisition-date sorts, while exact/present/range/currency/price-sort contradictions
  retain bounded `422` responses;
- acquisition-price recovery opens Filters, focuses currency and returns the visible sort control
  to the actually applied sort; an explicit currency then enables real decimal price ordering;
- expanded filters use a full-width second row on desktop and bounded single-column mobile layout;
- new/legacy Portable v1.3 issue evidence covers server → local → server, absent-key null restore
  and offline local editing without a format or schema change.

Final gates report affected Angular `145/145`, full Angular `645/645`, PostgreSQL `14/14 + 2/2`,
real browser `1/1 + 1/1`, RU/EN `3,658 / 3,658`, Ruff/format/mypy/lint and optimized web/native
builds passing. Initial bundle is `680.96 kB`, `+0.41 kB` from R3D. Sole Alembic head remains
`20261030_0068` with no drift.

The corrected 10k evidence compares datasets, not 10k-row pages. Page sizes `1` and `24` both use
five SQL statements and report the same total; the representative count plan completed in
`3.276 ms`. Four settled originals across RU/EN, Light/Dark and 1440/768/390/320 were inspected.
Exact fixture cleanup completed `8/8` object deletes, left no targeted accounts and stopped the
automation stack.

Tested application code is `82ec792dcb6c2683f8122a902ec5e2a888e52318`; browser/evidence harness
is `14cf89a9ae70a628d017d6cabf6652d0b7f14c6f`. Production remains unchanged and `NOT TESTED`.
Independent review subsequently accepted cumulative R3D/R3D.1 at
`4596932b3ee4483db8797cfaa986fe3ad842058b`.

## R3E outcome

R3E originally closed as local repository/package `PASS`; independent review retained its results
but later marked it `NEEDS FIX`:

- the existing `/collections` workspace now browses one, selected several or all owned server
  Collections without a second list system;
- the shared owner-private query applies the accepted R3D filters, sorts, totals and stable item-ID
  ties before page bounds; returned-page image enrichment remains set-wise;
- selected scope accepts `1..50` unique UUIDs with a separate `100` raw-value cap, validates the
  entire owner set once and rejects malformed/incompatible/mixed-owner scope without partial data;
- the scope chooser has independent draft Apply/Cancel, compact names/counts, exact categories,
  explicit Quick Add destination and no hidden multi-scope settings target;
- canonical URL and bounded account-scoped return context preserve normalized scope through
  refresh, Back/Forward and ordinary item Return, while the item Collection link remains an
  explicit single-Collection destination;
- full-scope generations fence obsolete item/category/count responses, errors and finalizers;
- seller whitespace is normalized before acquisition-conflict validation, closing the R3D.1
  carry-over without weakening real seller/price/detail contradictions.

Final gates report focused PostgreSQL `3/3`, focused Angular/Router `70/70`, full Angular
`653/653`, real isolated browser `1/1`, RU/EN `3,668 / 3,668`, Ruff/mypy/lint/format and optimized
web/native builds passing. Initial bundle is `682.61 kB`, `+1.65 kB` from accepted R3D.1;
inherited warnings remain and no hard budget changed.

The 10k fixture kept selected pages at six SQL statements and All at five for page sizes `1/24`.
Large cold/warm observations were `20.579–40.349 ms`; the disclosed first small cold request was
`208.456 ms`. Count and ordered-page plans executed in `6.102 ms` and `6.916 ms`; no index was
justified. Four final RU/EN, Light/Dark, 1440/768/390/320 originals were inspected. Exact cleanup
completed `6/6` object calls, left fixed synthetic users/Collections/items at zero and stopped the
isolated stack.

Backend implementation is `c565940913a68eed9805b633746cfb09b7e8575c`; tested application and
browser harness is `cca2370083dddf2a6c0286bf8a1c3bd2c80b5019`. Sole Alembic head remains
`20261030_0068` with no drift. Production remains unchanged and `NOT TESTED`. At that checkpoint,
R3F had not started.

Independent review retained those successful R3E results but marked the package `NEEDS FIX` for
two bounded defects: rejected canonical scope could be revived or replaced by a fallback through
ordinary controls/late async work, and the owner read filter rejected an inactive category that
remained legitimately assigned to an existing item.

## R3E.1 corrective outcome

R3E.1 closed locally as repository/package `PASS` and was subsequently independently accepted as
the cumulative R3E checkpoint `6b860f64352ee2275270a75b873939e93bb1e7b7`:

- invalid/unavailable requested scope now remains a distinct authoritative recovery state until a
  deliberate valid chooser Apply or real valid navigation; Retry, Refresh, Clear and other
  scope-dependent controls cannot request or serialize All/default/previous scope;
- a single navigation/lifetime boundary fences Collection-list, category/definition metadata and
  item continuations, including stale success, error and finalizer paths after invalid navigation,
  another scope or destruction;
- valid A → invalid URL → Back/Forward restores the correct page even when A repeats the last valid
  semantic signature; transient errors on valid scope keep ordinary Retry;
- selected draft over `50` choices is visible and blocked rather than silently truncated; server
  limits remain `50` unique / `100` raw;
- existing inactive category assignments remain exact readable filters in singleton, selected and
  All owner views, while active-only create/changed-assignment rules remain unchanged.

The required red baseline reported `5 failed / 45 passed` frontend and one failing PostgreSQL
endpoint test. Final gates report focused Angular/Router `77/77`, full Angular `660/660`, focused
PostgreSQL `4/4`, real isolated browser `1/1`, RU/EN `3,669 / 3,669`, Ruff/mypy/lint/format and
optimized web/native builds passing. Initial bundle remains `682.61 kB`; Collections lazy chunk is
`143.97 kB`. The R3E 10k evidence is inherited because page/count/enrichment query shape did not
change. Two changed-state originals were inspected. Exact cleanup deleted `6/6` known objects,
left target synthetic users/Collections/items/categories at zero and stopped/removed the isolated
stack and volumes.

Tested application is `e7a424b2ec07923b85252b058aee6e5291e80f90`; browser/evidence harness
is `68508db9fb6d98aded586ae007e09fc91b20a9e6`. Sole/current Alembic head remains
`20261030_0068` with no drift. Production remains unchanged and `NOT TESTED`. Independent review
subsequently accepted cumulative R3E/R3E.1 at
`6b860f64352ee2275270a75b873939e93bb1e7b7`.

## R3F outcome

R3F retains its original local repository/package `PASS`. Independent review marked it
`NEEDS FIX` for settings discarded by scope-chooser open/cancel, settings-only Apply silently
depending on choice metadata, misleading selected membership under partial choices, and a bounded
second label-lookup race:

- the existing Analytics endpoint and page now support All, one legacy Collection or an explicit
  set of `1..50` owned Collections (`100` raw-ID cap), with deterministic UUID normalization and
  complete ownership resolution before any labels or metrics;
- every existing report section uses the selected physical-item membership predicate in
  PostgreSQL while preserving lifecycle/archive/deletion, purchase-only money, date precision,
  per-currency valuation and Collection-local category identity;
- selected Wishlist counts only explicit targets in the set; untargeted entries remain All-only,
  so all-owned selected item aggregates match All while Wishlist may intentionally differ;
- canonical URL state preserves applied scope, period and valuation through refresh and
  Back/Forward; draft Apply/Cancel, exact Retry and generation/lifetime fencing prevent invalid or
  stale work from broadening/relabeling the report;
- the compact RU/EN selector supports same-name identity, the `50`-choice limit and explicit
  recovery from invalid/unavailable sets without sending local/offline IDs.

Final gates report backend Analytics `6/6`, focused Angular `17/17`, full Angular `668/668`, legacy
Analytics Playwright `4/4`, real isolated R3F browser `1/1`, RU/EN `3,679/3,679`, Ruff/mypy/lint/
format and optimized web/native builds passing. Initial bundle is `685.22 kB`; Analytics lazy
chunk is `40.99 kB`; inherited warnings remain and budgets/optimization are unchanged.

The guarded 10k run used `45` statements for legacy `scope=collection` and directly measured
selected sets of three/five IDs (`43` for All). Its first/second measured passes were not proven
cold/warm cache states; its EXPLAIN inputs were separately handwritten representative SQL rather
than captured endpoint statements. Responses were `6,848–9,843` bytes and representative plans
were around `1.84/1.50/5.39 ms`; no index or migration was justified. Four RU/EN Light/Dark
originals at 1440/768/390/320 were inspected. Tested application
and browser harness is `822cb31a1fb614425a3ac06937f51fca02e848d9`; sole/current Alembic head
remains `20261030_0068`, with no drift. Production remains unchanged and `NOT TESTED`.

## R3F.1 outcome

R3F.1 received local repository/package `PASS` and was subsequently independently accepted with
the cumulative planned functional R3 scope at
`a413214f18c47896f735bf104e9297cb99889d2d`:

- period/valuation settings survive chooser open, repeated open, Cancel, Close and Escape while
  chooser scope edits remain independently discardable;
- settings-only Apply can use the exact normalized applied scope confirmed by the current report
  while choice metadata is pending/failed, but new/unconfirmed scope remains fail-closed;
- main-page validation is visible, and A+B remains two Collections with empty/partial/stale choice
  metadata;
- incomplete backend second label lookup returns whole-request non-disclosing
  `404 RESOURCE_NOT_FOUND` rather than `KeyError` or partial output.

The exact-base red evidence is frontend `5 failed / 18 passed` and backend `1 failed / 1 passed`.
Final gates report backend `8/8`, focused Angular `24/24`, full Angular `675/675`, mocked Analytics
Playwright `4/4`, real isolated browser `1/1`, RU/EN `3,681/3,681`, Ruff/mypy/lint/format and
optimized web/native builds passing. Initial bundle is `685.29 kB` (`+0.07 kB` from R3F) and the
Analytics lazy chunk is `43.03 kB` (`+2.04 kB`); inherited warnings remain and budgets are
unchanged. Two originals were inspected. Exact cleanup completed `6/6` known object deletes,
found all checked fixture row counts at zero and removed the isolated stack/volumes.

Tested application is `f0f76708b6eb8e6c2f75e7b90fb296147bdff19c`; browser/evidence harness
is `e4c658bd603909eed143d821d340c95a51affd7e`; sole/current Alembic head remains
`20261030_0068` with no drift. Production remains unchanged and `NOT TESTED`.

Independent acceptance checked the exact GitHub diff and branch HEAD, raw evidence, evidence ZIP
checksum/payload manifest and both originals. It also used a bounded control script containing 16
verbatim component methods; that script is a source-level control, not another Angular/browser
suite. The earlier R3F independent `NEEDS FIX` and the R3F.1 historical local-acceptance-pending
report remain accurate records of their respective dates.

## R4A outcome

R4A is a documentation/source-discovery package `PASS`. It changed no application source, schema,
migration, runtime configuration, dependency, test or data. At that historical checkpoint, the
source-backed contract was created and
[ADR-R4-001](adr/ADR-R4-001-recoverable-mistaken-entry-removal.md) remained
`PROPOSED — OWNER DECISION REQUIRED`; the Owner subsequently accepted it for R4B.

Discovery confirms that disposition/correction, terminal archive, 30-day Recently Deleted,
same-identity restore, exact-generation worker purge, private-media retention and deletion-aware
list/Analytics/public/share/Exchange projections already exist. The bounded conflict is narrower:
an owned curated or duplicate item entered by mistake cannot use recovery without fabricating a
terminal disposition and archive.

R4A recommends an explicit mistaken-entry exception on the existing recovery pipeline, without a
new lifecycle or fake disposition. It also records two compatibility boundaries that must be fixed
or explicitly scoped in a later implementation: server Portable restore can copy deletion
timestamps without creating a purge job, while local IndexedDB deletion is immediate and has no
Recently Deleted/background worker. R4A itself approved or implemented no runtime policy; later
R4B–R4B.3 outcomes are recorded separately below. Alembic at R4A remained `20261030_0068`;
production was unchanged and `NOT TESTED`.

## R4B / R4B.1 / R4B.2 / R4B.3 outcome

R4B implemented the approved ADR-R4-001 mistaken-entry path and migration `20261030_0069`. Its
original local results remain valid historical evidence, but independent review marked the package
`NEEDS FIX` at `248e5266fe94b41fded83c1a2dab29d65d637948`: overlapping Portable attempts shared
object keys, list mutation callbacks were not navigation-bound, and a known historical deletion
generation could reach an uncontrolled uniqueness conflict.

R4B.1 closes those findings locally. Portable uploads now use per-attempt object namespaces and
reference-aware exact cleanup; a losing/stale attempt cannot overwrite or delete committed media or
rewrite a completed result. Known historical deletion generations return stable
`409 DELETION_GENERATION_REUSED`. List removal/restoration adopts the confirmed response before an
independent read refresh and fences every callback by component/navigation/signature lifetime, so a
late A outcome cannot alter B, Back/Forward or destroyed state. The bounded UX correction adds
deliberate dialog focus, truthful enabled styling, concise consequences and an explicit expired
recovery state while preserving immediate local deletion.

Final local evidence at tested application/browser harness
`28f01906769a52f584df429f52300e00bc7c16cd` includes backend `10 + 23 + 2 + 2` focused passes,
focused/full Angular `159/159 + 683/683`, i18n `3,697/3,697`, optimized web/native builds and one
real isolated PostgreSQL/Garage/worker/browser journey. Sole/current Alembic head remains
`20261030_0069`; no schema change or migration was added. Independent R4B.1 acceptance is recorded
as `NEEDS FIX` for the cancellation boundary below. Production remains unchanged and `NOT TESTED`.

Independent review accepted R4B.1's correction groups but retained `NEEDS FIX` at
`9a147c7e751cbe123305615de2166e79383e12a9`: worker lease-loss cancellation could bypass cleanup,
and a blocking S3 `PUT` delegated through `asyncio.to_thread` could complete after an immediate
delete. R4B.2 shields and settles the actual write before exact reference-aware cleanup, always
re-raises cancellation, preserves database-adopted media and records exact restore/attempt/key
identity when cleanup must be deferred or retried. It adds no schema, general cleanup queue or
product-policy change.

R4B.2 final direct evidence at backend application `e5180da` and browser/evidence harness
`452ba17` includes the exact-base `3 failed / 1 passed` red baseline, five green cancellation
regressions, one final non-overlapping selector command with `23 passed`, Ruff/mypy, one real
isolated browser journey and two inspected settled Dark originals. Independent review accepted its
continuing-`PUT`, deferred-write, exact-identity, owned-lifecycle, visual and evidence corrections,
but records R4B.2 `NEEDS FIX` at `0d5d2bc...`: cleanup could query references and delete objects
while SQLAlchemy's shielded PostgreSQL transaction exit was still committing them.

R4B.3 gives database adoption its own task and makes cleanup wait for its conclusive commit or
rollback outcome. A bounded unknown outcome retains exact restore/attempt/key identity and is
reconciled by a strongly referenced task; ambiguity never becomes proof of rollback. The actual
PostgreSQL/Garage exact-base regression failed with cleanup first and all four committed objects
missing. The corrected commit, rollback and deferred cases pass `3/3`, all cancellation cases pass
`8/8`, and the final exact selector set passes `26/26` at tested backend application
`7471f434d361ec2d6f9a47d41c27e481a84f9f59`. Ruff format/check (`470` files), strict mypy (`177`
sources) and Alembic current/heads/drift pass; sole/current head remains `20261030_0069`.

Frontend application and harness are unchanged, so Angular `683/683`, RU/EN `3,697/3,697`,
optimized web/native builds, one real browser journey and the two settled Dark originals are
inherited at exact R4B.1/R4B.2 provenance rather than rerun. Independent review accepted R4B.3 and
the corrected cumulative R4B implementation at
`137776238ab4e5b88c3a98e57994c406ca7a5776`. Historical R4B/R4B.1/R4B.2 `NEEDS FIX` records remain
unchanged. Production remains unchanged and `NOT TESTED`.

## R4C closeout outcome

R4C is a documentation/source-review local `PASS`. It reconciles the current R4 capability matrix,
exact-generation repeat/restore wording and accepted versus historical evidence without changing
runtime code, tests, schema, migrations, dependencies, styles or translations.

`AUD9-012` receives disposition **B**. Current source and existing tests establish separate actions
for recording an exchanged disposition, offering an owned item, and contextually discovering or
contacting another collector. Negotiated cross-account/multi-item transfer remains deliberately
absent. The private Role UX source was retained by R0 only as an archive hash, so the original
route, actor, lifecycle/profile/capability state and intended action cannot be reconstructed from
the normalized backlog row. The finding remains open only as a bounded role/action evidence gap.

Accordingly, corrected R4B is independently accepted and R4C is complete locally, while overall R4
functional closeout remains `PARTIAL` pending that exact verification. Immediate local deletion is
the approved R4B distinction; recoverable local deletion remains a separate product decision and
does not silently become server parity. The accepted in-process Portable reconciliation still does
not claim abrupt host/process-loss safety. Sole Alembic head remains `20261030_0069`; production is
unchanged and `NOT TESTED`.

## R4D public Exchange action outcome

Independent review accepted R4C at `303b49c173827c82e49a71768d500624ade48543` and authorized the
bounded current `AUD9-012` acceptance contract. R4D is a local `PASS` at tested application/browser
harness `c71a37f2176db2819eb21fc4da7d4195eef82ba7`; later independent repository/source review accepts
R4D and cumulative functional R4 at `701539cda981590eddb3ebdd98bae2eda6a4211f`.

The exact-base API regression and real browser reproduced one current inconsistency: an
authenticated collector without an active current-consent public profile received
`proposal_state=available` and a **Propose exchange** action even though direct messaging rejected
the sender. The set-wise public-offer projection now applies the existing sender-profile contract
before advertising the action. It keeps the offer readable, uses a generic unavailable state,
leaves send-time validation authoritative and adds no public field, transfer engine, schema or
broader permission.

The real isolated journey verifies owner offer enablement, eligible direct PublicItem/Profile/
Catalogue contact, cancellation without a message, one explicit exact-context send, Guest/self/
no-profile/blocked boundaries and stale withdrawal with the draft retained. Focused backend
integration is `20 passed`, focused Angular is `38 passed`, and the real browser is `4 passed`.
Sole/current Alembic head remains `20261030_0069` with no drift. Production is unchanged,
`NOT TESTED` and `NOT DEPLOYED`.

Those runtime counts remain the supplied execution report, with test/harness source reviewed
independently. The reviewer did not rerun the stack or inspect the raw evidence ZIP/original
screenshots. The browser proves cancel-time focus restoration, not Tab/Enter activation; exact
context policy also relies on the backend regression; its constant `private_sentinel_exposed` flag
is not an independent privacy assertion; and residual-zero cleanup is attributed to actual
residual-query evidence rather than intended cleanup counts.

## R5A social/discovery/Saved contract outcome

R5A is a documentation/source-discovery local `PASS`. It changes no application, test/harness,
schema, migration, dependency, infrastructure, style, translation or runtime configuration. No
stack, runtime test, build, database drift, benchmark or screenshot campaign is run.

See the [R5A package](packages/R5A-social-discovery-unified-saved-contracts.md),
[run report](reports/2026-10-31-R5A-social-discovery-unified-saved-contracts.md) and
[source-discovered contract](design/R5-social-discovery-saved-contracts.md).

At the R5A checkpoint, source confirmed optional consented profiles, outgoing private Following,
legacy Feed, Community Posts/discussion, direct and contextual Exchange messages,
blocks/reports/notifications, and both private save stores already existed. Missing/inconsistent
scope was narrower: no opt-in
directory, no incoming follower presentation, no recipient policy for a new ordinary conversation,
a Profile Message action that does not preflight the sender's own active profile before Compose,
inconsistent block integration between base Follow/legacy Feed and Community/messaging, and no one
aggregate Saved read/UI over `SavedPublicContent` plus `SavedPost`. Server-authoritative Send still
fails closed for a no-profile sender; the Profile action is a presentation/preflight gap, not an
authorization bypass.

[ADR-R5-001](adr/ADR-R5-001-discovery-followers-incoming-messages.md) recommends authenticated
default-OFF discovery, private incoming follower presentation, no public graph/count, symmetric
block suppression and `people_i_follow` as the default for new ordinary conversations while live
Exchange offers remain separately contactable. At R5A this remained
`PROPOSED — OWNER DECISION REQUIRED`; R5C/R5D later accepted and implemented the bounded decisions.

[ADR-R5-002](adr/ADR-R5-002-unified-saved.md) preserves the Owner-approved one Saved destination
and accepts a typed deterministic aggregate over existing rows, neutral removable unavailable
entries, source-specific unsave and URL/return continuity without Wishlist, Catalogue bookmarks or
data migration. R5B.1 does not change those accepted semantics.

R5A was subsequently accepted at `4f208dc74426c769655c593aca6e00a5507b40ac` for documentation
and source discovery only. Its historical no-runtime-evidence statements remain correctly scoped.

## R5B Unified Saved outcome

R5B recorded local `PASS` at tested application/browser harness
`35eed81a077790e89a37fe9430fe845353814fae`, then independent review marked the implementation
`NEEDS FIX` for four bounded findings. Its accepted ADR-R5-002 product/architecture boundary
remains unchanged: one private `/saved` workspace over the unchanged `SavedPublicContent` and
`SavedPost` stores.

The new owner-qualified SQL aggregate provides All/Items/Collections/Posts, deterministic typed
keyset traversal, exact private totals, page-bounded current-policy enrichment and detail-free
neutral unavailable rows. Typed removal dispatches to the exact owner source relationship. Post
removal reuses `COMMUNITY_SAVE_CHANGED`; Community OFF permits only neutral listing/removal and
never projects Post content or enables new saving. Wishlist, Catalogue bookmarks, source schemas,
IDs/timestamps, account-erasure/export boundaries and hard-delete cascades are unchanged.

R5B.1 corrects the implementation at frontend application
`1bcae640a22e19b4a433b78525c57559d24e3bdc`, browser/evidence harness
`e388fe29c438d312161b5b4ad8f468390c9e19e5` and tested backend source
`a053a76834b0f38ca3494c3d69289e8af08f236e`: foreign rows/count/cursor cannot survive a route
change and failed read; Previous uses a bounded account-scoped Saved predecessor rather than
arbitrary browser history; confirmed removal reconciles idempotently without giving a stale
callback another visit's UI; and every affected SavedPost mutation uses one User-first lock order.
Community's duplicate full Saved-post section remains replaced by a compact Posts-filter link.

R5B.1 red evidence is frontend `4 failed / 6 passed` and a deterministic PostgreSQL deadlock.
Final gates are backend `29 passed`, focused Angular `47 passed`, full Angular `703 passed`, real
isolated browser `4 passed`, Ruff/mypy/lint/i18n/build pass and RU/EN `3710/3710`. The R5B 10k
campaign is inherited because aggregate query/enrichment shape is unchanged; it applies to the
recorded one-author/one-viewer dataset without media, not universal production performance. The
R5B.1 fixture creates no storage objects. Sole/current Alembic head remains `20261030_0069` with no
drift and no new index/migration.

The initial bundle remains `685.73 kB`; inherited budget warnings remain visible. The Community
stylesheet remains 4.49 kB, below the unchanged 8 kB hard limit. Changed-file formatting passes.

R5B.1 is independently accepted at `2e8949fce5e45f003cb917ba6951dd4861d085a8`. Production remains
unchanged, `NOT TESTED` and `NOT DEPLOYED`.

## R5C Opt-in Collector Directory outcome

R5C is local `PASS` at tested application/browser harness
`3b8ebe7c62d58eb71a52021c8cd3950127066abb`. Additive migration `20261031_0070` stores an explicit
default-false `PublicProfile.directory_discoverable` preference; owner omission preserves it and
preference transitions are audited without manufacturing consent or activating a profile.

`GET /api/v1/collectors` is Participant-authenticated and SQL-filters active account/profile,
authoritative current publication consent, opt-in, symmetric blocks, normalized query, keyset and
limit before returning only handle, display name and canonical profile path. Angular `/collectors`
adds URL-owned query/page state, bounded account-scoped predecessor/return context and fenced
requests/focus callbacks. Direct public profile policy remains independent.

Executed evidence: `25` focused backend tests; Ruff/mypy; 10,000-profile mixed-eligibility plans
with two SQL statements/page; `718` Angular tests; lint/changed formatting and `3740/3740` i18n;
optimized web/native builds; `2` real isolated browser cases; six inspected originals. Sole/current
Alembic head is `20261031_0070` with no drift. Local fixture cleanup reports zero remaining users,
profiles, Collections and storage objects; it created no storage objects.

R5C is pending independent acceptance. Production remains unchanged, `NOT TESTED`, `NOT DEPLOYED`.
R5D/R5E and later packages are not authorized automatically.

## R5C.1 Collector Search Return Context & Acceptance Corrections outcome

Independent review marked R5C `NEEDS FIX` for the original-list browser Back path; it did not
independently rerun Angular, PostgreSQL or Playwright. R5C.1 is local `PASS` at tested application
and browser harness `74f5a2f9ec627883684b9869870eedee7069996d`.

Activation now associates the bounded account/query/page/visit return key with the exact current
directory history entry, preserves Angular history state and captures departure scroll at the
actual pointer/keyboard event. A fresh direct Back restores exact query/cursor, selected-card focus
and scroll; disappeared results use the heading fallback. Forward and explicit return remain valid,
and the existing generation/account/destruction fences remain intact.

The real PostgreSQL check reproduced a Unicode mismatch and now verifies `İpek` and `ΟΣ` through
the endpoint and a later cursor page under PostgreSQL 18.6, libc provider, `en_US.utf8`. Shared
current-consent consumers are explicitly covered for Saved Post outer joins, aliased comment
replies and dual-profile notifications. Executed evidence is `22` focused backend passes plus one
separate 10k pass, Ruff/mypy, `721` full Angular passes, lint/format/i18n, optimized web/native
builds, two real-browser passes and two inspected originals. Sole/current Alembic head remains
`20261031_0070` with no drift. Exact fixture cleanup reports zero remaining users, profiles and
Collections; no storage objects were created.

Independent review later accepted the bounded R5C.1 navigation/privacy/evidence corrections while
requiring R5C.2 for the remaining Unicode-provider mismatch. Production remains unchanged, `NOT
TESTED`, `NOT DEPLOYED`. R5D/R5E and later packages are not authorized automatically.

## R5C.2 Consistent Unicode Collector Search outcome

Independent review accepted R5C.1's direct-history navigation, activation-time scroll,
account/visit/lifecycle fencing, missing-card fallback, consent-consumer evidence and report
corrections. It retained the supplied `22` backend, `721` Angular and `2` browser passes, but found
that Python full casefold and PostgreSQL 18.6 libc casefold are not generally equivalent. Its
finding was exact-source/provider/documentation analysis, not a new runtime rerun.

R5C.2 is local `PASS` at backend application/test harness
`979e07628fc130e2b69f789963c5544d6e97934d`. Directory display-name matching now uses NFKC,
collapsed whitespace, lowercase, explicit U+0307 removal and final-`ς` to `σ` mapping on both the
query and SQL expression. Real endpoint fixtures verify `Weiß/WEIẞ`, `ος/ΟΣ`, `Νίκος/ΝΊΚΟΣ` and
`İpek/İPEK`, page-size-one original/canonical cursor traversal and unrelated-query 422. Plain
`weiss` remains distinct from `weiß`; no fuzzy, transliteration or accent folding was added.

Executed evidence is one red and one green real-PostgreSQL endpoint matrix, `22` affected backend
passes, one separate 10k pass, Ruff/mypy and sole/current/no-drift Alembic `20261031_0070`. The 10k
run retained two SQL statements/page and `2,626/2,634 B`, measuring `173.27/38.39 ms`. Frontend
source/build configuration is unchanged, so R5C.1's `721/721`, `3740/3740`, optimized web/native,
two browser passes and screenshots are inherited under the approved conditional gate. Exact
cleanup left zero synthetic rows; no storage objects were created; package containers/network/
volumes were removed.

R5C.2 is pending independent acceptance. Production remains unchanged, `NOT TESTED`, `NOT
DEPLOYED`. R5D/R5E and later packages are not authorized automatically.

Independent review subsequently accepted cumulative R5C at
`2a5798fbd7931cbd03caf281dc343a1297988de7`; the paragraph above remains the historical R5C.2
local disposition.

## R5D Private Followers & Incoming Message Policy outcome

R5D is local `PASS` at tested application/browser harness
`85095873f947ce5891250c6510025c32f70f16d7`. Owner-private `/followers` uses a bounded exact
retained-row total, current safe follower identity when eligible and detail-free **Private
follower** otherwise. Exact target-owner removal is idempotent, cannot delete a later refollow and
is neither Block nor notification. No follower identities/counts became public.

Follow, Unfollow, incoming removal and Block now share canonical User-pair lock order. Either block
direction neutrally denies new Follow and suppresses effective legacy Feed, Community follower
audience, pairwise Directory and contact behavior without deleting the edge or changing canonical
public Collection/Item access.

Migration `20261031_0071` adds owner-only `incoming_message_policy`, default
`people_i_follow`. Its direction is recipient → sender; `any_active_profile` and `nobody` are the
other choices. Existing conversations are resolved first and retain live-profile/block send rules.
New ordinary Send atomically rechecks the exact policy/follow/block/profile state, so rejection
leaves no conversation/message. Exact live Exchange remains a separate contextual invitation under
all preferences and stale context cannot fall back to ordinary messaging.

Executed evidence: `47/47` focused PostgreSQL policy/migration/Feed/Community cases; Ruff/mypy;
`50/50` focused and `733/733` full Angular tests; lint/format; RU/EN `3771/3771`; optimized web and
native builds; `3/3` real multi-account browser journeys; eight inspected originals across the
required languages/themes/widths. The 10,000-row incoming fixture used five SQL statements at page
sizes 24/48, with measured first/later 10k pages `13.081/11.912 ms`; this is local synthetic
evidence, not an SLA. Sole/current Alembic head is `20261031_0071`, round-trip is integration-tested
and drift is clean. Exact cleanup left zero synthetic users/follows/conversations/Catalogue items
and zero storage objects.

Independent review subsequently marked R5D `NEEDS FIX` at
`1a46f34b3c7fe2defe7ab7cf78ac946814638dec`; the results above remain the historical R5D local
disposition. Exact-source probes found five groups: stale final-policy evaluation demonstrated by
two schedules, three Followers route/mutation continuity failures and an independent
profile/message-policy draft collision.

## R5D.1 Message Policy Freshness & Followers State Continuity outcome

R5D.1 is local `PASS` at tested application/browser harness
`f6651ceace4361cffcfee3b30388a22024e9f0eb`. The final locked profile read refreshes retained
SQLAlchemy identity-map rows, preventing Send from combining an old recipient policy with a newly
committed Follow. Followers rows, totals, notices and mutation state now belong to the exact route
visit; exact-row reconciliation prevents double decrement, and a failed new cursor never renders
the previous page. Profile and message-policy drafts adopt their own responses independently.

Red evidence records `2` failing PostgreSQL policy races and `4 failed / 12 passed` focused Angular
tests on the exact base. Final evidence records `52/52` focused PostgreSQL/security cases, `17/17`
focused and `739/739` full Angular cases, Ruff/mypy/lint/Prettier, RU/EN `3771/3771`, optimized
web/native builds and `4/4` real isolated browser journeys. The unchanged incoming query boundary
inherits R5D's verified five-statement 10k evidence. Alembic remains sole/current
`20261031_0071` with no drift and no new migration. Exact cleanup and stack removal left no package
rows, objects, containers, volumes or network.

Independent review subsequently accepted corrected cumulative R5D at
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`; the paragraphs above retain R5D/R5D.1's historical
local and `NEEDS FIX` dispositions. Production remains unchanged, `NOT TESTED`, `NOT DEPLOYED`.

## R5E Social Journey Consolidation outcome

R5E is local `PASS` at tested frontend application
`54863d799ebe6836637ae4485dd5001161ffca36` and final browser/evidence harness
`5a2f1bb1682942cd891f57ea0259d74b61045c8f`. A strict account-scoped, 24-hour bounded context now
connects Community, public Profile and Notifications to canonical Post/discussion/Profile/Messages
targets and explicit return. Community/Profile retain at most five cursors; Notifications retains
at most five loaded pages. Canonical deep links work without context; invalid, expired or
account-mismatched keys are ignored rather than becoming authority or arbitrary redirects.

Community feed identity is canonical in the URL, source actions restore bounded pages/scroll/focus,
and late reads/errors/finalizers cannot replace a new feed or route visit. Public Profile Compose
cancel creates no conversation; opening an existing conversation issues no create request; Messages
retains an available source context. Notifications preserve exact anchors/read semantics. Saved
keeps its typed/filter/cursor contract while restoring known Previous on an empty cursor page and
rechecking queued focus after the second animation frame. Legacy Feed and exact Exchange semantics
remain unchanged.

Exact-base Saved evidence is `2 failed / 16 passed`; final evidence is `83/83` focused, `18/18`
Saved and `751/751` full Angular, `50/50` affected PostgreSQL/security, Ruff/mypy/lint/Prettier,
RU/EN `3774/3774`, optimized web/native, `4/4` R5E browser and `4/4` strengthened R5D carry-over
browser journeys. Four originals cover EN/RU, Light/Dark and 1440/768/390/320 CSS px. No backend
query/schema changed, so accepted R5B/R5D 10k evidence is inherited. Sole/current Alembic remains
`20261031_0071`; exact fixture and package-stack cleanup is zero.

Independent review subsequently accepted R5E and cumulative functional R5 at
`36bbf17834489b68d2270ee81c961235d5fb6ade`. It verified the submitted code/evidence lineage,
manifest, raw logs and originals without independently rerunning the complete stack. Historical
R5 `NEEDS FIX` records remain intact. This is not release-candidate or production acceptance;
production remains unchanged, `NOT TESTED`, `NOT DEPLOYED`.

## R6A Shared Design & Accessibility Reconciliation outcome

R6A is independently accepted at `ed88158de27e2652cbe79e950b55670205dd9964` as a documentation/
current-state audit package against checkpoint `36bbf17834489b68d2270ee81c961235d5fb6ade`.
It adds one source-backed design/accessibility authority, a current route/surface inventory,
explicit backlog reconciliation and bounded R6B–R6E implementation contracts. Application, SCSS,
template, translation, dependency, schema and migration source remained unchanged in R6A.

The isolated audit inspected 32 original viewport captures: EN `17`, RU `15`; Light `17`, Dark
`15`; 1440 `8`, 768 `7`, 390 `10`, 320 `7`. No capture had document-level horizontal overflow,
broken media or a navigation error. Axe on 16 representative states reproduced one serious current
dark-Item Edit contrast failure and returned 28 incomplete/manual-review results. Target-size
sampling, the physical-Item heading skip, oversized Saved no-image cards, social/admin mobile
density, Analytics width use and shell/footer/token drift remain explicit R6 work; Firefox/WebKit,
physical devices and screen readers are not claimed.

Guarded synthetic fixtures were removed exactly, and the `oma-r6a` stack, volumes and network were
stopped/removed. Isolated Alembic `heads/current/check` all pass at sole head
`20261031_0071`. Accepted R5E full-suite/build evidence is inherited rather than rerun. Production
remains unchanged, `NOT TESTED`, `NOT DEPLOYED`.

## R6B Global Shell, Navigation & Product Information outcome

R6B is independently accepted at `9da45167d026e9a1900563f650178a4855521ef5`; its tested frontend
application is `9689b6f36de731b05b4070825418660344d3f640`. It implements
the Owner-approved PRD-12 split: authenticated work navigation contains tasks, public/workspace
footers contain the exact six product-information destinations, and local/native contains the
deliberate four-link subset. Apps is Web-first; no About page was added.

The package replaces undefined rust shell references with a semantic terracotta Support role,
preserves System/Light/Dark with monitor/sun/moon semantics, brings compact shell controls to 44 px,
and corrects modal background isolation, conditional ARIA relationships and named language groups.
Contacts configured and unavailable states are both evidenced, closing `AUD9-018` locally. No
backend, DTO, auth/session, capability, PWA, storage, schema or migration contract changed.

Final gates are `26/26` focused and `755/755` full Angular, lint/format, RU/EN `3777/3777`, optimized
web/native at `690.29 kB`, 50 real browser assertions, 13 original captures and 13 Axe scans with
zero violations. The remaining 43 Axe incomplete nodes are manually reviewed gradient/composited
contrast cases. There is no sampled horizontal overflow or broken image. Sole/current Alembic
remains `20261031_0071`, exact fixture residuals are zero and the `oma-r6b` stack/volumes/network
are removed.

At that accepted checkpoint R2-UI-002 Item Edit and all other R6C/R6D/R6E findings retained their
assigned boundaries. Production remained unchanged, `NOT TESTED`, `NOT DEPLOYED`; the subsequent
R6C outcome is recorded below.

## R6C Collector Core & Analytics outcome

R6B is independently accepted at `9da45167d026e9a1900563f650178a4855521ef5`. R6C is local `PASS`
at tested frontend application `0bb4dc37d4865770168a0721f9e68a72d2ef0587`; independent R6C
acceptance remains pending. The package uses shared task/wide lanes and semantic controls across
Home, Collections, physical Item/editor/photos, Wishlist, public Catalogue, Analytics, Transfers
and Account/Profile/Privacy while preserving the accepted R6B shell/IA.

The dark Item primary action now measures above `4.5:1` in normal/hover/disabled states and has a
visible focus outline; the Item heading skip is removed. Media/name/facts/context/actions precede
specialist disclosures without changing separate saves. Photograph/prototype, required/no credit,
processing fallback, delete-last Catalogue fallback and true placeholder states are directly
tested. Wishlist uses redundant outline/filled, text and `aria-pressed` states. Canonical
maker/series plus NAP/Saratov existing group contracts are regression-proved without a taxonomy
change. Analytics uses the wide workspace, reflows on collapse and de-emphasizes lost/disposed
without dropping data or history.

Fresh gates are `211/211` focused and `762/762` full Angular, lint/format, RU/EN `3777/3777`,
optimized web/native at `692.38 kB`, `5/5` bounded PostgreSQL backend regressions, Ruff/mypy,
`23/23` browser assertions plus `4/4` real interaction journeys, 18 inspected originals and 12 Axe
scans with zero violations. Sole/current Alembic remains `20261031_0071`; there is no backend/schema
or migration change. Exact synthetic cleanup and stack removal are recorded in the package evidence.

R2-UI-002, the Item heading finding, AUD7-001, AUD9-014, AUD9-022, PRD-09, PRD-10 and PRD-14 are
closed locally at the proven R6C boundary. OWNER-UX-018/019 are closed locally; OWNER-UX-020 remains
partial for deliberately long independent specialist workflows and final R6E assistive/reflow
review. R6D and R6E remain separate packages. Production remains unchanged, `NOT TESTED`,
`NOT DEPLOYED`.

## R6D Catalogue Administration & Social Presentation outcome

R6C is independently accepted at `253ec4fc2e742b8968edeb98d1690109b5e08730`. R6D is local
`PASS` at tested frontend application `93c5ad77e28d30f746d7428adea7bed440906306` and independently
accepted at `cc9422be4c3cbcd35aa51125113dc1bd959653b7`. It adds no backend product source, DTO, schema or
migration change.

Catalogue administration now uses a calm current/published treatment, task-first narrow audit
hierarchy, predictable status/label/filter geometry and progressive technical disclosure while
retaining every independent publication, rights, merge, batch, Quick Publish, logo and historical
state. Owner mutation actions remain distinct from a calm Reviewer read-only presentation.

Social surfaces now use natural display-name wrapping, compact Followers/Following and Saved
no-image rows, a content-first Community composer, actor-first Notifications and localized RU/EN
counter forms. The exact R6D full matrix covers follower/profile/item/collection/saved-entry;
pre-existing record/variant forms remain separate, and post/comment/result/image are not claimed.
Messages/Discussion/Logos/Duplicates were exercised in populated or representative
states without unnecessary policy/domain rewrites. Real visual review additionally corrected the
Owner Admin accent contrast and item-workspace unavailable-image fallback.

Fresh gates are `143/143` focused and `778/778` full Angular, lint, scoped formatting, RU/EN
`3783/3783`, optimized web/native at `692.57 kB / 162.02 kB`, `10/10` bounded PostgreSQL contracts,
`53` browser assertions, 20 inspected originals and 16 Axe scans. Sole/current Alembic remains
`20261031_0071` with no drift. Exact synthetic cleanup removed all fixture rows/objects plus the
isolated stack and ports.

R2-UI-001/003, AUD9-011/019/020/021, OWNER-SOC-003/004 and OWNER-UX-023 close locally at their
current R6D inventories; OWNER-UX-022 closes only for the explicitly tested affected noun
inventory. OWNER-UX-020 remains partial. Firefox/WebKit runtime, screen readers, full 200% reflow,
Physical/native devices and production remain untested and belong to R8.

## R6E Accessibility & Responsive Visual Closeout outcome

R6E is local `PASS` at tested frontend application
`66f8e0062c3d0b3426a389f8ddd9ffa41ea10a6b`; independent cumulative R6 acceptance remains pending.
It installs only Playwright-matched Firefox/WebKit binaries in the local cache and changes no
dependency, backend, schema, policy or route contract.

The real isolated optimized application passes `77/77` broad cross-browser assertions plus `13/13`
physical-Item PhotoViewer assertions on Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5, with
`23` ARIA snapshots, `23` target samples and `29` inspected originals. A personal photo uploaded
through the real `/items/:id` UI, Garage and worker became `display_image.source=personal` before
the Chromium/WebKit focus, Escape/Close, narrow resize and unavailable-delivery checks. The captures
cover EN/RU, Light/Dark and 1440/768/390/320 risk states without document overflow or broken settled
images.

Four bounded semantic defects were corrected: Community actions, candidate strip and Collections
view switch now use labelled groups; the empty Admin invitations table now has a localized data
cell. Final Chromium Axe has zero violations and no ARIA/table incomplete; the raw `575` remaining
contrast incomplete nodes are clustered and retained. Twelve deterministic gradient-endpoint
measurements across six text roles pass at a minimum `4.59:1`; no material text/control contrast
pattern remains unresolved. Real screen-reader interaction remains `NOT TESTED`.

The documented 200% equivalent matrix passes `14/14` routes and `68/68` supplemental assertions,
including six keyboard journeys, Light/Dark/System and capability presentation. Target sampling
finds zero standalone category-A controls below 24 CSS px. `OWNER-UX-020` is closed as:
**presentation/accessibility slice CLOSED; independent transactional sections intentionally
preserved.**

Final gates are `44/44` focused and `778/778` full Angular, lint, scoped formatting, RU/EN
`3784/3784`, optimized web/native at `692.57 kB / 162.00 kB`, unchanged 4/8 kB budgets and
sole/current Alembic `20261031_0071` with no drift. Exact reverse-order fixture cleanup and removal
of the `oma-r6e` stack/volumes/network left all six package ports absent.

Physical Safari/iPhone, actual VoiceOver/NVDA, native-device runtime, production, deployment,
backup/rollback and exact release-candidate acceptance remain R8 boundaries. R6 is a candidate for
cumulative independent acceptance, not independently accepted by the local package.

## R6E.1 Accessibility Evidence & Mobile Shell Closeout outcome

Independent evidence review retained the R6E application work but found a real mobile Menu Light-
hover contrast defect (`~1.0885:1`) and gaps in theme identity, atomic browser journeys, incomplete
node mapping, target classification and evidence wording. R6E.1 recorded local `PASS` at tested
frontend application `0b4d2ed2f929ffb4b47e11236c9a7261ffbe3e37`; later independent review
marked the package `NEEDS FIX`. The local results below remain historical evidence, not the current
acceptance state.

The shell-specific Menu now controls foreground, background and border without `!important` in
normal, pointer-hover, keyboard-focus-visible and active/open states. Final assertions are Chromium
`44/44`, Firefox `22/22`, WebKit `22/22`; 32 captured state samples have a minimum measured contrast
of `9.6002:1`, and Escape restores the exact opener. The corrected harness hard-fails without
ThemeSelector and records requested/actual theme plus computed canvas/text/control colours.

Fourteen final Axe scans have zero violations. All `240` raw incomplete nodes are mapped to exact
selectors, colours/compositing, ratios, screenshots and dispositions: `240` pass and `0`
unresolved. The repeated Firefox dark Admin scan discovered a separate `2.91:1` active-status
defect; the themed semantic success token closes it in the fixed application.

The atomic PhotoViewer run passes `45/45`: zero initial private media, real UI/Garage/worker
processing, personal DTO/derivative, Chromium/WebKit focus behavior, guest `401`, other-user `404`
and exact one-row/`11/11` object cleanup. Its narrow WebKit unavailable-image capture is explicitly
a UI error-state simulation, not a protected-delivery outage. The fresh Community run passes
`12/12`, creates a unique `201` post, exercises reaction/save/discussion/return and leaves exact
post/reaction/save residual counts at zero.

The reflow evidence is explicitly **200%-equivalent geometry**, not actual zoom: all 14 route
families pass `171/171` strengthened checks and retain distinct originals. The target inventory
contains 625 raw targets and zero failures; Collection-title anchors now measure at least 24 CSS
px. Actual browser/text zoom remains open/deferred.

Final repository gates are focused Angular `93/93`, full Angular `778/778`, lint/format/diff pass,
RU/EN `3784/3784`, optimized web/native `692.87 kB / 162.13 kB`, unchanged 500 kB initial warning
and 4/8 kB component thresholds, exact PostgreSQL role/privacy `2/2`, and sole/current Alembic
`20261031_0071` with no drift. R6D documentation now claims only the proven full counter matrix:
follower/profile/item/collection/saved-entry; pre-existing record/variant remain separate.

Exact fixture/object cleanup passed. The `oma-r6e1` containers, volumes and network were removed,
and ports `18110`, `13910`, `11035`, `18035`, `55442`, `14310` are absent. Production, actual zoom,
screen readers, physical Safari/iPhone, native-device runtime and release behavior remain
`NOT TESTED`. At this historical R6E.1 boundary cumulative R6 was not declared accepted and R7A had
not started; the later disposition is recorded in the current status and R7A outcome below.

## R6E.2 Messages Reflow, Target Geometry & Evidence Repair outcome

Independent review marked R6E.1 `NEEDS FIX` after reproducing one inherited application defect and
evidence-methodology inaccuracies. R6E.2 is local `PASS` at tested frontend application
`38f0cf375333045a8d97cb54d44546ca22a42671`; independent review accepted the bounded Messages
application correction as `PASS` and marked the package `PARTIAL`.

At the exact inherited application, 720×450 CSS/DPR 2 compressed message history beneath the
composer: a click at Report centre hit the textarea. The two-file correction keeps a 34 rem
short-viewport workspace in document flow and gives Report a real 24 px target. The exact green
run has 182 px usable history, no history/composer or Report/composer overlap, no horizontal
overflow and successful pointer/Enter activation. No Messages source changed in R6E or R6E.1, so
the defect is recorded as inherited.

The corrected geometry compares a 12 px target circle with an undersized peer circle or a larger
target's real/effective rectangle, including checkbox-label unions, with a 0.25 px tolerance. Tests
pass `9/9`; the 14 declarative routes pass `194/194` with 895 records and zero failures. This is
**200%-equivalent geometry**, not browser/text zoom.

Exact pre-fix Menu Chromium is `16/17`; final Chromium/Firefox/WebKit are `68/68`, `34/34`,
`34/34`. Fourteen Axe scans have zero violations; all 240 incomplete nodes resolve to 175 pass,
65 not applicable and zero unresolved, with 171/171 owning controls verified.

Atomic PhotoViewer has a canonical `45/45`, including real Garage/worker derivatives, guest `401`,
other-user `404`, Chromium/WebKit focus paths and exact cleanup. One earlier focus wait timed out
after successful processing/cleanup; two immediate full reruns passed `45/45` without application
change, but independent review retained focus reliability as an R6E.3 evidence condition. Atomic
Community is `12/12` and truthfully records Discuss → the same card's stable Open post focus, not
exact source-control focus.

Final gates are focused Angular `8/8`, full Angular `779/779`, lint/Prettier pass, RU/EN
`3784/3784`, optimized web/native `692.87 kB / 162.10 kB`, unchanged 24 warnings and thresholds,
PostgreSQL privacy `2/2`, and sole/current/no-drift Alembic `20261031_0071`. Cleanup found zero
synthetic rows and storage objects, removed the isolated stack and freed all six package ports.

Production, actual browser/text zoom, VoiceOver/NVDA, physical Safari/iPhone/touch, native-device
runtime and release behavior remain `NOT TESTED`. R6E.2 did not establish cumulative R6 acceptance.
R7A/R8 did not start.

## R6E.3 R6 Authority, Evidence Ledger & Focus Reliability Closeout outcome

R6E.3 is local `PASS` on `codex/renovation-r6e3` with the application unchanged at
`38f0cf375333045a8d97cb54d44546ca22a42671`. No application, backend, schema, migration,
dependency, lockfile, budget or product contract changed.

The closeout reconciles this STATUS, the R6 shared contract, DECISIONS, ROADMAP and BACKLOG with
the independent R6E.1 `NEEDS FIX` and R6E.2 application `PASS` / package `PARTIAL` dispositions.
The portable ledger includes the four historical R6E.2 PhotoViewer commands and every retained
R6E.3 setup, infrastructure/auth failure, red/green execution, gate and cleanup with exact command,
working directory, relevant environment, checkout/SHA, resource identity, timestamps, exit code,
log and result artifact.

Three consecutive new-media PhotoViewer runs pass `45/45` each with real Garage/worker processing,
five exact-opener focus traces per run, Chromium/WebKit Escape and visible-Close restoration,
privacy `401/404`, and exact 1-row/11-object cleanup per graph. The original R6E.2 focus timeout is
retained as a non-reproduced observation because no product root cause was established.

The corrected Menu harness records genuinely distinct normal/hover/focus state and passes
Chromium `80/80`, Firefox `40/40`, WebKit `40/40`; this new `160/160` includes added state-validity
assertions and does not rewrite the historical R6E.2 `136/136`. Axe is 14 zero-violation scans,
240/240 evidence-backed dispositions, 175 pass / 65 N/A / 0 unresolved and 171/171 named owning
controls. Target geometry is `9/9`; the 895-record inventory has 559 target-size-eligible records,
91 current-viewport centre hits, 468 eligible offscreen/not centre-hit and zero failures. Reflow is
`194/194` on 14 routes and remains **200%-equivalent geometry**, not actual zoom.

Unchanged-code gates pass: focused Angular `8/8`; full Angular `779/779` in 102 files; lint,
scoped formatting and RU/EN `3784/3784`; optimized web/native `692.38 kB / 162.08 kB` with the same
24 warnings and budgets; PostgreSQL privacy `2/2`; sole/current/no-drift Alembic
`20261031_0071`; Community `12/12`. Final cleanup reports zero synthetic rows/objects, no isolated
container/volume/network and all six ports free.

Actual browser/text zoom, VoiceOver/NVDA, physical Safari/iPhone/touch, native-device runtime,
production, deployment and release-candidate behavior remain `NOT TESTED`. At the R6E.3 package
boundary cumulative R6 acceptance was still pending and R7A/R8 had not started. Subsequent
independent review accepted cumulative R6 at documentation SHA
`64e208acbaf1091ae143f901251096dc058ca6cd` with unchanged application
`38f0cf375333045a8d97cb54d44546ca22a42671`; that later disposition does not rewrite the historical
R6E.3 report.

## R7A Controlled Media Recovery Reconciliation outcome

R7A is a documentation/read-only package on `codex/renovation-r7a` from exact cumulative R6
documentation SHA `64e208acbaf1091ae143f901251096dc058ca6cd`. The application, backend, frontend,
schema, migrations, dependencies, lockfiles, media and storage remain unchanged at application SHA
`38f0cf375333045a8d97cb54d44546ca22a42671` and Alembic head `20261031_0071`.

Owner decision is binding: **R7 is included in the next accumulated release**. R7A does not reopen
that choice. It establishes:

- the current manual CatalogueMedia, selection, suitability and item-publication boundaries are
  suitable downstream foundations;
- an existing `record-candidate` command is only a partial registration foundation because it
  combines attempt, storage, QA, media creation and enqueueing without a complete durable R7
  operation/cancel/rollback/service-identity contract;
- production backend currently makes no image-generator call, while provider/model remain
  provenance metadata and render must stay external/interactive;
- current API authority makes Reviewer global-media access read-only, but the executable historical
  assistant-campaign path still permits Reviewer approval/rejection and must be fenced or converted
  to recommendation-only before any pilot;
- R7 requires a versioned subject/reference/rights/packet/handoff/result/QA/correction/registration/
  recommendation/cleanup chain, deny-by-default service authority, zero-effect dry-run, exact
  idempotency/recovery and a controlled non-production pilot;
- manual upload remains an equal full fallback and no candidate becomes public without the existing
  explicit Owner moderation, selection, suitability and publication checkpoints.

R7A recommends `PROCEED TO BOUNDED R7 IMPLEMENTATION`, pending independent acceptance of the
contract. No implementation stage, provider call, factory run, candidate, database/storage
mutation, pilot, accumulated candidate or R8 work was started.

## R7B Contract, Schema and Authority Foundation outcome

R7A was independently accepted at exact documentation SHA
`4ce9b725dfaf8be7cfd553c61ee88466189d3344`. R7B starts exactly there and records local `PASS` at
tested application/test SHA `ac7b32aa4ee40b6da60a7dd56d38a9a88a467227`.

R7B adds one additive migration, `20261101_0072`, and a typed provider-neutral foundation for the
R7 job, subject/reference/rights/packet, handoff/attempt/result, QA/correction, candidate-
registration, recommendation and cleanup/rollback contracts. Immutable evidence, exact FSM edges,
optimistic versions, idempotency/conflict facts and restrictive foreign keys are enforced in both
the repository policy and PostgreSQL. The historical R7A “17 entities/equivalents” wording is
corrected prospectively: its matrix contains 19 concepts, represented by 15 new domain concepts and
four retained downstream CatalogueMedia concepts.

The non-user authority is deny-by-default and limited to exact named service/worker/recovery
identities and operation families. It grants no Owner credential, private-media access,
moderation, selection, suitability, publication or revocation. The retained historical campaign
apply path now requires active Owner authority before replay or mutation; Reviewer preview remains
read-only. New R7 states never use `published`, and the legacy illustration-job status remains
factory history rather than proof of a public Catalogue projection.

Executed evidence includes the additive migration round-trip/current/no-drift checks, R7
unit/PostgreSQL/security tests, adjacent factory/media/worker regressions, Ruff, mypy and the full
backend suite (`1915 passed`, `2 skipped`, `2 inherited warnings`). No frontend/API presentation
surface changed, so frontend/browser/build gates are explicitly excluded rather than claimed.
Production is unchanged, `NOT TESTED` and `NOT DEPLOYED`.

R7B does not implement candidate-registration execution, provider/research/render handoff, raster
or storage ingress, processing enqueue, Reviewer recommendation UI/API, executable cleanup/dry-run,
pilot, R7C–R7I, accumulated candidate, R8, release or deployment. Independent R7B acceptance and a
separate exact-SHA authorization are required before R7C.

## R7B.1 FSM lifecycle, provenance and lineage corrective outcome

Independent review retained the original R7B evidence but marked the package `NEEDS FIX`. R7B.1
starts exactly from final R7B documentation SHA
`b02ba5dc6d87997771d1a1563dab14123179a7f0`. Required RED tests were committed first at
`ef6348ee0ad87eb6a23bd6ecf0564512a020d31b`; the tested corrective application/tests SHA is
`82d462900e6ca07334cfacd769bfd4e6f95309dc`.

R7B.1 enforces exact initial INSERT states for all eight mutable R7 aggregates, uses typed
edge-specific result payloads, binds outcome facts into replay identity, makes
`correction_required` terminal for the old attempt, and consumes an accepted correction atomically
with exactly one new linked `prepared` attempt. Structural URL canonicalization normalizes only
scheme/host/default ports and preserves case-sensitive path/query meaning. PostgreSQL lineage
triggers now reject mixed job/item/subject/packet/reference/rights/attempt/handoff/result/QA/
registration/media graphs independently of repository validation.

Migration `20261101_0072` is corrected in place because it remains unreleased, unaccepted and not
deployed. No shared/non-ephemeral consumer of its old form was found; every package-owned old-`0072`
database/volume was destroyed. There is no `0073`. Fresh, `0071→0072`, downgrade/re-upgrade,
sole-head/current and no-drift gates pass.

Executed evidence includes the required pre-fix `6 failed, 1 passed` reproduction, `50 passed`
focused R7/Reviewer/factory gate, and full backend suite `1935 passed, 2 skipped, 2 inherited
warnings`; Ruff, mypy, documentation links, Prettier and diff checks pass. The isolated database,
bucket, Docker resources and ports are cleaned after evidence assembly.

R7B.1 recorded local `PASS`, but its later independent disposition is `NEEDS FIX`. It added no
provider/generation, raster/storage ingress, CatalogueMedia registration executor, endpoint/UI or
pilot. Production remained unchanged, `NOT TESTED` and `NOT DEPLOYED`; R7B.2 below is the bounded
corrective checkpoint.

## R7B.2 Durable audit, replay, grant and transition-parity outcome

Independent review retained R7B.1's implemented corrections but marked it `NEEDS FIX`. R7B.2 starts
exactly from `88900daf5a98659bb92046bb6e2a6d8a68f01c54`. Required representative RED tests were
committed first at `ae3617d`; tested implementation/tests SHA is
`55946db978be6eca815edcfdb64c3ac7d0af485d`.

PostgreSQL now creates the exact immutable audit receipt for every accepted transition in the same
transaction and rejects forged/duplicate receipts. Repository replay authorizes before looking up
immutable audit history, so an exact old request remains a replay after later transitions without
rewinding current state. Changed actor, edge, versions, outcome, fingerprint, grant or correlation
conflicts deterministically. Explicit NULL/length/edge/immutability checks close every required
typed-outcome SQL bypass.

Actor kind/authority pairs and every operation family now agree in Python and PostgreSQL. Mutable
children must carry the exact parent job grant; forward child work is blocked under
`cancel_requested`, cancelled and terminal jobs. Correction consumption locks/rechecks job,
attempt, correction, packet and successor in fixed order. Two-session tests prove cancellation-first,
consume-first and duplicate-consume outcomes without partial mutations. Every one of the 18 R7
tables rejects ordinary hard DELETE.

The delete fence does not claim protection against a schema owner disabling triggers or using
`TRUNCATE`; a separately proven least-privilege runtime DB role does not yet exist. Cleanup and
rollback remain explicit compensation FSMs and cannot revive a terminal job. R7B.1 initial state,
typed outcome, URL, lineage, Reviewer and legacy-publication fences remain covered.

Migration `20261101_0072` remains sole/current and is corrected in place because it remains
unreleased, independently unaccepted and has no shared/non-ephemeral consumer. Fresh/upgrade/
downgrade/re-upgrade and no-drift gates pass. Final focused gate is `64 passed`; complete backend is
`1941 passed, 16 skipped, 2 inherited warnings`; Ruff, mypy and final documentation gates pass.

R7B.2 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. It adds no provider/generation,
raster/media/storage ingress, candidate-registration executor, endpoint/UI or pilot. Production is
unchanged, `NOT TESTED` and `NOT DEPLOYED`. R7C has not started and requires independent R7B.2
acceptance plus separate exact-SHA authorization.

## R7B.3 Exact Owner, parent-phase serialization and compound replay outcome

Independent review retained R7B.2's database-owned audit, ordinary replay, mandatory outcomes,
lineage and deletion fences but marked it `NEEDS FIX`. R7B.3 starts exactly from
`3dca538dd105d4f31959a59c035ef7cb298f1f66`. RED tests were committed at
`69996c886d5c0644ad0f3bbefef9a45595d6210f`; tested implementation/tests SHA is
`10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`.

PostgreSQL and Python now require a current active role and exact job-authorized Owner for every
Owner operation. Reviewer remains current-role recommendation-only. Forward child work and
correction consumption require a `running` parent; compensation is limited to cancellation or
terminal phases. Repository and direct SQL paths lock the parent job before child mutation, and
two-session tests prove both parent-first and child-first orderings without partial commits.

Compound correction replay authorizes and resolves its immutable receipt/successor before current
execution gates. Exact retry after later parent state returns one replay with no extra attempt or
audit; every changed actor, lineage, grant, correlation, fingerprint, version, ordinal, checksum,
ceiling or successor fact conflicts. Job-create replay also binds actor and audit correlation.

Migration `20261101_0072` remains sole/current and is corrected in place because it is still
unreleased, unaccepted, undeployed and without a shared/non-ephemeral consumer. Final R7B.3 tests
are `54 passed`; focused R7/Reviewer/factory/migration tests are `118 passed`; complete backend is
`1995 passed, 16 skipped, 2 inherited warnings`; Ruff, mypy and migration gates pass.

R7B.3 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. It adds no provider/generation,
raster/media/storage ingress, candidate-registration executor, endpoint/UI or pilot. Production is
unchanged, `NOT TESTED` and `NOT DEPLOYED`. R7C has not started and requires independent R7B.3
acceptance plus separate exact-SHA authorization at this historical package boundary.

Independent review subsequently retained those useful corrections but found that live role checks
could reuse cached ORM state, generic replay could disclose resource existence, create replay could
return stale state, generation-packet membership was not sealed, rights authority was ambiguous,
zero UUID parity was incomplete and raw direct SQL could deadlock despite the broader lock-order
claim. R7B.4 supersedes only those R7B.3 claims; the historical result and evidence remain intact.

## R7B.4 Packet sealing, fresh authorization and non-disclosing replay outcome

R7B.4 starts exactly from R7B.3 documentation SHA
`888522b8808464a940ea678cd018dba4c45ebae5`. Committed RED SHA
`24638a1eec58a9cad106cfa6609e6804efb4c087` reproduces `10 failed, 1 passed`; tested
functional implementation SHA is `261368b07e629c71e581c7c37105239dc36f2af9`; final
formatted/tested application SHA is `d54454d9c5b86c57cb502ce4895e0bfaf7b98d98`.

Every user-authorized operation now refreshes the current active role before resource or replay
lookup. Generic transitions authorize the exact Owner/non-user grant and parent before loading a
child or receipt, so missing, foreign and known-receipt probes share the same bounded denial.
Create-job replay refreshes the conflicting row instead of returning an identity-map snapshot.

Generation packets now assemble attributed ordered memberships and become immutable only through
an exact Owner seal whose SHA-256 fingerprint is independently recomputed in Python and PostgreSQL.
Attempts, handoffs, factual QA and candidate registration require that exact sealed membership.
Rights evidence accepts only the current exact authorized Owner at this foundation boundary;
unmodelled legal/operator authority fails closed until R7E. All-zero R7 identities are rejected in
both repository and database paths.

Repository/runtime writes preserve parent-first locking. Raw direct child SQL can acquire its tuple
before the trigger obtains the parent and may receive SQLSTATE `40P01`; its supported contract is
complete transaction rollback and retry, never a universal no-deadlock guarantee. Migration
`20261101_0072` remains the sole corrected unreleased/current head; no `0073` was added.

Final gates at `d54454d...` are: R7B.4 `16 passed`, cumulative R7B–R7B.4 `91 passed`, focused
R7/Reviewer/factory/migration `149 passed`, complete backend `2011 passed / 16 skipped / 2`
inherited warnings, Ruff and mypy clean, Alembic one head/current/no drift. Exact teardown evidence
records zero rows in every R7 table and related package fixture tables before removing the isolated
PostgreSQL project.

R7B.4 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. It adds no provider/generation,
raster/media/storage ingress, candidate-registration executor, endpoint/UI or pilot. Production is
unchanged, `NOT TESTED` and `NOT DEPLOYED`. R7C has not started and requires independent R7B.4
acceptance plus separate exact-SHA authorization.

Independent review subsequently accepted corrected cumulative R7B–R7B.4 at exact documentation
SHA `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`. That disposition preserves the historical local
results above and authorizes the exact R7C base used below.

## R7C Provider-neutral candidate registration outcome

R7C starts exactly from accepted R7B.4 SHA
`c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`. RED commit
`a83cc4bd66dcc6102b4165b2f8dec3e780eb1c08` records the missing registration executor before
implementation. Commit `96b31e7ccc9d65ff30cb626fff2afde28b9738e6` implements one internal
operator CLI/application service and the additive `20261102_0073` execution evidence. Later
test/operational-head commits change no R7C application behavior.

The service revalidates current exact Owner authority, sealed packet membership, exact subject,
attempt/handoff/result lineage, current lawful rights, completed technical and factual/visual QA,
unchanged item facts and receipt-bound bytes. It derives deterministic media/job/storage identity
and executes as fixed non-user `r7-orchestrator`. The caller cannot supply actor, grant, authority,
bucket or object key. The created media uses no fake participant submitter and proceeds through the
same normal decoder/derivative worker as manual upload.

PostgreSQL atomically records CatalogueMedia, the normal processing job and the successful R7
registration. Object-storage progress is explicitly staged and verified; pre-commit failure
compensates only exact recorded keys, and post-success temporary cleanup failure remains
append-only cleanup-required stage evidence for exact replay. Same-command replay is stable,
changed facts conflict and exact duplicate item/output registration cannot create a second media,
job or object.

R7C is bounded to `prototype_illustration`. It adds no provider/generator call, general result
ingestion, packet export, Reviewer recommendation, HTTP/frontend surface, approval, selection,
suitability, publication, pilot or production action. Manual CatalogueMedia remains a fully usable
independent fallback with the same downstream Owner gates.

R7C is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production is unchanged, `NOT TESTED`
and `NOT DEPLOYED`. R7D has not started and requires independent R7C acceptance plus separate
exact-SHA authorization.

Independent review subsequently accepted R7C at exact documentation SHA
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`, preserving tested application
`d204ef3506f41a41bbdcfa8098fb6b779bb48d84`. That disposition authorizes the exact R7D base.

## R7D Bounded worker and external/interactive handoff outcome

R7D starts exactly from accepted R7C SHA
`32497288ea79dc34fa902bb3c53a2fa2a9d27edd`. RED commits
`911bdf77263db394962ccd30516402cba2afd042` and
`eb0baf038153d38e4b71038619b9ede9efb01eb7` record the missing handoff/worker behavior and
terminal-parent replay defect. Commit `82583b89f361054321a9b9ce6d882cf7f0513d7f` implements the
bounded service, adapters, CLI and existing-worker handler. Exact tested application is
`fe22f2834c0ca565e63b2c1aceaf95386bf58267`.

One recursive positive schema produces byte-identical canonical provider-visible packets. The
credential-free adapter protocol contains only `interactive_file_v1` and a deterministic local
stub; no live provider or external network call is used. Exact server-derived result/key identity,
decoded raster facts and an encrypted durable queue intent bind the external result.

The existing worker revalidates exact current authorization/lineage and proves its live lease before
storage access and atomic domain commit. Dispatch, acknowledgement, timeout, cancellation and
replay are durable and idempotent; changed facts conflict, stale workers cannot commit, and
cancellation reconciles only the exact key. R7D stops at `accepted_for_qa` and creates no
successful QA, automatic R7C registration, CatalogueMedia or product/publication effect.

Final gates are: focused R7D `14 unit + 7 PostgreSQL/Garage/worker + 4 R7C replay + 1 manual
fallback`; cumulative focused R7B–R7D `57 unit + 137 integration`; complete backend
`2089 passed / 2 skipped`; Ruff/mypy clean; Alembic fresh/current/head/downgrade/re-upgrade/no
drift at unchanged `20261102_0073`. The two skips are existing opt-in SMTP tests outside this
PostgreSQL/Garage-only stack.

At its local closeout R7D was `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production was
unchanged, `NOT TESTED` and `NOT DEPLOYED`. The later independent acceptance and authorized R7E
start are recorded below without rewriting that historical result.

Independent review subsequently accepted R7D at exact documentation SHA
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`, preserving tested application
`fe22f2834c0ca565e63b2c1aceaf95386bf58267`. That disposition authorized the exact R7E base.

## R7E Rights, provenance and QA validation outcome

R7E starts exactly from accepted R7D SHA
`1bd739a89d6f394cb4c27fb413f983ebd9174e03`. RED commit
`8664269dce354fe3e3c21df5378bef521fb346ed` records missing policy execution and the legacy
`allowed` dispatch bypass. Exact tested implementation is
`967f80e2818e3ddcc7c870ce5acfe49ec3e2cccb`.

`r7-rights-policy-v1` permits only complete PD, CC0 or attribution-complete CC BY 4.0 evidence
with explicit transformation use and no restrictions. Ambiguous/custom/incomplete evidence creates
an immutable open legal-review blocker; no qualified resolver exists, and Owner/Reviewer/service/
worker are not treated as legal authority. Source/rights corrections use immutable linear
successors.

One shared validator recomputes exact Owner/item/subject/packet/instruction/reference membership,
current rights and legal blockers for R7D and R7C. Exact passing technical and factual QA is also
required for attempt completion/new R7C registration. QA is local and bounded; the deterministic
factual stub is test-only, and no provider/model call occurs. Receipt HMAC uses a versioned
domain-separated R7 key.

Final gates are: focused R7 unit `76 passed`; R7B integration `91 passed`; R7 migration
`2 passed`; R7C–R7E PostgreSQL/Garage `56 passed`; manual fallback `1 passed`; complete
backend `2116 passed / 2 skipped`; Ruff/mypy clean; Alembic fresh/current/head/
downgrade-re-upgrade/no drift at sole `20261103_0074`. The two skips are existing opt-in mail
tests; R7 Garage tests were enabled.

At the historical R7E closeout, R7E was `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`,
production was unchanged/`NOT TESTED`/`NOT DEPLOYED`, and R7F had not started. The later
independent correction and R7F disposition are recorded below without rewriting that checkpoint.

## R7E.1 Public attribution projection and QA completeness outcome

Independent review retained R7E's useful rights/legal/technical-QA foundation but marked the
package `NEEDS FIX`: R7C discarded mandatory CC BY public credit, one positive factual finding
could yield pass, application completion lacked an explicit exact attempt/result check, and the
source-checksum description exceeded its actual inputs. Historical R7E local results and evidence
remain unchanged.

R7E.1 starts from exact R7E documentation SHA
`11c2efc3d01ce8821eed4c6687d6d82eec2cf6c6`. RED commit
`05b9ce511e413cfb7e8c45da0f1809ea770610ad` records the five expected contract failures. Tested
application `ccfd22aff52ae807f1b9388087706b600ce947f9` implements exact
`r7-public-attribution-v1`, registration v2 evidence and locked revalidation, complete
`r7-factual-visual-qa-v2`, exact attempt/result application lineage and
`r7-source-reference-checksum-v2`. Historical incomplete rows remain preserved and fail closed.

Final evidence is `1433` unit plus `700` integration passes (`2` existing mail opt-in skips), Ruff
and mypy clean, and fresh/round-trip/no-drift Alembic at sole/current `20261103_0075`. An earlier
cumulative attempt with three worker-claim failures is retained honestly; the affected file then
passed `8/8` and the complete integration inventory passed in one isolated final run. No frontend,
provider call, automatic product effect or production action occurred.

R7E.1 recorded `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Independent review subsequently
accepted R7E + R7E.1 at exact documentation SHA
`47846be91f2d858f397210939e61da591002234e`; that disposition authorized the R7F base without
rewriting the historical local package record.

## R7F Protected human-review workflow outcome

R7F starts exactly from accepted R7E.1 SHA
`47846be91f2d858f397210939e61da591002234e`. RED commit
`03587527748bc842dee2e9d0a01fb71cbe6dcf3d` records the missing review service. Tested
application/browser harness `2619c10c445aac5ba8a78a4b33c21b9954fc1629` implements one canonical
v2-only R7 review context/fingerprint, bounded protected queue/detail API, append-only Reviewer
recommendations and role-correct UI in the existing Catalogue media-review workspace.

Reviewer advice is advisory only. Current role is rechecked, exact retry is idempotent, concurrent
recommendations remain one supersession chain, and stale/tampered/v1 evidence fails closed. The
exact authorized Owner uses only existing explicit approve/reject routes; those transactions now
lock and revalidate the complete R7 graph. Approve/reject does not select, mark suitable or publish,
and rejection preserves immutable evidence. Manual media retains its pre-existing path.

Final gates are: cumulative focused R7B–R7F backend `253 passed / 2 explicit S3 opt-in skips`;
manual/public/Quick Publish/campaign regressions `53 passed`; complete backend inventory `2148`
tests collected; full Angular `785/785`; lint, `3846/3846` i18n, formatting, optimized web/native,
Ruff/mypy and Alembic no-drift passed. Real Chromium/Firefox/WebKit plus stateful Chromium produced
`6 passed / 10 intentional matrix skips`; Axe found zero violations and one retained incomplete
item per engine. Three real synthetic candidates proved Owner approve, Owner reject and tampered
fail-closed with zero selection/suitability/publication effects. The exact isolated stack was
removed and all six package ports were closed.

R7F is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production is unchanged, `NOT TESTED`
and `NOT DEPLOYED`. R7G has not started and requires independent R7F acceptance plus separate
exact-SHA authorization.

Independent review subsequently marked R7F `NEEDS FIX`. It confirmed the useful advisory/product-
authority split and zero selection/suitability/publication effects but found that the cached-session
role test was insufficient, actual Garage bytes were not verified, R7 rejection could enqueue
generic deletion, terminal history was not proved after worker drain, and hidden Unicode input was
not fully rejected. The historical result above is retained as its local run record.

## R7F.1 Authority, byte-integrity and history closeout outcome

R7F.1 starts at exact R7F documentation SHA
`b5e2cff381e7555927416deedd8a610b47fc9f16`. RED commits `ab91f3d...` and `9f706e2...` reproduce
cached-session authority (`10 failed / 15 passed`) and actual real-Garage overwrite (`1 failed`).
Implementation `399507c...`, final tested application `90e1f98...` and browser harness
`a9ca702...` add:

- a locked `populate_existing=True` active/non-deleted/current-role check before replay/resource
  lookup for Reviewer and Owner mutations;
- exact-key actual original/thumbnail/gallery/detail validation against recorded facts and the
  existing deterministic media processor before recommend/approve/reject;
- R7-specific rejection quarantine without generic deletion and a sanitized terminal historical
  projection with no fingerprint or controls;
- Unicode `Cc`/`Cf`/`Cs` rejection after normalization while preserving ordinary RU/EN;
- complete Axe incomplete details/manual classification and truthful actual-object/post-drain
  screenshots.

Final gates are focused backend `33/33`, cumulative R7B–R7F.1 `275/275`, affected regressions
`53/53`, complete unit/integration execution `2166 passed / 2 explicit Mailpit skips`, full Angular
`786/786`, `3849/3849` i18n, optimized web/native, Ruff/mypy and sole/current/no-drift Alembic
`20261103_0075`. The real browser phases pass `6` plus `1` scenarios across Chromium, Firefox and
WebKit. Axe has zero violations; its one fully retained `color-contrast` incomplete per engine was
manually resolved against the tested gradient/tokens (minimum 4.59:1), with the remaining arrow
node decorative and `aria-hidden`.

The post-drain fixture proves zero generic cleanup jobs, four retained rejected-candidate objects,
readable recommendation/Owner history, no actionability and zero selection/suitability/publication.
Rejected R7 objects intentionally remain in private quarantine pending separately authorized R7G
durable cleanup evidence. The exact isolated stack/volumes/network were removed and all six ports
were free.

R7F.1 was subsequently independently accepted at documentation SHA `d0f1a6d...`, authorizing R7G
from that exact checkpoint.

## R7G Deterministic dry-run, retry, cleanup and rollback outcome

R7G starts at exact accepted R7F.1 documentation SHA
`d0f1a6ddc99753b1821c27969070bc7735a5372b`. RED `d057f09...` fails `7/7` before the recovery
module exists. Implementation `5ddae7f...` and final tested source `0f34f39...` add:

- strict `r7g-manifest-v1`, canonical `r7g-dry-run-plan-v1`, 10 default/25 hard subject bounds and
  a server-enforced read-only dry-run with no mutation authority;
- exact append-only current-Owner authorization and durable per-target cleanup/rollback facts;
- ordinary-worker lease fencing, 15-minute operation deadline, three-attempt ceiling, explicit
  cancel and fresh unchanged-facts resume/extended-attempt authorization;
- exact-key-only cleanup/rollback with checksum/size/type/ownership/product-effect checks,
  idempotent missing-object recovery and bounded residual outcomes;
- processor/config/Pillow compatibility fencing and a separate read-only data-bearing schema
  rollback preflight;
- additive sole/current Alembic `20261103_0076` because `0075` could not reconstruct exact target
  state after crash/partial execution.

Final gates are focused R7G `20/20`, cumulative R7B–R7G `295/295`, affected manual/public/Quick
Publish/campaign `67/67`, complete unit/integration `2186 passed / 2 explicit Mailpit skips / 2
inherited FastAPI warnings`, Ruff clean and mypy clean over `191` files. Frontend diff is empty;
full Angular passes `786/786`, lint and `3849/3849` i18n pass, and optimized localized web/native
builds pass with the existing `693.18 kB` initial bundle and inherited warnings. Full Prettier
continues to report three inherited unchanged files; R7G does not perform an unrelated formatting
sweep.

Real isolated PostgreSQL/Garage regressions prove deterministic zero-effect dry-run, exact replay,
conflicting facts, changed/missing/unknown objects, storage and DB boundary recovery, cancellation,
fresh resume, three-attempt ceiling, two-worker fencing, processor mismatch, current-product-effect
blocking, exact rejected cleanup, exact failed-registration rollback and readable terminal history.
Empty downgrade/re-upgrade passes; a data-bearing downgrade fails closed and requires preserved
evidence plus compatible forward fix/application rollback.

R7G reported `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`, but independent review marked it
`NEEDS FIX`. The deterministic manifest, read-only planning, exact target inventory and product-
effect fences were retained. Its fresh Owner consent, batch resume, cancellation/lease
linearization, retry ceiling, direct-SQL parity, repeatable snapshot and downgrade claims were not
accepted and are corrected by R7G.1 below. Production remained unchanged, `NOT TESTED` and
`NOT DEPLOYED`.

## R7G.1 Owner authority, batch resume and effect-fencing closeout

R7G.1 starts from exact R7G documentation SHA
`de0ed8835afecfd93effc9f69ee229dc131b5a1c`. Committed RED `e033ace...` produces
`22 failed / 1 passed`. Final application/schema revision `bae5a99...` and final tested source
`c2520df...` add:

- protected Owner-authenticated grant/cancel endpoints using the existing unsafe-request/session
  boundary; the operator CLI consumes exact grants but cannot mint Owner actors or consent;
- action-, manifest-, graph-, subject-, event-, target-, nonce-, expiry- and audit-bound durable
  grants, with stable replay and fresh current Owner/session checks;
- one exact event/job/prior mapping per subject, independent resume and one-successor lineage;
- a durable chain-wide ceiling of three normal attempts plus one separately authorized extension;
- PostgreSQL grant/authorization/target fingerprints, contiguous target-set checks, transition
  triggers and direct-SQL mutation/delete fences;
- one full locked graph revalidation for authorization and one `REPEATABLE READ READ ONLY`
  snapshot for zero-effect dry-run;
- current lease/cancellation serialization at the storage boundary and a real Garage-verified
  conditional same-key copy fence that retains bytes changed after inspection;
- truthful migration policy: `0076` intrinsically blocks downgrade for R7G-owned rows; the wider
  v2-registration/attribution/retained-media check remains a separate operational preflight.

The first cumulative run exposed six compatibility/schema failures while sealing old immutable
R7 history. The correction preserves those legacy rows as immutable history but requires complete
seals for every new/resumed event. Final gates are R7G/R7G.1 `36/36`, cumulative R7B–R7G.1
`318/318`, affected media/publication `67/67`, complete backend
`2209 passed / 2 explicit Mailpit skips / 2 inherited warnings`, Ruff clean and mypy clean over
`192` files. Full Angular is `786/786`; lint, Prettier, `3849/3849` i18n and optimized localized
web/native builds pass. Frontend diff is empty.

R7G.1 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production is unchanged,
`NOT TESTED` and `NOT DEPLOYED`. R7H has not started and requires independent R7G.1 acceptance plus
the separately authorized and qualified pilot preflight recorded above.

Independent review subsequently marked R7G.1 `NEEDS FIX`. It retained the protected Owner API,
subject lineage, attempt ceiling, target inventory, zero-effect dry-run and product-effect fences,
but demonstrated stale-current-facts resume, session/direct-SQL consumption gaps, issued-grant
execution, application-clock authority, non-reissuable invalid grants, the Garage post-copy/delete
race, terminal cancellation, a changed resume-manifest contract and false Prettier evidence.

## R7G.2 Current facts, grant consumption and effect-fence closeout

R7G.2 starts from exact R7G.1 documentation SHA
`2a7e73b5bb44f085cad9c50c8779e8b4e61f084c`. Last test-only RED
`9ad5bbc81bac9b4e729399b3879cdbb7a744dd2f` produces `34 failed`; a separate real Garage test
demonstrates that R7G.1 silently deletes a replacement written after successful conditional copy.
Implementation `942d1698273a5d32b3d6b5643d47b79a4fdba453` and final tested source
`dec5f842427d5f50a53c3591a269d9690006ee4e` add:

- deterministic full current-graph locking/revalidation at grant issuance, grant consumption and
  every worker effect, with whole-request rejection for any stale subject;
- the exact original operation manifest plus a separate strict per-registration prior map;
- separate grant-issuance nonce identity so a fresh authenticated Owner can replace an expired or
  session-invalid unconsumed grant without changing or reopening the operation;
- consumed-and-result-sealed grant before authorization/event/background insertion, plus a
  deferred PostgreSQL invariant for the complete exact result set;
- independent PostgreSQL checks of current Owner, issuing session, grant, action, manifest, event,
  authorization and background parity, repeated by the worker before every effect;
- PostgreSQL-authoritative session/grant/lease/deadline and security-transition time;
- replay-first cancellation authentication and a new-cancellation gate limited to genuinely
  `planned`/`executing` work;
- exact-version-only storage deletion. Garage 2.3 has no safe primitive, so it now retains the
  object as `residual/atomic_delete_unavailable` instead of using copy then unconditional delete;
- truthful bounded `planned -> failed` compensation evidence for a terminal pre-effect failure;
- a separate mechanical commit formatting exactly the three inherited frontend files for which
  R7G.1 had falsely reported Prettier success.

Final gates are R7G/R7G.1/R7G.2 `72 passed / 1 explicit S3 opt-in skip`, separate real Garage
`2/2`, cumulative R7B–R7G.2 `355/355`, affected media/publication `86/86`, complete backend
`2246 passed / 2 explicit Mailpit skips / 2 inherited warnings`, Ruff clean and mypy clean over
`192` files. Full Angular is `786/786`; lint, actual Prettier, `3849/3849` i18n and optimized
localized web/native builds pass. The initial bundle remains `693.18 kB`; budgets and optimization
are unchanged. Alembic full/predecessor/round-trip/no-drift and six data-bearing refusal cases pass
at sole/current amended unreleased `20261103_0076`.

At its local handoff R7G.2 was `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`; production was
unchanged, `NOT TESTED` and `NOT DEPLOYED`. It stated that R7H required independent R7G.2
acceptance, separate explicit at-most-10-subject pilot authorization, exact synthetic allowlist,
eligible rights with no open legal-review cases, approved provider/DPA/retention/privacy terms,
isolated credentials/storage and an exact zero-residual cleanup plan.

Independent review retained R7G.2 evidence as authentic but did not accept the implementation. It
reproduced a commit-after-session/Owner invalidation window, selected-only resume revalidation, an
insufficient deferred result/background linkage and mutable S3 null-version deletion.

## R7G.3 Commit-time authority and versioned-storage closeout

R7G.3 starts from exact R7G.2 documentation SHA
`56d1e7127103a7b335d399868e41dbb3a7e2e41f`. Committed test-only RED
`2c8b57b4c8cd96fc2f58de355af169a21cbcd0f4` produces `22 failed / 10 passed` against the unchanged
R7G.2 application. Implementation `403be669ab28fd23127a6153ae248608aec4ec38` and final tested
source `5effca2b8c86987e78d443a4f442f8a3e8a15c65` add:

- one grant → issuing session → Owner lock order, with immediate and deferred PostgreSQL-time
  revalidation so the two concurrency orderings linearize without partial rows or deadlocks;
- full immutable original-manifest validation at issue, consume and resume, while a separate
  selected map controls only which eligible successors create new effects;
- PostgreSQL-canonical result identity/reference/fingerprint plus exact immutable background-job
  identifier, kind and allowlisted payload linkage at commit;
- destructive storage cleanup only for a non-null immutable version in an `Enabled` bucket,
  followed by an exact-key absence postcondition; unsupported/mutable/older/newer cases remain
  visible residuals; and
- preservation of all prior dry-run, attempt, lease/cancellation, product-effect, Reviewer and
  manual-upload boundaries.

Final gates are R7G–R7G.3 `119 passed / 1 explicit S3 opt-in skip`, deterministic two-session
PostgreSQL `15/15`, real Garage `1/1`, deterministic S3 version contract `12/12`, cumulative
R7B–R7G.3 `398 passed / 4 explicit S3 opt-in skips`, affected media/publication `86/86` and full
backend `2275 passed / 20 explicit opt-in skips / 2 inherited warnings`. Ruff and mypy pass; full
Angular is `786/786`; lint, genuine Prettier, `3849/3849` i18n and optimized localized web/native
builds pass. Initial bundle remains `693.18 kB`; budgets and optimization are unchanged. Alembic
fresh/predecessor/round-trip/no-drift and data-bearing checks pass at sole/current amended
unreleased `20261103_0076`.

R7G.3 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production is unchanged,
`NOT TESTED` and `NOT DEPLOYED`. R7H has not started and requires independent R7G.3 acceptance,
separate explicit at-most-10-subject pilot authorization and the qualified preflight already
recorded by the programme.

Subsequent independent review retained the R7G.3 correction evidence but assigned `NEEDS FIX` for
one delayed maintenance defect: generic terminal-job retention selected immutable R7 authority
jobs, the database correctly rejected their deletion, and startup pruning could stop a worker
before registration/polling.

## R7G.4 Durable authority-job retention and worker maintenance

R7G.4 starts from exact R7G.3 documentation SHA
`a61b785fd8eda1e7a32d0d32383706a31401686c`. Committed test-only RED
`e4ff8f3b72516606654819ad89f447024df5542a` produces `2 failed / 1 passed` against the unchanged
R7G.3 application: direct pruning is rejected and rolls back eligible ordinary rows, actual worker
startup fails before polling, while direct R7 deletion remains correctly forbidden.

Implementation and final tested source `02851417cfbd2a34393a369293bdb16b5320b8f7` adds only
`r7_authority_payload IS NULL` to the generic old-`SUCCEEDED` and old-`DEAD` pruning predicates.
Ordinary 30/90-day retention remains active. Durable R7 jobs, their exact authority payload and
complete graph remain intact; repeat pruning and actual bounded worker startup are healthy; direct
deletion remains rejected. No whole-graph archival/deletion policy is invented.

Final gates are direct PostgreSQL `3/3`, worker maintenance `16/16`, focused R7G–R7G.4
`129 passed / 1 explicit S3 opt-in skip`, cumulative R7B–R7G.4
`401 passed / 4 explicit S3 opt-in skips`, affected media/publication `86/86`, and full backend
`2278 passed / 20 explicit opt-in skips / 2 inherited warnings`. Ruff and mypy pass over `192`
source files. Alembic is unchanged sole/current `20261103_0076` with no drift. The frontend diff
is empty, so Angular `786/786`, `3849/3849` i18n, lint/Prettier and optimized web/native evidence
are inherited from exact R7G.3 tested source `5effca2...` rather than rerun.

R7G.4 is `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. Production is unchanged,
`NOT TESTED` and `NOT DEPLOYED`. R7H has not started and requires independent R7G.4 acceptance,
separate explicit pilot authorization and the qualified preflight already recorded by the
programme.

Independent review subsequently accepted R7G.4 and cumulative R7G at exact checkpoint
`b394073ba05f4eabc859e1169877312066467607`, including the authentic RED/green retention evidence,
worker startup, cumulative backend gates, unchanged frontend provenance and exact cleanup.

## R7H Controlled non-production pilot

The Owner authorized R7H from exact accepted checkpoint `b394073...`, with a maximum of eight
isolated synthetic subjects, no live provider/research, no publication and no application/schema
correction inside the pilot. The first mandatory positive case, P2, exposed a contract gap:
`research_grounded_text_only` is explicitly permitted without generation-input pixels by the
domain/pilot contract, but current packet sealing and rights/QA code reject an empty reference set,
and migration `0072` independently requires at least one packet-reference membership.

Test-only reproduction `b690720...` uses the normal repository service and real isolated
PostgreSQL. Required P2 success is RED (`1 failed`); a separate final postcondition test passes
while the required-success test remains expected-failure (`1 passed / 1 xfailed`). PostgreSQL also
rejects the direct negative constraint probe. Two synthetic instances of one logical P2 case were
used, below the hard limit of eight. Handoffs, results, QA, registrations, CatalogueMedia,
background jobs, source/rights rows, storage mutations, provider/research calls and publication
operations all remain zero after fixture teardown.

R7H is `NEEDS FIX`. P1/P3–P8 and the browser/full-suite campaign were deliberately not continued
after the mandatory foundation blocker. A bounded R7H.1 must version and align a text-only evidence
mode across application and database while retaining mandatory rights-qualified references for
visual-conditioning modes. No R7H.1 implementation is authorized here. Production is unchanged,
`NOT TESTED` and `NOT DEPLOYED`; R7I and R8 remain unstarted.

## R7H.1 Versioned packet evidence modes

The Owner subsequently authorized one two-phase branch: first the bounded R7H.1 correction, then a
fresh full R7H rerun only after every correction gate passed and source was frozen. Committed RED
`dcd4656...` reproduces the old `0076` service/SQL gap as three expected failures. Implementation
and Phase-A tested source `8848b10b94c35e941add3fec18c45551a81d2607` adds sole/current additive
head `20261108_0077` and three immutable version-1 evidence modes.

Licensed visual conditioning retains the exact old nonempty reference/rights fingerprint.
Text-only uses a complete packet/subject/current-facts-bound dossier and no visual memberships.
Owner-guided reconstruction additionally binds a current Owner attestation, makes no licence or
qualified-legal conclusion, supplies/retains no third-party pixels and is accepted only through the
interactive/manual handoff. All modes still stop at ordinary QA/candidate/CatalogueMedia review
boundaries and create no automatic product or publication effect.

Phase-A gates are focused `29 passed / 1 explicit S3 opt-in skip`, R7G–R7G.4 `129/1`, cumulative
R7B–R7H.1 `424/4`, affected media/publication `86/86`, Ruff/mypy pass and Alembic sole/current
`0077` with no drift. The isolated post-test R7/media/background inventory is zero. Frontend source
is unchanged and its accepted R7G.4 evidence remains inherited. R7H.1 is `LOCAL PASS` with
independent acceptance pending. The separately authorized Phase-B rerun may proceed only from the
frozen correction checkpoint and may not change application/domain/schema source.

## R7H conditional rerun outcome

Test-only harness `95886331ab1d408ef11c1193f1c3821b120cd0c7` executed eight fresh synthetic
P1-P8 subjects. The pilot harness passed `8/8`; focused R7H/R7H.1/rerun tests passed `29`, cumulative
R7B-R7H passed `436`, authority/recovery/retention passed `140`, compatibility passed `77`, and
Ruff/mypy passed. No provider/research call, selection, suitability, publication or revocation was
performed.

The single shared full backend suite then found a migration-tooling compatibility defect and ended
`4 failed, 2323 passed, 2 skipped`. Alembic itself is healthy at sole/current head `0077` with no
drift, but `p7_6_postgres_smoke.py`, `p7_13_backup_restore_smoke.py`,
`infra2b_cloud_restore_drill.py` and the deploy-safety expected-head assertion retain `0076`.
The exact four-test reproduction also fails `4/4`. The frozen-source rule required an immediate
stop without patching this second foundation defect; the Reviewer/Owner browser journey was not
run. Package containers, volumes and network were removed and all package ports are free.

Therefore the combined execution and R7H rerun are `NEEDS FIX`; R7H.1 focused evidence remains
retained but the shared final gate prevents cumulative acceptance. A separately authorized
bounded R7H.2 must update and prove the operational previous-head/current-head contract before any
R7I work.

## R7H.2 operational alignment outcome

R7H.2 begins at exact documentation base `ba4819925439a3891f6ec6d1fb7e3b9b647f8eff` and preserves
migration `0077` byte-for-byte. Implementation `3104e947...` introduces one explicit operational
head authority, aligns P7.6, P7.13, the Cloud.ru drill source and deploy-safety tests, and proves
stale/zero/multiple repository heads plus wrong/multiple database-current outputs fail closed.
Real local P7.6 and P7.13 restore drills pass; Cloud.ru/production remains deliberately untested.

Harness `ca19d1f...` only strengthens synthetic browser evidence: an already-published image A
remains selected, suitable and public while R7 candidate B is reviewed. The real three-engine
journey passes `7` tests and post-verification records zero revocations. Focused R7H is `29`,
cumulative R7B–R7H.2 is `436`, authority/recovery/retention is `130`, publication compatibility is
`77`, and the single full backend suite is `2330 passed, 2 skipped`. The isolated stack and volumes
were removed and package ports are free.

R7H.2 is therefore `LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`. This does not rewrite the
historical R7H/R7H.1-rerun `NEEDS FIX` records and does not authorize R7I, R8, release or deployment.

## R7H.3 strict schema, restore and publication-continuity correction

Independent review retains the useful R7H.2 local results but records `NEEDS FIX`: database-current
parsing could ignore an additional arbitrary revision, the autonomous repository parser did not
reject a missing parent, the production-shaped INFRA-2B entry had no actual isolated local restore
proof, and the browser fixture did not prove that publication A existed before B preparation.

R7H.3 starts at exact R7H.2 documentation SHA `8f3f849...`. Committed RED `b8b44b5...` reproduces
both schema false passes. Implementation `bf83d6b...` makes revision parsing complete, validates
the entire literal migration graph and adds a shared fail-closed restore-revision contract plus a
real disposable PostgreSQL/Garage/restic INFRA-2B drill. Harness/tested source `659ccc7...`
publishes A first through the ordinary services, then registers/processes B, and records exact
selection/suitability/publication/public identities across every checkpoint. Guest and Ordinary
read the complete public DTO; protected role denials remain enforced.

Migration `20261108_0077` and product application/frontend source remain unchanged. Cloud and
production are not accessed. The final executed counts are recorded in the R7H.3 run report; the
post-commit documentation SHA and external archive checksum are recorded in the final handoff and
archive sidecar. Independent cumulative R7H acceptance remains required; R7I, R8, release and
deployment remain not authorized.

## R7H.4 local INFRA-2B destination isolation

Independent review accepted R7H.3's correction groups but retained cumulative R7H as `NEEDS FIX`:
the new local restore adapter inherited target-affecting restic/Docker environment, and its direct
fixture accepted arbitrary test-looking DSNs. R7H.4 starts at exact R7H.3 documentation SHA
`3f40f55...`. Committed RED `f0d2f28...` records nine deterministic destination leaks without a
real external address or operation.

Implementation `5a21a02...` pins the package Garage repository/region, validates an unambiguous
local Unix Docker endpoint and the effective rendered Compose contract before daemon operations,
and structurally binds direct fixture seed/verify to the exact source/restore PostgreSQL targets
before database construction. Tested source `13e10ea...` adds the explicit ambiguous
host-plus-context denial regression. The final affected selection is `48 passed`; rejected paths
prove zero process/database/SQL effects.

One actual isolated PostgreSQL/Garage/restic drill passes current `0077`, conflicting-metadata
denial, R7 trigger/function/constraint checks and historical `0076 -> 0077`, then removes all
package containers, volumes and networks. Migration `0077` is byte-identical and the product,
frontend, factory, publication and dependency surfaces are unchanged. R7H.4 is
`LOCAL PASS — cumulative R7H pending independent acceptance`. Production and Cloud.ru remain
`NOT TESTED / NOT DEPLOYED`; R7I and R8 are not started.

## R7H.5 PostgreSQL-client and buildx isolation

Independent review retained R7H.4's local `PASS` and actual restore but found two remaining
override paths: libpq's `PGHOSTADDR`/service profile could redirect the direct fixture after URL
validation, and Compose build could use an environment or saved foreign buildx builder.

R7H.5 starts at exact R7H.4 documentation SHA `d1e04ae...`. Committed RED `ed90eac...`
reproduces eight cases through stubbed process/database boundaries. Final tested source
`eaee99d...` rejects the three libpq variables before `Database`, explicitly scopes Docker to
the validated local context, selects its built-in `default` builder and uses `up --no-build`.
The foreign builder is neither inspected nor contacted.

Directed tests are `8/8`, complete isolation `23/23`, and the final affected selection `56/56`.
The final isolated PostgreSQL/Garage/restic drill passes current `0077`, metadata-conflict denial,
R7 trigger/function/constraint checks and historical `0076 -> 0077`; cleanup leaves zero package
containers, volumes and networks. Migration/product/frontend/factory/publication/dependency inputs
remain unchanged. R7H.5 is `LOCAL PASS — cumulative R7H pending independent acceptance`.
Production and Cloud.ru remain `NOT TESTED / NOT DEPLOYED`; R7I and R8 are not started.

## R7I cumulative acceptance and R8 handoff

Owner records R7H.5 and corrected cumulative R7H as independently accepted at exact checkpoint
`f6427647fd2ba5d1819e0942fedbdba1319895c6`. R7I starts from that immutable SHA and performs no
runtime implementation. Its main acceptance matrix reconciles all eleven mandatory section 12
rows and all section 14 criteria against exact code/schema/API paths, tested SHAs, primary tests or
artifacts and final-checkpoint applicability.

Archive integrity and internal manifests for the cited R7B.4–R7H.5 evidence pass. P1–P8 remain
`8/8` at `9588633...`; R7H.3 supplies the later full backend `2337 passed / 2 expected mail opt-in
skips`, chronological A-before-B continuity and protected browser/role checks; R7H.5 supplies the
latest isolated restore/tooling proof. Path diffs show no later change to the responsible R7
domain/frontend/schema/dependency inputs. The R7H rerun archive has no historical external
sidecar, so R7I identifies its newly computed external hash rather than presenting it as
contemporaneous evidence.

The local result is `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`. The last
section 14 condition—explicit independent cumulative R7 acceptance—remains the next external gate
and is not self-awarded. Production and Cloud.ru remain `NOT TESTED / NOT DEPLOYED`; R8,
accumulated-candidate assembly, release and deployment have not started.

## Production Freeze

OPS-01 is active from 2026-10-27. Renovation R1–R7 and agreed UX polish proceed predominantly as
local work-branch packages. Isolated tests, documentation, small commits, and branch pushes
continue. A package does not automatically start a production gate or deployment. The next
accumulated candidate, full release gate, and deployment each require separate owner approval.
A confirmed critical security incident may justify a separately approved hotfix; the exception is
never automatic.

## Confirmed facts still requiring action

1. The bounded current `AUD9-012` contract and cumulative functional R4 are independently accepted
   at `701539c...`; the historical private screenshot/route/actor/state remains unavailable and is
   not claimed as reproduced. Production remains `NOT TESTED`.
2. Corrected R4B.3 resolves server mistaken-entry removal with an exact 30-day generation,
   attempt-owned Portable media, graceful upload cancellation reconciliation and an adoption
   commit/rollback fence; local/offline recovery remains a separate Owner decision.
3. Unified Saved is implemented locally by R5B over the existing save stores, separate from
   Wishlist. ADR-R5-002 now fixes typed identity/order/pagination, neutral unavailable rows,
   Community-OFF management, exact removal, Refresh and return navigation. Cumulative R5B is
   independently accepted at `2e8949f...`; production remains frozen.
4. The owner-only Privacy overview reporting drift remains outside R1D and requires a separately
   scoped correction.
5. Cumulative R3B, R3C, R3D/R3D.1, R3E/R3E.1 and corrected R3F/R3F.1 are independently accepted;
   the planned functional R3 scope closes at `a413214...`. Original `NEEDS FIX` findings remain
   historical. Analytics remains private, currency-separated and set-wise; R6/native-device/
   release/production acceptance is not implied.
6. R4B.3 preserves a fresh exact generation/job for valid deleted Portable copies and makes
   overlapping, failed and gracefully cancelled upload/adoption cleanup winner-safe. Local
   IndexedDB intentionally remains immediate deletion with truthful irreversible copy.

## Owner-approved future principle

PRD-18, “OMA VERSTAS — Simple Surface, Powerful Core,” now guides R2–R6: keep primary screens
simple and progressively reveal complexity without deleting capabilities, data, audit history, or
specialist workflows. The owner-nominated site is a high-level clarity/compactness cue only; no
design, branding, or components were copied. PRD-18 authorized no UI work in R1A.

## Owner decisions requested before later packages

- Decide local/offline recovery only in a separately authorized package; R4B does not infer parity.
- R6B records the approved PRD-12 information architecture; R6C and R6D are independently accepted;
  R6E implements only its authorized accessibility/responsive closeout. No new product decision is
  inferred from the local R6E `PASS`.
- R7 inclusion is no longer an open decision. Provider terms, licence/transformation policy beyond
  the current allowlist, protected instruction retention and pilot subjects still require their
  named implementation/legal gates without changing the inclusion decision.

## Next gate

R7G.4/cumulative R7G and corrected cumulative R7H are independently accepted. Historical R7H
`NEEDS FIX` records remain unchanged. R7I locally reconciles the complete R7 contract at frozen
checkpoint `f642764...`; explicit independent cumulative R7 acceptance is the next gate. R8,
accumulated-candidate assembly, merge, release and deployment are not authorized.

Under the Production Freeze, the cumulative work branch is a local package candidate, not a release
candidate and not ready to deploy. A later accumulated gate must bind an exact immutable candidate,
verify current production SHA, confirm backup/rollback readiness, receive explicit gate/deployment
authorization, and include post-deploy production smoke. A confirmed critical security incident
may be proposed separately as a hotfix but cannot bypass those explicit approvals.

## 2026-11-10 production UAT corrective deployment

The earlier release `4657494ebbe8d03207773a08d5a0045e2716a175` and its Owner production UAT
remain historical `PARTIAL`. The bounded `PROD-UAT-CORRECTIVE-20261110` package corrected
AUD8-001/AUD8-002, aligned the Privacy notice with verified processing and completed one
rights-qualified isolated operator-assisted R7 pilot without automatic publication.

Exact candidate and main GitHub CI passed at application/release SHA
`c48df0187584c30232726346e06b7e593c0af189`. Immutable backend/worker/migrator and edge images
passed zero-Critical/zero-High scans. A fresh production backup and isolated restore passed before
the controlled cutover. Production was already at sole/current `20261108_0077`, so strict
preflight reported no pending migration and no production DDL ran.

The exact SHA is deployed and the protected deployment record outcome is `committed`. Bounded smoke,
real Opera GX regression and 16 observation samples over 1,227 seconds passed. The only host warning
is approximately 122 MiB swap in use, with no readiness, worker, resource or application-error
degradation. Post-deploy independent review remains pending; the historical UAT is not rewritten.

## 2026-11-11 production UAT closeout

Exact candidate CI 42898926751 and main CI 42904425872 passed at
`4b6cf318d088e3774e1f50ddd16c90629c51763a`. The published backend and edge digests passed the
Critical and High scan gates. A fresh independent backup and isolated restore passed at
`20261108_0077`. Strict preflight found zero pending migrations.

The authorized cutover deployed the exact release and passed production smoke. Seven stale
Saratov reviews were refreshed. Anonymous delivery matched all 52 expected images for each of
gallery, detail and thumbnail. The confirmed Owner's personal item count went from 163 to 0,
including removal of four photos and twelve derivatives. The account and default Collection
were retained. The exact repeat passed. Both HEAD and GET confirmed absence for all 30 keys.

The existing Owner browser session updated through **Обновить сейчас** and reached the new main
bundle. Escape closed Quick Add and returned focus to its trigger. The actual DeAgostini TRABANT
P601 card opened the upload workspace and returned to the same model. The isolated Quick Publish
journey exercised upload, processing, publication and guest delivery.

The protected deployment record is `committed`. All 16 observation samples over 1,226 seconds
passed with the existing host swap warning; monitor heartbeat was delivered. See the
[closeout report](reports/2026-11-11-PROD-UAT-CLOSEOUT.md) for the evidence archive and limits.
