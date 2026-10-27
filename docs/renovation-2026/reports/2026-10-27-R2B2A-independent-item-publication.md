# R2B.2A Independent Item Publication — Run Report

**Date:** 2026-10-27

**Verdict:** `PASS` for the bounded R2B.2A repository package

**Combined R2B.2:** `PARTIAL`; R2B.2B manual Owner workflow is not implemented or authorized

**Production:** unchanged and not tested; OPS-01 active

**Branch:** `codex/renovation-r2b2`

**Exact base:** R2B.1 `2cd08c83147eda7646a4cf29b533a094df52b5f8`

**Implementation commit:** `d6b19b79689e4f306712e3ce12e5cf8bcc9fbad7`

**Verification commit:** `cff87f319414bc00f21d1abf90d7975e8aad42ed`

**Documentation closeout:** recorded by the ordinary final commit/push after this report; no history
rewrite

## Executive result

The complete-cohort requirement is no longer the only publication unit. R2B.2A adds an independent,
append-only Owner checkpoint for one CatalogueItem while preserving the five-layer fail-closed
architecture and every historical cohort snapshot. Exact optimistic tokens include the latest item
event, so stale preview, concurrent selection and post-revocation replay cannot create a partial or
false-success publication.

Global Catalogue media is now server-enforced Owner-only for every mutation. Reviewer can inspect
queues/evidence/history/readiness but cannot reject, route an illustration action, change
suitability, select or publish. Historical Reviewer decisions remain unchanged. Manual upload and
test processing prove no factory dependency.

No production service/data/storage was accessed or changed. No real Catalogue candidate was
processed. No mass generation, merge, release gate or deployment occurred.

## Accepted decision versus implemented capability

| Area | Owner-approved target | R2B.2A result |
| --- | --- | --- |
| Publication unit | One ready item; batch later composes independent items | Implemented and integration-tested for one item |
| Legacy cohorts | Preserve snapshots/history and public compatibility | Implemented; item event takes precedence, cohort fallback remains only without item events |
| Concurrency | Exact item preview token, atomic recheck, honest conflict | Implemented with item lock, latest-event-bound token and idempotent repeat |
| Replacement | New unready candidate cannot accidentally remove valid public bytes | Implemented as `replacement_staged`; same-candidate invalidation remains fail closed |
| Roles | Owner alone mutates global media; Reviewer read-only | Implemented in backend and current Reviewer UI |
| Manual/factory | Equal inputs to one CatalogueMedia system; no factory dependency | Existing manual path validated; integration contract documented; factory unchanged/not run |
| Guided Owner flow | Create + upload/replace + review/publish with few transitions | Deferred to R2B.2B; not claimed |
| Batch queue | Per-item results: success/skipped/stale/blocked/failed | Contract recorded for R2C; not implemented |
| Personal photo fallback | Private photo → Catalogue fallback → placeholder | Contract recorded for R3; not implemented |
| Factory automation | Provenance-rich recommendations, explicit Owner publish | Contract recorded for R7; not implemented |

## Changed runtime and endpoints

### Persistence/runtime

- additive migration and `CatalogueMediaItemPublication` model;
- item-readiness and exact publication-request fingerprint computation;
- transactional publish/revoke services and audit events;
- item-first public projection with bounded cohort compatibility;
- safe different-candidate staging and strict same-candidate invalidation;
- legacy `is_primary`/factory fallback materialization without redefining `/primary` as `/select`.

### API

- added `GET .../items/{item_id}/publication` for Reviewer/Owner preview;
- added Owner-only `POST .../publication/publish` and `POST .../publication/revoke`;
- changed media `reject`, `illustration-action` and item `decision` from Reviewer/Owner to
  Owner-only;
- retained all historical cohort endpoints as transitional compatibility.

### Current frontend

- Reviewer no longer sees or can invoke comment/suitability, selection/upload or cohort publication
  controls on the current review page;
- focused localized public-reason copy remains accurate;
- no compact Owner create/upload/publish workflow was added.

## Test evidence

All database tests used the isolated automation PostgreSQL database and test object storage with
synthetic UUIDs/bytes. Current source and tests were mounted read-only into the pinned automation
dependency image. Production credentials, objects and records were outside scope.

