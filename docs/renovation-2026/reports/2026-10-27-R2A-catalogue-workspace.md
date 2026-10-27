# Run Report — R2A Catalogue Administration Workspace Foundation

> Historical R2A record: its proposed ADR-R2-001 stop was superseded on 2026-10-27 when the Owner
> accepted Option A and authorized R2B.1. The accepted ADR and R2B.1 report are current policy.
> ADR-R2-002/R2B.2A later made item checkpoints the normal path and Reviewer global-media access
> read-only.

## Run identity

| Field                                 | Value                                                                                                                                                       |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Local date                            | 2026-10-27 EET (`+0200`)                                                                                                                                    |
| Run ID                                | `R2A-20261027-01`                                                                                                                                           |
| Package                               | R2A — Catalogue Administration Workspace Foundation (`AUD9-003`, `AUD9-006`, `AUD9-007`, `AUD9-008`, `AUD9-009`; Catalogue-authoring overlap of `AUD9-010`) |
| Repository                            | `oshaltaev-1995/scale-model-collection`                                                                                                                     |
| Branch                                | `codex/renovation-r2a`                                                                                                                                      |
| Verified base / R1D                   | `428cda5dcd8da03759fa3ec8e95c85ae76981d37`                                                                                                                  |
| R1C reference                         | `9d91ef5c68221ddd917fdc848914ed2368d672fb`                                                                                                                  |
| R1B reference                         | `2808de25cbc36c935b5b97de1d28c7324bce69ef`                                                                                                                  |
| R1A reference                         | `685582b7e990b99c372544a2880cc940e3d1014b`                                                                                                                  |
| R0 reference                          | `b2a152d57c55a2ee0af258193c7f6f762b748a28`                                                                                                                  |
| Historical production application SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; not treated as current                                                                                          |
| Current production SHA                | `NOT VERIFIED`; production inspection was outside R2A scope                                                                                                 |
| Upstream at report freeze             | Not configured for the new R2A branch; final closeout must verify a normal `origin` push and clean local/remote SHA equality.                               |
| Final package commit                  | Not assigned at report freeze: this report belongs to the final commit and cannot contain its own SHA. The owner closeout records the pushed branch SHA.    |

## Authorization and result boundary

The Owner accepted R1A-R1D as the completed local R1 stage and authorized R2A from the exact R1D
HEAD. The branch was created after verifying the worktree, remote, upstream state and ancestry.
Production Freeze OPS-01 remained active.

R2A maps the complete current Catalogue-administration lifecycle and implements only a navigation
and Catalogue-record authoring foundation. It changes no backend endpoint, authorization dependency,
DTO, model, migration, stored data, UUID, media object, public projection or production state.

**Final package verdict:** `PASS` at repository/package level. The package is not merged or
deployed, and production remains `NOT TESTED`.

## Architecture result

The implementation is five independent state axes, not a single linear state machine:

1. Catalogue record editorial state (`draft`, `published`, `archived`) with Owner-only optimistic
   locking.
2. CatalogueMedia upload/processing/moderation from intent through technical approval, rejection,
   hidden/restore or failure.
3. Append-only suitability bound to one exact item version, selection fingerprint and checksum.
4. Append-only current selection, with legacy/factory fallback before an explicit row exists.
5. Owner-only immutable complete-cohort publication and revocation.

An item decision of `suitable` is deliberately insufficient for a public image. Public delivery
also requires an active snapshot containing that item, the still-active matching decision, approved
canonical media with the same checksum and the requested derivative. This explains why a Reviewer
can record **Suitable** without seeing a publish action and why an Owner can be blocked by another
member of the cohort.

The detailed lifecycle, current routes, API reuse, role matrix, replacement flow, queue constraints,
history invariants and R2B-R2D proposal are in
[`design/R2-catalogue-workspace-blueprint.md`](../design/R2-catalogue-workspace-blueprint.md).

## Contract conflict and stop

Authoritative `DOMAIN_MODEL.md` / `ARCHITECTURE.md` wording treats `CatalogueMedia.approved` as
publication, while the runtime adds selection, suitability and cohort-snapshot requirements.
[ADR-R2-001](../adr/ADR-R2-001-catalogue-media-publication-boundary.md) records this and four related
choices:

- technical approval versus public publication terminology;
- `is_primary` versus active selection;
- membership semantics for manufacturer, series and presentation-group cohorts;
- publish-time concurrency/public validation and merge effects on media-publication history.

