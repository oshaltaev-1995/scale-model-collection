# Run Report — R1B Guest Catalogue Continuity

## Run identity

| Field | Value |
|---|---|
| Local date | 2026-10-27 EET (`+0200`) |
| Run ID | `R1B-20261027-01` |
| Package | R1B — Guest Catalogue Continuity (`AUD1-001`, P1) |
| Repository | `oshaltaev-1995/scale-model-collection` |
| Branch | `codex/renovation-r1b` |
| Verified base | R1A `685582b7e990b99c372544a2880cc940e3d1014b` |
| R0 reference | `b2a152d57c55a2ee0af258193c7f6f762b748a28` |
| Starting `origin/main` | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Historical production application SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; not accepted as current |
| Current production SHA | `NOT VERIFIED`; read-only SSH authentication failed before command execution |
| Final package commit | At report freeze, not yet assigned: the commit contains this report and cannot contain its own SHA; branch history and owner closeout provide it. |
| Worktree at report freeze | 16 intended R1B paths; uncommitted because this report is part of the final commit. |

## Authorization and scope

The owner accepted R1A as `PASS` and authorized only R1B: repair guest Catalogue list/detail
continuity, retain participant-only Exchange access, add real regression coverage, continue the
renovation journals, commit, and push the work branch. The branch was created from the exact R1A
HEAD after confirming the repository state and absence of a conflicting local or remote R1B
branch.

No merge, deployment, production migration or mutation, R1C/R2 work, redesign, QA-object deletion,
Catalogue image work, or R1A privacy-control change was authorized or performed.

## Root cause and policy boundary

The Catalogue detail itself was already public. After it loaded, `CatalogueDetailPage.load()`
unconditionally called `loadOffers()`, which invoked
`GET /api/v1/catalogue/items/{id}/exchange-offers`. The backend intentionally declares
`ParticipantAuth` for that endpoint. An anonymous request therefore returned `401`, and the common
auth-session interceptor correctly treated the protected API response as an expired session and
called `AuthService.expireSession()`. Catalogue was not among its narrow anonymous exceptions, so
the public route navigated to Login.

R1B fixes the caller boundary: `loadOffers()` returns before any request when no initialized user
is present. That single guard also covers initial load, retry, and pagination. It does not change
the backend endpoint, `ParticipantAuth`, the interceptor, or `expireSession()`.

With Exchange enabled, a guest now sees a localized sign-in invitation with a return URL to the
Catalogue item. With Exchange disabled, the section remains absent. Authenticated users retain the
existing Exchange request/UI path; a real protected `401` still redirects an expired authenticated
shell to Login.

## Changed files

| File | Change |
|---|---|
| `frontend/src/app/catalogue/catalogue-detail-page.ts` | Stop Catalogue Exchange loading before the service call when `auth.user()` is absent. |
| `frontend/src/app/catalogue/catalogue-detail-page.html` | Show offer count/states only to authenticated users; show localized guest sign-in invitation only when Exchange is enabled. |
| `frontend/src/app/catalogue/catalogue-detail-page.spec.ts` | Assert zero guest Exchange calls, visible invitation, and no false empty-offers state. |
| `frontend/src/locale/messages.xlf` | Register the two EN source messages. |
| `frontend/src/locale/messages.ru.xlf` | Add final RU translations for the prompt and action. |
| `frontend/e2e/r1b-guest-catalogue.spec.ts` | Add deterministic and real-isolated-backend Guest Catalogue, capability, privacy, responsive, navigation, and session-expiry regressions. |
| `backend/tests/integration/test_catalogue.py` | Prove public DTO neutrality/private-key absence and invalid-cookie list/detail/provenance continuity. |
| `backend/scripts/r1b_guest_catalogue_fixture.py` | Seed and remove the fixed real-API browser fixture behind explicit test-environment, opt-in, and `*_test` guards. |
| `Makefile` | Make the supported full E2E runner install the guarded fixture, enable the real scenario, and clean up on exit. |
| `docs/renovation-2026/{README,STATUS,BACKLOG,DECISIONS,ROADMAP}.md` | Record package closure, PRD-03 policy, remaining gate, and no-deploy state. |
| `docs/renovation-2026/packages/R1B-guest-catalogue.md` and this report | Define the package contract and reproducible execution record. |

No backend application source, authorization dependency, schema, migration, production
infrastructure/data, media, R1A privacy source, or production file changed. The only infrastructure
change is bounded local test-runner fixture orchestration.

## Regression design

### Deterministic browser matrix

The route-backed Catalogue fixture deliberately includes a public image and complete maker/series
links while leaving the real Exchange endpoint unmocked. It checks:

- real runtime capability reports Exchange enabled;
- real `/auth/me` and protected Catalogue Exchange endpoints return `401` for the invalid cookie;
- direct detail, refresh, list → detail → browser back, manufacturer, and series navigation in EN
  and RU;
- the localized sign-in prompt and locale-correct `returnUrl`;
- rendered public image and allowed public characteristics;
- no known private fixture strings and no horizontal overflow at 390 px and 320 px;
- zero Catalogue Exchange requests initiated by the guest page.

