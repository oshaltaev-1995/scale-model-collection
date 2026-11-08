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

## Final snapshot and archive

- Git-derived R8A.2 snapshot:
  `17675d99e61db26299f57477ee57a17715db7704`
- Evidence ZIP:
  `artifacts/renovation-2026/R8A2-20261108-01-evidence.zip`
- SHA-256:
  `450f6af7aa76f67d1d7ff5c23e7aea350b2f67732efdb9ff4247ccb6ad221a89`
- Verification after separate extraction: `15/15` payload hashes.
- Snapshot verification: all six committed document copies match their Git blobs byte-for-byte.

This final index/checksum note is the only intended documentation delta after the snapshot commit;
the final documentation SHA is reported from Git after this note is committed and pushed.

No production data, credential, database/storage export, raster/media artifact or runtime test
output is added.
