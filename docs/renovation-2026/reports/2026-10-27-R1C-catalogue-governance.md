# Run Report — R1C Owner-Admin-Only Catalogue Governance

> **Historical report:** R2B.2A later narrowed Catalogue Reviewer global-media access to read-only.
> The matrix below remains evidence of the R1C checkpoint, not the current media-role contract.

## Run identity

| Field | Value |
|---|---|
| Local date | 2026-10-27 EET (`+0200`) |
| Run ID | `R1C-20261027-01` |
| Package | R1C — Owner-Admin-Only Catalogue Governance (`AUD9-002`, P1 policy/access) |
| Repository | `oshaltaev-1995/scale-model-collection` |
| Branch | `codex/renovation-r1c` |
| Verified base | R1B `2808de25cbc36c935b5b97de1d28c7324bce69ef` |
| R1A reference | `685582b7e990b99c372544a2880cc940e3d1014b` |
| R0 reference | `b2a152d57c55a2ee0af258193c7f6f762b748a28` |
| Starting `origin/main` | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Historical production application SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; not treated as current |
| Current production SHA | `NOT VERIFIED`; production inspection was outside R1C scope and no production claim is made |
| Final package commit | At report freeze, not yet assigned: the commit contains this report and cannot contain its own SHA; branch history and owner closeout provide it. |
| Worktree at report freeze | Intended R1C application, test, documentation, and browser-evidence-helper paths; uncommitted because this report belongs to the final commit. |

## Authorization and scope

The owner accepted R1B as `PASS` and authorized R1C from the exact R1B HEAD. The authorization
approved PRD-01, required an architectural permission contract before implementation, and added the
Production Freeze. The branch was created only after verifying the clean R1B worktree, exact local
and remote R1B SHA, branch/upstream state, and absence of a conflicting R1C branch.

R1C changed the repository policy/access boundary only. It did not merge to `main`, deploy, access
or mutate production, run a production migration, process Catalogue images, delete QA objects,
begin R1D/R2, redesign the administrative workspace, or alter R1A consent and R1B Guest Catalogue
controls.

## Architecture reconciliation

The original implementation did not have a clean review/publish split in every workflow:

- contribution approval created or edited canonical `CatalogueItem` data;
- duplicate merge execution rewired the canonical graph and wrote a tombstone;
- Catalogue-media `approved`, hidden/restored, and primary states affected public eligibility or
  presentation;
- illustration suitability was already separable from final cohort publication.

Adding a new recommendation/countersignature model was unnecessary for the approved slice and
would have required schema, migration, UI, and historical-state decisions. ADR-R1-001 therefore
uses existing capabilities: Reviewer retains evidence inspection and non-publishing/negative review;
Owner Admin owns every positive canonical or publication mutation. There is no unresolved conflict
that blocks this bounded model.

## Permission matrix: before and after

| Capability | Before R1C | After R1C |
|---|---|---|
| Guest published Catalogue | Allowlisted list/detail/media/provenance | Unchanged; R1B continuity preserved |
| Ordinary User Catalogue use | Read/use UUID; create contribution/correction; own history/withdraw | Read/use UUID; own historical read/withdraw only; new writes denied |
| Reviewer contribution work | Create own proposal; queue/read; approve/reject | Queue/read/reject; no create and no canonical approval |
| Reviewer duplicate work | Candidates, preview, execute merge | Candidates and non-mutating preview only |
| Reviewer media work | Queue; approve/reject; hide/restore; primary; illustration actions/decisions | Queue/read/reject; bounded non-publishing action and suitability; no publication-state mutation |
| Owner Admin | Reviewer powers plus canonical authoring/media/source/publication administration | Canonical author/edit/lifecycle; old-proposal approval; merge execution; media publication state; final publication |
| Personal `CollectionItem` | Owner-scoped physical object and private data | Unchanged |

The complete normative matrix is in
[`ADR-R1-001`](../adr/ADR-R1-001-catalogue-governance.md).

## Changed API endpoints

Exactly seven existing endpoint authorization boundaries changed:

