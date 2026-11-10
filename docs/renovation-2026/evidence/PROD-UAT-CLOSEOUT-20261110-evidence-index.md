# PROD-UAT-CLOSEOUT-20261110 — evidence index

See the [run report](../reports/2026-11-11-PROD-UAT-CLOSEOUT.md) and [package](../packages/PROD-UAT-CLOSEOUT-20261110.md). The exact deployed application is `4b6cf318d088e3774e1f50ddd16c90629c51763a`; the optimized local browser application is `62d5eb9b4c5632b132c0b53cb6a432f30e2560bc`, differing only in one subsequent exact E2E locator. `main` is the release; this package branch carries documentation and sanitized runner sources after it.

The local package root is `artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/`. Its distributable ZIP contains these explicitly reviewed groups:

| Group | Evidence |
| --- | --- |
| Visual and browser | `visual-review-ledger.json` / `.md`, `visual-original-review-manifest.json`, route/secondary controls originals, same-fixture comparisons, genuine optimized browser workflows and actual Chrome zoom receipts |
| Tests and cleanup | Bounded PostgreSQL/Garage helper and real workflow receipts, lint/build reports, raw sanitized CI logs with exact source hashes, complete candidate and exact-main runs, fixture teardown and local ports |
| Release | Workflow results, immutable digests and revision binding, SPDX and sanitized provenance, Trivy reports, exact-source and package staging checks |
| Production | Sanitized backup/restore and preflight, seven-review recovery and anonymous public delivery, exact purge/repeat/retention receipts, smoke, actual Owner browser bundle and operational observation |
| Git | Exact package/documentation and runner Git blobs from the snapshot; archive SHA-256 and later index commit are handed off separately |

`FILE-INVENTORY.txt` lists archive files. `SHA256SUMS` hashes every payload file including that inventory and excludes itself. Packaging verifies ZIP entries, separately extracts all bytes, checks the entire manifest and compares documentation/runner snapshots to Git. The later archive-binding index entry records the actual snapshot and ZIP SHA-256 without embedding a circular hash or claiming a future commit in the archive.

The original Owner UAT archive, signed requests, raw traces, exact private replay manifests, production credentials and private provider paths remain outside distribution. No screenshots of real personal items are distributed. Protected production records remain available to the operator outside the ZIP.

## Verified archive binding

- Snapshot: `e8a7cf4b0ba2c81bb579466cffda6a61c03583c1`, direct child of the exact deployed application SHA above. The 17 changed Git files are only documentation and sanitized evidence runners.
- ZIP: `artifacts/renovation-2026/PROD-UAT-CLOSEOUT-20261110/final-evidence/PROD-UAT-CLOSEOUT-20261110-evidence.zip` (42,565,993 bytes).
- External SHA-256: `8d2c21f2edd909dcc04758f2917bbd0e37b9b432cc3a0a1542253b333bd32464`.
- Separate extraction verified 620/620 payload hashes and 17/17 Git blobs; 621 inventory entries include the hash manifest itself.
- The archive-binding commit changes only this index and remains outside the ZIP. The final full Git SHA is supplied in the handoff.
