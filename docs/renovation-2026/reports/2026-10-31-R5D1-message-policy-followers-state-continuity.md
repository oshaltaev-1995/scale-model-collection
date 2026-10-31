# R5D.1 Message Policy Freshness & Followers State Continuity — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; independent acceptance pending

**Branch/base:** `codex/renovation-r5d1` from
`1a46f34b3c7fe2defe7ab7cf78ac946814638dec`

**Tested application/browser harness:** `f6651ceace4361cffcfee3b30388a22024e9f0eb`

**Schema:** sole/current Alembic head `20261031_0071`; no migration; no drift

**Evidence directory:** `artifacts/renovation-2026/R5D1-20261031-01/`

**Evidence ZIP:** `artifacts/renovation-2026/R5D1-20261031-01.zip`; external SHA-256 sidecar is
authoritative so the archive can include the final documentation SHA without a circular hash

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Independent finding disposition

R5D's local results remain historical evidence, but independent review set R5D to `NEEDS FIX` at
the required base. The reviewer verified its remote lineage, evidence ZIP and `39/39` payload
hashes and inspected all eight originals; their extra probes were exact-source reduced-boundary
reproductions, not PostgreSQL/API/Angular/browser-stack reruns.

R5D.1 reproduced all five finding groups in actual project tests before correction:

- two real PostgreSQL transaction schedules returned `201 Created` even though the final
  recipient state never authorized ordinary contact;
- focused Angular returned `4 failed / 12 passed`: delayed old Delete stranded the next page,
  overlapping acknowledgement produced a false zero, a rejected new cursor retained old rows,
  and an older profile response replaced a newer draft.

The exact red logs and nonzero exits are retained under `red/`.

## Implementation result

The backend correction is a narrow final-lock refresh: `_active_profiles(lock=True)` combines
`FOR UPDATE` with `populate_existing=True`. It refreshes only the selected profiles in the intended
transaction and keeps existing UUID lock order. Both deterministic schedules now fail closed with
zero conversation/message/abuse-event residue.

The Followers page now makes rows, notices and mutation state visit-owned. Acknowledgements reconcile
by exact relationship presence, so a newer authoritative page is never decremented again. Old
visits remain fenced. The profile editor independently snapshots submitted public fields and the
stored message policy, adopting each returned section only when the corresponding draft has not
changed meanwhile.

No route, DTO, schema, translation or stylesheet changed. The original recipient-directed policy,
private relationship projection, existing-conversation rules and exact Exchange invitation remain
unchanged.

## Executed gates

```text
# exact-base red evidence
focused PostgreSQL policy races
# 2 failed, 14 deselected

focused Followers/Profile Angular specs
# 4 failed, 12 passed

# final backend
pytest test_direct_messaging_api.py test_public_profiles.py test_follows.py \
  test_feed.py test_community_feeds.py test_community_for_you.py
# 52 passed in 46.43 s

pytest test_direct_messaging_api.py -k \
  'rechecks_committed_recipient_policy or never_combines_stale_policy'
# 2 passed, 14 deselected in 1.74 s

ruff format --check <five changed backend files>
ruff check <five changed backend files>
mypy backend/src/scale_model_collection/api/direct_messaging.py
# pass

# final frontend
npx ng test --watch=false --include=<Followers/Profile specs>
# 2 files, 17 tests passed

npm test
# 99 files, 739 tests passed

npm run lint
npm run i18n:check
npx prettier --check <five changed frontend files>
# pass; 3771 EN / 3771 RU

npm run build
npm run build:native
# both optimized/localized builds pass

npm run test:e2e -- e2e/r5d-followers-messaging-real-api.spec.ts
# 4 passed in 7.1 s
```

The affected backend run explicitly includes legacy Feed. It proves both block directions, exact
repeat-safe old-ID removal after refollow, existing ordinary-conversation behavior and exact
Exchange paths. The full Angular suite ran once after application changes settled. The later E2E
edits changed only the browser harness and screenshot theme selection.

## Real isolated browser evidence

The optimized Angular app used six synthetic accounts against isolated PostgreSQL, FastAPI,
worker and Garage. Normal reads and mutations used the real backend; only these network boundaries
were deliberately controlled:

1. the first removal's list refresh was held while the second database deletion committed; the
   first refresh supplied the newer total, the second acknowledgement then received a forced
   refresh failure, and the page retained the correct remaining row/total plus Retry;
2. an old Delete response was held while the actual Next link loaded a new page; releasing it did
   not strand mutation state, and the new page removed its own relationship successfully;
3. profile Save was delayed long enough to keep an unsaved `Nobody` policy draft visible after the
   real profile response;
4. the bounded ordinary initiation and exact/stale Exchange smoke journeys remained green.

The journey also verifies a later-page return key, vanished-row focus fallback, keyboard operation,
localized theme controls and no horizontal overflow. It is not used as a substitute for the two
deterministic database schedules.

## Screenshots

The three new originals under `browser/real/` were inspected at full resolution:

- `09-overlap-recovery-ru-dark-390.png`;
- `10-delayed-delete-next-page-en-light-390.png`;
- `11-policy-draft-en-dark-768.png`.

They cover the changed recovery/draft surfaces only. R5D's eight-image archive remains inherited
evidence for unchanged pages and viewport combinations.

## Builds, inherited evidence and limitations

Web and native builds both report initial `686.31 kB`, estimated transfer `161.14 kB`. Raw size is
unchanged from R5D and transfer is `-0.02 kB`. Existing initial/component warning budgets remain;
none was raised or disabled. Native output is build evidence, not device acceptance.

The R5D 10k incoming projection is inherited because list/count SQL, enrichment and DTO code are
unchanged: five SQL statements per 24/48-row page, with the original synthetic
`13.081/11.912 ms` first/later observations. The R5D migration round trip is likewise inherited;
R5D.1 directly verifies sole/current `20261031_0071` and no pending operations. These local figures
are not production SLAs.

## Cleanup and stop

Final fixture verification reported owner policy `nobody`, `0` incoming relationships, `2`
ordinary messages, `1` contextual message, restored offer and `0` storage objects. Exact cleanup
then reported zero remaining fixture users, follows, conversations and Catalogue items, plus zero
objects. The `oma-r5d1` containers, network and three exact volumes were removed; residual checks
returned empty.

The evidence archive contains red/final raw logs and exits, Playwright JSON, original screenshots,
command/source snapshots, exact cleanup/stack output and a non-circular payload SHA-256 manifest.
Its external checksum and extraction verification are reported in the final handoff.

R5D.1 is local `PASS`; independent acceptance remains pending. No PR, main merge, production
access/migration/deployment, real-user mutation, R5E/R6/R7/R8 or later package occurred.