The ADR is `proposed`, not accepted. R2A changes none of those semantics. R2B domain work is stopped
until the Owner chooses the contract; no hidden decision was implemented.

## UI changes

| Area               | Result                                                                                                                                                                                                                                 |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Role navigation    | Owner sees Catalogue, Catalogue records, Images, Review queue, Duplicates and Logos. Reviewer sees Catalogue, Review queue and Duplicates. Guest/Ordinary see only Catalogue from this group. Existing routes/guards remain unchanged. |
| Authoring context  | New/Edit headings identify Manufacturer, Series or Model instead of one generic Catalogue-entry title.                                                                                                                                 |
| Required state     | Name and manufacturer/publisher show visible Required labels and accessible semantics. Save explains the exact missing prerequisites and saving state.                                                                                 |
| Canonical identity | Immutability and spelling guidance is visible before the first save and remains visible afterward.                                                                                                                                     |
| Discoverability    | New and selected record actions focus/scroll the editor; mobile has Back to records. Internal reset/save/reload operations do not steal focus.                                                                                         |
| Narrow tabs        | Semantic roving tablist supports ArrowLeft/Right, Home/End and horizontal reveal; a visible hint explains continuation. Explicit min-content shrink rules prevent 320 px page overflow.                                                |
| Error semantics    | Failed writes retain local edits. Only HTTP 412 or `CATALOGUE_AUTHORING_VERSION_CONFLICT` takes the stale-record reload path; unrelated 409 conflicts remain ordinary save errors without **Reload latest version**.                   |
| Draft safety       | Create uses the existing draft endpoint and emits no publication action.                                                                                                                                                               |
| Image entry        | An unscoped Owner Images page points to Catalogue records and the existing exact-item image action instead of a personal Collection item.                                                                                              |

`AUD9-003`, `AUD9-006`, `AUD9-007`, `AUD9-008` and `AUD9-009` are closed at the
repository/package level. R2A also fixes the
Catalogue-authoring instance of the `AUD9-010` below-viewport editor pattern. The original R3
physical-item editor scope remains open, so `AUD9-010` is only `PARTIAL` rather than closed.

## Changed files and interfaces

| Area                 | Files / purpose                                                                                                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Application shell    | `frontend/src/app/app.html`, `app.spec.ts` — exact role navigation using existing routes.                                                                                       |
| Catalogue authoring  | `catalogue/catalogue-manage-page.ts`, `.html`, `.scss`, `.spec.ts` — headings, required/help/error state, focus/scroll, mobile return, accessible narrow tabs and overflow fix. |
| Images entry         | `catalogue/media-page.html` — correct Owner path to an exact Catalogue model.                                                                                                   |
| Authoring errors     | `core/catalogue-authoring.service.ts`, `.spec.ts` — distinguish stale-version conflict from unrelated 409 errors.                                                               |
| Shared picker        | `ui/searchable-picker.ts`, `.html`, `.scss`, `.spec.ts` — visible/accessibility required state and disabled-clear guard.                                                        |
| Localization         | `frontend/src/locale/messages.xlf`, `messages.ru.xlf` — EN/RU workspace copy.                                                                                                   |
| Browser acceptance   | `frontend/e2e/r2a-catalogue-workspace.spec.ts`, `r2a-evidence.ts` — role, draft/edit/error/conflict, focus/keyboard/viewport matrix and privacy-safe capture.                   |
| Design/control plane | Blueprint, proposed ADR, this package/report, and updates to `README`, `ROADMAP`, `DECISIONS`, `BACKLOG` and `STATUS`.                                                          |

No backend application file, API contract, migration or production configuration changed.

## Verification

Observed output for the final candidate:

