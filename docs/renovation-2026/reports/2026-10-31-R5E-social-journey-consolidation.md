# R5E Social Journey Consolidation — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5e` from
`ff3ed4e9994f2a6a650f159a93c3704c502a716c`

**Tested frontend application:** `54863d799ebe6836637ae4485dd5001161ffca36`

**R5E browser fixture commit:** `4bc3681637e7ca5d1d7f1cc72e380fd9a25e97c8`

**Final browser/evidence harness:** `5a2f1bb1682942cd891f57ea0259d74b61045c8f`

**Schema:** sole/current Alembic head `20261031_0071`; no migration; no drift

**Evidence directory:** `artifacts/renovation-2026/R5E-20261031-01/`

**Evidence ZIP:** `artifacts/renovation-2026/R5E-20261031-01.zip`; its external `.sha256`
sidecar is authoritative and avoids a circular archive hash

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Accepted entry state

Independent review accepted cumulative R5B, R5C and corrected R5D at the exact checkpoints recorded
in the package. Historical local/`NEEDS FIX` dispositions remain intact. R5E begins from the accepted
R5D.1 final HEAD and does not relabel any earlier local gate as an independent pass.

## Implementation result

The frontend now has one strict account-scoped social return context for Community, public Profile
and Notifications. Community and Profile retain only bounded replay state; Notifications retain a
bounded page count. Canonical destination routes work without the context. Invalid, expired or
account-mismatched keys never become authority or arbitrary redirects.

Community feed identity is canonical in the URL. Author/Post/discussion actions record their exact
source before navigation; replay, scroll and focus belong to the current route visit. Public Profile
ordinary-contact flow distinguishes existing conversation from a new Compose: opening an existing
conversation issues no create request, and Escape/Cancel creates no empty conversation. Messages
retains the available source context while moving between inbox and conversation.

Notification source links keep the exact fragment and mark only their own unread notification
before navigation. Return restores the current notification link when it still exists. Saved now
renders known Previous recovery even when the cursor page is empty and rechecks generation,
account and component lifetime at both animation frames before applying scroll/focus.

No backend route, DTO, policy, query or schema changed. Legacy Feed, exact Exchange, Community-OFF
Saved management and accepted privacy boundaries are preserved.

## Evidence map

| Finding or requirement | Baseline / source | Correction | Final evidence |
| --- | --- | --- | --- |
| empty Saved cursor page loses known Previous | real source observation reproduced by component test | pagination remains available independently of nonempty rows | Saved `18/18`; real 320 px journey removes the two page rows and returns via Previous |
| queued Saved focus outlives visit | component red test; old callback scrolled once | generation/visit/account checks surround the second animation frame | focused unit plus full suite |
| later Community/Profile navigation loses bounded source | route/source audit | strict return service, canonical feed state, bounded replay/focus | Router/DOM tests and real later-page Community journey |
| ordinary Profile contact has ambiguous creation/return | route/action audit | existing open and new Compose are separate; source carried into Messages | real Cancel, one real first Send, zero POST for existing open |
| Notification target/fragment/return continuity | existing R1D contract | exact destination and bounded return context | Router/DOM plus real read/Back/Forward/explicit return |
| R5D carry-over second removal followed a remount | accepted R5D.1 harness source | real second Delete now executes before any profile/remount; later-page profile return is separately seeded/tested | `4/4` carry-over browser run and exact zero cleanup |

The complete route/action matrix is in the package document and source map.

## Executed gates