| Endpoint | Before | R1C |
|---|---|---|
| `POST /api/v1/catalogue-contributions` | authenticated user | Owner Admin |
| `POST /api/v1/catalogue-contribution-reviews/{id}/approve` | Catalogue Reviewer or Owner | Owner Admin |
| `POST /api/v1/catalogue-merge-reviews/execute` | Catalogue Reviewer or Owner | Owner Admin |
| `POST /api/v1/catalogue/review/media/{id}/approve` | Catalogue Reviewer or Owner | Owner Admin |
| `POST /api/v1/catalogue/review/media/{id}/hide` | Catalogue Reviewer or Owner | Owner Admin |
| `POST /api/v1/catalogue/review/media/{id}/unhide` | Catalogue Reviewer or Owner | Owner Admin |
| `POST /api/v1/catalogue/review/media/{id}/primary` | Catalogue Reviewer or Owner | Owner Admin |

No public read endpoint changed. Reviewer contribution/media rejection, review queues/details,
duplicate candidate/preview, illustration action/suitability, and existing Owner-only authoring,
media upload/finalize/select, cohort publish/unpublish, logo, and export boundaries remain in their
documented scopes. Frontend hiding is not the security boundary: integration tests call the changed
routes directly as Guest, Ordinary User, pure Reviewer, and Owner Admin.

## Changed user-facing entry points

| Surface | R1C result |
|---|---|
| Main desktop/mobile Catalogue navigation | Removed `Catalogue contributions` for every user role. |
| Public Catalogue detail | Removed correction invitation and proposal link; public read stays intact. |
| Linked physical Collection item | Removed `Suggest a correction`; link/unlink and personal data stay intact. |
| Unlinked physical Collection item | Removed `Catalogue entry missing? Suggest one`; matching/linking stays intact. |
| `/catalogue/contributions` | Now authenticated historical/delegated-review surface; all creation forms/query-target handling removed. |
| Historical contribution actions | Author can withdraw pending; Reviewer/Owner can reject; only Owner sees approval. |
| Duplicate review | Reviewer sees candidates/preview and an Owner-confirmation notice; reason/confirmation/execute are Owner-only. |
| Community Guidelines | Removed the invitation to submit collector Catalogue corrections; describes Owner-controlled workflow. |
| Frontend contribution client | Removed create DTOs and write method; retained owner-scoped history/withdraw and review operations. |

## Preserved data and workflows

No schema, table, UUID, relationship, or stored row was migrated or deleted. In particular R1C
preserves:

- approved, rejected, withdrawn, and pending `CatalogueContribution` rows with payloads, snapshots,
  evidence, reviewer references, resulting IDs, and timestamps;
- contributor-scoped historical list/detail and pending withdrawal;
- Reviewer/Owner queue inspection and rejection, plus Owner approval under the existing locking,
  staleness, duplicate, and idempotency checks;
- `CatalogueItem`, source links, aliases, merge tombstones, facts/assertions, Catalogue media,
  derivatives, rights declarations, selections, suitability decisions, cohort publication,
  provenance, `AuditEvent`, and historical social activity;
- personal Collections, physical `CollectionItem` rows, private media, Wishlist, Exchange,
  Messaging, and all tenant/owner authorization;
- historical Feed/provenance references to earlier approved contributions.

Host/operator Catalogue tooling remains a trusted offline operational boundary under explicit
Owner authorization; R1C did not run it, expose it as HTTP, or treat it as application Reviewer
authority.

## Changed files

| Area | Files / purpose |
|---|---|
| Backend authorization | `catalogue_contributions.py`, `catalogue_merges.py`, `catalogue_media.py` — narrow Owner Admin dependencies on canonical/publication mutations. |
| Backend integration tests | `test_catalogue_contributions.py`, `test_catalogue_merges.py`, `test_catalogue_media.py` — direct role denial/success, historical-state, non-mutation, and publication-boundary regressions. |
| Frontend policy/UI | app navigation/routes, contribution history page/service, Catalogue detail, physical item page, duplicate review page, Community Guidelines, and EN/RU catalogues. |
| Frontend tests | affected component/route/shell/item/detail specs plus focused contribution and merge Playwright scenarios and privacy-safe evidence helper. |
| Authoritative contracts | `PRODUCT.md`, `DOMAIN_MODEL.md`, `ARCHITECTURE.md`, `SECURITY.md`, and `PLATFORM_MASTER_ROADMAP.md`. |
| Historical reconciliation | P3.4/P3.5/P3.6/P3.6B/P3.8 and completion-checkpoint records plus illustration/Owner workspace contracts carry explicit R1C supersession/current-role wording. |
| Renovation control plane | ADR-R1-001, package, this report, and `README`, `STATUS`, `BACKLOG`, `DECISIONS`, `ROADMAP`. |

