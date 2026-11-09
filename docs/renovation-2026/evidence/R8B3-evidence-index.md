# R8B3 evidence index

## Binding

- materials base: `213317ce0c6c0c39622c4e17f8f365d5f4d96292`;
- frozen tested application: `081f41ea33e1694366652384b61279c0e219fff6`;
- Alembic sole/current: `20261108_0077`;
- evidence snapshot commit: `TO_BE_RECORDED`;
- final documentation commit: `TO_BE_RECORDED`;
- evidence directory:
  `artifacts/renovation-2026/R8B3-20261109-01/`;
- evidence ZIP: `TO_BE_RECORDED`;
- external ZIP SHA-256: `TO_BE_RECORDED`.

## Primary claims

| Claim                                              | Authoritative payload                                                                   |
| -------------------------------------------------- | --------------------------------------------------------------------------------------- |
| 51 explicit Angular route records plus wildcard    | `matrix/router-source-count.txt`, route/action matrix                                   |
| 30 new + 22 inherited route closure                | route/action matrix; `results/route-action-matrix.json`                                 |
| 18 action-family closure                           | route/action matrix                                                                     |
| Chromium real-stack journey                        | `results/route-action-matrix.json`, log `111`                                           |
| Chromium/Firefox/WebKit versions and common subset | `results/cross-browser-accessibility.json`, log `107`                                   |
| nine axe scans                                     | `results/cross-browser-accessibility.json`                                              |
| actual 100/200/400% browser zoom                   | `results/browser-zoom-manual.json`, snapshot HTML, logs `104`–`105`, screenshots `12-*` |
| visual states                                      | `screenshots/`, `results/screenshot-sha256.txt`                                         |
| frozen RC1 and materials lineage                   | `git/` payloads                                                                         |
| schema/fixture/stack cleanup                       | `logs/` cleanup payloads and run report                                                 |

## Final screenshot set

The final set contains the route runner's 11 images, three cross-browser Support images and three
actual zoom images. `results/screenshot-sha256.txt` is the authoritative hash list. A former
development-only `01-login-error` capture is excluded from the final set; its associated failed
runner logs remain.

## Archive construction

The archive contains this index, package/report/matrices, runner sources, raw logs/results,
original screenshots, Git/schema/cleanup evidence and a payload `SHA256SUMS`. The ZIP hash is kept
outside the archive to avoid a circular digest. Verification extracts to a new temporary directory
and checks every listed payload there.

## Limits

- physical Safari/iPhone, Android/native-device and real screen reader: `NOT TESTED`;
- separate text-only enlargement: `NOT TESTED`;
- production: `NOT TESTED / NOT DEPLOYED`;
- no full backend/Angular/release gate was repeated; the frozen RC1 build and focused acceptance
  routes were used, while unchanged accepted evidence is cited explicitly.
