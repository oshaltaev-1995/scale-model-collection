# R8A.2 evidence binding and R7/Catalogue authority — run report

**Run date:** 2026-11-08
**Branch:** `codex/renovation-r8a2`
**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`
**R8A.1 base:** `1b9c5e02b0aaaa061d9a19496944968a17377fb4`
**Scope:** documentation/evidence correction only

Independent R8A.1 review found material defects, not an established application defect. Accepted
OWNER-UX, PRD-05, Portable/R5D.1, replay/concurrency/handoff and build-provenance corrections are
not reopened. No runtime gate was repeated.

## Four decisions

### 1. Git → snapshot → ZIP binding

`git rev-parse 1b9c5e0^`, `git show`/`cat-file` and the remote ref resolve the R8A.1 material parent
to `e296d8268dca4c8d53f4730b5e063987c28972d3`. The previously written
`e296d8278337bfd12a30ae8e808c057701111bf2` is not a Git object; the shared short prefix hid the
manual transcription error.

The original R8A.1 ZIP is available and was not modified. Its SHA-256 is
`1ba7d8cfa5fe5df9805380c751e8e12a285d8190ba977c90c73b840a4c2d5193`; the internal manifest
passes `13/13`. Its own `raw/git-lineage.log` names `e296d826...`, and all five document snapshots
match that commit's Git blobs byte-for-byte. The ZIP therefore corresponds to the actual commit;
only the post-snapshot SHA annotation in the final R8A.1 report/index was wrong.

### 2. Exact R7 decision versus later Catalogue operations

The controlled-media-recovery contract lines 448–451 and current routes agree:

- recommendation requires current Reviewer authority;
- R7 approve/reject requires `OwnerAdminUnsafeAuth` **and** the exact-job Owner check through
  `_assert_owner_review_current()`/`assert_r7_owner_action_current()`;
- later selection uses `OwnerAdminUnsafeAuth` + `select_item_media()`;
- suitability uses `OwnerAdminUnsafeAuth` + `set_item_decision()`;
- publish/revoke use `OwnerAdminUnsafeAuth` + `publish_item()`/`revoke_item_publication()`.

The latter three are ordinary Catalogue endpoints with their own approval, selection, fingerprint,
readiness and concurrency checks; they do not call the R7 exact-job Owner guard. The existing RC1
negative test proves unrelated Owner approve returns non-disclosing `404`; it does not call or deny
the later Catalogue endpoints. This is static contract/source reconciliation, not a new
two-Owner runtime test and not a permission change.

### 3. Two registry corrections

- `R2-MEDIA-002`: the named exact RC1 manual/replacement/Quick Publish tests use real PostgreSQL
  plus `MemoryStorage`, not Garage. Their assertions about no-factory manual flow and safe A→B
  cutover remain valid. Real Garage is cited only by separately identified inherited runs.
- `OWNER-UX-016`: R3C.2 tested application is
  `41da37393245fd4a0e1b630b33fd64f98771243c`, browser harness is
  `c701064dfbb136074e61ccdc0675830879a5784d`, and final docs are
  `6dfd3a285ec554e8484aae0933b8e32bdbc6c9fc`. The registry now distinguishes direct-photo,
  draft/route and explicit-return cases present in the exact RC1 JUnit from the local A→B
  pending/failure/Retry and real IndexedDB journey inherited from R3C.2. Finding a spec file is not
  represented as executing it, and no tests-only-diff claim remains.

### 4. Denominators

`152` is the number of stable parent IDs. `245` is the number of testable conditions under the
accepted R8A.1 decomposition. The `4 / 145 / 3` values are **parent counts**: fresh verified /
applicable inherited / fully deferred parent. Mixed parents retain visible deferred child
conditions and are not flattened or reclassified merely to change totals.

## Validation and boundary

Executed: Git object/remote/parent resolution, original ZIP SHA, manifest verification after
separate extraction, five snapshot-to-Git-blob comparisons, registry arithmetic, docs-only diff,
Markdown links, Prettier and `git diff --check`. No backend, Angular, browser, build, database,
storage, provider, migration or production action ran.

Git created the exact R8A.2 snapshot
`17675d99e61db26299f57477ee57a17715db7704`. The sanitized archive is
`artifacts/renovation-2026/R8A2-20261108-01-evidence.zip`, SHA-256
`450f6af7aa76f67d1d7ff5c23e7aea350b2f67732efdb9ff4247ccb6ad221a89`; all `15/15` payload
hashes pass after separate extraction and all six document snapshots match their Git blobs. This
checksum note is the only intended documentation delta after the snapshot. RC1, application,
tests, dependencies, migrations, budgets and release tooling remain unchanged.

**R8A.2 LOCAL PASS — INDEPENDENT ACCEPTANCE PENDING**
**R8B NOT STARTED**
**PRODUCTION NOT TESTED / NOT DEPLOYED**
