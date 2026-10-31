# R5D Private Followers & Incoming Message Policy — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5d` from
`2a5798fbd7931cbd03caf281dc343a1297988de7`

**Tested application/browser harness:** `85095873f947ce5891250c6510025c32f70f16d7`

**Backend implementation commit:** `b0f8c98` (`feat(r5d): enforce private follower and contact policy`)

**Schema:** sole/current Alembic head `20261031_0071`; no drift

**Evidence:** `artifacts/renovation-2026/R5D-20261031-01/`

**Evidence ZIP SHA-256:** `747543fc42fe7c4529824ad15e09148836dc8ae07fa216a62891b1f2a16896b4`

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R5D implements the Owner-approved remaining ADR-R5-001 relationship/contact policy. The target
profile owner now has one bounded private Followers surface with exact total, safe current public
identity or neutral **Private follower**, and exact relationship removal. No public graph/count or
identity snapshot was introduced.

Either block direction now prevents a new Follow and suppresses effective Follow across legacy
Feed, Community follower audience, pairwise Directory and contact actions while retaining stored
edges for neutral owner management. It does not alter public Collection/Item authorization.

The profile owner can choose who may start a **new ordinary** conversation. The default
`people_i_follow` means recipient → sender, not the inverse. Existing conversations continue under
current profile/block send rules. A live exact Exchange offer is still separately contactable under
all three ordinary preferences, but is rechecked at Send and cannot fall back to ordinary contact.

## Implemented routes and persistence

| Boundary | Implementation |
| --- | --- |
| private incoming read | `GET /api/v1/follows/incoming`, page size 24/max 48, exact count, strict keyset |
| private incoming removal | `DELETE /api/v1/follows/incoming/{relationship_id}`, exact target-owner scope |
| preference persistence | `PublicProfile.incoming_message_policy`; owner-only profile response/update |
| initiation preflight | existing `GET /api/v1/direct-conversations/by-participant/{handle}` gains safe action state |
| authoritative Send | new ordinary conversation rechecks recipient policy under the existing pair transaction |
| UI | `/followers`, `/following` companion tabs, independent owner setting, truthful profile actions |
| migration | `20261031_0071`, additive column/default/check constraint only |

The cursor contains only version, view kind, relationship time and UUID. It grants no authority;
the session-derived target owner remains in every SQL predicate. Available identity enrichment is
set-wise and allowlisted. Neutral rows contain no target handle/UUID, email, former identity,
suppression reason or block direction.

## Transaction and race behavior

Follow, Unfollow, incoming removal and Block acquire the same canonical UUID-ordered User-pair
locks. Conversation creation already locks that pair; R5D then locks current profiles and the exact
recipient → sender Follow where applicable before committing the first ordinary message. A policy,
Follow, block or profile change after advisory preflight therefore returns neutral conflict and
rolls back all newly persisted conversation/message/rate-event state.

Conversation lookup resolves an existing pair before evaluating new initiation, so restrictive
preference changes do not retroactively close history. Exchange context travels the established
typed path and is revalidated after persistence but before transaction commit; stale/foreign/
withdrawn offers roll back without ordinary fallback.

## Executed gates

```text
env SMC_RUN_DATABASE_TESTS=1 SMC_ENVIRONMENT=test \
  SMC_DATABASE_URL=postgresql+psycopg://smc_test:...@127.0.0.1:65432/smc_r5d_test \
  uv run pytest -q \
  tests/integration/test_follows.py \
  tests/integration/test_direct_messaging_api.py \
  tests/integration/test_public_profiles.py \
  tests/integration/test_r5d_migration.py \
  tests/integration/test_community_feeds.py \
  tests/integration/test_community_for_you.py
# 47 passed in 41.01 s

uv run ruff check <changed backend files/tests/scripts>
uv run ruff format --check <changed backend files/tests/scripts>
uv run mypy <six changed backend source files>
# pass; mypy: no issues in 6 source files

npx ng test --watch=false --include=<five affected specs>
# 5 files, 50 tests passed

npm test
# 99 files, 733 tests passed

npm run lint
npm run i18n:check
npx prettier --check <changed frontend code/templates/styles/specs>
# pass; 3771 EN / 3771 RU

npm run build
npm run build:native
# both optimized/localized builds pass

npm run test:e2e -- e2e/r5d-followers-messaging-real-api.spec.ts --reporter=line,json
# 3 passed in 7.0 s
```

The migration integration case performs `0070 -> 0071 -> 0070 -> head`, proves the conservative
default/check constraint and preserves the existing profile row. Isolated `alembic heads`,
`current` and `check` report sole/current `20261031_0071` and no pending operations.

## Real multi-account browser evidence

The optimized localized Angular application ran against isolated PostgreSQL, FastAPI, worker and
Garage using six synthetic users and no storage objects:

1. Owner viewed outgoing Following, switched by keyboard to Followers, saw one active identity and
   two neutral rows with exact total `3`, navigated profile → Browser Back/Forward → explicit return
   with focused row, then removed one neutral relationship by Space. Total became `2` and the row
   remained removed.
