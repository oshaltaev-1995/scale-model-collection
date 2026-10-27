# R2B.2B Guided Owner Catalogue Workspace — Run Report

**Date:** 2026-10-28

**Verdict:** `PASS` for the bounded R2B.2B repository package

**Combined R2B.2:** `PASS` on the work branch; no later package is authorized automatically

**Production:** unchanged and not tested; OPS-01 active

**Branch:** `codex/renovation-r2b2b`

**Exact base:** R2B.2A `6151656e89dc9daa5829ce0b7d1eba4d64b1864e`

**Design contract commit:** `e23b8096d609321191c81c8e7f61e97d76b21f74`

**Implementation commit:** `1a188dff775335574adea54834740a1e38a71640`

**Documentation closeout:** this report is included by the final ordinary documentation commit;
its immutable pushed HEAD, upstream equality and clean status are recorded in the Git handoff and
final response because a commit cannot contain its own SHA

## Executive result

Owner Admin can now complete the full one-model task in one exact-item workspace: create a draft,
manually upload a rights-documented image without the factory, wait for real worker processing,
approve, select, decide suitability, publish the Catalogue record, publish the exact image
checkpoint, and see the loaded public result. An existing candidate is resumable after a direct URL
refresh without re-uploading. A replacement remains staged beside the still-public old image until
its own explicit checkpoint cuts over.

The interface exposes one state-derived next action and a compact five-layer summary. Legal inputs,
blockers and errors remain visible; rights/provenance, alternate candidates, history, UUIDs,
checksums and fingerprints remain available in disclosures. Record and image publication are never
reported as one result.

The real acceptance run used synthetic data, isolated PostgreSQL, Garage object storage, the real
worker, real backend/session/CSRF APIs and a localized browser. No factory endpoint was called. No
production or real Catalogue data was accessed.

## UX before and after

| Measure                                                |                     R2B.2A baseline |                                                     R2B.2B result |
| ------------------------------------------------------ | ----------------------------------: | ----------------------------------------------------------------: |
| Administrative pages for one item task                 |            3; public publish absent |                  1 exact-item workspace plus optional public link |
| Repeated model searches                                |                          At least 1 |                                                                 0 |
| Cross-route transitions, upload → review → publication |    At least 2; final action missing |                                                                 0 |
| Safe-action confirmations                              |               Inconsistent by route |                                                                 0 |
| Final publication confirmation                         |            Item-image action absent | 1 inline confirmation for record and 1 for image; reasoned revoke |
| Technical identifiers in primary reading path          |       UUID/SHA/fingerprint dominant |                                       0; retained in a disclosure |
| Public-result truth                                    | Inferred from separate admin states |                    Public DTO and actual derivative load verified |

The workflow keeps every required mutation explicit. Its reduction is in navigation, repeated
search and context reacquisition, not in legal or publication checks.

### Owner tasks made simpler

- **New model:** Save draft immediately continues into image upload in the same component and URL
  context; the upload panel opens without losing the newly created record.
- **Existing candidate:** Direct URL/refresh reloads the candidate and derives its next valid action;
  no upload is requested again.
- **Replacement:** current public and staged images remain visually distinct and comparable until
  cutover.
- **Recovery:** processing, stale state and verification failure explain the next safe step instead
  of claiming success.
- **Return:** records/review links carry the exact item and preserved return URL, eliminating a
  second search.

## Implemented surface and APIs

The new dynamic route is `/catalogue/manage/items/:catalogueItemId`; `new` is Owner-only and an
existing UUID permits Owner operation or Reviewer read-only inspection. One route configuration is
intentional: replacing `new` with the created UUID no longer destroys the component and its pending
upload/notice state.

The workspace reuses existing protected operations:

- Catalogue item create/update and explicit `publish` action;
- `/catalogue/media/items/{item_id}/upload-intent`, direct object-store form upload and finalize;
- protected media detail, `/approve` and `/select`;
- `/catalogue/review/illustrations/items/{item_id}/decision`;
- `GET .../items/{item_id}/publication` plus exact-token `/publish` and reasoned `/revoke`;
- public `GET /api/v1/catalogue/items/{item_id}` and its eligible derivative URL.

