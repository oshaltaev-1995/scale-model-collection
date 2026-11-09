# R8B4 evidence index

**Frozen application:** `081f41ea33e1694366652384b61279c0e219fff6`

**Materials base:** `5667c047ab393f48766ae560deff298f7f87c66f`

**Evidence snapshot:** `TO_BE_RECORDED`

**Final documentation:** `TO_BE_RECORDED`

**Archive:** `R8B4-20261109-01-evidence.zip`, external SHA-256 `TO_BE_RECORDED`

The archive is a sanitized copy of package evidence. `SHA256SUMS` covers each payload except the
manifest itself; the manifest is verified after extraction to a separate directory. `FILE-LIST.txt`
is an inventory, not a hash manifest.

| Evidence                            | Archive path                                                                              | Meaning                                                                             |
| ----------------------------------- | ----------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| contrast JSON and two original PNGs | `results/contrast-recheck-rc1.json`, `screenshots/`                                       | six requested sequences, actual roles, computed samples, inspected settled captures |
| populated restore result/log        | `results/restore-0071-0077.json`, `logs/restore-0071-0077.log`                            | exact 0071→0077 DB/storage/application/worker/private/Catalogue/R7 result           |
| existing guarded restore logs       | `logs/infra2b-*`, `logs/p7-13-*`, `logs/p7-14-*`                                          | current/historical recovery and local deployment-safety simulations                 |
| backend raw gate                    | `logs/backend-check.log`                                                                  | complete 2357/4/1 result and nonzero cause                                          |
| corrected-mount probe               | `logs/backend-failing-test-corrected-mount.log`                                           | exact missing-mount test passes; not substituted for the red aggregate              |
| frontend gates                      | `logs/frontend-*`                                                                         | unit, format, lint, i18n, optimized web/native and output contracts                 |
| standard E2E raw/inventory          | `logs/e2e-standard.log`, `results/e2e-failure-inventory.txt`                              | 134/61/52 and exact failed cases                                                    |
| audits and composition              | `results/*audit*`, `results/*sbom*`, `logs/*vulnerability*`, `logs/local-composition.log` | full/production dependency and disposition inputs                                   |
| Git/docs snapshots                  | `git/`, `docs-snapshot/`, `runners/`                                                      | exact lineage, package documents and executed runner sources                        |
| cleanup                             | `logs/cleanup.log`                                                                        | isolated projects/resources removed and package ports free                          |

The R8B3/R8B3.1 archives remain historical and are not repackaged. Production, immutable registry
digests, image publication/scanning and deployed facts are not claimed.