2. Sender → recipient Follow in the wrong direction left ordinary Message disabled. The actual
   recipient-following-sender account opened Compose and created one conversation/message. Owner
   switched preference to `nobody`; that existing conversation still opened and accepted a reply.
3. With `nobody`, an exact Exchange offer still opened contextual Compose and created an
   `exchange_offer` message. A second offer was withdrawn after Compose; Send returned `409`, kept
   the draft, showed the truthful stale message and created no fallback ordinary message. The
   fixture restored the offer before cleanup.

The browser assertions also inspect page overflow, actual localized theme controls, response
status, focus restoration and current URL/content. Mocked component tests additionally cover late
list/remove/preference results, failed refresh after confirmed removal and account/visit fencing.

## Visual evidence

All originals were inspected at original resolution:

1. `01-private-following-en-light-1440.png`
2. `02-private-followers-en-light-1440.png`
3. `03-neutral-removal-ru-dark-390.png`
4. `04-wrong-follow-direction-en-dark-768.png`
5. `05-ordinary-compose-en-light-390.png`
6. `06-message-policy-en-light-320.png`
7. `07-exchange-under-nobody-ru-dark-320.png`
8. `08-stale-exchange-en-light-390.png`

The first visual run exposed a 768 px action-grid defect that compressed **Message** vertically.
The final CSS changes the action area to a responsive grid, the full real journey was rerun `3/3`,
and screenshot 04 was overwritten and re-inspected. The final set has no horizontal page overflow;
the focused heading outline after a removed row is intentional focus recovery, not an error state.

## Bounded 10k measurement

The isolated shape contains 10,000 incoming relationships for one target, 2,500 eligible public
identities and no objects. It is intentionally a worst-case single-target count shape, not a
production distribution or SLA.

| Measurement | SQL | Time | Response | Rows |
| --- | ---: | ---: | ---: | ---: |
| small first, 100 total, page 24 | 5 | `143.010 ms` cold | `3,844 B` | 24 |
| 10k first, page 24 | 5 | `13.081 ms` | `3,846 B` | 24 |
| 10k later, page 24 | 5 | `11.912 ms` | `3,846 B` | 24 |
| 10k first, page 48 | 5 | `14.883 ms` | `7,500 B` | 48 |

The page plan uses backward `ix_public_profile_follows_target_created` scan plus bounded
incremental sort (`0.066 ms` plan execution). Count used a sequential scan because every fixture
row shares the target (`1.371 ms`). Query count is invariant across page sizes and later pages; no
new index is justified. Plans are representative executed equivalents of the ORM shapes.

## Builds and warnings

Web and native initial bundles are both `686.31 kB`, estimated transfer `161.16 kB`. Against the
recorded R5C boundary `686.20/161.08 kB`, delta is `+0.11/+0.08 kB`. Existing warnings remain:
initial 500 kB warning and previously known component 4 kB warnings, including the near-hard-limit
Catalogue workspace/media-review styles. `public-profile-page.scss` is `7.25 kB`, below the
unchanged 8 kB hard error. Optimization/budgets were not disabled or raised.

## Inherited evidence and limitations

- Cumulative R5C is independently accepted at the exact base. Its Unicode/directory/navigation
  evidence is inherited; affected block policy is directly rerun in R5D.
- Public Collection/Item code and DTOs are unchanged, so their accepted canonical visibility source
  boundary is inherited rather than replaying the full privacy/release campaign.
- R5B Saved and R4D public Exchange projection remain accepted source boundaries; R5D directly
  exercises only the new contact-policy integration.
- Native output is build evidence, not device acceptance. The 10k local timing is not a production
  SLA. Production and real social data were not accessed.
- Existing global/component budget warnings remain for R6; no broad social redesign occurred.

## Cleanup and evidence archive

Before cleanup the final browser fixture truthfully reported one contextual message, two retained
incoming rows after exact removal, two ordinary messages, owner policy `nobody`, restored offer and
zero storage objects. Exact cleanup then reported zero remaining fixture users, follows,
conversations and Catalogue items, plus zero objects. The independent 10k fixture also reported
zero remaining users/profiles/follows.

The `oma-r5d` stack and its exact package volumes were stopped/removed after the final gates. The
evidence directory contains command logs, Playwright JSON, performance JSON, original screenshots,
contract snapshots, cleanup output and a payload SHA-256 manifest. The ZIP was extracted and all
`39/39` payload entries reverified before handoff.

- evidence directory: `artifacts/renovation-2026/R5D-20261031-01/`
- evidence ZIP: `artifacts/renovation-2026/R5D-20261031-01.zip`
- ZIP SHA-256: `747543fc42fe7c4529824ad15e09148836dc8ae07fa216a62891b1f2a16896b4`

Independent acceptance remains pending. Production is unchanged and was not accessed, tested,
migrated or deployed. No PR, main merge, real-data mutation, R5E/R6/R7/R8 or later package occurred.