No backend write endpoint and no schema migration were added. Protected illustration detail now
includes the existing editorial state so UI copy does not infer whether the record itself is public.

## Changed files

### Guided workspace and navigation

- `frontend/src/app/catalogue/catalogue-item-workspace-page.ts`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.html`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.scss`
- `frontend/src/app/catalogue/catalogue-item-workspace-page.spec.ts`
- `frontend/src/app/app.routes.ts`
- `frontend/src/app/app.routes.spec.ts`
- `frontend/src/app/catalogue/catalogue-manage-page.ts`
- `frontend/src/app/catalogue/catalogue-manage-page.html`
- `frontend/src/app/catalogue/catalogue-manage-page.scss`
- `frontend/src/app/catalogue/catalogue-manage-page.spec.ts`
- `frontend/src/app/catalogue/media-review-page.ts`
- `frontend/src/app/catalogue/media-review-page.html`
- `frontend/src/app/catalogue/media-review-page.spec.ts`

### API contract and localization

- `frontend/src/app/core/catalogue-media.service.ts`
- `frontend/src/app/core/catalogue-media.service.spec.ts`
- `frontend/src/locale/messages.xlf`
- `frontend/src/locale/messages.ru.xlf`
- `backend/src/scale_model_collection/api/catalogue_illustration_review.py`
- `backend/tests/integration/test_catalogue_media.py`

### Real acceptance infrastructure

- `frontend/e2e/r2b2b-owner-real-api.spec.ts`
- `backend/scripts/r2b2b_owner_fixture.py`
- `Makefile`

### Programme documentation

- `docs/renovation-2026/design/R2B2B-screen-and-interaction-contract.md`
- `docs/renovation-2026/design/R2-catalogue-workspace-blueprint.md`
- `docs/renovation-2026/packages/R2B2B-guided-owner-workspace.md`
- `docs/renovation-2026/reports/2026-10-28-R2B2B-guided-owner-workspace.md`
- `docs/renovation-2026/README.md`
- `docs/renovation-2026/ROADMAP.md`
- `docs/renovation-2026/STATUS.md`
- `docs/renovation-2026/BACKLOG.md`
- `docs/renovation-2026/DECISIONS.md`

The fixture refuses non-test environments and database names, creates only synthetic Owner,
Reviewer and Catalogue records, and cleans the scoped publication/revision/media/item history.

## Real Owner and Reviewer E2E

`make r2b2b-real-e2e` completed two tests in 23.0 seconds:

1. **Owner creates, resumes, publishes and safely replaces one model image** — 20.1 seconds.
2. **Reviewer sees the same evidence read-only and direct mutations remain forbidden** — 1.3
   seconds.

The Owner test performed real draft creation, upload intent, Garage transfer, finalize, worker
processing, direct refresh, technical approval, selection, suitability, record publication and
item publication. It deliberately changed suitability concurrently before publication: the first
request returned stale, the UI sent no automatic retry, refreshed the exact fingerprint, and
required a new explicit confirmation. The successful retry was verified through the public item DTO
and a browser-loaded derivative.

Replacement candidate B then progressed through the same real path. Public candidate A remained
available while B reported `replacement_staged`; B cut over only after its checkpoint. Publication
history contained both events and A remained preserved. A separate unpublished sibling under the
same manufacturer remained unready and did not block the item, proving independent publication.

The Reviewer loaded the same evidence without mutation controls. Direct approval and item-publish
requests returned `403`. The test captured all application requests matching factory/job routes and
asserted the list was empty. Fixture cleanup passed.

## Verification results

| Check                                                        | Result                                                                                        |
| ------------------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| Real PostgreSQL + Garage + worker Owner/Reviewer Playwright  | `PASS` — 2/2                                                                                  |
| Focused Angular workspace/service/route tests                | Included in full suite; `PASS`                                                                |
| Full frontend unit suite                                     | `PASS` — 90 files / 500 tests                                                                 |
| Frontend format check and lint                               | `PASS`                                                                                        |
| i18n parity                                                  | `PASS` — 3,006 EN / 3,006 RU messages                                                         |
| Localized RU/EN production build                             | `PASS`; pre-existing bundle/SCSS warnings only; workspace SCSS 7.98 KiB                       |
| Focused Catalogue-media integration/security/publication set | `PASS` — 10 tests / 18 deselected                                                             |
| Representative R1A–R2B.2A backend regression                 | `PASS` — 9 tests in 8.25 s                                                                    |
| Backend Ruff format/lint                                     | `PASS` — 433 files / all checks                                                               |
| Backend mypy                                                 | `PASS` — 168 source files                                                                     |
| Alembic heads                                                | `PASS` — sole head `20261027_0062`                                                            |
| Real layout/accessibility                                    | `PASS` — RU/EN, Light/Dark, 1440/768/390/320, no overflow, zero serious/critical axe findings |
| `git diff --check`                                           | `PASS` before implementation commit and documentation closeout                                |

