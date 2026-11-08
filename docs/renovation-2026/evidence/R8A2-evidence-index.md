# R8A.2 evidence index

**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`
**Material base:** `1b9c5e02b0aaaa061d9a19496944968a17377fb4`

The ignored evidence root is `artifacts/renovation-2026/R8A2-20261108-01/`. It contains:

- full local/remote Git object and parent resolution;
- original R8A.1 ZIP checksum and `13/13` extracted-manifest verification;
- five byte-for-byte snapshot-to-Git-blob comparisons;
- exact R7 route dependency/service-guard source excerpts and contract lines 448–451;
- corrected registry excerpts and R3C.2 application/harness/docs lineage;
- denominator and documentation validation logs;
- the exact committed R8A.2 document snapshots.

The new ZIP is assembled only after the snapshot commit, and the final documentation commit records
the Git-derived snapshot SHA and external ZIP SHA-256. The old R8A.1 archive is retained unchanged;
the new archive is a correction/evidence package, not a reconstruction of it.

No production data, credential, database/storage export, raster/media artifact or runtime test
output is added.