## Isolated verification

No manual development or production database/bucket was used.

| Purpose | Isolation | Result |
|---|---|---|
| Backend role/security suites | Compose project `scale-model-collection-r1c-backend`; database `smc_r1c_backend_test`; separate `*-test` bucket and ports | Removed after the run, including its isolated volumes |
| R1C deterministic browser/UI | Current localized frontend on isolated ports `14316/18116`; Playwright route fixtures | No persistent application data; captures use synthetic values |
| Focused real R1B runtime regression | Compose project `scale-model-collection-r1c-real`; database `smc_r1c_real_test`; bucket `smc-r1c-real-private-media-test`; PG/Garage/backend/gateway ports `55445/13912/18120/14320` | Migrated, fixture-seeded, tested, fixture-cleaned, then removed with isolated volumes |

## Commands and outcomes

| Check | Outcome |
|---|---|
| Backend Ruff format/check | `PASS`: 428 files formatted; lint clean. |
| Backend strict MyPy | `PASS`: 168 application source files. |
| Contributions + merges + media integration group | `PASS`: 28 tests after correcting one test-fixture role overlap. |
| Authoring + Catalogue/R1B + public-profile + Exchange group | `PASS`: 31 tests; two existing Starlette deprecation warnings. |
| R1A changed privacy-module regression group | `PASS`: 40 tests. |
| Full frontend unit suite | `PASS`: 88 files / 453 tests. |
| Frontend lint and Prettier | `PASS`. |
| Frontend i18n parity | `PASS`: 2,852 EN / 2,852 RU units. |
| Localized production build | `PASS`: RU and EN; existing non-fatal bundle/style budget warnings remain. |
| Final Owner-media copy regression | `PASS`: media page 3/3; EN/RU XLIFF well-formed; touched TS/HTML Prettier clean. |
| Focused R1C Playwright | `PASS`: 2/2; Ordinary/Reviewer/Owner, EN/RU, 390/320 px, accessibility/overflow, reviewer preview/no execute, Owner execute, absent proposal form/navigation. |
| Focused real R1B Playwright | `PASS`: 4/4 against the isolated current backend; real API hard-load/refresh, guest protected Exchange boundary, Exchange OFF, and expired authenticated-session 401 redirect. |
| Documentation links, manifest JSON, Git whitespace, migration/secret-path diff | `PASS`: local links valid; JSON valid; no whitespace error; no migration or credential/secret-named path changed. |

The first backend role run produced 27 passes and one fixture-induced failure because the legacy
test helper temporarily gave the Reviewer Owner capability. The negative publication assertion was
updated to demote that test identity before the call; the focused case and complete groups above
then passed. The superseding clean passes are the acceptance evidence.

A diagnostic R1B browser attempt without a live backend produced expected `502`/timeouts in the
real-runtime cases; its route-backed Exchange-disabled scenario passed. It is not candidate evidence
and is replaced by the 4/4 isolated real-runtime result recorded above. The clean runtime migrated
an empty database through the sole head `20261023_0061`, installed and removed only the guarded R1B
fixture, and removed its dedicated Compose volumes afterward.

## Local privacy-safe evidence

Ignored evidence lives under `artifacts/renovation-2026/R1C-20261027-01/browser/`. It uses only
synthetic fixtures. The capture helper hides offline/account e-mail UI and temporarily redacts UUID
and e-mail-shaped text/input values before each screenshot, then restores the DOM. All captures
were visually reviewed; no production or personal data is present.

