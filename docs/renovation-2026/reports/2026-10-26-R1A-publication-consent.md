# Run Report — R1A Publication Consent Fail-Closed Correction

## Run identity

| Field | Value |
|---|---|
| Local date | 2026-10-26 EET (`+0200`) |
| Run ID | `R1A-20261026-01` |
| Package | R1A — Publication Consent Fail-Closed Correction |
| Repository | `oshaltaev-1995/scale-model-collection` |
| Branch | `codex/renovation-r1a` |
| Verified base | R0 `b2a152d57c55a2ee0af258193c7f6f762b748a28` |
| Starting `origin/main` | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` |
| Recorded production application SHA | `63784d18f9a69f52761a1b84fcfa17b93ebec6c6`; not queried as current by R1A |
| Final package commit | At report freeze, not yet assigned: the commit contains this report and cannot contain its own SHA; branch history and owner closeout provide it. |
| Worktree at report freeze | 17 intended R1A paths only; uncommitted because this report is part of the final commit. The owner closeout records the post-commit verification. |

## Objective and scope

The owner approved only `AUD4-001`: correct direct/correlated publication-consent divergence, audit
all actual public/cross-account consumers, prove fail-closed grant/revoke behavior in an isolated
PostgreSQL environment, and update the renovation control plane. No deployment, production/data
mutation, UI redesign, R1B work, or image pipeline was authorized.

## Sources inspected

- root `AGENTS.md`, `docs/SECURITY.md`, and `docs/DOMAIN_MODEL.md`;
- renovation ROADMAP, DECISIONS, BACKLOG, STATUS, R0 package, and R0 report;
- legal consent constants, direct and correlated helpers, every helper call site, adjacent
  PublicProfile projections, and their integration tests;
- documented automation isolation in `docs/LOCAL_DEV_ISOLATION_MAIL.md`, `Makefile`,
  `compose.automation.yaml`, CI, and `tests/destructive_safety.py`;
- the owner's current R1A instruction, including PRD-18. The nominated external site was recorded
  only as the owner's high-level reference; no design, branding, or components were copied.

No production account, private production row, or raw owner evidence was queried.

## Root cause

The direct helper derives required dissemination categories from the populated profile, including
`location`. The correlated SQL predicate was separately hand-written and omitted the `location`
condition. It also treated whitespace-only `bio` as absent via `btrim`, while Python truthiness
treats whitespace as populated. A valid profile could therefore be suppressed by the direct path
but remain eligible in correlated identity/content queries.

The all-consumer audit found three adjacent fail-closed gaps in the same consent boundary:

1. legacy Item-comment Notifications did not apply either consent helper to actor or Item owner;
2. the Community linked-object resolver used only the synchronous profile/account status gate;
3. discussion-report target eligibility used active status/resource visibility without current
   consent for the comment author or Item owner.

The owner-only Exchange state also used the synchronous evaluator and could report
`effectively_public=true` even though the public Exchange loader correctly excluded the row.

Synthetic isolated tests proved a repository-level eligibility divergence. Direct leakage of the
`location` value, current production exposure, and any real-user incident were not established.

## Corrected contract

- latest event only;
- action `grant` only;
- current legal-document version only;
- all `PUBLIC_PROFILE_REQUIRED_FIELDS` plus every populated optional category;
- `NULL`/exact empty string are absent; whitespace remains populated public data;
- optional correlated rules are checked against `PUBLIC_PROFILE_OPTIONAL_FIELDS` so field drift
  raises before a query can broaden dissemination;
- lifecycle, account, block, audience, resource visibility, moderation, and bearer-capability
  rules remain additional gates;
- invalid consent suppresses the projection, not its durable relationship/history row.

## Changed files and functions

| File | Functions / change |
|---|---|
| `backend/src/scale_model_collection/public_profile_consent.py` | Added required/optional legal-constant coverage, `_correlated_optional_field_requirements()`, `location`, and exact-empty scalar parity in `current_public_profile_consent_predicate()`. |
| `backend/src/scale_model_collection/notifications.py` | Gated legacy actor/owner joins and effective predicates; added `_effective_community_source_query()` so Community inbox, unread count, and read-all share current consent/availability. |
| `backend/src/scale_model_collection/community_links.py` | Gated Collection/Item owner profiles inside linked-object projection; unavailable rows expose no route/title. |
| `backend/src/scale_model_collection/discussion_reports.py` | `_reportable_target()` now requires current consent for comment author and Item owner. |
| `backend/src/scale_model_collection/api/exchange_offers.py` | `_state()` treats a non-current owner profile as unavailable before evaluating effective-public state. |
| `backend/tests/integration/test_public_profiles.py` | Central required/optional parity, complete/missing/stale/revoke/absent/whitespace matrix. |
| `backend/tests/integration/test_follows.py` | Two-account incomplete-location suppression and restoration with durable edge preservation. |
| `backend/tests/integration/test_notifications.py` | Legacy actor/owner consent suppression, strict unavailable DTO, unread count, restoration, and row preservation. |
| `backend/tests/integration/test_community_interactions.py` | Community notification suppression, unread/read-all parity, and restoration. |
| `backend/tests/integration/test_community_posts.py` | Direct linked-object resolver suppression/restoration defense-in-depth regression. |
| `backend/tests/integration/test_discussion_reports.py` | Author and Item-owner consent eligibility regressions. |
| `backend/tests/integration/test_exchange_offers.py` | Current-consent owner state and existing fixture contract. |
| `docs/renovation-2026/{BACKLOG,STATUS,DECISIONS}.md` | R1A closure state, remaining limits, and owner-approved PRD-18. |
| `docs/renovation-2026/packages/R1A-publication-consent.md` and this report | Package contract and factual execution record. |

No migration, dependency, frontend, infrastructure, Catalogue, media, or production file changed.

## Consumer audit and projection semantics

| Consumer | Code audit | Dynamic evidence | Result / preserved semantics |
|---|---|---|---|
| Profile and public Collections/Items | direct helper verified | public profile and public-view modules | Suppressed profile/resource returns neutral 404. |
| Follow | direct list + correlated target/effective IDs | two-account grant, incomplete grant, restore, inactive target | Edge remains; list is unavailable and effective IDs empty until eligible. |
| Feed / Activity | correlated predicate | social activity, feed, privacy propagation | Activity publication/hydration is excluded. |
| Community posts/feeds/interactions/interests/mentions/links | direct and correlated paths plus resolver audit | posts, feeds, For You, interactions, comments, mentions, linked-object regression | Post/identity/action fails closed; permitted tombstones keep no identity. |
| Saved | correlated target/hydration | Saved and feed privacy regressions | Durable bookmark remains with `available=false`. |
| Notifications | legacy and Community gates | actor/owner, Community unread/read-all, lifecycle, email modules | Durable row remains; unavailable DTO is allowlisted; effective unread excludes it. |
| Messaging | correlated lookup/start/hydration | direct-messaging module | History stays participant-private; lookup/start/send fail closed and identity is placeholder. |
| Exchange / offers | direct/correlated public loader plus owner state gate | owner offers and public Exchange modules | Public loaders and owner effective state agree. |
| ShareLinks | correlated optional owner | ShareLink module | Bearer resource remains accessible; optional public owner becomes absent. |
| Discussion reports | direct helper for both identities | report eligibility module | Hidden comment cannot be confirmed/reported through a public eligibility path. |

Static audit found no remaining public/cross-account identity projection that bypasses the consent
contract. Private account export, moderation/evidence retention, relationship cleanup, and mention
reconciliation intentionally use owner/legal/history scope rather than unlimited-audience
publication consent.

The exact incomplete/stale/revoke scenarios were injected dynamically for the central Profile
contract and selected Follow, Notification, Community-link, discussion-report, and Exchange paths.
Feed/Activity, Saved, Messaging, ShareLinks, comments, mentions, interests, and Community feeds
were code-verified through the shared predicate and covered by their existing module regressions,
but did not each receive a dedicated incomplete-`location` fixture. Every current production and
real-account consumer remains `NOT TESTED` because R1A did not access production.

## Isolated test environment

R1A used a dedicated Compose project and never the ordinary development or production database:

| Resource | Isolated value |
|---|---|
| Compose project | `scale-model-collection-r1a` |
| PostgreSQL database | `smc_r1a_test` |
| S3 bucket | `smc-r1a-private-media-test` |
| PostgreSQL / Garage / backend ports | `55434` / `13901` / `18101`, loopback only |
| Mailpit SMTP / UI ports | `11026` / `18026`, loopback only |
| Guard inputs | `SMC_ENVIRONMENT=test`, `SMC_RUN_DATABASE_TESTS=1`, database suffix `_test`; S3 test opt-in in the full gate |

The project created only `scale-model-collection-r1a_*` containers, network, and volumes. Test
fixtures truncated only `smc_r1a_test` after the fail-before-mutation guard accepted it.

## Commands and exact outcomes

| Command / scenario | Outcome |
|---|---|
| Local changed-file Ruff + strict mypy iterations | `PASS`; final source count 168. |
| Initial `make automation-migrate` | Tooling invocation failed while building because Docker's credential helper directory was absent from `PATH`; no product test result was claimed. |
| Isolated `make automation-migrate` with Docker Desktop helper on `PATH` | `PASS`; fresh `smc_r1a_test` upgraded from base through `20261023_0061`. |
| Directly changed integration-test modules | `PASS`: 40 tests across Profile, Follow, legacy/Community Notifications, Community links, discussion reports, and Exchange offers passed inside the final full gate. Intermediate WIP failures (ambiguous ORM join and an obsolete consent-free Exchange fixture) were corrected and rerun. |
| Affected consumer matrix | `PASS`: 101 passed, 1 Mailpit-only test skipped before the final hardening additions; the final full gate supersedes it. |
| `make backend-check` in the isolated R1A Compose project | `PASS`: Ruff format/check; strict mypy over 168 source files; 1741 pytest passed, 4 environment-gated skipped, 2 FastAPI deprecation warnings; 450.08 seconds. |
| `alembic current`, `alembic heads`, `alembic check` | `PASS`: current and sole head `20261023_0061`; no new upgrade operations detected. |
| `uv run --directory backend pip-audit` | `PASS`: no known vulnerabilities; the local non-PyPI package itself was not auditable. |
| Secret hygiene, Markdown links, `git diff --check` | `PASS`: 1328 tracked paths checked, local links valid, diff whitespace clean. |
| `make automation-down` for the dedicated R1A project | `PASS`: isolated containers and network removed; dedicated test volumes preserved for reproducibility. |

The four full-gate skips were explicit environment gates: two Mailpit delivery tests require
`SMC_RUN_MAIL_TESTS=1`, and two production-foundation tests require Docker CLI inside the backend
test container. The affected Mailpit-only test had already been recorded in the focused matrix;
none of the skips covered R1A consent behavior.

## Privacy and security evidence

- Missing consent for each populated optional field makes both helpers false.
- Stale-version grant and revoke make both helpers false; valid current re-grant restores only the
  projection.
- Whitespace-only `bio`/`location` requires consent and cannot exploit SQL trimming.
- Two isolated accounts prove that another account cannot resolve/follow the suppressed profile;
  no relationship row is destroyed.
- Legacy and Community unavailable notification payloads contain only
  `kind`, `id`, `created_at`, `read_at`, and `is_read`; actor handle/display name, location, Item
  name, body, and route are absent.
- No test used a production token, account, database, bucket, or user record.

## Before and after

| Dimension | Before R1A | R1A candidate |
|---|---|---|
| Correlated optional fields | `bio`, `interests`, `links`; `location` omitted | every legal optional field, exact-empty parity |
| Future field drift | separate hand-written lists could diverge silently | required and optional legal constants drive/validate SQL coverage |
| Legacy Notifications | active status/visibility only | actor and owner consent-gated; unavailable/read semantics aligned |
| Community notification aggregate | unavailable row could remain unread | inbox, unread, and read-all share effective source query |
| Linked object/report eligibility | synchronous status gate only | current consent required at projection/eligibility boundary |
| Owner Exchange state | could disagree with public loader | current consent applied before eligibility evaluation |
| Schema/data/production | unchanged | unchanged |

## Risks, limitations, and remaining defects

- Current production exposure and current real-account behavior remain `NOT TESTED`; R1A was not
  deployed. No incident claim is made.
- The owner-only Privacy overview still derives `effectively_public` from a synchronous
  status/visibility gate and can temporarily describe an active profile with non-current consent
  as public. Actual public readers remain fail closed. Correcting its reason/copy requires a small
  API/frontend contract package and was not bundled into R1A.
- The profile mutation path can leave a profile active but invisible after a stale direct-DB grant;
  read/publication paths correctly suppress it. API-created grants remain current and exact.
- Helpers accept a consent-field superset; normal API writes validate the exact disseminated set.
  Unknown/corrupt superset-row policy remains an adjacent legal-data-hardening question, not a
  demonstrated publication expansion.
- Guest Catalogue `AUD1-001`, role-policy `AUD9-002`, Community deep-link `OWNER-SOC-001`, and all
  other R2–R8 work remain open and untouched.

## Commits, push, and deploy

- Base: `b2a152d57c55a2ee0af258193c7f6f762b748a28`.
- Final commit/push: pending at report freeze; exact SHA is available in branch history and the user
  closeout after the report is committed.
- Merge / pull request / release / deployment: not performed.

## Verdict

**R1A result: `PASS`; programme remains `PARTIAL`.**

`PASS` means the approved R1A work-branch candidate satisfies its code, isolated
PostgreSQL, consumer-regression, and documentation acceptance criteria. It does not mean deployed,
merged, released, or production-verified.

## R1B recommendation

After owner acceptance of this R1A candidate, the recommended next independently authorized slice
is `R1B — Guest Catalogue continuity`: keep anonymous list → detail → back/refresh working in RU/EN
without allowing the authenticated Exchange request to expire a public route. R1B was not started.