| Check | Result |
| --- | --- |
| Catalogue media + item publication + migration suite | `PASS` — 48 tests |
| Manual upload → processing → approve → select → suitable → item publish, no factory | Included above; `PASS` |
| Role/security matrix and public DTO/privacy | Included above; `PASS` |
| Stale token, repeat, revoke/replay, parallel selection/publish | Included above; `PASS` |
| Cohort compatibility, replacement, facts/rights/derivative/suitability fail closed | Included above; `PASS` |
| Public Exchange representative query budget | `PASS` — 1 test; established `<=5` SQL statements retained |
| Neighbouring authoring/contribution/merge/public/privacy regressions | `PASS` — 62 tests; two pre-existing FastAPI deprecation warnings |
| Full migration matrix + deploy-safety unit contract | `PASS` — 71 tests; every pinned head/operational revision updated to sole head `20261027_0062` |
| Backend Ruff format/lint | `PASS` — 431 files / all checks |
| Backend mypy | `PASS` — 168 source files |
| Focused Angular unit | `PASS` — 2 files / 17 tests |
| Frontend lint | `PASS` |
| i18n parity | `PASS` — 2,882 EN / 2,882 RU messages |
| Localized RU/EN build | `PASS`; pre-existing bundle/SCSS budget warnings only |
| Focused Playwright role/responsive/accessibility | `PASS` — 3/3 |
| Real isolated Reviewer API/browser | `PASS` — 1/1; real login, EN/RU page, direct suitability/publish `403`, no write controls |
| `git diff --check` | `PASS` before implementation commit; repeated at documentation closeout |

The visual browser matrix covers Owner, Ordinary and read-only Reviewer fixtures; RU/EN; Light/Dark;
desktop, tablet, 390 px and 320 px; keyboard/focus; no serious/critical axe finding; and no
horizontal overflow. It is frontend fixture evidence. Privacy-safe ignored screenshots include:

- `artifacts/ui-review/redesign-phase4/catalogue-reviewer-read-only-en-light-320.png`;
- `artifacts/ui-review/redesign-phase4/catalogue-reviewer-read-only-en-light-tablet.png`;
- `artifacts/ui-review/redesign-phase4/catalogue-reviewer-read-only-ru-dark-390.png`.

The separately gated `r2b2a-reviewer-real-api.spec.ts` uses a synthetic database fixture, real
session/CSRF/backend endpoints and the localized browser frontend. It proves Reviewer can load the
real item queue/detail in EN/RU while direct suitability and item-publish writes return `403` and
write controls remain absent at 390 px. Fixture cleanup passed. It does not mock application APIs.

The manual Owner workflow requested for R2B.2B has no visual acceptance evidence in this package.
Existing Owner captures are not presented as proof that its transition count was reduced.

The normal Docker rebuild path remains affected by the host's absent
`docker-credential-desktop` helper. As in R2B.1, already built isolated dependencies were used with
current source/test mounts; Alembic upgrade/downgrade and all reported product tests passed. This
host tooling issue is not hidden and is not counted as a product success.

The expanded migration closeout caught and corrected stale `0061` expectations in older migration
tests, deploy-safety graph coverage and three isolated backup/restore/PostgreSQL drill constants.
The new migration's deliberate upgrade-from/downgrade-to `0061` assertions remain unchanged. The
full 71-test matrix then passed against sole head `0062`.

## Security, privacy and preservation

- Guest and Ordinary receive no administrative read/write capability.
- Reviewer gets read-only media review/readiness; direct write attempts are denied server-side.
- Owner must present the exact item token for publication; repeat is idempotent and a pre-revoke
  token is stale after revocation.
- Public DTOs still omit original keys/files, signed inspection grants, rights evidence, actor/
  reviewer identities and private Collection fields/media.
- Item events and cohort rows coexist without deletion/backfill. Rights, provenance, moderation,
  selection, suitability, derivative and audit histories are preserved.
- Personal `CollectionItem` uploads and private-media authorization are unchanged.
- Москвич-407, ГАЗ-12 ЗИМ, early «Автолегенды СССР» and other real candidates were not touched.

## Limitations and residual risks

- R2B.2B is required before the Owner has the requested simple create/upload/replace/publish UI and
  real browser/API acceptance. The current backend sequence remains multiple protected calls.
- R2C must design bounded batch orchestration, durable individual results and safe retry; no batch
  endpoint exists yet.
- R3 must implement Catalogue fallback set-wise in Collection lists/detail/web/native and preserve
  error-versus-absence/privacy semantics.
- R7 must define narrow service credentials/operations and recommendation provenance before any
  factory automation; no autonomous approval/publication is allowed.
- R2D merge execution still does not transfer publication and must preserve original-UUID item
  events under the accepted conservative contract.
- Production migration/data/performance/runtime remain `NOT TESTED`; the migration exists only in
  isolated local test state.

## Verdict and next recommendation

`PASS` is justified for R2B.2A because the changed publish path is atomic and integration-tested,
role enforcement is server-side and real-browser verified for Reviewer, legacy publications and
histories are preserved, replacement is safe, public output remains fail closed and bounded, and
all focused checks passed.

The larger R2B.2 objective remains `PARTIAL`: the correct next package is R2B.2B under separate
Owner authorization. It should consume the implemented item API to provide one compact manual
Owner journey and must verify the real public projection after processing/publication. Do not start
R2C, R3 or R7 as part of that work. OPS-01 remains in force.
