# R8B4.1 release gates, regression correction and RC2 — run report

**Date:** 2026-11-09, Europe/Helsinki

**Status:** local verification complete; independent acceptance pending

**RC1 base:** `081f41ea33e1694366652384b61279c0e219fff6`

**RC2 tested/final application:** `71cabb9fb4e8e1f5c43ac2112637df31324474ce`

**Materials base:** `ea8b64ed04a5d4f2a76c77659fee3a109379bc3e`

**Historical R8B4 evidence:** snapshot `f5133eb73a8222eea50fbf5e9a1cf0015086d3c9`,
ZIP SHA-256 `0714e002de56954803a04a0155790900879ad7bf652037dc3ceadd6882d2d0e0`;
retained unchanged.

**Evidence archive/final materials SHA:** recorded in the final handoff after the snapshot and
documentation commits exist.

## Corrections

The backend mount omission is corrected with one read-only
`./compose.backup-test.yaml:/compose.backup-test.yaml:ro` entry. No deployment mount changes.

The 52 baseline E2E failures are reconciled in the attached registry. Fifty-one were obsolete
fixture/selector/canonical-URL assumptions relative to already accepted current product contracts;
one shared Home CTA contrast defect was real and received the bounded semantic-token correction.
No skip, timeout increase, Axe disablement, authorization weakening or data assertion removal was
used. Two further latent mock persona gaps discovered by the complete repeat were corrected and
retained as regression tests.

## Executed result

| Gate                           | Result                                                                                                                                                         |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| backend format/check/mypy/full | PASS: Ruff format/check, mypy and 2358 passed / 4 explicit opt-in skips / 2 deprecation warnings                                                               |
| original mail opt-ins          | PASS: 2 selected Mailpit integration cases / 28 deselected                                                                                                     |
| original Docker-CLI opt-ins    | 5/5 PASS on the host with local Docker CLI                                                                                                                     |
| Alembic                        | PASS: current/head `20261108_0077`; no new upgrade operations (two inherited dialect-option warnings)                                                          |
| Angular                        | 103 files, 786/786 PASS                                                                                                                                        |
| Prettier/lint/i18n             | PASS; 3849 EN / 3849 RU                                                                                                                                        |
| optimized web/native           | PASS; 694.56 kB initial / 162.14 kB transfer; inherited warnings, no hard error                                                                                |
| supported project Playwright   | PASS: 186 passed / 61 explicit skips; includes seeded real R1B API/browser case and exact fixture cleanup                                                      |
| live priority                  | PASS: contrast 4.8528:1, Axe 0; Quick Add 503→201; expiry read 401                                                                                             |
| pip-audit production/full      | 0 / 0 vulnerabilities                                                                                                                                          |
| npm audit production/full      | 0 / 16 moderate development findings                                                                                                                           |
| populated restore/API/worker   | PASS at exact RC2 SHA: populated 0071→0077, eight exact Garage objects, API/worker/private media/Catalogue smoke and R7 seal trigger; isolated project removed |

The backend suite's four ordinary aggregate skips are two explicitly opt-in Mailpit tests and two
tests requiring a Docker CLI inside the hermetic backend container. Mailpit is run through its
guarded project command; the two Docker-gated cases pass through the host-local Docker CLI selection
(5/5 file total). The standard Playwright skip registry distinguishes project-runner R1B execution,
60 other specialized real-stack guards and one capture-only test.

## Residual boundaries

- Full npm audit retains 16 moderate development-tool findings requiring a separately coordinated
  lint/toolchain version decision. Production-only npm remains zero.
- Existing initial/component build warnings are unchanged in policy; no budget is raised.
- Physical devices, packaged native runtime and VoiceOver are `NOT TESTED`.
- Local SBOM/image facts do not provide the immutable published digest, registry scan/provenance or
  protected-environment backup required before a closed deployment decision.
- Production is unchanged and `NOT TESTED / NOT DEPLOYED`.

RC2 is handed to independent acceptance only. No PR, merge, tag, registry publication, release or
deployment occurred.
