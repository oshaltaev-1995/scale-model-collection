# R8B3.1 evidence index

Frozen application: `081f41ea33e1694366652384b61279c0e219fff6`.

Materials base: `3ad0b6320e5de2e8485373833b3e72f1b9e2d314`.

Evidence snapshot SHA: `d5838ddb3a17ed611be39362114a025436236ba0`.

Final documentation SHA: reported externally after the closeout commit.

Delta archive: `artifacts/renovation-2026/R8B31-20261109-01-evidence.zip`, external SHA-256
`49b2d3a6097e3fd52349c80615c90f520ae2190984034c8be65569ab6fb5dff2`.

Historical input remains unchanged:

- R8B3 evidence snapshot `26e428c39c9085ee688e2ec179d3ea458f2b0802`;
- original ZIP SHA-256 `14c41e6f8ae8150dabe6a115a6f67956dbdbc8c691a1820c63482c90cdfccc4a`.

## Payload map

| Evidence                                      | Path in archive                                                                             | Meaning                                                                |
| --------------------------------------------- | ------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| exact route/UI/keyboard/story/contrast result | `results/interface-delta.json`                                                              | 44 passed assertions and exact IDs/measurements                        |
| settled capture result                        | `results/settled-captures.json`                                                             | Admin exact result and loaded closed-menu Owner workspace              |
| three-engine action                           | `results/cross-browser-action.json`                                                         | Appreciate false→true→false in Chromium/Firefox/WebKit                 |
| native browser result                         | `results/native-browser-smoke.json`                                                         | Firefox text-only/normal zoom, Safari smoke and exact NOT TESTED rows  |
| route/action ledger                           | `docs-snapshot/.../R8B31-route-action-reconciliation.md`                                    | 52 routes and 18 action families at honest evidence levels             |
| technical plan                                | `docs-snapshot/.../R8B31-technical-acceptance-plan.md`                                      | migration/restore/build/advisory/release boundaries                    |
| UI runners                                    | `source-snapshot/runners/`                                                                  | exact external runners, with secrets supplied only through environment |
| screenshots                                   | `screenshots/`                                                                              | inspected original PNG/JPEG files and manifest                         |
| cleanup                                       | `logs/*cleanup*`, `logs/residual-db-check-final.log`, `logs/stack-cleanup-verification.log` | exact fixture and stack removal                                        |
| Git                                           | `git/`                                                                                      | frozen app, materials lineage, changed paths and final state           |

`SHA256SUMS` hashes every archive payload except itself. `FILE-INVENTORY.txt` is a name/size
inventory, not a content-hash manifest. The external archive checksum is stored beside the ZIP.
Archive acceptance requires extraction to a separate directory and successful verification of all
payload hashes. The final archive contains 57 hashed payloads; a separate extraction verified
`57/57` successfully.

## Screenshot set

The compact set covers authenticated and guest Dark mobile menus, loaded Reviewer media, loaded
Notifications, settled Admin search, loaded closed-menu Owner workspace, one meaningful Post
action in three engines, native Firefox text-only/normal 200% and desktop Safari. Every original
was inspected at its native dimensions. The screenshot manifest records SHA-256, dimensions,
locale/theme and settled-state assertion.

No production data, credentials, signed URLs, private originals or literal synthetic fixture
passwords are included. Production remains `NOT TESTED / NOT DEPLOYED`.
