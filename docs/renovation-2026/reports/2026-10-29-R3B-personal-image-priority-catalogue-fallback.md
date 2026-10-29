# R3B Personal Image Priority & Catalogue Fallback — run report

**Run date:** 2026-10-29

**Verdict:** `PASS` at repository/package level

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3b` from
`4e6d714c6b26382394441fbe7d7426f9011d84e9`

**Tested application code:** `470ae2073eaf1dbf325c537bafaeff69197023b9`

**Alembic:** unchanged sole head `20261029_0067`; `alembic check` reports no operations

## Result

R3B implements the owner-private display-image contract across the existing one-Collection list,
current personal search and physical-item detail. A ready personal primary/ordered photo wins;
otherwise the exact eligible Catalogue photograph or prototype illustration is a labelled
display-only fallback; otherwise the existing placeholder remains.

Source identity, delivery and private processing are separate. A known source with failed
delivery remains known and unavailable. Pending or failed uploads do not hide a usable current
image. Deleting the last ready personal photo restores the Catalogue fallback on the same existing
workflow, with no copied bytes and no broadened public projection.

The package record is
[R3B Personal Image Priority](../packages/R3B-personal-image-priority-catalogue-fallback.md), and
the reconciled contract is
[R3 Personal Collection Contracts](../design/R3-personal-collection-contracts.md).

## Changed behavior

### Backend

- added one page-bounded owner resolver over private Media plus the authoritative Catalogue public
  projector;
- extended the three existing owner read paths with typed display/delivery/processing fields;
- retained legacy thumbnail fields only for an actual private primary;
- isolated expected object-storage delivery failures per selected source;
- preserved ownership, list totals/order/paging, public/share DTOs and Catalogue policy;
- added guarded synthetic fixture seed/verify/cleanup and focused real-PostgreSQL regressions.

### Frontend

- Collection cards and current personal-search cards consume server source metadata;
- detail supports Catalogue photographs and illustrations without client publication inference;
- Catalogue fallback is labelled and excluded from private gallery/mutation controls;
- exact projection refresh follows upload readiness, primary/order/delete and link changes;
- stale image requests are fenced and image-load recovery is one-shot;
- terminal processing failure no longer leaves the contradictory “processing” banner;
- RU/EN labels, attribution, mobile layouts and existing PhotoViewer behavior are preserved.

### R3A carry-over corrections

- section 6.2's three-column table no longer contains unescaped enum pipes;
- the local-service source is correctly named
  `frontend/src/app/core/local-collection.service.ts`;
- browser reload restores the applied URL state and page, while any future explicit Refresh action
  may separately reset page 1; no Navigator implementation was started.

## Final validation

| Gate                                      | Result                                                                    |
| ----------------------------------------- | ------------------------------------------------------------------------- |
| focused backend R3B PostgreSQL            | `2 passed`; bounded page marker emitted                                   |
| affected backend PostgreSQL/privacy       | `43 passed`, `5 skipped` behind the isolated S3 flag                      |
| query/signing measurement                 | 1 Item: `8` SELECTs / `1` grant; 50 Items: `8` SELECTs / `2` grants       |
| Ruff / affected mypy                      | pass / pass (`4` source files)                                            |
| focused Angular                           | `4` files / `115` tests pass                                              |
| full Angular                              | `93` files / `584` tests pass                                             |
| Angular lint                              | pass                                                                      |
| frontend formatting                       | all R3B files pass; full repository reports two inherited unchanged files |
| RU/EN parity                              | `3,590` EN / `3,590` RU, complete                                         |
| optimized localized web build             | pass; initial `668.31 kB`, inherited `168.31 kB` warning                  |
| optimized localized native build          | pass with the same warning set                                            |
| real PostgreSQL/Garage/worker/API/browser | `1/1` pass, `11.7 s` final browser run                                    |
| schema                                    | sole `20261029_0067`; no migration and no drift                           |
| exact cleanup / stack stop                | `2` private rows, `9` targeted objects; complete; stack stopped           |

The full format check's inherited findings are
`frontend/e2e/r2c2-selective-batch-publication-real-api.spec.ts` and
`frontend/src/app/catalogue/catalogue-item-workspace-page.html`. R3B did not rewrite them.

Existing build warnings remain for the initial bundle and pre-existing component styles. Of the
R3B surfaces, `home-page.scss` remains at its inherited `7.89 kB` warning; Collection and item-page
styles remain below the 4 kB warning threshold. No hard 8 kB component error was introduced.

## Real acceptance path

The final guarded scenario used an ordinary Collection owner, a separate ordinary account and a
synthetic Owner Admin only for prerequisite Catalogue publication/revocation:

1. list, personal search and detail returned the same published Catalogue photograph source;
2. Guest received `401`, foreign owner received `404`, and owner DTOs omitted rights/storage-key
   fields;
3. a real browser upload wrote bytes to Garage, finalized, ran through the real worker and exposed
   the ready personal derivative in all three owner paths without another click;
4. deleting the last ready private photo restored the Catalogue fallback;
5. a malformed JPEG reached the worker's failed state while the current display remained usable;
6. Owner-admin revocation removed the Catalogue fallback on the next authoritative read and the
   public Catalogue DTO still contained no private media;
7. fixture verification distinguished the active and failed rows before exact cleanup.

No successful browser response was mocked.

## Screenshot evidence

All originals were opened and inspected; page overflow checks and changed-surface
serious/critical Axe checks passed.

| Original                                             | State                            | SHA-256                                                            |
| ---------------------------------------------------- | -------------------------------- | ------------------------------------------------------------------ |
| `01-collection-catalogue-fallback-en-light-1440.png` | Collection Catalogue fallback    | `f0ae9b21c787d05e83a2ef434be738a4ec9e110650230a03ced016484a1731b6` |
| `02-detail-catalogue-fallback-ru-dark-390.png`       | labelled RU detail fallback      | `7a2f4b65af05a686691359e19ab12d88484d0fc50931bb4a1190087904a5394b` |
| `03-detail-private-ready-en-dark-768.png`            | ready private photo              | `abb1bf0574b6abd64460b77d87307dedf502d17969b2106538e32eb7c710ef56` |
| `04-collection-private-ready-ru-light-320.png`       | narrow Collection private source | `63d677659935f4b19e976c2bb14be42542e9dec9394164e04746b0d1b166a50f` |
| `05-detail-fallback-restored-en-light-390.png`       | delete-last fallback restoration | `f7789346e852fb3aba589ecb193f38f237064ab5f981e95bfe8666d75822230b` |
| `06-failed-upload-en-dark-320.png`                   | truthful corrupt-media failure   | `924d408e3ed01adc88999f30d2e6ac6c356ebcf463131ef129d3bd29349ea3da` |

The ignored evidence root is `artifacts/renovation-2026/R3B-20261029-01/`. Its sanitized ZIP,
manifest, exact final documentation SHA and checksum are generated after the documentation commit
and reported in the final handoff to avoid a self-referential archive hash.

## Limitations and stop

The changed surfaces pass scoped accessibility checks. A deliberate whole-page diagnostic also
found an inherited dark-theme `Edit` button contrast of `3.04:1`; this is retained for the shared
R6 token audit rather than hidden or redesigned inside R3B.

Instant byte revocation after a signed delivery is not promised. Production, real users and real
Catalogue/media data were not accessed or tested. No full R8/production gate, migration, PR, main
merge, deployment, factory run or R3C–R3F/R4–R7 work occurred. Stop after normal branch push.
