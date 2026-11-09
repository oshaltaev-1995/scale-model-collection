# R8B4.1 evidence index

Evidence root: `artifacts/renovation-2026/R8B41-20261109-01/final`.

| Evidence              | Paths                                                                                                                                          | Meaning                                                                                            |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| RC1 RED               | `../results/priority-live.json`, `../logs/priority-live-rc1-red.log`, R8B4 `logs/e2e-standard.log`                                             | reproduced CTA defect, real Quick Add/session controls and original 52/61 gate result              |
| RC2 live GREEN        | `priority-live-final-sha/results/priority-live.json`, `priority-live-final-sha/screenshots/*.png`                                              | settled contrast/Axe, 503→201 exact item, 401 private-shell removal at exact final application SHA |
| backend               | `logs/backend-check.log`, `logs/backend-docker-cli-opt-in.log`, mail and Alembic logs                                                          | exact mount, full suite, Docker-host opt-in cases, mail opt-in and sole/current/drift              |
| standard browser      | `logs/e2e-standard-green-project.log`                                                                                                          | supported project runner including real R1B fixture                                                |
| frontend              | `logs/frontend-test.log`, format/lint/i18n and web/native build logs                                                                           | 786 unit tests, 3849/3849 and optimized outputs                                                    |
| dependency/security   | `security/*`, `composition/*`, `R8B41-dependency-disposition.md`                                                                               | before/after audit facts, reverse paths and CycloneDX inventories                                  |
| restore applicability | `restore/*`, `logs/restore-0071-0077.log`                                                                                                      | final dependency image over populated 0071→0077 restore, API/worker and object checks              |
| reconciliation        | `R8B41-e2e-failure-reconciliation.md`, `R8B41-standard-e2e-skip-registry.md`                                                                   | each original failure and skip condition                                                           |
| archive integrity     | `FILE-LIST.txt`, `SHA256SUMS`, extraction verification and external SHA-256 `27df6d3e9d5efdfdac729c44a0502084cb6ee1782403b045df91d327ccd4aea4` | 62/62 non-circular payload hashes pass after separate extraction                                   |

Screenshots are original 390×844 viewport captures and were inspected at original resolution. No
password, session token, production target, private production datum or storage credential belongs
in the distributable archive.

The archive documents materials snapshot `f4676d8c28d25ba9d48d5eefe99cc23d1a114353` and tested
application `71cabb9fb4e8e1f5c43ac2112637df31324474ce`. The subsequent final documentation commit only
records the already-built archive checksum and handoff state; its SHA is supplied alongside the
archive rather than circularly embedded in it.