```text
# exact-base red evidence
npx ng test --watch=false --include=src/app/saved/saved-page.spec.ts
# 2 failed / 16 passed

# final frontend
npx ng test --watch=false --include=<10 affected specs>
# 83/83 passed
npx ng test --watch=false --include=src/app/saved/saved-page.spec.ts
# 18/18 passed
npm test
# 751/751 passed across 101 files
npm run lint
npm run i18n:check
npx prettier --check <changed frontend files>
# pass; 3774 EN / 3774 RU
npm run build
npm run build:native
# optimized/localized builds pass; 686.31 kB / 161.15 kB

# affected backend/security
pytest <community feeds/posts, notifications, messaging, saved, public-profile integration>
# 50/50 passed in 50.06 s
ruff check <changed backend fixture>
mypy backend/src
# pass; 180 source files

# real isolated browsers
playwright test e2e/r5e-social-journey-real-api.spec.ts
# 4/4 passed
playwright test e2e/r5d-followers-messaging-real-api.spec.ts
# 4/4 passed; strengthened continuous Delete carry-over

alembic heads; alembic current; alembic check
# one/current 20261031_0071; no new upgrade operations
```

All final application gates use source represented by application commit
`54863d799ebe6836637ae4485dd5001161ffca36`. Commit
`4bc3681637e7ca5d1d7f1cc72e380fd9a25e97c8` adds only the R5E synthetic fixture/browser harness.
Commit `5a2f1bb1682942cd891f57ea0259d74b61045c8f` then changes only the accepted R5D browser harness and
is covered by its separate `4/4` real run. Documentation follows those tested revisions.

## Real and intentionally controlled browser states

The browser used real isolated PostgreSQL, FastAPI, worker, Angular and guarded synthetic accounts.
Successful reads/mutations were not mocked. Deliberate control was limited to network scheduling or
failure where the assertion specifically concerns stale work:

- Community later-page target deletion was a real API delete after navigation;
- Notification comment creation, read mutation and post cleanup were real;
- Saved performed two real typed removals before the empty-page recovery;
- R5D carry-over held the first real Delete acknowledgement, navigated Next and performed the
  second real Delete before remount; later-page profile return used separately created real edges.

The fixture created 26 Posts and 26 Saved relationships plus the exact R5D accounts/relations. Final
cleanup reports zero Posts, Saved rows, users, follows, conversations, Catalogue fixtures and
storage objects. The `oma-r5e` containers, volumes and network were removed.

## Screenshots

| File | CSS viewport / state | SHA-256 |
| --- | --- | --- |
| `01-community-late-page-return-en-light-1440.png` | 1440, EN/Light, restored loaded page | `413722bdf4b28d9a78756d1bf9b7f642e27aa0a3e1d407d0420e375964afc8fd` |
| `02-messages-profile-return-en-dark-768.png` | 768, EN/Dark, Profile-aware conversation | `62369b5274bcb9f4ff752e8a24d315c6d5a96d47596e045b16a860bba81cfbd8` |
| `03-notification-return-ru-dark-390.png` | 390, RU/Dark, exact notification return | `ff030002abf4f29362720227cb2006be571e981be50306ee1707ae92a3f0a6ac` |
| `04-saved-empty-cursor-recovery-en-light-320.png` | 320, EN/Light, empty cursor Previous | `cc78115d24351b33183d9ab0ff449b4a6035dde69461eb0736877bdd2672fa3c` |

All originals were inspected after the claimed state settled. Device scale factor explains their
larger physical pixel dimensions. No horizontal page overflow was observed. Broader density,
typography, pluralization and shell work remains R6.

## Warnings, inheritance and stop

The optimized web/native builds retain the known initial-bundle warning: `686.31 kB` against the
500 kB warning budget. Existing component-style warnings also remain, including Community
`4.49 kB`, Profile `7.25 kB` and Messages `6.41 kB`; hard budgets and optimization are unchanged.

No backend query/enrichment code changed. R5B Unified Saved and R5D Followers 10k measurements are
therefore inherited from their independently accepted boundaries rather than replayed. This package
does not claim native-device, production or R8 acceptance.

R5E is local `PASS` and the functional R5 scope is a candidate for cumulative independent
acceptance. Independent acceptance is pending. Production is unchanged and was not accessed,
tested, migrated or deployed. R6/R7/R8 were not started.