| Check                                                | Outcome                                                                                                                                                                                                                                    |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Focused affected Angular unit tests                  | `PASS`: 5 files / 28 tests at the implementation checkpoint; the final full suite includes the added picker regression.                                                                                                                    |
| Full frontend unit suite                             | `PASS`: 89 files / 485 tests.                                                                                                                                                                                                              |
| Frontend lint                                        | `PASS`.                                                                                                                                                                                                                                    |
| i18n parity                                          | `PASS`: 2,876 EN / 2,876 RU units.                                                                                                                                                                                                         |
| Localized production build                           | `PASS` for RU and EN after the 320 px correction; only existing non-fatal bundle/style budget warnings remain.                                                                                                                             |
| R2A Playwright                                       | `PASS`: final 5/5 serial scenarios on isolated ports 14358/18158; the 5/5 evidence-capture run used 14331/18131. Deterministic synthetic route fixtures fail every unhandled API with 501.                                                 |
| Focused R1A-R1D browser regressions                  | `PASS`: 17/17 route-backed Catalogue/privacy/governance scenarios plus 3/3 R1B scenarios using the real isolated backend. One R1B seeded-public-Catalogue case and all three R1D real-fixture cases remained explicitly environment-gated. |
| Isolated backend role/security/lifecycle regressions | `PASS`: 90/90 integration tests in two groups (44 Catalogue; 46 representative R1A privacy, R1B Exchange and R1D logout-all/session cases).                                                                                                |
| Formatting / diff / documentation links              | `PASS`: frontend Prettier, `git diff --check` and local Markdown-link validation.                                                                                                                                                          |
| Independent review                                   | `PASS`: no blocking code, security, role, i18n, accessibility, lifecycle-map, evidence or scope finding. Disabled-picker clearing, mobile Owner-nav coverage and malformed blueprint-table findings were corrected before freeze.          |

The direct backend groups were:

```text
uv run pytest -q tests/integration/test_catalogue_authoring.py \
  tests/integration/test_catalogue_media.py \
  tests/integration/test_catalogue_merges.py \
  tests/integration/test_catalogue_contributions.py \
  tests/integration/test_catalogue.py
# 44 passed, 2 pre-existing FastAPI/Starlette deprecation warnings, 35.00s

uv run pytest -q tests/integration/test_public_profiles.py \
  tests/integration/test_follows.py \
  tests/integration/test_notifications.py \
  tests/integration/test_community_interactions.py \
  tests/integration/test_community_posts.py \
  tests/integration/test_discussion_reports.py \
  tests/integration/test_exchange_offers.py \
  tests/integration/test_public_exchange.py \
  tests/integration/test_identity.py::test_logout_all_revokes_other_sessions_and_idle_expiry_is_recorded
# 46 passed, 0 warnings, 40.14s
```

Both groups ran through `compose.automation.yaml` with `SMC_ENVIRONMENT=test`,
`SMC_RUN_DATABASE_TESTS=1` and `SMC_RUN_S3_TESTS=1`. A first image-build invocation could not find
Docker Desktop's credential helper; the same build succeeded after its installed directory was
added to `PATH`. That invocation issue did not run tests and is not a product failure.

An early after-capture run found a real 320 px min-content overflow (`scrollWidth=367` for a 320 px
viewport). The assertion was preserved. R2A added a `minmax(0, 1fr)` page grid track and zero
min-width on tab navigation, then required the complete matrix to be rerun. This is evidence that
the browser gate tested rendered layout rather than merely successful mocks.

Browser checks are deterministic frontend acceptance against explicit API fixtures. They do not
substitute for the separate direct backend authorization/lifecycle tests listed above.

## Privacy-safe visual evidence

Evidence is ignored by Git under
`artifacts/renovation-2026/R2A-20261027-01/browser/{before,after}/`. The exact R1D base was built in
a detached temporary worktree; after images use the R2A candidate. Both phases use the same
synthetic data, role, locale, theme and viewport cases. Captures hide the offline banner and account
email and redact UUID/email-shaped text.

| Viewport / state                            | Before SHA-256                                                     | After SHA-256                                                      |
| ------------------------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------ |
| `owner-workspace-en-light-1440-new.png`     | `c3a6cc826545897f618fdf4525dc1eb3d495c34bbb963be1e7b32fed4d308b61` | `77fc6a212516ce6bec455420c906ba8e61a5b1d9230f5f8b283b5b515cab09f4` |
| `owner-workspace-ru-dark-768-edit.png`      | `71bb49f0cf7a8aa76791f827742572323445ab691fbb6d1b71092fed156068fc` | `5f0dd8cfb75832d2f20301bbec6018e35c2825961479851cc8d241a1455fc9a9` |
| `owner-workspace-en-dark-390-new.png`       | `cfcc2f674772be5ee1d7c0dff3087d7cd0a81ad9e1b8e4d571f50f719e57237b` | `30fd7902466b5dc83b1424be1cc76d1029125169e50c7fc24292e3aea9337def` |
| `owner-workspace-ru-light-320-conflict.png` | `f692dc898843e33a5bba042f3e61d6053421370650e0f88b3326a94ca8f1e31d` | `68a783779b1e7acee1a545902c9b1a6fc33369194ade750554145a65fbc1d921` |
| `reviewer-workspace-en-dark-1440-nav.png`   | `6234e9b98a5b0d2c8c180a2372d91771f463cb0670e1824c901053a4e82cbf98` | `c83f8cdb5fa3998032618d09c180991817558bc7edf91c61a5905024ef18f8e0` |
| `reviewer-workspace-ru-light-390-nav.png`   | `41969c071f4f4bfa06fc0ba105621f40b9c22e700e69f001c701208111b6ff2e` | `61b4bdee87cb3c78f64ac88bc7fb387bea759508aee56545b292e8fc64d4ba1f` |
| `ordinary-workspace-en-light-768-nav.png`   | `0470ffb6be3ac2ee1c4a1933e97fde634e576934d5fb38e3b01ddd6a7abfc7bf` | `0470ffb6be3ac2ee1c4a1933e97fde634e576934d5fb38e3b01ddd6a7abfc7bf` |
| `ordinary-workspace-ru-dark-320-nav.png`    | `23b89891e14b7334d69d0ec0bdc5e380c78bb897e59233f5a1fbc0c8be905e35` | `23b89891e14b7334d69d0ec0bdc5e380c78bb897e59233f5a1fbc0c8be905e35` |

