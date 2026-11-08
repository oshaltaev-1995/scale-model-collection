# R8A.1 evidence index

**Frozen tested RC1:** `081f41ea33e1694366652384b61279c0e219fff6`
**R8A base:** `683d2670242d4442a9c183b24bd34424b1990163`

## Reused, independently confirmed evidence

- Original archive:
  `artifacts/renovation-2026/R8A-20261108-01-evidence.zip`
- External SHA-256:
  `a8a41d1e32368fe8bbbd63c82144a72f4b37f83764d4d01656ea7f98e859fdcf`
- Snapshot commit: `6cd98d55edc8f378d21c4ea5bac0895df2b9e660`
- Backend JUnit: `R8A-20261108-01/raw/rc1-critical-seams.xml` (`36/36`)
- Angular JUnit: `R8A-20261108-01/raw/rc1-focused-angular.xml` (`255/255`)

R8A.1 does not copy or relabel those runs as new. It adds a traceability archive containing the
corrected docs, Git/source mappings, input-diff proof, manifest and documentation validation logs.

## New archive contract

The ignored archive root is `artifacts/renovation-2026/R8A1-20261108-01/`. Its payload contains no
credentials, production data, database/storage export or raster/media artifact. `SHA256SUMS` covers
every payload file except itself; verification is repeated after extraction. The ZIP hash is stored
outside the archive to avoid a circular hash.

- Corrected material/evidence-source commit:
  `e296d8278337bfd12a30ae8e808c057701111bf2`
- Archive:
  `artifacts/renovation-2026/R8A1-20261108-01-evidence.zip`
- External SHA-256:
  `1ba7d8cfa5fe5df9805380c751e8e12a285d8190ba977c90c73b840a4c2d5193`
- Verified after extraction: `13/13` payload hashes.

## R8A.2 correction to the commit reference

The full SHA above was entered incorrectly after the archive snapshot. It is not a Git object. The
actual parent of final R8A.1 commit `1b9c5e02b0aaaa061d9a19496944968a17377fb4`, confirmed by local
and remote Git, is `e296d8268dca4c8d53f4730b5e063987c28972d3`. The short prefix `e296d82`
masked the transcription error.

The original ZIP was not reconstructed or overwritten. Its SHA-256 remains
`1ba7d8cfa5fe5df9805380c751e8e12a285d8190ba977c90c73b840a4c2d5193`; its internal manifest
passes `13/13`, `raw/git-lineage.log` records the actual `e296d826...`, and all five document
snapshots match the corresponding Git blobs at that commit byte-for-byte. Therefore the original
archive is authentic evidence for `e296d826...`; only the later manual full-SHA annotation was
wrong. The R8A.2 report/evidence index is the current correction notice; historical files and ZIP
remain unchanged.

The final report records the tested RC1 SHA separately from the later documentation SHA. Production,
Cloud, live providers, device/AT and legal review remain untested.