The nine-test cross-package regression covered R1A incomplete-location consent suppression, R1B
bounded/viewer-safe public Catalogue, R1C contribution role/history preservation, R1D logout-all,
R2A explicit authoring publication and Reviewer denial, and R2B manual item publication,
replacement and historical-cohort compatibility.

### Error and recovery evidence by level

| Case                                                                            | Evidence level                                                                |
| ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Unsupported file and missing rights confirmation                                | Angular component tests                                                       |
| Object-storage transfer failure and honest no-candidate state                   | Angular component test                                                        |
| Worker/processing failure, rights enforcement, duplicate and private-domain DTO | Backend integration coverage                                                  |
| Stale selection/review and stale item publication                               | Backend integration plus real stale-publication browser path                  |
| Reviewer permission denial                                                      | Backend integration plus real direct API/browser `403`                        |
| Public derivative unavailable after checkpoint                                  | Angular verification/error-state test; successful derivative load is real E2E |

This distinction is intentional: only the sequential Owner/Reviewer scenarios above are claimed as
real browser/API/storage/worker acceptance.

## Role, privacy and publication boundaries

- Guest and Ordinary users cannot enter the administrative workspace or write Catalogue/media.
- Reviewer can inspect an existing item, candidate evidence, history and readiness, but cannot
  create an item or mutate approval, selection, suitability or publication.
- Owner actions remain individually authorized by the backend; the frontend never chains several
  mutations behind one action.
- Exact readiness fingerprint is used as received. A stale conflict refreshes state and never
  silently publishes.
- Public DTO/derivative checks remain fail closed and do not expose original object keys, signed
  inspection grants, private rights evidence, actor identities or personal Collection media.
- Old cohort snapshots, per-item events, media, selections, decisions, provenance and audit history
  are preserved.

## Visual evidence and hashes

Evidence is synthetic and ignored by Git under
`artifacts/renovation-2026/R2B2B-20261028-01/`. The complete machine-readable manifest is
`manifest.json`. Baseline captures were copied from the privacy-safe R2A evidence set. SHA-256:

