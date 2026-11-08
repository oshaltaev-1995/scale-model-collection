# R7I evidence index

**Package:** R7I cumulative R7 acceptance and R8 handoff

**Frozen R7 checkpoint:** `f6427647fd2ba5d1819e0942fedbdba1319895c6`

**R7H.5 tested source:** `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0`

**Schema head:** `20261108_0077`

**Final documentation SHA / ZIP SHA-256:** populated by the final Git/evidence closeout; a commit
or archive cannot contain its own final digest

## Authoritative R7I documents

- [package](../packages/R7I-cumulative-r7-acceptance-r8-handoff.md)
- [run report](../reports/2026-11-08-R7I-cumulative-r7-acceptance-r8-handoff.md)
- [cumulative acceptance matrix](../design/R7I-cumulative-acceptance-matrix.md)
- [controlled media recovery contract](../design/R7-controlled-media-recovery-contract.md)
- [ADR-R7-001](../adr/ADR-R7-001-controlled-media-recovery-foundation.md)

## Historical archives verified by R7I

| Package   | Archive                              | External SHA-256                                                   | Internal manifest |
| --------- | ------------------------------------ | ------------------------------------------------------------------ | ----------------- |
| R7B.4     | `R7B4-20261102-01.zip`               | `2a1717431ca5d644efb6ba6f36930c3db3b0318f978eb3644a3f516d829b3c16` | `56/56` pass      |
| R7C       | `R7C-20261102-01.zip`                | `e78dfa6cab646c0b0b7319cd0b08c925268f4ee79b8c92e7bf2d0519dbefe72d` | `78/78` pass      |
| R7D       | `R7D-20261102-01.zip`                | `11401b9f56398372177373ea7eb03d8cb0e4faf06252412066a96cd1d7c0b174` | `34/34` pass      |
| R7E.1     | `R7E1-20261103-01.zip`               | `387944cc792322bcdb77f07ca06f97502e24b9d81030ceda9caaaf159802b774` | `17/17` pass      |
| R7F.1     | `R7F1-20261103-01-evidence.zip`      | `9a33de6ead5602c74006fdeb102ce060949897bea491cfabf30e15d9fdce584b` | `66/66` pass      |
| R7G.3     | `R7G3-20261107-01-evidence.zip`      | `17c38ccbd30441264422f669351c38494b2a3bf161e66ea412cac9642152563e` | `77/77` pass      |
| R7G.4     | `R7G4-20261108-01-evidence.zip`      | `14077169515b9b0f1cca92161b8fd8539b8ecc4925631b1e0e4f48261611a239` | `47/47` pass      |
| R7H rerun | `R7H-RERUN-20261108-01-evidence.zip` | `941382ee7a03cbb35cc6d40016d1a479965b0751b0bf640f4888ef6365bb4408` | `26/26` pass      |
| R7H.3     | `R7H3-20261108-01-evidence.zip`      | `dc0c790b7c1dc1681ae520fbff252ba13da4aeb2cc47e44058f8b31665028406` | `61/61` pass      |
| R7H.5     | `R7H5-20261108-01-evidence.zip`      | `f357e4d4969ef3aa84e739ecb92a952a7640fc5c5dc6f2639cf59b411cffef86` | `20/20` pass      |

All available historical sidecars match. The R7H rerun archive has no historical external sidecar;
its external digest above was calculated during R7I. Its internal payload manifest still verifies
in full. R7I does not modify or repackage any historical archive.

## Compact R7I archive payload

The package artifact is `artifacts/renovation-2026/R7I-20261108-01-evidence.zip`. It contains:

- snapshots of the R7I package, report, matrix and evidence index;
- `archive-verification.log` with ZIP/sidecar/payload results;
- `source-applicability.log` with exact path diffs, migration chain and hashes;
- Alembic head, documentation validation and final Git state;
- file inventory and payload SHA-256 manifest.

It intentionally does not duplicate old large archives, credentials, private data, provider
payloads, raster artifacts or production material. The archive is checked after separate extraction.

## Evidence provenance and limitations

- P1–P8 are automated synthetic pilot evidence, not a live-provider or human-operated run.
- R7H.3 browser evidence is `7 passed / 17 expected project skips`; it is not a physical-device or
  assistive-technology test.
- R7H.5 local restore is PostgreSQL/Garage/restic evidence, not Cloud.ru/production restore.
- Optimized native build evidence is a build gate, not a native-device acceptance result.
- No production state, live provider, research endpoint or real user/Catalogue data was accessed.

**Verdict:** `R7I LOCAL PASS — CUMULATIVE R7 READY FOR INDEPENDENT ACCEPTANCE`.

Independent cumulative R7 acceptance remains pending. R8 has not started.
