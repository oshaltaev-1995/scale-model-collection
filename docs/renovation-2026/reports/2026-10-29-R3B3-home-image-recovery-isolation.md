# R3B.3 Home Image Recovery Isolation — run report

**Run date:** 2026-10-29

**Verdict:** local repository/package `PASS`; independent acceptance pending

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

**Branch/base:** `codex/renovation-r3b3` from
`9f76f2e3e30a058c5c2360579175c218a46a21cc`

**Tested application code:** `2a29b22949a45b6704579e7239e193b6c81f45d6`

**Implementation commit:** `2a29b22` — isolate Home image-delivery failure presentation by exact
occurrence and transport while retaining one shared logical recovery allowance

**Alembic:** inherited sole head `20261029_0067`; no migration

## Reproduction and correction

The focused baseline used the real component methods and DOM handlers. The same physical item was
present in Recent and Search with one old transport. While its shared protected refresh remained
pending, `loadSearch()` or `loadDashboard()` replaced only one occurrence with a fresh URL and
expiry. The old error then set the logical identity's global failure flag, hiding the fresh image.
A related partial-success path updated only still-current Recent, but a delivery error on that
renewed image again hid independently refreshed Search. Three tests failed as expected; the shared
still-current failure control passed.

The correction separates two concerns:

1. the bounded automatic allowance remains keyed to logical item/link/source/media identity;
2. displayed failure is keyed to `recent|results` plus exact URL/expiry transport and is mutated
   only after generation and transport checks.

No callback is allowed to clear or poison another occurrence. Shared callbacks still update or
mark both when both exact original occurrences remain current.

## Executed versus inherited gate

| Gate                                 | Status                        | Result / reason                                                                       |
| ------------------------------------ | ----------------------------- | ------------------------------------------------------------------------------------- |
| pre-fix Home component               | executed                      | expected red: `3 failed / 13 passed`                                                  |
| final Home component                 | executed                      | `16/16` pass                                                                          |
| final affected image components      | executed                      | `3` files / `116` tests pass                                                          |
| final full Angular                   | executed once                 | `93` files / `604` tests pass                                                         |
| Angular lint                         | executed                      | pass                                                                                  |
| changed-file Prettier                | executed                      | pass                                                                                  |
| documentation Prettier / local links | executed                      | pass / pass                                                                           |
| RU/EN parity                         | executed                      | `3,596` EN / `3,596` RU, complete                                                     |
| optimized localized web build        | executed once                 | pass; initial `667.76 kB` with inherited warnings                                     |
| optimized localized native build     | executed once                 | pass with the same warning set                                                        |
| PostgreSQL/Garage/worker/API/browser | inherited from accepted R3B.2 | no backend, API, storage, worker or real-flow behavior changed                        |
| backend/privacy/query tests          | inherited from R3B.1/R3B.2    | R3B.1 affected backend evidence at `9006e01...`; R3B.2 changed no application backend |
| fixture verification/cleanup         | inherited from accepted R3B.2 | exact cleanup previously completed `17/17`; no fixture or real-stack run here         |
| schema/Alembic                       | inherited                     | sole head remains `20261029_0067`; no schema file changed                             |
| screenshots                          | inherited                     | no visible copy/layout/style change and no new PNG matrix authorized                  |

## Regression detail

- pending shared refresh + actual Search refresh + late error: old Recent becomes unavailable while
  fresh Search remains visible;
- the reverse order through actual dashboard refresh: fresh Recent remains visible while old
  Search becomes unavailable;
- pending refresh + Search refresh + late success: only still-current Recent receives the renewed
  transport; a later Recent delivery failure does not hide fresh Search and does not issue a
  second automatic item request;
- when both original occurrences remain applicable, one protected request still supplies shared
  success or shared unavailable state;
- the existing changed-URL/changed-expiry test still proves one automatic request across renewed
  grants.

The request counts and visible DOM states are asserted rather than inferred from helper state.

## Evidence, warnings and limitations

The ignored evidence root is `artifacts/renovation-2026/R3B3-20261029-01/`. It contains the exact
red baseline and final focused/full/lint/format/i18n/build logs. Metadata added after the final
documentation commit records the tested application SHA, final documentation SHA, command exit
codes and inherited gate references. The sanitized ZIP is generated last and is reported with its
SHA-256 in the handoff.

Existing build warnings remain unchanged. Initial bundle size is `667.76 kB`; `home-page.scss` is
still `7.98 kB`, and the inherited Catalogue workspace/media-review styles remain at their existing
budget boundary. R3B.3 changes no stylesheet and causes no hard budget error.

This bounded component regression does not replace the accepted R3B.2 real-stack evidence. It also
does not exercise production, real users or real Catalogue data. R3C workspace/navigation,
Navigator, selected-Collection scope, Analytics, R6, factory and release work remain separate
approvals.

Production was unchanged and `NOT TESTED`. No PR, main merge, production migration, deployment or
release candidate was created. Stop after normal branch push pending independent acceptance.