Separate scenarios suppress Exchange through the capability response and prove that neither the
section nor request appears, then model an initialized authenticated shell while sending the
Exchange call to the real protected endpoint to prove that `401` still redirects to Login.

### Real isolated API/browser matrix

A guarded fixture populated one published Catalogue item with fixed namespaced IDs in the dedicated
test database. `make e2e` refuses to install it unless the explicit flag, `SMC_ENVIRONMENT=test`,
`SMC_RUN_DATABASE_TESTS=1`, PostgreSQL driver, and a database name ending in `_test` all agree. It
removes only its four fixed rows after the suite; a post-run API query confirmed `total=0` for its
unique name. Playwright used the real Catalogue list/detail APIs and a real invalid session cookie,
then checked:

- `/auth/me` = `401`;
- public Catalogue detail = `200`;
- protected Catalogue Exchange offers = `401`;
- `owned=false`, `wishlist_state=null`, and `wishlist_item_id=null`;
- absence of `owner_user_id`, `purchase_price`, `private_notes`, `tags`, `photos`, and
  `acquisition` in the public detail DTO;
- EN/RU hard-load, refresh, list → detail → back, manufacturer, and series navigation;
- zero guest-page Exchange requests.

The real isolated fixture has no Catalogue image. R1B did not add one because Catalogue image work
was explicitly excluded. Image rendering is therefore demonstrated by deterministic public DTO
browser coverage and retained repository media/API regressions, not by a newly seeded real media
object.

## Isolated environments

No ordinary development or production database/bucket was used.

| Purpose | Compose project | PostgreSQL database | S3 bucket | PG / Garage / backend / public ports |
|---|---|---|---|---|
| Focused real R1B browser/API and backend gates | `scale-model-collection-r1b` | `smc_r1b_test` | `smc-r1b-private-media-test` | `55435` / `13902` / `18102` / `14302` |
| Final clean full Playwright/reproducibility gate | `scale-model-collection-r1b-repro` | `smc_r1b_repro_test` | `smc-r1b-repro-private-media-test` | `55437` / `13904` / `18100` / `14300` |

Mailpit used `11027/18027` and `11029/18029` respectively. Test-name guards accepted both
database and bucket names. Shutdown removed only the dedicated containers and networks and retained
the isolated volumes for reproducibility.

## Commands and exact outcomes

| Command / scenario | Outcome |
|---|---|
| Focused Angular detail + auth-interceptor specs | `PASS`: 2 files, 20 tests. |
| `npm --prefix frontend run i18n:check` | `PASS`: EN 2850 / RU 2850 units. |
| Frontend lint during focused verification | `PASS`. |
| Focused backend Catalogue/public Exchange/profile/feature-gate tests | `PASS`: 24 tests, plus the focused public Catalogue safety test 1/1. |
| Focused R1B Playwright with guarded real seed | `PASS`: 4/4; includes the real isolated Catalogue API/browser scenario. |
| `make frontend-check` | `PASS`: clean install, format, lint, 88 test files / 455 tests, localized production builds. Existing bundle/style budget warnings remained non-fatal. |
| Full supported `make e2e` from a fresh isolated database | `PASS`: the runner seeded and removed its fixed fixture; 179 passed, 1 explicitly conditional skipped, 0 failed in 2.2 minutes. The real R1B API/browser scenario passed in the full run. |
| `make backend-check` in the final isolated project | `PASS`: Ruff format/check over 428 files; strict mypy over 168 application source files plus a targeted clean mypy check of the fixture script; 1741 passed, 4 environment-gated skipped, 2 Starlette deprecation warnings in 431.70 seconds. |
| `alembic current`, `heads`, `check` | `PASS`: current and sole head `20261023_0061`; no new upgrade operations detected. |
| `uv run --directory backend pip-audit` | `PASS`: no known dependency vulnerabilities; the local non-PyPI project package itself is not auditable. |
| `npm --prefix frontend audit --omit=dev --audit-level=high` | `PASS`: 0 production-dependency vulnerabilities. |
| Secret hygiene, Markdown links, Compose configs, `git diff --check` | `PASS`; repeated after documentation/staging for the final candidate. |

The four backend skips are existing explicit environment gates: two mail-delivery tests require the
mail-test flag, and two production-foundation checks require a Docker CLI inside the backend test
container. None covers Catalogue, Exchange, or R1A consent behavior.

The one full browser skip is the existing opt-in Phase 2 screenshot capture. The real R1B scenario
ran and passed inside the full supported runner. R1B browser/runtime acceptance therefore does not
rest exclusively on unit mocks or manually prepared state.

## Diagnostic runs that were not candidate failures

- The first focused browser run exposed the original chain because an old localized
  frontend distribution was still being served: the guest page sent Exchange, received `401`, and
  left Catalogue. Rebuilding the current candidate and rerunning produced 4/4 passing scenarios.
