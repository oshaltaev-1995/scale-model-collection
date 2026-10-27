# R2B.1 Catalogue Media Publication Contract & Safety — Run Report

**Date:** 2026-10-27

**Verdict:** `PASS` at repository/package level

**Production:** unchanged and not tested; OPS-01 active

**Branch:** `codex/renovation-r2b1`

> **Historical report:** ADR-R2-002 later superseded the mandatory complete-cohort unit and the
> R2B.2A Reviewer amendment removed global-media mutations from Reviewer. This report remains exact
> evidence for R2B.1 and is not the current target contract.

**Exact base:** `c5598b8b06297ea28855534eef9887ff67fe43f2`

**R2B.1 commit:** recorded by the ordinary Git closeout and final handoff after this report is
committed; no history rewrite

## Executive result

ADR-R2-001 Option A is accepted and its bounded safety slice is implemented. Catalogue media now has
one authoritative layered contract across source-of-truth documentation, backend, current Angular
caller and tests. Publication requires the exact Owner-reviewed readiness fingerprint; membership
and member state are locked/rechecked before an all-or-nothing snapshot. Public projection remains
bounded but now rejects stale scope membership and stale selection history.

No schema or stored-data migration was needed. No existing publication, selection, suitability,
media, rights, provenance or audit row was rewritten or revoked. No production record, QA object or
object-storage byte was read or changed.

## Accepted product decision

The five independent states are:

1. Catalogue editorial state;
2. technical `CatalogueMedia` approval;
3. explicit active selection (with retained legacy fallback);
4. item suitability;
5. cohort public publication.

`approved` is an eligible technical candidate, not publication. `/select` is authoritative for the
new workflow; `/primary` remains compatibility state. Series, whole-manufacturer and presentation-
group membership, post-membership-change behavior, expected readiness token, and conservative R2D
merge effects are normative in ADR-R2-001.

## Implemented changes

### Backend

- Series cohort now requires a published Series and published Manufacturer.
- Presentation group now contains only published, non-merged items with published current parents.
- Manufacturer preserves whole-manufacturer meaning, including series-linked items.
- Valid roots are distinguished from unknown/draft/archived roots; invalid roots return 404 rather
  than a plausible empty cohort.
- Publish request requires 32-byte hex `expected_readiness_fingerprint`.
- Publish locks the scope root, locks member items in deterministic UUID order, rereads membership,
  materializes legacy fallback selection, recomputes readiness and rejects stale state before any
  revocation/snapshot write.
- Repeat publication of identical state is idempotent. Explicit revoke and later republish append
  history without deleting the prior snapshot.
- Cohort response adds `active`, `update_required`, `revoked`, and `unpublished`; compatibility
  `published` is true only for `active`.
- Public projection joins the exact active selection and decision from the snapshot, verifies
  checksum/canonical approval/derivative and batch-checks current item/parent/scope membership.

### Current frontend API caller

- The existing review page sends the displayed readiness fingerprint.
- Types include the four publication states.
- Focused service/page tests prove the exact request payload. No guided workflow or visual redesign
  was introduced.

### Authoritative documentation

Updated `DOMAIN_MODEL`, `ARCHITECTURE`, `SECURITY`, Owner Workspace, ADR-R2-001, R2 blueprint,
ROADMAP, DECISIONS, STATUS and BACKLOG. Added the R2B.1 package and this report.

## Compatibility and preserved history

- Existing `is_primary` rows and fallback resolution remain; publish materializes the chosen
  fallback rather than deleting or redefining it.
- Existing valid unchanged snapshot members remain publicly eligible when a new cohort member is
  added.
- The new member has no old snapshot and remains withheld.
- A member removed from the named scope is withheld even if the immutable old snapshot contains it.
- Changed selection, decision, checksum, approval or derivative remains fail closed.
- Selections, decisions, publication/member rows and revocation history remain append-only.
- ADR-R1-001 role boundaries, R1A privacy controls, R1B guest Catalogue, R1C governance and R2A
  workspace behavior are unchanged.

## Test evidence

All database tests ran against the isolated `SMC_ENVIRONMENT=test` automation PostgreSQL database
`smc_automation_test`; application code and tests were mounted read-only into the existing R2A
automation dependency image. No manual-development or production database was in scope.