| Capture                                                | SHA-256                                                            |
| ------------------------------------------------------ | ------------------------------------------------------------------ |
| `before/01-owner-record-creation-en-light-1440.png`    | `77fc6a212516ce6bec455420c906ba8e61a5b1d9230f5f8b283b5b515cab09f4` |
| `before/02-owner-record-creation-en-dark-390.png`      | `30fd7902466b5dc83b1424be1cc76d1029125169e50c7fc24292e3aea9337def` |
| `before/03-reviewer-legacy-workspace-en-dark-1440.png` | `c83f8cdb5fa3998032618d09c180991817558bc7edf91c61a5905024ef18f8e0` |
| `real/01-create-model-light-1440.png`                  | `c71f878010551d076a0bdeae8f02743a7d506ae2eaa7075c46e8bc6a307c0c41` |
| `real/02-manual-upload-light-1440.png`                 | `1891099f85a55e932f2a233bcb2effa33075c44db7d01a49c4b3471393bc0ac9` |
| `real/03-processing-light-1440.png`                    | `0614927a9067dfc0f307ad0cf88156ccc5acbd9b23a4a7c5948f9ae2ac8a9d9f` |
| `real/04-pending-review-light-1440.png`                | `67ededc33e8eb699bd7da19676def6da8aa6b3ab6fe1bc5d7299569b7760c1a1` |
| `real/05-approved-existing-candidate-light-1440.png`   | `2e2241a045b4f4585e348e9953d2701094b2afd4e2babcdd627fa75296a0f65d` |
| `real/06-suitable-record-draft-light-1440.png`         | `5269e5c3061780a35b7dad1ff2b5640469c7bebb825100931cfdbda088b262ae` |
| `real/07-ready-to-publish-light-1440.png`              | `5024cc00512b6f80cf00566c580c411934d3941c9e77ef373557154e56813a7a` |
| `real/08-stale-conflict-light-1440.png`                | `b6c3140494325fb13e7589c8e833cd52cd0f4eef0387ac8af963dfeb407301d3` |
| `real/09-published-light-1440.png`                     | `97c636d8949fb6c3be962d2276fa5fc6f31887bcc0fb338d0e922d0884f5149e` |
| `real/10-replacement-staged-light-1440.png`            | `bdda7c2cc1ad4f6d5167370566d5084e37e3e36cb52eccdceeb1dcf8f383caaa` |
| `real/11-replacement-published-light-1440.png`         | `b918d1c1e98c7d137ca68a107450bfd2e8bbc5f90d4ff47eee1dc75a1eef1eda` |
| `real/12-replacement-published-dark-1440.png`          | `602995f9d3259c4d4935726f11a3f92bce2c228e9c1872387e226dc0a0628921` |
| `real/13-replacement-published-dark-768.png`           | `bcc688cc3605c93b410c5f6dbac8cb3dc15b4e57ae891b9d1ae08b003d5a0939` |
| `real/14-replacement-published-ru-390.png`             | `013286e061ba69340edbf212d97aca037ca69e7372ece7634ede596e35999438` |
| `real/15-replacement-published-ru-320.png`             | `d8df9a3909563a9fd07b2c52a243829a2f45565bc6569b1ed0a502263ed5eebe` |
| `real/16-reviewer-read-only-light-1440.png`            | `c10171a9a8ba5bb0cf63beafc4bae7695966fdbad8ca7cb76106d61a9d63c782` |

The critical visual review removed a duplicated prepared/public image card, made upload versus
server processing explicit in both the summary and primary task, and replaced Reviewer-oriented
blocker wording with a clear read-only explanation. Final captures were inspected at original
resolution. No material R2B.2B UX blocker remained.

The evidence run temporarily delayed one real finalize request by 2.5 seconds in the browser to
make the genuine asynchronous processing state deterministic; the request was not mocked or
replaced. The skip link is normally focus-revealed and was hidden only during full-page stitched
evidence capture to avoid a Playwright screenshot artifact.

## Host tooling note

The host Docker configuration references a missing `docker-credential-desktop` helper. The run used
temporary `/tmp/smc-r2b2b-docker-config` containing only the available Compose plugin; the user's
Docker configuration was not edited. Current source was used by the rebuilt real E2E application
and by read-only source mounts for focused backend checks. The workaround is infrastructure-only
and is not counted as product evidence.

## Remaining defects and deferred scope

No material blocker remains for the bounded one-item workspace. Deliberately outstanding work is:

- R2C server-paged aggregate queue, Owner-wide processing view, selection of 1/10/N items and honest
  `success/skipped/stale/blocked/failed` batch results;
- raw pending-media operational actions still lack a dedicated routed aggregate surface;
- R2D duplicate/logo/provenance integration and conservative merge behavior;
- R3 private-photo priority/fallback and R7 factory integration;
- accumulated full release gate, production migration/data/performance/runtime and deployment.

The legacy Records, Images and Review routes remain for specialized/compatible use; this package
does not delete capabilities. AUD9-005 remains partial at programme level because scalable batch
review belongs to R2C, although single-item continuation and decision persistence are now complete.

## Verdict and next recommendation

`PASS` is justified for R2B.2B: the full manual Owner journey and safe replacement passed against
real isolated services; the public result was verified rather than inferred; stale state did not
auto-retry; Reviewer denial is enforced both in UI and backend; the independent item did not wait
for its sibling; responsive/accessibility/i18n gates passed; and critical visual findings were
corrected before closeout.

Combined R2B.2 is now `PASS` on the work branch. The next logical package is R2C, but it requires
separate Owner authorization. No R2C, R2D, R3, R7, main merge, production gate or deployment was
started. OPS-01 remains in force.