- A first attempt to run the full suite against custom `14302/18102` ports produced 164 passes,
  15 failures, and 1 skip because legacy p213 specs target the supported runner ports
  `14300/18100`; every R1B scenario passed in that attempt. The suite was rerun in a second
  isolated project on the supported ports and completed 178 passed, 2 skipped, 0 failed. A final
  review then identified that its real-backend R1B case still depended on a manually prepared row.
  The guarded fixture/cleanup was added and the full runner was repeated from a new empty project:
  179 passed, 1 conditional skip, 0 failed, including the real API case.

These diagnostic/interim runs were not reported as the final candidate `PASS`; the clean
superseding runs above are the acceptance evidence.

## Local privacy-safe evidence

Evidence is retained under ignored
`artifacts/renovation-2026/R1B-20261027-01/` and contains no production account or private
collection data.

| Artifact | SHA-256 | Meaning |
|---|---|---|
| `guest-catalogue-en-390.png` | `645633ea5d55dbc90049448ddf338a455b956bcb428c86d1381d2a24f158a6b3` | Deterministic EN guest detail at 390 px. |
| `guest-catalogue-ru-320.png` | `2cc2ffda46f9608ba17b52fca71f2d6ce17a0409a512a965d64fdead68887f4d` | Deterministic RU guest detail at 320 px. |
| `guest-catalogue-real-api-detail-ru-390.png` | `7070de5a05e459288054e9394b3bab49351ec0083f18a0b87e2bc3e9c49e09ad` | RU detail backed by the reproducibly seeded real isolated Catalogue API. |
| `real-api-network-summary.json` | `6588a1c08f4c0c6c02a4a8227e63a1b4856f870133faf9cb97a129df6cb52f0e` | Sanitized real API statuses/navigation and zero guest Exchange calls. |
| `synthetic-network-summary.json` | `8f4338cd81a78db031cc4e84d87ed494ae8ccdeeac4ead0393f7915a52a52d8f` | Sanitized deterministic RU/EN viewport/request summary. |

The artifacts remain untracked under the repository evidence policy; their hashes make the local
run set identifiable without committing browser output or private data.

## Production observation

The public liveness endpoint returned HTTP 200, but it does not expose an application Git SHA. A
strictly read-only SSH command was attempted through the configured production alias; public-key
authentication failed before any remote command executed. The current production SHA is therefore
`NOT VERIFIED`. The historical `63784d18...` value is not treated as current evidence.

No authenticated production endpoint, account, database, bucket, file, migration, configuration,
or deployment process was accessed or changed. Production R1B behavior remains `NOT TESTED`.

## Security and privacy invariants

- The backend Catalogue Exchange endpoint still requires `ParticipantAuth` and returns a real
  guest `401`.
- The global auth interceptor and `expireSession()` are unchanged; protected expired sessions
  still leave the authenticated shell.
- A guest page prevents the unauthorized request at source rather than ignoring a protected `401`.
- Public Catalogue DTOs remain allowlisted/neutral and the tested collection-private keys remain
  absent.
- Wishlist writes, personal Collections, Messaging, Exchange mutations, and other private
  operations retain their existing authorization.
- R1A publication-consent code was not changed and its regressions passed in the full backend gate.

## Risks and limitations

- Current production SHA, production rollout state, and real production user behavior remain
  `NOT VERIFIED` / `NOT TESTED`.
- Real isolated image delivery was not added to the R1B fixture; image work was out of scope. The
  deterministic browser fixture and existing full-suite media coverage are the bounded evidence.
- Browser Exchange-OFF capability is deterministic route-backed coverage; the backend's OFF
  route behavior is covered by an in-process ASGI route-boundary test.
- The authenticated browser shell is deterministic until the Exchange call, which reaches the
  real protected endpoint. Normal authenticated offer rendering retains existing tests.
- Existing frontend production builds emit non-fatal bundle/style budget warnings. Dependency
  audit found no production vulnerability, but the ordinary install reports development-tooling
  findings outside the runtime-only audit; they are not introduced by R1B.

## Commits, push, and deploy

- Base: `685582b7e990b99c372544a2880cc940e3d1014b`.
- Final commit/push: pending at report freeze; exact SHA is available in branch history and the
  owner closeout after this report is committed.
- Pull request / merge / release / deployment: not performed.

## Verdict

**R1B result: `PASS`; programme remains `PARTIAL`.**

`PASS` means the approved R1B work-branch candidate satisfies its bounded code, API, browser,
responsive, localization, privacy, migration, and documentation acceptance criteria. It does not
mean merged, released, deployed, or production-verified.

## R1A + R1B release assessment

The cumulative candidate is coherent and ready to enter a protected release gate. It is not yet
ready to deploy because an immutable candidate, current production SHA, backup/rollback proof,
explicit deployment authorization, and production smoke remain outstanding.

If coordinating R1B would delay the P1 privacy correction, releasing R1A independently is
reasonable: R1A is the smaller privacy-only delta and has its own full isolated gate. That is a
release-order recommendation, not deployment authorization; R1A still requires the same protected
release discipline and explicit owner approval.

Stop after R1B. R1C, R2, redesign, merge, release, and deployment were not started.
