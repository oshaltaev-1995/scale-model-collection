# Run Report — R0 Discovery

## Run identity

| Field | Value |
|---|---|
| Local date/time | 2026-10-26, 21:29–21:53 EET (`+0200`) for the recorded closing checks |
| Run ID | `R0-20261026-01` |
| Package | R0 — Discovery and Roadmap Bootstrap |
| Repository | `oshaltaev-1995/scale-model-collection` |
| Branch | `codex/renovation-r0` |
| Starting repository/docs HEAD | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Recorded production release / inspected matching application tree | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; current served SHA was not independently queried; application tree unchanged by R0 |
| Final repository HEAD | At report freeze, not yet assigned: the single commit contains this file and cannot contain its own hash; exact closing SHA is reported in branch history and the user closeout. |
| Documentation publication at report freeze | Not yet committed or pushed; this is a factual pre-commit freeze, not a claimed publication. |
| Initial worktree | clean on the canonical repository before creating the R0 branch |
| Worktree at report freeze | staged docs-only set plus final review corrections; no application file modified |

## Objective and scope

Read the repository authority, current implementation, migrations, owner renovation brief,
screenshots/PDFs, and historical audits; reconcile them into an additive R0–R8 programme; record
conflicts and uncertainty; propose one first R1 package. No R1 implementation, data mutation,
migration, media campaign, or deployment was authorized.

## Sources inspected

- root `AGENTS.md` and its Read First documents;
- platform roadmap, release report, closure/audit/package records, relevant code and tests;
- all Alembic revision metadata through `20261023_0061`;
- the four exact archives and hashes in [SOURCE_INDEX.md](../SOURCE_INDEX.md), including all three
  bootstrap Markdown files, 22 general screenshots, 9 Social QA screenshots, 8 Social QA PDFs, and
  18 Markdown files in the reports archive: 17 substantive audit/report documents plus its local
  `AGENTS.md`.

Raw evidence contained account email, identifiers, handles, private messages/media, and collection
content. It remained outside Git and was used only to create redacted factual summaries.

## What changed

Created the ten files under `docs/renovation-2026/` required by the kickoff and added
`artifacts/renovation-2026/` to `.gitignore`. No existing roadmap was overwritten. No application,
test, schema, dependency, deployment, or production file changed.

At the owner's explicit request, the separate 19 September checkout under
`Documents/ChatGPT/scale-model-collection` was removed from its old location by moving its root and
previously nested worktree to two recoverable folders in the macOS Trash. The canonical
`Code/scale-model-collection` checkout was resolved independently before the move and remained the
working repository.

## IDs and findings

- `AUD1-001` — reopened and reproduced against the current public surface. Anonymous list and item
  API return 200; direct browser detail redirects to login. Network/code correlation shows an
  auth-only Exchange offers request returns 401 and reaches session expiry while Catalogue is
  absent from the public allowlist.
- `AUD4-001` — `REOPENED` P1. Released fixes exist, but R0 found a static fail-closed gap: the
  correlated consent predicate omits the optional `location` requirement used by the direct helper,
  so a profile hidden by the direct path can remain eligible in correlated identity/content
  projections. Direct location-value leakage, current production exposure, and two-account
  revocation remain `NOT TESTED`; this is the first implementation gate.
- `AUD9-002` / `PRD-01` — current authenticated contribution/correction writes conflict with the
  owner-admin-only direction.
- `OWNER-SOC-001` — Community notification failure preserved as open; the fragment/read-path is a
  hypothesis until an isolated read/unread/request-URL reproduction.
- `OWNER-SOC-002` / `PRD-17` — separate Saved APIs are confirmed; data loss is not indicated;
  unified navigation remains an owner decision.
- `OWNER-SOC-003/004` — social density and narrow-layout observations recorded as UX backlog, not
  technical failures.
- `PRD-02` through `PRD-16` — normalized in the decision register with current implementation
  status and entry gates.
- `AUD9-013` — no source issue exists; no synthetic entry was created.

All other normalized IDs and destinations are in [BACKLOG.md](../BACKLOG.md).

## Commands and exact outcomes

