# R7B.3 evidence index

**Package:** R7B.3 exact Owner binding, parent-phase serialization and compound replay

**Evidence root:** `artifacts/renovation-2026/R7B3-20261102-01/`

**Exact base:** `3dca538dd105d4f31959a59c035ef7cb298f1f66`

**RED commit:** `69996c886d5c0644ad0f3bbefef9a45595d6210f`

**Tested implementation:** `10cf67691131713db1b5d1ac3c1d79c16d8a1cd8`

**Final documentation SHA:** see final Git metadata and external handoff

## Contents

- `logs/`: exact-base RED, compound RED, focused/final backend, migration and static gate output;
- `patches/`: RED, implementation and cumulative review patches;
- `contracts/`: exact-Owner, current-role, parent-phase and compound-replay matrices plus
  two-session concurrency traces and source/test/migration map;
- `metadata/`: Git lineage/state, command ledger, schema snapshot and cleanup proof;
- `FILE_INVENTORY.tsv`: path and byte size for every payload file;
- `SHA256SUMS`: SHA-256 for every payload file including the inventory, excluding itself;
- detached ZIP checksum: stored outside the ZIP to avoid a circular manifest.

The archive contains no credentials, personal data, production data, raster/media object or
provider payload. Raw logs are from isolated synthetic PostgreSQL only. Storage object count is zero
by construction because Garage was not started.

## Interpretation

The controlling final gates are `logs/010-focused-final.log` and `logs/009-full-backend.log`.
Earlier intermediate logs are retained rather than relabelled. `logs/002-expanded-exact-base-red.log`
is the complete exact-base RED run; `logs/004-compound-identity-red.log` records the subsequently
expanded identity cases.

Evidence supports a local package verdict only. It is not production, deployment, R7C, provider,
storage or browser evidence. Independent acceptance remains pending.
