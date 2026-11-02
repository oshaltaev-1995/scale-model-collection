# R7C evidence index

**Run:** `R7C-20261102-01`

**Repository branch:** `codex/renovation-r7c`

**Exact accepted base:** `c62feb897c4e7a9fd15d5b23738bdfa6939d7aa0`

**Evidence root:** `artifacts/renovation-2026/R7C-20261102-01/`

**Archive:** `artifacts/renovation-2026/R7C-20261102-01.zip`

**External archive SHA-256:** adjacent
`artifacts/renovation-2026/R7C-20261102-01.zip.sha256` and final handoff; it is deliberately not
embedded in the archive payload

The ignored evidence package contains:

- command manifest with exit statuses and sanitized environment description;
- exact-base RED, focused registration, cumulative R7, manual/media compatibility and complete
  backend logs;
- Ruff, mypy and Alembic head/current/drift/round-trip/fresh-chain logs;
- PostgreSQL and Garage fixture residual checks;
- source and Git state snapshots;
- payload inventory and SHA-256 manifest;
- archive extraction verification.

No raster screenshot or generated image is part of R7C. Fixture raster bytes are synthetic and
exist only in the isolated test storage during execution. Production was not accessed or tested.