The two Ordinary User pairs are intentionally byte-identical: R2A does not change that role's
Catalogue navigation. Their equality is a regression assertion, not missing after-capture output.

Evidence manifest: `artifacts/renovation-2026/R2A-20261027-01/manifest.json`, SHA-256
`772fdfd1ff03c3932c5da45d20ba61449830fb664e8af2ce817aac5f7cdf5945`.

## Isolation and cleanup

- Route-backed browser fixtures use only synthetic `.test` identities and do not persist rows.
- The exact-base build/capture runs from a detached temporary Git worktree and never changes the
  R2A branch.
- Direct backend regressions must use a unique Compose project, an explicit `*_test` database and a
  `*-test` bucket, followed by removal of that stack and its volumes.
- No manual-development database, normal media store, real account, QA object or production
  resource is a test target.

The detached exact-base checkout was removed with `git worktree remove` after deleting only its two
copied untracked R2A test helpers. Final `git worktree list` no longer contains
`/private/tmp/oma-r2a-baseline.GsSKIB/repo`.

Backend tests used Compose project `scale-model-collection-r2a-security`, database
`smc_r2a_security_test`, bucket `smc-r2a-security-private-media-test` and isolated PostgreSQL,
Garage, backend and Mailpit ports `57532`, `14950`, `18250`, `11225`/`18225`. The fresh database
migrated from zero to sole head `20261023_0061`. Final
`docker compose ... down --volumes --remove-orphans` left zero project containers, volumes or
networks, and the readiness probe on port `18250` failed closed with curl exit 7. No dev or
production resource was touched.

## Limitations

- Production and current production SHA remain `NOT TESTED`; this package is not deployed.
- The browser matrix is Chromium with deterministic route fixtures, not a live-backend or
  cross-browser acceptance run. Direct API tests separately establish authorization and lifecycle
  behavior.
- R2A does not provide a routed raw pending-media moderation queue, Owner-wide processing history,
  aggregate queue DTO, cohort history endpoint or post-merge media reconciliation.
- The media page still has a known distinction between `is_primary` and active selection; R2A does
  not hide or redefine it.
- Presentation-group/series/manufacturer cohort membership and publish-time concurrency remain
  unresolved in proposed ADR-R2-001.
- `AUD9-004`, `AUD9-005` and `AUD9-019` through `AUD9-021` remain open/partial for later authorized
  R2 slices; R2A does not claim a complete admin redesign.

## Verdict and recommendation

`PASS`: the authorized navigation/authoring foundation is implemented, the five-axis lifecycle is
mapped without changing its backend semantics, direct API role/security checks and responsive
browser acceptance pass, privacy-safe visual evidence is complete, and independent review found no
blocker. The intentionally gated live R1D two-account browser fixture and R1B seeded-public-
Catalogue case were not recreated for this UI-only package; representative backend regressions,
the full frontend suite and the other focused browser checks passed. This bounded gap does not
weaken the R2A changes or justify the expensive full release gate under OPS-01.

Stop after R2A. The recommended next design package is R2B only after the Owner decides
ADR-R2-001. R2B should then be a separately authorized guided exact-item media flow that preserves
append-only provenance/review history, shows all five states independently, verifies the public
projection after publication and never grants Reviewer publication authority. R2C should address
server-paged queue scale/audit visibility; R2D should integrate duplicate, logo and provenance
history without combining their lifecycles.

No merge, release gate or deployment follows automatically under OPS-01.