| Command/scenario | Outcome |
|---|---|
| Git branch/SHA/remotes/status/log inventory | Canonical repo confirmed; starting tree clean; `origin/main` and local starting SHA both `50f2fc47...`; R0 branch created without reset/rebase. |
| `uv run alembic heads` from `backend/` | PASS: exactly `20261023_0061 (head)`. A root-directory attempt could not locate the backend-only executable; rerun from the correct project directory passed. |
| `npm test -- --include=src/app/notifications/notifications-page.spec.ts --include=src/app/core/auth-session.interceptor.spec.ts` | PASS: 2 files, 17 tests. |
| `npm test -- --include=src/app/catalogue/catalogue-detail-page.spec.ts` | PASS: 1 file, 8 tests. Existing mocks return successful offers and therefore do not cover the live anonymous 401 interaction. |
| `./node_modules/.bin/vitest run src/app/notifications/notifications-page.spec.ts src/app/core/auth-session.interceptor.spec.ts` | FAILED BEFORE TESTS: Angular compiler/setup was bypassed (`describe` unavailable); 2 suites failed, 0 tests ran. Classified as an invalid operator invocation, not a product failure; supported Angular runner passed. |
| `uv run pytest tests/integration/test_catalogue.py::test_public_catalogue_read_is_bounded_searchable_and_viewer_safe -q` | SKIPPED: `SMC_RUN_DATABASE_TESTS=1` and an isolated `*_test` database were not configured. No database was contacted or mutated. |
| Read-only `/health/live`, `/health/ready` | HTTP 200 / live and ready. |
| Read-only runtime capabilities | HTTP 200; Community and Messaging reported enabled. |
| Read-only anonymous Catalogue list | HTTP 200; public total `1198`. |
| Read-only anonymous Catalogue item API | HTTP 200 for the sampled published item. |
| Anonymous browser direct item detail | REPRODUCED: final route login; expected item API 200, Exchange offers 401. |

The full protected test/release gate was not run because R0 is docs-only and no isolated database
or deployment was authorized.

## Before and after

| Dimension | Before | After R0 |
|---|---|---|
| Application/schema | release `63784d1`; repository/docs HEAD `50f2fc4`; migration head `0061` | application/schema unchanged; new docs pending commit at report freeze |
| Production/data/flags | existing state | unchanged; read-only observations only |
| Renovation reporting | owner archives and distributed historical docs | one indexed R0 control plane, backlog, decisions, roadmap, and status |
| Raw private evidence | local owner archives | still local; not copied to Git |
| Stale 19 September checkout | separate checkout under `Documents/ChatGPT` | moved recoverably to Trash; canonical `Code` checkout unchanged |

## Evidence paths

- `artifacts/renovation-2026/R0-20261026-01/guest-catalogue-detail-redirect.png`
  (`e031ef70277d36adc96d96fee0b20d8d9fb07c51ec5c02ab0f7b2580245c1d66`) — ignored,
  sanitized, no PII.
- Owner archive evidence — indexed by archive name/hash only; raw files remain outside Git.

## Privacy and data baseline

No destructive SQL or write API was run. No collection, Catalogue item, QA object, media object,
profile, consent, follow, message, Community record, Saved record, session, feature flag,
registration policy, backup, or production configuration was changed. The historical `1198/158`
release and later `1199/161` owner-audit snapshots were preserved as separate dated facts. R0 did
not attempt cleanup or infer data loss.

## NOT TESTED and limitations

- full backend/frontend/browser/i18n/security/accessibility suites;
- current CI status beyond repository/release records;
- authenticated production flows or current private DB/media totals;
- isolated two-account consent revocation across all projections;
- Community notification read/unread/copied-link/refresh root cause;
- physical iPhone, current native build, and native photo-viewer matrix;
- external Telegram/WhatsApp/LinkedIn/VK previews;
- formal product-wide WCAG/screen-reader acceptance;
- import/export/portable-restore, lifecycle/delete/restore, and backup/rollback dynamically;
- current production host capacity and backup freshness.

## Commits, push, and deploy

- Commit at report freeze: not yet performed; exact resulting SHA cannot be self-recorded in the
  commit that contains this report and is reported in branch history/user closeout.
- Push at report freeze: not yet performed; final remote/upstream verification is reported in the
  user closeout rather than predicted here.
- Pull request: not requested and not created by R0.
- Deploy: not performed and not authorized.

## Blockers and verdict

No blocker prevents closing the discovery package. The reopened P1 privacy gap blocks prioritizing
non-security implementation ahead of its correction unless the owner explicitly accepts that risk.
Other product conflicts and `NOT TESTED` work prevent treating the renovation or release as complete.

**R0 result: `PARTIAL` programme verdict; R0 deliverables complete.**

## Concrete next step

After explicit owner approval, implement only R1A Publication-consent fail-closed correction:
restore optional-`location` parity between the direct and correlated predicates, add a central
contract test, and cover every current predicate consumer with isolated two-account grant/revoke
negative cases. Do not query real accounts, migrate data, deploy, or bundle Guest Catalogue and
other R1/R2+ work. Guest Catalogue continuity becomes the next slice, R1B, after this privacy gate.
