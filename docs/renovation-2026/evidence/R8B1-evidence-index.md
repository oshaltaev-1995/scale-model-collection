# R8 Phase B, block 1 — evidence index

**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`  
**Material base:** `0dbc703424636dda8fd1289ea7e410d78f087755`  
**Branch:** `codex/renovation-r8b1`

The ignored evidence root is
`artifacts/renovation-2026/R8B1-20261108-01/`. It contains:

- exact optimized build and Compose-stack logs;
- raw original and final browser-run logs for stories A–F;
- two exact external-runner diffs/hashes where an inherited test assertion, rather than RC1, was
  defective;
- invitation/Mailpit, guest-network, money-input, database-postcondition and offline Portable
  structured results;
- 34 original screenshots across EN/RU, Light/Dark and 1440/768/390/320 CSS px;
- exact fixture/database/object cleanup and free-port evidence;
- committed documentation/runner snapshots and Git lineage;
- a payload `SHA256SUMS` manifest verified after separate extraction.

The ZIP is assembled after a Git-derived snapshot commit. The final documentation commit records
the snapshot SHA and external ZIP SHA-256 below. Credentials, production data, unrelated environment
material and package volumes are excluded.

## Final snapshot and archive

- Git-derived evidence snapshot: `9e4126790a000c52fff9b169fd8dd020aaaa616c`
- Evidence ZIP:
  `artifacts/renovation-2026/R8B1-20261108-01-evidence.zip`
- SHA-256: `623f1082256d2dd549812f60724068aa74abc7f3ef0c43f4a789adf9528af91f`
- Verification after separate extraction: `78/78` payload hashes.

This checksum note is the only intended documentation delta after the snapshot commit. The final
documentation SHA is reported after push.

Production remains **NOT TESTED / NOT DEPLOYED**.