| Check | Result |
| --- | --- |
| Catalogue media integration + public-media/review unit modules | `PASS` — 33 tests |
| Catalogue authoring/merge/public Catalogue/contribution/public-profile/Exchange regressions | `PASS` — 40 tests; two pre-existing FastAPI deprecation warnings |
| Public Exchange query-budget path + public collection + Follow/Notification privacy | `PASS` — 23 tests |
| New stale token, concurrent select/publish, membership, preservation/removal, repeat/revoke/republish cases | Included above; `PASS` |
| Focused Angular service/page contract | `PASS` — 2 files / 16 tests |
| Backend Ruff format/lint | `PASS` — 429 files / all checks |
| Backend mypy | `PASS` — 168 source files |
| Frontend Prettier/lint | `PASS` |
| i18n parity | `PASS` — 2,879 EN / 2,879 RU messages |
| Alembic current-head check | `PASS`; no R2B.1 migration |
| `git diff --check` | `PASS` |

The concurrent regression races real independent API requests for cohort publish and alternative
selection. The valid outcomes are serialized publication followed by selection, or a stale publish
conflict; both produce zero partial snapshot and no public stale image. The preservation regression
proves an old unchanged member remains visible after cohort growth while the new and later removed
members remain withheld.

The standard `make automation-migrate` rebuild step could not invoke the host's configured
`docker-credential-desktop` helper because that executable is absent from `PATH`. PostgreSQL,
Garage and Mailpit started successfully. The already built R2A automation image was therefore used
only as the pinned dependency runtime with current `src/` and `tests/` mounted read-only; Alembic and
all listed tests then passed. This host tooling issue is not treated as a product test pass or fail.

No browser/runtime PASS is claimed from mocks. R2B.1 changes no structural workflow; its changed
payload and stale/update-required status copy are covered by focused Angular unit tests, while
backend integration tests establish the security and publication behavior.

## Security and role result

- Reviewer may still inspect readiness and record suitability, but cannot publish, select or grant
  technical approval.
- Owner remains the only publisher and must provide the exact reviewed token.
- Ordinary User and Guest receive no administrative write surface or new endpoint authority.
- Public DTOs still omit private originals, storage keys, submitter/reviewer identities, rights
  evidence and private Collection fields.
- No per-item publication bypass, broad 401 exception, global lock or whole-cohort public-read
  recomputation was added.

## Limitations and deferred work

- The compact guided five-state interface is R2B.2, not this package.
- Owner-wide scalable processing/review/history is R2C.
- Duplicate merge execution is unchanged. R2D must implement/test original-UUID history, no
  automatic publication transfer and new review/checkpoint for affected survivor media.
- Presentation-group membership has no general runtime authoring endpoint today; the transactional
  guarantee covers supported writers, including item edits and merge execution. Any future direct
  group-membership writer must take the same group/item locks.
- Production SHA/data/state remain `NOT TESTED`; no full release gate or deployment was requested.

## R2B.2 UX recommendation

Use one prominent **Next step** card, not a five-step wizard. Under it show a compact five-state
summary:

| State | Default human label | Example next step |
| --- | --- | --- |
| Record | Draft / Published / Archived | Publish the record |
| Technical media | No image / Processing / Needs approval / Approved | Review rights and approve |
| Selected candidate | None / Selected | Select this approved image |
| Suitability | Needs review / Suitable / Replace | Check model accuracy |
| Public image | Withheld / Active / Update required / Revoked | Publish reviewed cohort |

The first blocking row drives the single primary action. IDs, checksums, rights details and full
history live in one accessible **Details and history** disclosure. On mobile the rows stack; on
desktop they form a one-line rail. Reviewer sees only Reviewer-allowed next steps. Publish always
sends the visible fingerprint, reloads on stale `409`, and declares success only when the returned
state is `active`, followed by real public-projection verification.

## Verdict

`PASS` is justified because the changed publish path is atomically verified, the public path is
fail-closed under membership and selection drift, old valid images are preserved, role boundaries
hold, compatibility/history is retained, and all required focused/regression/static checks passed.

R2B.1 stops here. Recommended next package: R2B.2 under separate Owner authorization. OPS-01 remains
in force.