| Artifact | SHA-256 | Meaning |
|---|---|---|
| `ordinary-history-en-390.png` | `36645eda5b2a7a10ffdcffc7dd557029e08c095af82f462a39990e114e6b9e17` | Ordinary User sees only retained history/withdrawal and no proposal form. |
| `reviewer-queue-en-390.png` | `163c054d360ea2cca01806eeb66459d57aaad39eebdca287c01911db03254bec` | Reviewer has queue/rejection without approval. |
| `owner-history-ru-320.png` | `45fade7b6208d1d338dbcb1707421489774fc8446246f427372ae932cbe10337` | Owner approval surface in RU at 320 px. |
| `reviewer-duplicate-preview-en.png` | `93d5d8d11e5c27d671abb480102585b59f9ce3d24ec6e2ede4c44bb76bde1e5e` | Reviewer preview is read-only and directs final decision to Owner. |
| `owner-duplicate-executed-en.png` | `f27466c924ab9f62d3271366c94fad4006316a3e9564c5f4b7e2c01543e59b80` | Owner completes the synthetic merge UI path. |
| `manifest.json` | `88d4886c07714a8a7ccc36a1ed2f4d0413f589b8ee894f48b1125789771c302c` | Run ID, privacy/redaction policy, fixture boundary, viewports, and hashes. |

These screenshots prove rendered role surfaces, not API authorization. The backend direct-call
integration tests are the authorization evidence.

## Production Freeze

OPS-01 is recorded in the decision register, status, and roadmap. Renovation R1–R7 and agreed UX
polish continue predominantly as local work-branch packages. Package-level isolated tests,
documentation, small commits, and branch pushes continue, but a package `PASS` does not start a
full production gate or deployment. The next accumulated immutable candidate, full gate, and
deployment each require separate owner authorization. Only a confirmed critical security incident
may be proposed for a separately approved hotfix; no automatic exception exists.

## Risks and limitations

- No production SHA or behavior was inspected; production remains `NOT VERIFIED` / `NOT TESTED`.
- The retained contribution create endpoint exists as an Owner-only compatibility path, but normal
  Owner work should use canonical authoring. A same-Owner proposal still follows the existing
  no-self-review invariant and would require a distinct Owner or direct authoring.
- Reviewer negative decisions alter a historical review/moderation state but cannot grant canonical
  publication. A durable recommendation awaiting Owner countersignature is not present and was
  deliberately not invented in R1C.
- Host/operator automation remains outside application RBAC and requires explicit Owner-authorized
  operational procedure. R1C did not execute it or process images.
- Focused package gates were used under the Production Freeze; the expensive complete repository
  release gate was intentionally not run.
- Existing frontend production builds continue to emit non-fatal budget warnings not introduced by
  R1C.
- A fresh Compose image build attempt encountered the local Docker credential-helper PATH issue.
  The real-runtime gate used the automation image built by the backend R1C verifier minutes earlier;
  its installed source was checked for the current R1C Owner-only dependencies before migration and
  browser execution.

## Recommendation for R1D

R1D is the logical next package only after explicit owner authorization. Keep it bounded and
evidence-first: reproduce and repair the Community-notification deep-link defect across unread/read,
copied URL, refresh, and two accounts; add logout-all confirmation with cancel/confirm/session
coverage; and restore browser scroll deterministically. Split those into independently reviewable
commits if one root cause expands. Do not mix R2 Catalogue redesign or Production Freeze release
work into R1D.

## Commits, push, and deploy

- Base: `2808de25cbc36c935b5b97de1d28c7324bce69ef`.
- Final commit/push: pending at report freeze; exact SHA is available in branch history and owner
  closeout after this report is committed.
- Pull request / merge / release / deployment: not performed.

## Verdict

**R1C result: `PASS`; programme remains `PARTIAL`.**

`PASS` means the bounded repository candidate enforces the accepted role matrix at the backend,
removes ordinary contribution/correction entry points, preserves historical/global/personal data,
retains public read-only Catalogue behavior, and reconciles the authoritative contracts with
sufficient isolated package evidence. It does not mean merged, released, deployed, or
production-verified.

Stop after R1C. R1D, R2, release gate, merge, migration, and deployment were not started.
